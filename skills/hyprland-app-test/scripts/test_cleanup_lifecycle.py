"""Focused tests for teardown reporting, evidence retention and name reuse."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import app_test
import headless


class CleanupLifecycle(unittest.TestCase):
    def run_foot_cleanup(self, was_exited=False, code=230, forced=False, log=""):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Path(directory)
            (runtime / "app.log").write_text(log)
            supervisor = headless.Supervisor(SimpleNamespace(app_kind="foot"), runtime)
            supervisor.processes = [("app", SimpleNamespace(pid=123))]
            with mock.patch.object(headless, "exited_without_reaping", return_value=was_exited), \
                 mock.patch.object(headless, "stop_group", return_value=(code, forced)), \
                 mock.patch.object(headless, "stop_private_app_helpers", return_value=[]), \
                 mock.patch.object(headless, "private_app_helpers", return_value={}):
                error = None
                try:
                    supervisor.cleanup()
                except RuntimeError as caught:
                    error = caught
            return error, json.loads((runtime / "cleanup.json").read_text())

    def test_log_confirmed_foot_hup_after_intentional_stop_is_expected(self):
        error, state = self.run_foot_cleanup(log="slave exited with signal 1 (Hangup)\n")
        self.assertIsNone(error)
        self.assertTrue(state["ok"])
        self.assertTrue(state["processes"][0]["expected_foot_shutdown"])

    def test_preexisting_foot_failure_is_not_normalized(self):
        error, state = self.run_foot_cleanup(was_exited=True, log="slave exited with signal 1 (Hangup)\n")
        self.assertIsNotNone(error)
        self.assertFalse(state["ok"])
        self.assertFalse(state["processes"][0]["expected_foot_shutdown"])

    def test_unexplained_exit_230_is_not_normalized(self):
        error, state = self.run_foot_cleanup()
        self.assertIsNotNone(error)
        self.assertFalse(state["ok"])

    def test_forced_exit_is_always_a_cleanup_failure(self):
        error, state = self.run_foot_cleanup(forced=True, log="slave exited with signal 1 (Hangup)\n")
        self.assertIsNotNone(error)
        self.assertFalse(state["ok"])
        self.assertTrue(state["processes"][0]["forced"])

    def test_failed_startup_name_cannot_overwrite_old_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / "failed"
            folder.mkdir()
            log = folder / "supervisor.err"
            log.write_text("saved failure")
            with mock.patch.object(app_test, "RUNS", Path(directory)), \
                 mock.patch.object(app_test, "setup") as setup:
                with self.assertRaisesRegex(RuntimeError, "name already has evidence"):
                    app_test.up(SimpleNamespace(name="failed", timeout=35))
            setup.assert_not_called()
            self.assertEqual(log.read_text(), "saved failure")

    def test_down_preserves_runtime_logs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            evidence, runtime = root / "evidence", root / "runtime"
            evidence.mkdir()
            runtime.mkdir()
            (evidence / "supervisor.err").write_text("")
            (runtime / "app.log").write_text("synthetic app log")
            (runtime / "hypr-exit.json").write_text('{"returncode":0}')
            (runtime / "cleanup.json").write_text('{"ok":true,"remaining_app_helpers":{}}')
            info = {"runtime": str(runtime), "evidence": str(evidence)}
            with mock.patch.object(app_test, "metadata", return_value=info), \
                 mock.patch.object(app_test, "is_active", return_value=False), \
                 contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(app_test.down(SimpleNamespace(name="own")), 0)
            self.assertEqual((evidence / "runtime-logs/app.log").read_text(), "synthetic app log")

    def test_repeat_down_uses_saved_cleanup_if_runtime_was_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            saved = {"ok": True, "evidence": str(root)}
            (root / "cleanup.json").write_text(json.dumps(saved))
            info = {"runtime": str(root / "absent"), "evidence": str(root)}
            with mock.patch.object(app_test, "metadata", return_value=info), \
                 mock.patch.object(app_test, "is_active", return_value=False), \
                 mock.patch.object(app_test.os, "kill") as kill, \
                 contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(app_test.down(SimpleNamespace(name="own")), 0)
            kill.assert_not_called()

    def test_late_helper_is_not_silently_counted_as_clean(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Path(directory)
            supervisor = headless.Supervisor(SimpleNamespace(), runtime)
            with mock.patch.object(headless, "private_app_helpers", return_value={123: "stamp"}):
                with self.assertRaisesRegex(RuntimeError, "private app helpers remain: 123"):
                    supervisor.cleanup()
            state = json.loads((runtime / "cleanup.json").read_text())
            self.assertFalse(state["ok"])
            self.assertEqual(state["remaining_app_helpers"], {"123": "stamp"})


if __name__ == "__main__":
    unittest.main()
