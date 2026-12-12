"""Repair and preservation checks in disposable repositories and process groups."""
import argparse
import json
import os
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
import test_repair_gate as helpers


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="feedback-audit-")
        self.root = Path(self.temp.name)
        self.cwd = Path.cwd()
        os.chdir(self.root)
        for args in (("init", "-q"), ("config", "user.name", "Fixture"),
                     ("config", "user.email", "fixture@example.invalid")):
            self.git(*args)
        Path("state.py").write_text("VALUE = 1\nKEEP = 0\n")
        Path("obsolete.py").write_text("old_behavior = True\n")
        Path("space name.txt").write_text("needle:3:body\nneedle:3:body\n")
        self.git("add", ".")
        self.git("commit", "-qm", "baseline")
        self.base = self.git("rev-parse", "HEAD").strip()

    def tearDown(self):
        os.chdir(self.cwd)
        self.temp.cleanup()

    def git(self, *args):
        return subprocess.check_output(["git", *args], text=True)


class AuditCoverageTests(RepositoryTests):
    def test_new_and_deleted_source_are_not_omitted(self):
        Path("state.py").write_text("VALUE = 2\nKEEP = 0\n")
        Path("obsolete.py").unlink()
        Path("new source.py").write_text("new_behavior = True\n")
        self.assertEqual({h["path"] for h in audit.hunks(self.base, [])},
                         {"state.py", "obsolete.py", "new source.py"})

    def test_binary_modes_empty_files_and_symlinks_require_audit(self):
        Path("state.py").chmod(0o755)
        Path("binary.bin").write_bytes(b"\0\xff\x80")
        Path("empty.txt").touch()
        Path("link").symlink_to("state.py")
        expected = {"state.py", "binary.bin", "empty.txt", "link"}
        self.assertEqual({h["path"] for h in audit.hunks(self.base, [])}, expected)

    def test_existing_answers_survive_unrelated_line_movement(self):
        content = "# stable context\n" * 20 + "VALUE = 1\nKEEP = 0\n"
        Path("state.py").write_text(content)
        self.git("add", ".")
        self.git("commit", "-qm", "spaced hunk fixture")
        self.base = self.git("rev-parse", "HEAD").strip()
        Path("state.py").write_text(content.replace("VALUE = 1", "VALUE = 2"))
        original = audit.hunks(self.base, [])
        out = self.root / "audit.md"
        # Keep evidence ignored so it does not become new source itself.
        (self.root / ".git/info/exclude").write_text("audit.md\n")
        audit.cmd_init(argparse.Namespace(base=self.base, exclude=[], out=str(out)))
        text = out.read_text()
        for key in audit.FIELDS:
            text = text.replace(f"- {key}: \n", f"- {key}: inspected contract\n")
        out.write_text(text)
        # A distant insertion shifts line numbers without changing that hunk.
        Path("state.py").write_text("# inserted above\n" + Path("state.py").read_text())
        Path("obsolete.py").write_text("old_behavior = False\n")
        audit.cmd_init(argparse.Namespace(base=self.base, exclude=[], out=str(out)))
        blocks, _ = audit.parse(str(out))
        self.assertEqual(blocks[original[0]["hash"]]["fields"]["reads"], "inspected contract")
        errors, _ = audit.check(str(out))
        self.assertTrue(any("obsolete.py" in e for e in errors))

    def test_test_hunks_need_an_explanation(self):
        Path('test_state.py').write_text('assert state.read() == 1\n')
        out = self.root / '.git/audit.md'
        audit.cmd_init(argparse.Namespace(base=self.base, exclude=[], out=str(out)))
        answers = out.read_text()
        for field in audit.FIELDS:
            answers = answers.replace(f'- {field}: \n', f'- {field}: test\n')
        out.write_text(answers)
        errors, count = audit.check(str(out))
        self.assertGreater(count, 0)
        self.assertEqual(len(errors), count * len(audit.FIELDS))
        out.write_text(answers.replace(': test\n', ': See the supported read scenario in D1.\n'))
        self.assertEqual(audit.check(str(out)), ([], count))

    def test_binary_content_changes_invalidate_old_answers(self):
        Path("binary.bin").write_bytes(b"\0old")
        before = audit.hunks(self.base, [])
        Path("binary.bin").write_bytes(b"\0new")
        after = audit.hunks(self.base, [])
        self.assertTrue(before)
        self.assertNotEqual([h["hash"] for h in before], [h["hash"] for h in after])

    def test_equal_edits_at_different_sites_need_separate_answers(self):
        original = "SECTION\nVALUE = 0\n" + "# unchanged\n" * 12 + "SECTION\nVALUE = 0\n"
        Path("repeated.txt").write_text(original)
        self.git("add", ".")
        self.git("commit", "-qm", "repeated source fixture")
        base = self.git("rev-parse", "HEAD").strip()
        Path("repeated.txt").write_text(original.replace("VALUE = 0", "VALUE = 1"))
        hunks = audit.hunks(base, [])
        self.assertEqual(len(hunks), 2)
        self.assertEqual(len({h["hash"] for h in hunks}), 2)


