"""Real temporary Git repositories and subprocesses; no application source touched."""

import argparse
import json
import os
import runpy
from unittest.mock import patch
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import audit
import classes
import repair_gate as gate
import triage


class PairedDeliveryTests(unittest.TestCase):
    def setUp(self):
        fixture = SCRIPTS.parents[1] / 'design-review/test_review.py'
        helpers = runpy.run_path(str(fixture))
        self.runner = helpers['runner']
        self.pair = helpers['RunnerTests']()
        self.addCleanup(self.pair.doCleanups)
        self.pair.setUp()
        self.current = dict(root=str(self.pair.root), head=self.pair.head)
        self.request = 'Confirm every operation.'

    def review(self, number=1):
        folder = self.pair.history/f'launch-{number:04d}/design'
        return dict(review_history=str(self.pair.history), session='review-design',
                    prompt=gate.artifact(folder/'prompt'), report=gate.artifact(folder/'report.json'),
                    trace=gate.artifact(folder/'trace.jsonl'))

    def test_full_pair_and_session_required(self):
        self.pair.launch('focused', original=self.request)
        first = self.review()
        with self.assertRaisesRegex(ValueError, 'latest full'):
            gate.check_paired_review(first, self.current)
        self.pair.launch(original=self.request)
        second = self.review(2)
        gate.check_paired_review(second, self.current)
        with self.assertRaisesRegex(ValueError, 'latest full'):
            gate.check_paired_review(first, self.current)
        with self.assertRaisesRegex(ValueError, 'session'):
            gate.check_paired_review(dict(second,session='wrong'), self.current)
        copy = self.pair.root.parent/'copied.json'
        copy.write_bytes(Path(second['report']['path']).read_bytes())
        with self.assertRaisesRegex(ValueError, 'review_history'):
            gate.check_paired_review(dict(report=gate.artifact(copy)), self.current)

    def approved(self, priority, action):
        with patch.dict(os.environ, ISSUE='design', PRIORITY=priority):
            self.pair.launch(original=self.request)
        plan = self.pair.root.parent/'plan.md'
        plan.write_text(f'# V2\nAction: {action}\nRequest: "Confirm every operation."\nDecision: D1 notify once\n'
                        'Alternatives:\n- Coordinate two writers\nVerification: count events\nLimitations:\n- Offline only')
        with patch.dict(os.environ, PLAN_STATUS='agreed'):
            self.pair.discuss(plan.read_text())
        self.runner['approve'](self.pair.history,plan)
        return self.review()

    def test_pending_change_blocks_delivery(self):
        review = self.approved('decision','change')
        with self.assertRaisesRegex(ValueError, 'implement the approved change'):
            gate.check_paired_review(review, self.current)

    def test_essential_cannot_be_waived(self):
        review = self.approved('essential','retain')
        with self.assertRaisesRegex(ValueError, 'outstanding essential'):
            gate.check_paired_review(review, self.current)
        with self.assertRaisesRegex(ValueError, 'already reviewed'):
            self.pair.launch('focused', original=self.request)
        with patch.dict(os.environ, RESOLVE='design'):
            self.pair.launch(original=self.request)
        history = self.runner['records'](self.pair.history)[0]
        self.assertEqual([r['round'] for r in history], [1, 2])
        self.assertEqual(history[0]['head'], history[1]['head'])
        gate.check_paired_review(self.review(2), self.current)
        with self.assertRaisesRegex(ValueError, 'already reviewed'):
            self.pair.launch(original=self.request)

    def test_essential_change_still_needs_a_revision(self):
        self.approved('essential','change')
        with self.assertRaisesRegex(ValueError, 'already reviewed'):
            self.pair.launch(original=self.request)

    def test_retained_design_preserves_multiline_limitations(self):
        gate.check_paired_review(self.approved('decision','retain'), self.current)
        self.assertEqual(self.runner['outcome'](self.pair.history)['prior_limitations'], ['- Offline only'])


class RepairGateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="feedback-gate-")
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.evidence = self.root / "evidence"
        self.repo.mkdir()
        self.evidence.mkdir()
        self.cwd = Path.cwd()
        os.chdir(self.repo)
        self.git("init", "-q")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "user.name", "Isolated test fixture")
        Path("state.py").write_text("VALUE = 0\nKEEP = 0\n")
        Path("check.py").write_text(
            "import sys\n"
            "from pathlib import Path\n"
            "scope = {}\n"
            "exec(Path('state.py').read_text(), scope)\n"
            "label = sys.argv[3]\n"
            "if scope['VALUE'] != int(sys.argv[1]) or scope['KEEP'] != int(sys.argv[2]):\n"
            "    print(label + ' assertion failed')\n"
            "    sys.exit(1)\n"
            "print(label + ' passed')\n")
        self.git("add", ".")
        self.git("commit", "-qm", "reviewed fixture")
        self.base = self.git("rev-parse", "HEAD").strip()
        self.fix_cmd = [sys.executable, "-B", "check.py", "1", "0", "fix"]
        self.keep_cmd = [sys.executable, "-B", "check.py", "1", "0", "keep"]
        gate.run_receipt(self.fix_cmd, self.evidence / "before.json", "fail",
                         "fix assertion failed", 5)
        import decision
        self.before_decision = decision.source(self.repo)
        Path("state.py").write_text("VALUE = 1\nKEEP = 0\n")
        for label, command, old, new in (
                ("fix", self.fix_cmd, "VALUE = 1", "VALUE = 0"),
                ("keep", self.keep_cmd, "KEEP = 0", "KEEP = 1")):
            gate.run_receipt(command, self.evidence / f"{label}-clean.json",
                             "pass", label + " passed", 5)
            gate.run_receipt(command, self.evidence / f"{label}-killed.json",
                             "fail", label + " assertion failed", 5,
                             {"path": "state.py", "old": old, "new": new})
            gate.run_receipt(command, self.evidence / f"{label}-restored.json",
                             "pass", label + " passed", 5)
        self.files = {}
        self.put("classes", "## rule\n- rule: preserve neighboring behavior\n"
                 "- seen: r1 B1\n- sites:\n  - state.py | VALUE = 1 | fixed\n")
        self.put("triage", f"round: r1\ntests: {shlex.join(self.fix_cmd)}\n"
                 "## B1: fixture issue\n- verdict: REAL\n- user sees: wrong value\n"
                 "- reproduced: baseline fix assertion failed\n- reachable: fixture CLI\n"
                 "- today: reviewed value is zero\n- rule: value must be one\n"
                 "- class: rule\n- fix: owning value corrected\n- test: fix\n- mutation: M1\n")
        report = self.evidence / "report.md"
        report.write_text("SYNTHETIC UNIT TEST REVIEW. No actual reviewer. No findings.\n")
        prompt = self.evidence / "prompt.txt"
        prompt.write_text("SYNTHETIC review fixture: attack repair and preserved behavior.\n")
        trace = self.evidence / "trace.txt"
        trace.write_text("SYNTHETIC trace fixture, not real model execution.\n")
        baseline_context = self.evidence / "baseline-context.txt"
        baseline_context.write_text("SYNTHETIC original review: VALUE is wrong on base A")
        baseline_delta = self.evidence / "baseline.patch"
        baseline_delta.write_text("SYNTHETIC fixture: tests already tracked, no baseline edits")
        self.put("prereview", f"round: pre\nreview: {report}\nreviewed: {self.base}\n"
                 "## NONE: zero findings\n- verdict: NOT-A-BUG\n"
                 "- user sees: no additional issue\n- reproduced: inspected synthetic fixture\n"
                 "- rule: preserve both promises\n- class: none\n"
                 "- reason: explicit no-findings fixture, not a confirmed problem\n")
        self.files["audit"] = str(self.evidence / "audit.md")
        audit.cmd_init(argparse.Namespace(base=self.base, exclude=[], out=self.files["audit"]))
        content = Path(self.files["audit"]).read_text()
        for key in audit.FIELDS:
            content = content.replace(f"- {key}: \n", f"- {key}: fixture inspection\n")
        Path(self.files["audit"]).write_text(content)
        spec = self.evidence / "legacy-spec.json"
        spec.write_text(json.dumps([{"id": "M1", "path": "state.py",
                                    "old": "VALUE = 1", "new": "VALUE = 0",
                                    "cmd": shlex.join(self.fix_cmd)}]))
        self.files["mutations"] = str(self.evidence / "mutations.jsonl")
        subprocess.run([sys.executable, "-B", str(SCRIPTS / "mutate.py"), str(spec),
                        "--log", self.files["mutations"]], check=True, capture_output=True)
        gate.run_receipt(self.fix_cmd, self.evidence / "suite.json", "pass", "fix passed", 5)
        self.manifest = {
            "version": 1, "base": self.base, "snapshot": gate.snapshot(), **self.files,
            "repairs": [{"id": "B1", **{k: "fixture contract inspection" for k in
                         ("rule", "entry", "consumers", "endings", "negative", "oracle")},
                         "before": str(self.evidence / "before.json"),
                         "baseline": {"snapshot": gate.load(self.evidence / "before.json")["snapshot"],
                                      "context": gate.artifact(baseline_context),
                                      "delta": gate.artifact(baseline_delta)},
                         "tests": [self.obligation("fix", "repair"),
                                   self.obligation("keep", "preserve")]}],
            "review": {"snapshot": gate.snapshot(), "reviewer": "SYNTHETIC test reviewer",
                       "session": "SYNTHETIC test session", "scope": "repair-and-preservation",
                       "prompt": gate.artifact(prompt), "report": gate.artifact(report),
                       "trace": gate.artifact(trace), "covered": ["B1/fix", "B1/keep"],
                       "findings": ["NONE"]},
            "suites": [str(self.evidence / "suite.json")]}
        self.manifest_path = self.evidence / "manifest.json"
        self.save()

    def tearDown(self):
        os.chdir(self.cwd)
        self.temp.cleanup()

    def git(self, *args):
        return subprocess.check_output(["git", *args], text=True)

    def put(self, key, text):
        path = self.evidence / f"{key}.md"
        path.write_text(text)
        self.files[key] = str(path)

    def obligation(self, label, role):
        return {"id": label, "role": role, "promise": "a distinct observable promise",
                "contrast": "changed storage boundary",
                "pass": str(self.evidence / f"{label}-clean.json"),
                "mutation": str(self.evidence / f"{label}-killed.json"),
                "restored": str(self.evidence / f"{label}-restored.json")}

    def save(self):
        self.manifest_path.write_text(json.dumps(self.manifest))

    def blocked(self, pattern):
        self.save()
        with self.assertRaisesRegex((ValueError, KeyError), pattern):
            gate.check_manifest(self.manifest_path)

    def attach_decision(self, *, deferred=False, retrospective=False):
        import decision
        from test_decision import example_plan
        plan = example_plan(self.evidence / "baseline-context.txt", self.evidence / "baseline-context.txt")
        if deferred:
            plan.update(choice="defer", allowed_paths=[])
            plan["problem"]["cause"] = "unrelated"
        record = self.evidence / "decision.json"
        record.write_text(json.dumps({"version": 1, "decision": plan,
                                     "before": decision.source(self.repo) if retrospective else self.before_decision}))
        self.manifest["review"]["decision"] = gate.artifact(record)
        self.save()
        return record

    def run_final_gate(self):
        record = self.attach_decision()
        gate.check_manifest(self.manifest_path)
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "repair_gate.py"),
                                 "gate", str(self.manifest_path), "--decision", str(record)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("REPAIR GATE PASSED", result.stdout)

    def test_complete_evidence_and_final_gate(self):
        self.run_final_gate()

    def test_mixed_review_requires_comparison_and_current_check_without_fake_failure(self):
        comparison = self.evidence / "comparison.md"
        comparison.write_text("Before: repeated setup. After: shared setup, same assertions.")
        with Path(self.files["classes"]).open("a") as out:
            out.write("## setup\n- rule: shared setup\n- seen: r1 M2\n- sites:\n  - check.py | setup | fixed\n")
        with Path(self.files["triage"]).open("a") as out:
            out.write("## M2: setup\n- verdict: REAL\n- kind: maintenance\n- impact: duplicated setup\n"
                      "- source: check.py\n- rule: reuse shared setup\n- class: setup\n"
                      "- fix: extract setup\n- verification: compare scenarios\n")
        repair = {"id": "M2", "kind": "maintenance", "rule": "reuse setup", "change": "extract setup",
                  "preserve": "same scenarios", "comparison": gate.artifact(comparison),
                  "check": str(self.evidence / "suite.json")}
        self.manifest["repairs"].append(repair)
        self.blocked("every repair/preservation")
        self.manifest["review"]["covered"].append("M2/comparison")
        self.run_final_gate()
        repair["kind"] = "structural"
        self.blocked("kind must match")
        repair["kind"] = "maintenance"
        comparison.write_text("Changed after review")
        self.blocked("evidence changed")

    def test_behavior_cannot_use_a_structural_record(self):
        self.manifest["repairs"][0]["kind"] = "structural"
        self.blocked("kind must match")

    def test_deferred_or_retrospective_decision_cannot_authorize_repair(self):
        for deferred, retrospective, message in ((True, True, "deferred decision"),
                                                 (False, True, "no edits since the decision")):
            with self.subTest(deferred=deferred):
                record = self.attach_decision(deferred=deferred, retrospective=retrospective)
                result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "repair_gate.py"),
                                         "gate", str(self.manifest_path), "--decision", str(record)],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn(message, result.stderr)

    def test_final_gate_requires_decision(self):
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "repair_gate.py"),
                                 "gate", str(self.manifest_path)], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--decision", result.stderr)

    def test_missing_preservation_is_blocked(self):
        self.manifest["repairs"][0]["tests"].pop()
        self.blocked("both repaired and preserved")

    def test_missing_review_is_blocked(self):
        self.manifest.pop("review")
        self.blocked("review")

    def test_review_cannot_omit_preservation(self):
        self.manifest["review"]["covered"].pop()
        self.blocked("every repair/preservation")

    def test_changed_report_is_blocked(self):
        Path(self.manifest["review"]["report"]["path"]).write_text("changed report")
        self.blocked("evidence changed")

    def test_changed_log_is_blocked(self):
        r = gate.load(self.evidence / "fix-clean.json")
        Path(r["log"]["path"]).write_text("fix passed but edited later")
        self.blocked("evidence changed")

    def test_tracked_edit_invalidates_evidence(self):
        Path("state.py").write_text("VALUE = 2\nKEEP = 0\n")
        self.blocked("exact working tree")

    def test_untracked_source_invalidates_evidence(self):
        Path("new_source.py").write_text("new = True\n")
        self.blocked("exact working tree")

    def test_ignored_evidence_does_not_invalidate_source(self):
        self.git("config", "core.excludesfile", str(self.root / "ignore"))
        (self.root / "ignore").write_text(".work/\n")
        Path(".work").mkdir()
        Path(".work/log").write_text("evidence")
        gate.check_manifest(self.manifest_path)

    def test_source_delete_and_mode_changes_invalidate(self):
        before = gate.snapshot()
        Path("state.py").chmod(0o755)
        self.assertNotEqual(gate.snapshot(), before)
        Path("state.py").chmod(0o644)
        Path("state.py").unlink()
        self.assertNotEqual(gate.snapshot(), before)

    def test_ancestor_review_is_rejected_even_when_on_branch(self):
        self.git("add", ".")
        self.git("commit", "-qm", "fixed fixture")
        self.manifest["snapshot"] = gate.snapshot()
        self.blocked("exact current HEAD")

    def test_suite_receipt_is_required(self):
        self.manifest["suites"] = []
        self.blocked("final suites")

    def test_restored_rerun_must_follow_mutation(self):
        rpath = self.evidence / "fix-restored.json"
        r = gate.load(rpath)
        r["started"] = 0
        rpath.write_text(json.dumps(r))
        self.blocked("after restoring")

    def test_compile_error_is_not_assertion(self):
        with self.assertRaisesRegex(ValueError, "command evidence failed"):
            gate.run_receipt([sys.executable, "-c",
                              "print('fix assertion failed: error: compile'); exit(1)"],
                             self.evidence / "compile.json", "fail", "fix assertion failed", 5)

    def test_unrelated_failure_does_not_kill_mutation(self):
        with self.assertRaisesRegex(ValueError, "command evidence failed"):
            gate.run_receipt([sys.executable, "-c", "print('fixture failed'); exit(1)"],
                             self.evidence / "wrong.json", "fail", "fix assertion failed", 5)

    def test_zero_exit_without_named_collection_marker_is_blocked(self):
        with self.assertRaisesRegex(ValueError, "command evidence failed"):
            gate.run_receipt([sys.executable, "-c", "print('zero tests')"],
                             self.evidence / "empty.json", "pass", "fix passed", 5)

    def test_mutation_timeout_restores_source(self):
        before = Path("state.py").read_bytes()
        with self.assertRaises(subprocess.TimeoutExpired):
            gate.run_receipt([sys.executable, "-c", "import time; time.sleep(10)"],
                             self.evidence / "timeout.json", "fail", "assertion", 0.1,
                             {"path": "state.py", "old": "VALUE = 1", "new": "VALUE = 0"})
        self.assertEqual(Path("state.py").read_bytes(), before)

    def test_mutation_sigterm_restores_source(self):
        spec = self.evidence / "signal-spec.json"
        spec.write_text(json.dumps({"path": "state.py", "old": "VALUE = 1", "new": "VALUE = 0"}))
        marker = self.evidence / "running"
        command = [sys.executable, "-B", str(SCRIPTS / "repair_gate.py"), "mutation",
                   "--spec", str(spec), "--out", str(self.evidence / "signal.json"),
                   "--match", "assertion", "--", sys.executable, "-c",
                   f"from pathlib import Path; import time; Path({str(marker)!r}).touch(); time.sleep(10)"]
        proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            # This bounded wait synchronizes a test fixture, not a background harness job.
            deadline = time.monotonic() + 5
            while not marker.exists() and proc.poll() is None and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue(marker.exists())
            proc.send_signal(signal.SIGTERM)
            proc.communicate(timeout=5)
            self.assertEqual(proc.returncode, 143)
            self.assertEqual(Path("state.py").read_text(), "VALUE = 1\nKEEP = 0\n")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()

    def test_legacy_hunk_answers_still_required(self):
        path = Path(self.files["audit"])
        path.write_text(path.read_text().replace("- reads: fixture inspection", "- reads: "))
        self.blocked("'reads' is empty")

    def test_legacy_class_sweep_still_required(self):
        self.put("classes", "## rule\n- rule: preserve behavior\n- seen: r1 B1\n"
                 "- search: `git grep -n VALUE`\n- sites:\n")
        self.blocked("search hit not listed")

    def test_no_test_exception_needs_owner_acceptance(self):
        self.manifest["repairs"][0]["exception"] = {"category": "platform", "reason": "unavailable"}
        self.manifest["repairs"][0].pop("tests")
        self.blocked("evidence")

    def test_accepted_platform_gap_is_explicit(self):
        evidence = self.evidence / "manual.txt"
        evidence.write_text("SYNTHETIC unavailable-platform check fixture")
        owner = self.evidence / "owner.txt"
        owner.write_text("SYNTHETIC owner acceptance fixture, not real authorization")
        repair = self.manifest["repairs"][0]
        repair.pop("tests")
        repair["exception"] = {"category": "platform", "reason": "fixture platform unavailable",
                               "evidence": gate.artifact(evidence),
                               "owner_acceptance": gate.artifact(owner)}
        self.manifest["review"]["covered"] = ["B1/exception"]
        self.save()
        gate.check_manifest(self.manifest_path)

    def test_receipts_from_different_directories_are_not_the_same_test(self):
        Path("pass_dir").mkdir()
        Path("fail_dir").mkdir()
        Path("pass_dir/test.py").write_text("print('same_test passed')\n")
        Path("fail_dir/test.py").write_text("print('same_test assertion failed'); exit(1)\n")
        command = [sys.executable, "-B", "test.py"]
        os.chdir(self.repo / "pass_dir")
        clean = gate.run_receipt(command, self.evidence / "cwd-clean.json",
                                 "pass", "same_test passed", 5)
        os.chdir(self.repo / "fail_dir")
        killed = gate.run_receipt(command, self.evidence / "cwd-killed.json",
                                  "fail", "same_test assertion failed", 5,
                                  {"path": str(self.repo / "state.py"),
                                   "old": "VALUE = 1", "new": "VALUE = 0"})
        os.chdir(self.repo)
        self.assertNotEqual(clean["cwd"], killed["cwd"])
        # The fingerprint is the same: the actual command location must be checked.
        self.assertEqual(clean["snapshot"], killed["snapshot"])
        with self.assertRaisesRegex(ValueError, "working directory"):
            gate.same_test(clean, killed)

    def test_repair_introduced_bug_can_have_a_later_baseline(self):
        # A had correct KEEP; B introduces a regression; C restores it.
        Path("state.py").write_text("VALUE = 1\nKEEP = 1\n")
        self.git("add", ".")
        self.git("commit", "-qm", "B introduces a preservation regression")
        before = gate.run_receipt(self.keep_cmd, self.evidence / "later-before.json",
                                  "fail", "keep assertion failed", 5)
        Path("state.py").write_text("VALUE = 1\nKEEP = 0\n")
        context = self.evidence / "later-review.txt"
        context.write_text("SYNTHETIC review of B finding the KEEP regression")
        delta = self.evidence / "later-baseline.patch"
        delta.write_text("SYNTHETIC fixture: no reproduction-only source changes")
        repair = {"before": str(self.evidence / "later-before.json"),
                  "baseline": {"snapshot": before["snapshot"],
                               "context": gate.artifact(context), "delta": gate.artifact(delta)}}
        gate.check_baseline(repair, self.base, gate.snapshot())

    def test_legacy_checks_and_source_unchanged_after_final_suite(self):
        path = Path(self.files["triage"])
        path.write_text(path.read_text().replace(
            "round: r1\n", "round: r1\ntests: " + shlex.join([
                sys.executable, "-c", "from pathlib import Path; p = Path('state.py'); p.write_text(p.read_text() + '# changed\\n')"]) + "\n"))
        record = self.attach_decision()
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "repair_gate.py"),
                                 "gate", str(self.manifest_path), "--decision", str(record)], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(Path("state.py").read_text(), "VALUE = 1\nKEEP = 0\n# changed\n")
        self.assertIn("source changed while the gate ran", result.stderr)
        self.assertNotIn("REPAIR GATE PASSED", result.stdout)


if __name__ == "__main__":
    unittest.main()
