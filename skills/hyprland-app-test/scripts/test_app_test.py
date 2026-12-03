"""Tests for app_test.py: evidence labels, overwrite refusal, refused actions, stale sessions, CLI mapping.

Run with: python3 -I -B -m unittest discover -s scripts -p test_app_test.py
Every subprocess and Cua call is mocked. No app or compositor is started.
"""

from argparse import Namespace
from contextlib import redirect_stderr, redirect_stdout
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from io import StringIO
from types import SimpleNamespace
from unittest import mock

import app_test


def cli(**fields):
    """The argparse namespace that app_test.call() expects, with defaults."""
    defaults = dict(name="s1", action=None, label="step", window_id=None, steps=None, text=None,
                    file=None, key=None, x=None, y=None, button="left", app="zed", binary=None,
                    command_json=None, timeout=35)
    defaults.update(fields)
    return Namespace(**defaults)


class SessionCase(unittest.TestCase):
    """Sessions live in a temporary RUNS folder. The supervisor is this test process, so it is 'active'."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.runs = self.root / "runs"
        patch = mock.patch.object(app_test, "RUNS", self.runs)
        patch.start()
        self.addCleanup(patch.stop)
        self.info = self.write_session("s1", os.getpid(), app_test.start_id(os.getpid()))
        self.evidence = self.runs / "s1"

    def write_session(self, name, supervisor_pid, supervisor_start):
        folder = self.runs / name
        folder.mkdir(parents=True, exist_ok=True)
        info = {"name": name, "runtime": str(self.root / "runtime"), "supervisor_pid": supervisor_pid,
                "supervisor_start": supervisor_start, "evidence": str(folder),
                "work": str(self.root / "work"), "app": "custom", "command": ["/bin/true"], "window_id": 456}
        (folder / "session.json").write_text(json.dumps(info))
        return info


class EvidenceLabelTests(SessionCase):
    def test_labels_must_be_simple_names(self):
        request = mock.Mock(return_value={"ok": True})
        bad = ["../escape", "a/b", "Upper", "", "-lead", "a" * 41, "dot.name", "new\nline"]
        with mock.patch.object(app_test, "request", request):
            for label in bad:
                with self.subTest(label=label), self.assertRaises(ValueError):
                    app_test.observe(self.info, label)
        request.assert_not_called()

    def test_longest_simple_label_is_accepted(self):
        with mock.patch.object(app_test, "request", return_value={"ok": True}):
            app_test.observe(self.info, "a" * 40)

    def test_output_refuses_traversal_labels(self):
        with redirect_stdout(StringIO()), self.assertRaises(ValueError):
            app_test.output(self.info, "../escape", {"ok": True})
        self.assertFalse((self.runs / "escape.json").exists())

    def test_action_with_traversal_label_is_refused_before_input(self):
        request = mock.Mock(return_value={"ok": True})
        with mock.patch.object(app_test, "request", request), mock.patch.object(app_test.time, "sleep"), \
             redirect_stdout(StringIO()):
            with self.assertRaises(ValueError):
                app_test.call(cli(action="click", label="../escape", x=1.0, y=2.0))
        self.assertNotIn("run_steps", [c.args[1] for c in request.call_args_list])
        self.assertFalse((self.runs / "escape.json").exists())

    def test_shot_with_invalid_label_writes_nothing(self):
        request = mock.Mock(return_value={"ok": True})
        with mock.patch.object(app_test, "request", request), redirect_stdout(StringIO()):
            with self.assertRaises(ValueError):
                app_test.call(cli(action="shot", label="Bad Label"))
        request.assert_not_called()
        self.assertEqual(sorted(p.name for p in self.evidence.iterdir()), ["session.json"])


class OverwriteTests(SessionCase):
    def test_existing_label_is_refused_before_input(self):
        (self.evidence / "before.json").write_text("{}")
        request = mock.Mock(return_value={"ok": True})
        with mock.patch.object(app_test, "request", request), redirect_stdout(StringIO()):
            with self.assertRaisesRegex(ValueError, "already exists"):
                app_test.call(cli(action="click", label="before", x=1.0, y=2.0))
        request.assert_not_called()
        self.assertEqual((self.evidence / "before.json").read_text(), "{}")

    def test_existing_png_blocks_action_even_without_json(self):
        (self.evidence / "pic.png").write_bytes(b"\x89PNG kept")
        request = mock.Mock(return_value={"ok": True})
        with mock.patch.object(app_test, "request", request), redirect_stdout(StringIO()):
            with self.assertRaisesRegex(ValueError, "already exists"):
                app_test.call(cli(action="key", label="pic", key="enter"))
        request.assert_not_called()
        self.assertEqual((self.evidence / "pic.png").read_bytes(), b"\x89PNG kept")

    def test_output_never_overwrites_evidence(self):
        path = self.evidence / "shot.json"
        path.write_text('{"kept": true}')
        with redirect_stdout(StringIO()), self.assertRaisesRegex(ValueError, "already exists"):
            app_test.output(self.info, "shot", {"ok": True})
        self.assertEqual(path.read_text(), '{"kept": true}')

    def test_capture_never_overwrites_existing_image(self):
        (self.evidence / "shot.png").write_bytes(b"original")
        source = self.root / "artifacts" / "shot.png"
        source.parent.mkdir(parents=True)
        source.write_bytes(b"new")
        out = json.dumps({"ok": True, "screenshot": str(source)})
        with mock.patch.object(app_test.subprocess, "run", return_value=SimpleNamespace(stdout=out, stderr="")):
            response = app_test.request(self.info, "get_window_state", {}, screenshot="shot.png")
        self.assertFalse(response["ok"])
        self.assertEqual((self.evidence / "shot.png").read_bytes(), b"original")


class RefusedActionTests(SessionCase):
    def test_refused_batch_is_observed_once_and_not_replayed(self):
        def fake(info, tool, payload, screenshot=None, window_id=None):
            if tool == "run_steps":
                return {"ok": False, "error": "type_text is ASCII only", "stdout": "", "stderr": "", "screenshot": None}
            return {"ok": True, "screenshot": None}
        request = mock.Mock(side_effect=fake)
        with mock.patch.object(app_test, "request", request), mock.patch.object(app_test.time, "sleep"), \
             redirect_stdout(StringIO()):
            code = app_test.call(cli(action="type", label="refused", text="café"))
        self.assertEqual(code, 1)
        calls = request.call_args_list
        self.assertEqual([c.args[1] for c in calls], ["run_steps", "get_window_state"])
        self.assertEqual(calls[0].args[2]["steps"], [{"tool": "type_text", "args": {"text": "café"}}])
        self.assertEqual(calls[0].args[2]["delivery_mode"], "foreground")
        saved = json.loads((self.evidence / "refused.json").read_text())
        self.assertFalse(saved["ok"])
        self.assertFalse(saved["delivery"]["ok"])
        self.assertTrue(saved["observation"]["ok"])

    def test_failed_observation_fails_the_action(self):
        def fake(info, tool, payload, screenshot=None, window_id=None):
            if tool == "run_steps":
                return {"ok": True, "stdout": "", "stderr": "", "error": None, "screenshot": None}
            raise RuntimeError("Cua could not list windows")
        with mock.patch.object(app_test, "request", side_effect=fake), mock.patch.object(app_test.time, "sleep"), \
             redirect_stdout(StringIO()):
            code = app_test.call(cli(action="key", label="obs", key="enter"))
        self.assertEqual(code, 1)
        saved = json.loads((self.evidence / "obs.json").read_text())
        self.assertFalse(saved["ok"])
        self.assertIn("Cua", saved["observation"]["error"])


class ActionMappingTests(SessionCase):
    def steps_for(self, **fields):
        request = mock.Mock(return_value={"ok": True, "screenshot": None})
        with mock.patch.object(app_test, "request", request), mock.patch.object(app_test.time, "sleep"), \
             redirect_stdout(StringIO()):
            app_test.call(cli(**fields))
        return request.call_args_list[0].args[2]["steps"]

    def test_key_combination_becomes_hotkey(self):
        self.assertEqual(self.steps_for(action="key", label="k1", key="Ctrl+Shift+P"),
                         [{"tool": "hotkey", "args": {"keys": ["ctrl", "shift", "p"]}}])

    def test_key_aliases(self):
        self.assertEqual(self.steps_for(action="key", label="k2", key="Esc"),
                         [{"tool": "press_key", "args": {"key": "escape"}}])
        self.assertEqual(self.steps_for(action="key", label="k3", key="control+return"),
                         [{"tool": "hotkey", "args": {"keys": ["ctrl", "enter"]}}])

    def test_right_click_is_an_explicit_tool(self):
        self.assertEqual(self.steps_for(action="click", label="rc", x=10.0, y=20.0, button="right"),
                         [{"tool": "right_click", "args": {"x": 10.0, "y": 20.0}}])

    def test_left_click_stays_click(self):
        self.assertEqual(self.steps_for(action="click", label="lc", x=1.0, y=2.0),
                         [{"tool": "click", "args": {"x": 1.0, "y": 2.0}}])

    def test_type_sends_text_as_one_type_step(self):
        self.assertEqual(self.steps_for(action="type", label="t1", text="hello"),
                         [{"tool": "type_text", "args": {"text": "hello"}}])

    def test_act_passes_steps_unchanged(self):
        steps = [{"tool": "scroll", "args": {"x": 1, "y": 2, "direction": "down", "amount": 3}}]
        self.assertEqual(self.steps_for(action="act", label="a1", steps=json.dumps(steps)), steps)


class StaleSessionTests(SessionCase):
    def test_request_refuses_a_reused_supervisor_pid(self):
        info = dict(self.info, supervisor_start="not-the-start-time")
        with mock.patch.object(app_test.subprocess, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "no longer active"):
                app_test.request(info, "list_windows", {})
        run.assert_not_called()

    def test_is_active_refuses_a_missing_start_id(self):
        gone = subprocess.Popen([sys.executable, "-I", "-c", "pass"])
        gone.wait()  # reaped: its /proc entry is gone, so start_id() returns None
        self.assertIsNone(app_test.start_id(gone.pid))
        self.assertFalse(app_test.is_active({"supervisor_pid": gone.pid, "supervisor_start": None}))
        self.assertFalse(app_test.is_active({"supervisor_pid": gone.pid, "supervisor_start": ""}))
        self.assertFalse(app_test.is_active({"supervisor_pid": gone.pid, "supervisor_start": "1"}))
        self.assertFalse(app_test.is_active({"supervisor_pid": gone.pid}))

    def test_down_does_not_signal_a_reused_supervisor_pid(self):
        self.write_session("s2", os.getpid(), "stale")
        (self.runs / "s2" / "supervisor.err").write_text("")
        with mock.patch.object(app_test.os, "kill") as kill, redirect_stdout(StringIO()):
            code = app_test.down(cli(name="s2"))
        kill.assert_not_called()
        self.assertEqual(code, 1)  # no Hyprland exit status was recorded


class StartTests(SessionCase):
    def test_up_refuses_active_or_used_names_before_setup(self):
        self.write_session("s3", os.getpid(), app_test.start_id(os.getpid()))
        self.write_session("s4", os.getpid(), "stale")
        with mock.patch.object(app_test, "setup", side_effect=AssertionError("setup must not run")):
            for name, message in (("s3", "session is active"), ("s4", "name already has evidence")):
                with self.subTest(name=name), self.assertRaisesRegex(RuntimeError, message):
                    app_test.up(cli(name=name, app="custom", command_json=json.dumps([sys.executable])))

    def test_up_timeout_bounds_are_refused_before_setup(self):
        with mock.patch.object(app_test, "setup", side_effect=AssertionError("setup must not run")):
            for timeout in (0, 0.5, 121):
                with self.subTest(timeout=timeout), self.assertRaisesRegex(ValueError, "between 1 and 120"):
                    app_test.up(cli(name="s9", app="custom", command_json=json.dumps([sys.executable]),
                                    timeout=timeout))
        self.assertFalse((self.runs / "s9").exists())

    def test_custom_command_is_argv_not_shell(self):
        kind, command = app_test.app_command("zed", None, json.dumps([sys.executable, "-c", "print('$(id)')"]))
        self.assertEqual(kind, "custom")
        self.assertEqual(command, [app_test.executable(sys.executable), "-c", "print('$(id)')"])

    def test_custom_command_must_be_a_list_of_strings(self):
        for raw in ('"/bin/true"', "[]", '["/bin/true", 1]'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                app_test.app_command("custom", None, raw)

    def test_chrome_preset_keeps_the_sandbox(self):
        kind, command = app_test.app_command("chrome", sys.executable, None)
        self.assertEqual(kind, "chrome")
        self.assertNotIn("--no-sandbox", command)
        self.assertNotIn("--disable-setuid-sandbox", command)


class ScreenshotTests(SessionCase):
    def test_missing_capture_is_not_success(self):
        missing = self.root / "artifacts" / "shot.png"
        out = json.dumps({"ok": True, "screenshot": str(missing)})
        with mock.patch.object(app_test.subprocess, "run", return_value=SimpleNamespace(stdout=out, stderr="")):
            response = app_test.request(self.info, "get_window_state", {}, screenshot="shot.png")
        self.assertFalse(response["ok"])
        self.assertIn("missing", response["error"])

    def test_capture_is_copied_into_evidence(self):
        source = self.root / "artifacts" / "shot.png"
        source.parent.mkdir(parents=True)
        source.write_bytes(b"\x89PNG fake")
        out = json.dumps({"ok": True, "screenshot": str(source)})
        with mock.patch.object(app_test.subprocess, "run", return_value=SimpleNamespace(stdout=out, stderr="")):
            response = app_test.request(self.info, "get_window_state", {}, screenshot="shot.png")
        self.assertTrue(response["ok"])
        self.assertEqual(response["screenshot"], str(self.evidence / "shot.png"))
        self.assertEqual((self.evidence / "shot.png").read_bytes(), b"\x89PNG fake")


class CommandLineTests(SessionCase):
    def test_right_click_flag_reaches_call(self):
        argv = ["app_test.py", "click", "s1", "lbl", "1", "2", "--button", "right"]
        with mock.patch.object(sys, "argv", argv), mock.patch.object(app_test, "call", return_value=0) as call:
            self.assertEqual(app_test.main(), 0)
        self.assertEqual(call.call_args.args[0].button, "right")

    def test_label_is_required(self):
        with mock.patch.object(sys, "argv", ["app_test.py", "shot", "s1"]), redirect_stderr(StringIO()):
            with self.assertRaises(SystemExit) as status:
                app_test.main()
        self.assertEqual(status.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