class SearchCoverageTests(RepositoryTests):
    def test_single_file_searches_return_all_occurrences(self):
        for command in ("rg -n needle 'space name.txt'",
                        "grep -n needle 'space name.txt'",
                        "git grep -n needle -- 'space name.txt'"):
            with self.subTest(command=command):
                hits, error = classes.run_search(command)
                self.assertIsNone(error)
                self.assertEqual(hits, {("space name.txt", "needle:3:body"),
                                        ("space name.txt", "needle:3:body [2]")})

    def test_suppressed_search_output_is_not_no_matches(self):
        hits, error = classes.run_search("rg --quiet needle 'space name.txt'")
        self.assertIsNotNone(error)
        self.assertIsNone(hits)

    def test_no_matches_and_real_search_errors_stay_distinct(self):
        self.assertEqual(classes.run_search("rg -n absent 'space name.txt'"), (set(), None))
        hits, error = classes.run_search("rg -n needle missing.txt")
        self.assertIsNone(hits)
        self.assertIsNotNone(error)

    def test_colons_in_filenames_and_content_are_unambiguous(self):
        Path("part:7:thing.txt").write_text("needle:3:body\n")
        hits, error = classes.run_search("rg -n needle 'part:7:thing.txt'")
        self.assertIsNone(error)
        self.assertEqual(hits, {("part:7:thing.txt", "needle:3:body")})


class FinalCoverageTests(unittest.TestCase):
    def test_final_gate_rejects_excluded_production_hunks(self):
        fixture = helpers.RepairGateTests("test_complete_evidence_and_final_gate")
        fixture.setUp()
        try:
            audit.cmd_init(argparse.Namespace(base=fixture.base, exclude=["*"],
                                             out=fixture.files["audit"]))
            with self.assertRaisesRegex(ValueError, "exclu"):
                gate.check_manifest(fixture.manifest_path)
        finally:
            fixture.tearDown()


class MutationLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="feedback-process-")
        self.root = Path(self.temp.name)
        self.source = self.root / "state.py"
        self.source.write_text("VALUE = 1\n")

    def tearDown(self):
        self.temp.cleanup()

    def command(self, child, timeout="10"):
        spec = self.root / "spec.json"
        spec.write_text(json.dumps([{"id": "M1", "path": str(self.source),
                                    "old": "VALUE = 1", "new": "VALUE = 0",
                                    "cmd": shlex.join([sys.executable, "-B", str(child)])}]))
        return [sys.executable, "-B", str(SCRIPTS / "mutate.py"), str(spec),
                "--log", str(self.root / "mutations.jsonl"), "--timeout", timeout]

    def test_sigterm_stops_mutation_child_before_restoration(self):
        ready = self.root / "ready"
        child = self.root / "child.py"
        worker = ("import os,time\nfrom pathlib import Path\n"
                  f"Path({str(ready)!r}).write_text(str(os.getpid()))\n"
                  "time.sleep(30)\n")
        # A real descendant, not merely the command's direct process: killing
        # only the shell/launcher must fail this test even if it execs Python.
        child.write_text("import subprocess,sys,time\n"
                         f"subprocess.Popen([sys.executable, '-c', {worker!r}], "
                         "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
                         "time.sleep(30)\n")
        proc = subprocess.Popen(self.command(child), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        group = None
        try:
            deadline = time.monotonic() + 5
            while not ready.exists() and proc.poll() is None and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue(ready.exists())
            pid = int(ready.read_text())
            group = os.getpgid(pid)
            self.assertNotEqual(group, os.getpgrp())
            proc.send_signal(signal.SIGTERM)
            proc.communicate(timeout=5)
            self.assertEqual(proc.returncode, 143)
            self.assertEqual(self.source.read_text(), "VALUE = 1\n")
            # A zombie is terminated; merely using kill(pid, 0) would misclassify it.
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)],
                                       capture_output=True, text=True).stdout.strip()
                if not state or state.startswith("Z"):
                    break
                time.sleep(0.01)
            self.assertTrue(not state or state.startswith("Z"),
                            "mutation child survives restoration and can still write source")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
            if group is not None:
                try:
                    os.killpg(group, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def test_timeout_and_assertion_failure_both_restore_original(self):
        for label, content, timeout, expected in (
                ("timeout", "import time; time.sleep(30)\n", "1", "TIMEOUT"),
                ("assertion", "raise AssertionError('named preservation assertion')\n", "10", "KILLED")):
            with self.subTest(label=label):
                child = self.root / (label + ".py")
                child.write_text(content)
                subprocess.run(self.command(child, timeout), capture_output=True, check=False)
                self.assertEqual(self.source.read_text(), "VALUE = 1\n")
                row = json.loads((self.root / "mutations.jsonl").read_text().splitlines()[-1])
                self.assertEqual(row["result"], expected)


if __name__ == "__main__":
    unittest.main()
