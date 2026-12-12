import copy
import importlib.util
import json
import os
import sys
from pathlib import Path
import subprocess
import tempfile
import unittest


SPEC = importlib.util.spec_from_file_location("implementation_plan", Path(__file__).with_name("check_implementation_plan.py"))
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)


class PlanGateTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "repo"
        self.root.mkdir()
        for arguments in (("init", "-q"), ("config", "user.email", "fixture@example.invalid"), ("config", "user.name", "Fixture")):
            subprocess.run(["git", *arguments], cwd=self.root, check=True)
        (self.root / "source.rs").write_text("fn operation() {}\n")
        subprocess.run(["git", "add", "source.rs"], cwd=self.root, check=True)
        subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "commit", "-qm", "Fixture"], cwd=self.root, check=True, env={**__import__('os').environ, "GIT_EDITOR": "true"})
        self.design = Path(self.temporary.name) / "design.md"
        self.design.write_text("## D1. Complete owner\nBody.\n## N1. Honest names\nBody.\n")
        self.proof = Path(self.temporary.name) / "proof.md"
        self.proof.write_text("Observed defining source and executable evidence.\n")
        self.manifest_path = Path(self.temporary.name) / "ledger.json"
        self.manifest = {
            "version": 1,
            "sources": [gate.descriptor(self.design)],
            "review_history": str(self.proof.parent / "reviews"),
            "declared_slices": ["A", "B", "C"],
            "completed_slices": [],
            "snapshot": gate.snapshot(self.root),
            "items": [{"id": identifier, "title": title, "source": location, "owner_slice": "A", "status": "implemented", "summary": "One complete operation owns this responsibility.", "code": [f"[operation]({self.root / 'source.rs'}#L1)"], "evidence": [f"[inspection]({self.proof}#L1)"]} for identifier, title, location in gate.headings(self.design)],
            "naming_audit": [{"name": "operation", "description": "Completes one owned state transition.", "decision": "Retain the name for the complete operation.", "evidence": f"[definition]({self.root / 'source.rs'}#L1)"}],
        }
        self.manifest["evidence_runs"] = [{"artifact": gate.descriptor(self.proof), "snapshot": self.manifest["snapshot"]}]
        self.seal()

    def seal(self):
        self.manifest["self_review"] = {"artifact": gate.descriptor(self.proof), "snapshot": self.manifest["snapshot"], "candidate_digest": gate.candidate_digest(self.manifest, self.manifest_path.parent)}

    def previous(self):
        previous = self.proof.parent / "previous.json"
        previous.write_text(json.dumps({"status": "accepted", "declared_slices": self.manifest["declared_slices"], "completed_slices": ["A"], "owners": {item["id"]: "A" for item in self.manifest["items"]}}))
        self.manifest["previous"] = gate.descriptor(previous)

    def check(self, stage="ready", selected="A"):
        gate.check(self.manifest, self.manifest_path, self.root, stage, selected)

    def rejected(self, message):
        return self.assertRaisesRegex(ValueError, message)

    def record_review(self, mode="focused", report=None):
        execution = self.proof.parent / "execution.json"
        execution.write_text(json.dumps({"cycle": "orders", "round": 1, "base": self.manifest.get("feature_base"), "commit": self.manifest["snapshot"]["head"], "status": "complete", "exit_code": 0, "session": "fixture-session-identifier", "before": self.manifest["snapshot"], "after": self.manifest["snapshot"]}))
        self.manifest["review"] = {
            "mode": mode, "launch": gate.reserve_review(self.proof.parent / "reviews", "orders", mode, "Inspect the change"),
            "execution": gate.descriptor(execution),
            "snapshot": self.manifest["snapshot"], "plan_digest": gate.plan_digest(self.manifest, self.manifest_path.parent), "slice": "A",
            "prompt": gate.descriptor(self.proof), "report": gate.descriptor(report or self.proof), "trace": gate.descriptor(self.proof), "triage": gate.descriptor(self.proof),
            "reviewer": "Independent fixture reviewer", "session": "fixture-session-identifier", "disposition": "no-blocking-findings",
        }

    def test_review_budget_survives_changes_of_scope(self):
        directory = self.proof.parent / "reviews"
        gate.reserve_review(directory, "orders", "focused", "Review slice A")
        gate.reserve_review(directory, "orders", "repair", "Review repair in slice B")
        with self.rejected("user review limit"):
            gate.reserve_review(directory, "another", "full", "Verify combined change", limit=2)
        with self.rejected("reassessment"):
            gate.reserve_review(directory, "orders", "full", "Review again")
        gate.reserve_review(directory, "orders", "repair", "Check new owner",
                            reassessment="Callers bypassed the previous operation")
        with self.rejected("progress and preservation"):
            gate.reserve_review(directory, "orders", "full", "Review again", progress="Other paths pass")
        gate.reserve_review(directory, "orders", "full", "Verify final integration",
                            progress="All supported callers now pass", preservation="Existing tests still pass")
        with self.rejected("no fifth"):
            gate.reserve_review(directory, "orders", "focused", "Review one more time")

    def test_challenge_uses_one_launch_but_cannot_accept_code(self):
        directory = self.proof.parent / "reviews"
        challenge = gate.reserve_review(directory, "proposal", "challenge", "Check ownership", limit=2)
        with self.rejected("already used"):
            gate.reserve_review(directory, "renamed", "challenge", "Try again")
        self.record_review()
        self.manifest["review"].update(mode="challenge", launch=challenge)
        with self.rejected("review mode"):
            self.check("accepted")
        with self.rejected("user review limit"):
            gate.reserve_review(directory, "integration", "full", "Final review")

    def test_resume_keeps_total_budget_across_cycles(self):
        directory = self.proof.parent / "reviews"
        gate.reserve_review(directory, "orders", "focused", "Check order entry", limit=2)
        gate.reserve_review(directory, "orders", "repair", "Check repair")
        with self.rejected("user review limit"):
            gate.reserve_review(directory, "integration", "full", "Final review")
        with self.rejected("cannot raise"):
            gate.reserve_review(directory, "integration", "full", "Final review", limit=3)

    def test_cannot_use_a_different_features_review_history(self):
        self.record_review()
        self.manifest["review"]["launch"] = gate.reserve_review(
            self.proof.parent / "other", "orders", "focused", "Other project")
        with self.rejected("this feature's review history"):
            self.check("accepted")

    def test_focused_review_cannot_satisfy_final_acceptance(self):
        self.record_review()
        self.check("accepted")
        with self.rejected("full design review"):
            gate.check(self.manifest, self.manifest_path, self.root, "accepted", "A", final=True)
        self.manifest["review"]["mode"] = "full"
        with self.rejected("recorded launch"):
            gate.check(self.manifest, self.manifest_path, self.root, "accepted", "A", final=True)

    def test_final_acceptance_runs_bundled_checker_on_pinned_range(self):
        fixture = Path(__file__).resolve().parents[2] / "design-review/test_check_design_review.py"
        spec = importlib.util.spec_from_file_location("review_fixture", fixture)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        review = module.DesignReviewGateTests()
        review.setUp()
        self.addCleanup(review.doCleanups)
        base, commit = review.git_feature()
        root = self.proof.parent / "candidate"
        subprocess.run(["git", "clone", "-q", str(review.root), str(root)], check=True)
        snapshot = gate.snapshot(root)
        self.manifest.update(feature_base=base, snapshot=snapshot, declared_slices=["A"])
        self.manifest["evidence_runs"][0]["snapshot"] = snapshot
        for item in self.manifest["items"]:
            item["code"] = [f"[helper]({root / 'src/helper.txt'}#L1)"]
        self.manifest["naming_audit"][0]["evidence"] = self.manifest["items"][0]["code"][0]
        self.seal()
        self.record_review("full", review.final_path)
        gate.check(self.manifest, self.manifest_path, root, "accepted", "A", final=True)
        review.project_path.unlink()
        with self.assertRaises(subprocess.CalledProcessError):
            gate.check(self.manifest, self.manifest_path, root, "accepted", "A", final=True)

    def test_ready_and_accepted(self):
        self.check()
        self.record_review()
        self.check("accepted")
        self.manifest["items"][0]["summary"] = "Changed decision after the independent review."
        with self.rejected("self-review decisions"):
            self.check("accepted")

    def test_missing_duplicate_and_stale_source_inventory(self):
        original = copy.deepcopy(self.manifest)
        self.manifest["items"].pop()
        with self.rejected("inventory mismatch"):
            self.check()
        self.manifest = copy.deepcopy(original)
        self.manifest["items"].append(self.manifest["items"][0])
        with self.rejected("duplicate ledger"):
            self.check()
        self.manifest = original
        self.design.write_text(self.design.read_text() + "## D2. Newly agreed responsibility\n")
        with self.rejected("changed artifact"):
            self.check()
        self.manifest["sources"] = [gate.descriptor(self.design)]
        with self.rejected("inventory mismatch"):
            self.check()

    def test_previous_slice_cannot_hide_pending_work(self):
        self.manifest["items"][0]["status"] = "pending"
        self.manifest["completed_slices"] = ["A"]
        self.previous()
        with self.rejected("unfinished"):
            self.check(selected="B")
        self.manifest["completed_slices"] = []
        self.manifest["replanning"] = {"reopen:A": {"reason": "Reopened the earlier incomplete responsibility.", "validation": "The next C slice now owns its complete verification."}, "owner:D1:A->C": {"reason": "Move incomplete work explicitly to planned C.", "validation": "No behavior changed; explicit pending closure at C."}}
        self.manifest["items"][0]["owner_slice"] = "C"
        self.seal()
        self.check(selected="B")
        self.manifest["items"][0]["owner_slice"] = "A"
        with self.rejected("unexplained replanning|self-review decisions"):
            self.check(selected="B")
        self.manifest["items"][0]["owner_slice"] = "C"
        self.check(stage="inventory")

    def test_reuse_can_replace_a_planned_mechanism(self):
        original = self.design.read_bytes()
        item = self.manifest['items'][0]
        item.update(status='removed', summary='The existing operation already handles the requested input.',
                    departure=dict(reason='The proposed second operation duplicates the existing one.',
                                   alternatives='Pass the new input to the existing operation instead.',
                                   caller_burden='Callers keep the same public interface.',
                                   maintenance='One implementation owns the rule for all inputs.',
                                   validation='Checked the new and existing inputs through the public interface.',
                                   authority='The product requires the result, not a second operation.'))
        self.seal()
        self.check()
        self.assertEqual(self.design.read_bytes(), original)

    def test_departure_needs_actual_reason_and_costs(self):
        item = self.manifest["items"][0]
        item["status"] = "revised"
        with self.rejected("departure needs reason"):
            self.check()
        item["departure"] = {field: "Concrete decision and supporting evidence." for field in gate.DEPARTURE_FIELDS}
        self.seal()
        self.check()
        item["departure"]["authority"] = "TBD owner approval"
        with self.rejected("authority"):
            self.check()

    def test_snapshot_detects_tracked_untracked_deleted_and_mode_changes(self):
        source = self.root / "source.rs"
        original = gate.snapshot(self.root)
        source.write_text("fn replacement() {}\n")
        with self.rejected("snapshot is stale"):
            self.check()
        source.write_text("fn operation() {}\n")
        self.assertEqual(original, gate.snapshot(self.root))
        extra = self.root / "untracked.rs"
        extra.write_text("new source\n")
        self.assertNotEqual(original, gate.snapshot(self.root))
        extra.unlink()
        source.chmod(0o755)
        self.assertNotEqual(original, gate.snapshot(self.root))
        source.chmod(0o644)
        source.unlink()
        self.assertNotEqual(original, gate.snapshot(self.root))
        source.symlink_to("missing-target")
        self.assertNotEqual(original, gate.snapshot(self.root))

    def test_bad_links_naming_and_self_review_block(self):
        self.manifest["items"][0]["code"] = [f"[bad]({self.root / 'source.rs'}#L200)"]
        with self.rejected("invalid line range"):
            self.check()
        self.manifest["items"][0]["code"] = [f"[good]({self.root / 'source.rs'}#L1)"]
        self.manifest["naming_audit"] = []
        with self.rejected("naming audit"):
            self.check()
        self.manifest["naming_audit"] = [{"name": "operation", "description": "Completes one owned operation.", "decision": "Retain the accurate operation name.", "evidence": f"[source]({self.root / 'source.rs'}#L1)"}]
        self.manifest["self_review"]["snapshot"] = {}
        with self.rejected("self-review is stale"):
            self.check()

    def test_accepted_requires_real_artifacts_and_matching_source(self):
        with self.rejected("missing independent review"):
            self.check("accepted")
        self.proof.write_text("Changed evidence after the self-review.\n")
        with self.rejected("changed artifact"):
            self.check()

    def test_unassigned_owner_and_changed_linked_evidence_block(self):
        self.manifest["items"][0]["owner_slice"] = "unassigned"
        with self.rejected("undeclared slice"): 
            self.check()
        self.manifest["items"][0]["owner_slice"] = "A"
        original = gate.plan_digest(self.manifest, self.manifest_path.parent)
        self.proof.write_text("Different executable evidence after review.\n")
        self.assertNotEqual(original, gate.plan_digest(self.manifest, self.manifest_path.parent))

    def test_removed_requires_departure(self):
        self.manifest["items"][0]["status"] = "removed"
        with self.rejected("departure needs"):
            self.check()

    def test_fenced_examples_are_not_inventory(self):
        self.design.write_text("## D1. Real decision\n```md\n## X9. Example heading\n```\n")
        self.assertEqual([row[0] for row in gate.headings(self.design)], ["D1"])

    def test_null_self_review_is_actionable(self):
        self.manifest["self_review"] = None
        with self.rejected("self-review"):
            self.check()

    def test_empty_review_artifacts_rejected(self):
        self.proof.write_text("   \n")
        with self.rejected("empty artifact"):
            gate.artifact(gate.descriptor(self.proof))

    def test_revision_continuity(self):
        self.manifest["declared_slices"] = ["A", "B", "C"]
        self.manifest["items"][0]["owner_slice"] = "unknown-later"
        with self.rejected("undeclared slice"):
            self.check()

    def test_naming_evidence_and_self_review_bind_decisions(self):
        proof = self.proof.parent / "names.md"
        proof.write_text("Independent naming evidence before review.\n")
        self.manifest["naming_audit"][0]["evidence"] = f"[names]({proof}#L1)"
        self.seal()
        source_before = gate.snapshot(self.root)
        ledger_before = json.dumps(self.manifest, sort_keys=True)
        hashes_before = gate.linked_files(self.manifest, self.manifest_path.parent)
        first = gate.plan_digest(self.manifest, self.manifest_path.parent)
        proof.write_text("Independent naming evidence changed later.\n")
        self.assertEqual(source_before, gate.snapshot(self.root))
        self.assertEqual(ledger_before, json.dumps(self.manifest, sort_keys=True))
        self.assertNotEqual(hashes_before, gate.linked_files(self.manifest, self.manifest_path.parent))
        self.assertNotEqual(first, gate.plan_digest(self.manifest, self.manifest_path.parent))
        with self.rejected("self-review decisions"):
            self.check()

    def test_silent_replanning_and_final_pending_are_blocked(self):
        self.previous()
        self.manifest["completed_slices"] = ["A"]
        self.manifest["items"][0]["owner_slice"] = "C"
        self.manifest["items"][0]["status"] = "pending"
        with self.rejected("unexplained replanning"):
            self.check(selected="B")
        self.manifest["items"][0]["owner_slice"] = "A"
        self.manifest["completed_slices"] = []
        with self.rejected("reopen:A"):
            self.check(selected="B")
        self.manifest["replanning"] = {"reopen:A": {"reason": "Explicitly reopen missing design implementation.", "validation": "Original work must be verified before final delivery."}}
        with self.rejected("final gate has pending"):
            gate.check(self.manifest, self.manifest_path, self.root, "ready", "B", final=True)

    def test_changed_decisions_and_older_runs_require_renewal(self):
        self.manifest["items"][0]["summary"] = "A different design responsibility after self-review."
        with self.rejected("self-review decisions"):
            self.check()
        self.manifest["evidence_runs"][0]["snapshot"] = {"root": str(self.root), "head": "a" * 40, "tree": "b" * 64}
        with self.rejected("justified reuse"):
            self.check()
        self.manifest["evidence_runs"][0]["reuse_reason"] = "Production is unchanged; only ledger wording changed."
        self.seal()
        self.check()

    def test_markdown_closing_fences_and_reused_identity(self):
        for marker in ("```", "~~~"):
            self.design.write_text(f"## D1. Real before\n{marker}\n{marker}not-a-close\n## D2. Example only\n{marker}\n## D3. Real after\n")
            self.assertEqual([row[0] for row in gate.headings(self.design)], ["D1", "D3"])
        for identity in ({"root": None, "head": None, "tree": None}, {"root": [], "head": {}, "tree": False}):
            with self.rejected("snapshot"):
                gate.validate_snapshot(identity)

    def test_malformed_containers_and_blank_names(self):
        self.assertTrue(gate.substantive("Fix empty input placeholder text rendering."))
        self.assertTrue(gate.substantive("Entity<Workspace> when count < 1 and max > 0"))
        for marker in ("TODO", "TBD", "placeholder", "<fill this field>"):
            self.assertFalse(gate.substantive(marker))
        for field in ("items", "naming_audit", "evidence_runs", "sources"):
            original = self.manifest[field]
            self.manifest[field] = [None]
            with self.rejected("must contain objects"):
                self.check()
            self.manifest[field] = original
        self.manifest["naming_audit"][0]["name"] = "   "
        with self.rejected("missing audited name"):
            self.check()

    def test_cli_checks_decision_and_binds_it_to_self_review(self):
        bundled_decision = Path(__file__).resolve().parents[2] / "taking-feedback/scripts/decision.py"
        decision_script = Path(os.environ.get("DECISION_SCRIPT", str(bundled_decision)))
        spec = importlib.util.spec_from_file_location("shared_decision", decision_script)
        decision = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(decision)
        helper_spec = importlib.util.spec_from_file_location("shared_decision_tests", decision_script.parent.parent / "tests/test_decision.py")
        helper = importlib.util.module_from_spec(helper_spec)
        helper_spec.loader.exec_module(helper)
        plan = helper.example_plan(self.design, self.proof)
        plan["allowed_paths"] = ["source.rs"]
        receipt = self.proof.parent / "choice.json"
        before = decision.source(self.root)
        (self.root / "source.rs").write_text("fn operation() { /* corrected fixture */ }\n")
        receipt.write_text(json.dumps({"version": 1, "decision": plan, "before": before}))
        self.manifest["snapshot"] = gate.snapshot(self.root)
        self.manifest["evidence_runs"][0]["snapshot"] = self.manifest["snapshot"]
        self.manifest["decision"] = gate.descriptor(receipt)
        self.seal()
        self.manifest_path.write_text(json.dumps(self.manifest))
        command = [sys.executable, "-B", str(Path(gate.__file__)), "check", str(self.manifest_path),
                   "--root", str(self.root), "--slice", "A"]
        result = subprocess.run(command, capture_output=True, text=True,
                                env={**os.environ, "HOME": str(self.root / "unconfigured-home")})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        command.extend(["--decision-script", str(decision_script)])
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        original = receipt.read_text()
        receipt.write_text(original + "\n")
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("changed artifact", result.stderr)
        deferred = json.loads(original)
        deferred["decision"].update(choice="defer", allowed_paths=[])
        deferred["decision"]["problem"]["cause"] = "unrelated"
        deferred["before"] = decision.source(self.root)
        receipt.write_text(json.dumps(deferred))
        self.manifest["decision"] = gate.descriptor(receipt)
        self.seal()
        self.manifest_path.write_text(json.dumps(self.manifest))
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("deferred decision cannot authorize delivery", result.stderr)

    def test_cli_init_snapshot_and_write_once(self):
        script = str(Path(gate.__file__))
        initialize = ["python3", script, "init", "--source", str(self.design), "--out", str(self.manifest_path)]
        subprocess.run(initialize, check=True, capture_output=True)
        contents = self.manifest_path.read_bytes()
        self.assertEqual(len(json.loads(contents)["items"]), 2)
        self.assertEqual(json.loads(contents)["review_history"], str(self.manifest_path.parent / "reviews"))
        self.assertNotEqual(subprocess.run(initialize, capture_output=True).returncode, 0)
        self.assertEqual(self.manifest_path.read_bytes(), contents)
        result = subprocess.run(["python3", script, "check", str(self.manifest_path), "--root", str(self.root), "--stage", "ready", "--slice", "A"], capture_output=True)
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
