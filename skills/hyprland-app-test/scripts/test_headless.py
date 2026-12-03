import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr
from io import StringIO
from types import SimpleNamespace
from unittest import mock

import headless


class FakeDriver:
    """Stands in for the Cua driver: lists the given windows and records every call."""

    def __init__(self, windows):
        self.windows = windows
        self.calls = []

    def __call__(self, tool, arguments, screenshot=None):
        self.calls.append((tool, arguments, screenshot))
        if tool == "list_windows":
            return SimpleNamespace(returncode=0, stdout=json.dumps({"windows": self.windows}), stderr="")
        return SimpleNamespace(returncode=0, stdout="{}", stderr="")

    def tools(self):
        return [tool for tool, _, _ in self.calls]


def supervise(directory, driver, owned=(123,), app_pid=123, window_id=456, plugin=None):
    """A supervisor with a fake ownership check and fake driver. No process or GUI is started."""
    supervisor = headless.Supervisor(SimpleNamespace(plugin=plugin), Path(directory))
    supervisor.app_pid, supervisor.window_id = app_pid, window_id
    supervisor.owns_app_pid = lambda pid: pid in owned
    supervisor.driver_call = driver
    return supervisor


class EnvironmentTests(unittest.TestCase):
    def test_fresh_environment_ignores_live_desktop(self):
        with mock.patch.dict(os.environ, {
            "DISPLAY": ":0", "WAYLAND_DISPLAY": "wayland-live",
            "DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/user/1000/bus",
            "DBUS_STARTER_ADDRESS": "unix:path=/run/user/1000/bus",
            "HYPRLAND_INSTANCE_SIGNATURE": "live", "LD_PRELOAD": "/bad.so",
        }, clear=True):
            environment = headless.no_bus_environment("/tmp/z-test", "/tmp/z-test/home")
        self.assertEqual(environment["DBUS_SESSION_BUS_ADDRESS"], "unix:path=/tmp/z-test/no-bus")
        self.assertEqual(environment["DBUS_SYSTEM_BUS_ADDRESS"], environment["DBUS_SESSION_BUS_ADDRESS"])
        for name in ("DISPLAY", "WAYLAND_DISPLAY", "DBUS_STARTER_ADDRESS", "HYPRLAND_INSTANCE_SIGNATURE", "LD_PRELOAD"):
            self.assertNotIn(name, environment)

    def test_invalid_paths_fail(self):
        for runtime, home in (("relative", "/tmp/home"), ("/", "/home"),
                              ("/tmp/z", "/home/user"), ("/tmp/z", "/tmp/z"),
                              ("/tmp/z,evil", "/tmp/z,evil/home"),
                              ("/tmp/" + "a" * 30, "/tmp/" + "a" * 30 + "/home"),
                              ("/tmp/z/../x", "/tmp/z/home")):
            with self.subTest(runtime=runtime, home=home), self.assertRaises(ValueError):
                headless.no_bus_environment(runtime, home)

    def test_runtime_must_leave_space_for_plugin_socket(self):
        runtime = "/tmp/" + "a" * 14
        with self.assertRaisesRegex(ValueError, "too long"):
            headless.no_bus_environment(runtime, runtime + "/home")

    def test_no_bus_path_rejects_files_and_dangling_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "no-bus"
            headless.check_no_bus_path(directory)
            path.touch()
            with self.assertRaises(ValueError):
                headless.check_no_bus_path(directory)
            path.unlink()
            path.symlink_to("missing")
            with self.assertRaises(ValueError):
                headless.check_no_bus_path(directory)

    def test_launcher_requires_opt_in(self):
        args = ["headless.py", "run", "--app-command", '["/example/app"]', "--project", "/example/project",
                "--cage", "/cage", "--hyprland", "/hypr", "--hyprctl", "/hyprctl", "--driver", "/driver",
                "--virtual-devices", "/devices", "--render-node", "/dev/node"]
        with mock.patch.object(sys, "argv", args), redirect_stderr(StringIO()) as error:
            with self.assertRaises(SystemExit) as exit_status:
                headless.main()
        self.assertEqual(exit_status.exception.code, 2)
        self.assertIn("--acknowledge-isolated-test is required", error.getvalue())


class WindowPolicyTests(unittest.TestCase):
    def test_window_observation_is_bound_to_window(self):
        result = headless.window_request("get_window_state", {"include_screenshot": True}, 100, 200)
        self.assertEqual(result, {"pid": 100, "window_id": 200, "session": "app-test-100", "include_screenshot": True})
        self.assertFalse(headless.window_request("get_window_state", {}, 100, 200)["include_screenshot"])

    def test_foreground_action_is_bound_to_window(self):
        result = headless.window_request("run_steps", {
            "delivery_mode": "foreground",
            "steps": [{"tool": "hotkey", "args": {"keys": ["ctrl", "shift", "p"]}}],
            "observe": {"include_screenshot": True},
        }, 100, 200)
        self.assertEqual((result["pid"], result["window_id"], result["delivery_mode"]), (100, 200, "foreground"))
        self.assertEqual(result["session"], "app-test-100")
        self.assertEqual(result["observe"], {"include_screenshot": True})

    def test_background_is_default(self):
        result = headless.window_request("run_steps", {
            "steps": [{"tool": "press_key", "args": {"key": "enter"}}],
        }, 100, 200)
        self.assertEqual(result["delivery_mode"], "background")

    def test_window_pointer_actions(self):
        steps = [
            {"tool": "double_click", "args": {"x": 1, "y": 2}},
            {"tool": "scroll", "args": {"x": 1, "y": 2, "direction": "down", "amount": 3}},
            {"tool": "drag", "args": {"from_x": 1, "from_y": 2, "to_x": 3, "to_y": 4}},
        ]
        self.assertEqual(headless.window_request("run_steps", {"steps": steps}, 100, 200)["steps"], steps)

    def test_reject_desktop_and_arbitrary_tools(self):
        for name in ("get_desktop_state", "run_script", "click", "list_windows", "unknown"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                headless.window_request(name, {}, 100, 200)

    def test_reject_target_and_scope_overrides(self):
        cases = [
            ("get_window_state", {"pid": 1}),
            ("get_window_state", {"target": {"kind": "desktop"}}),
            ("get_window_state", {"capture_mode": "desktop"}),
            ("run_steps", {"pid": 1, "steps": []}),
            ("run_steps", {"delivery_mode": "desktop", "steps": []}),
            ("run_steps", {"steps": [{"tool": "click", "args": {"x": 1, "y": 2, "scope": "desktop"}}]}),
            ("run_steps", {"steps": [{"tool": "click", "args": {"x": 1, "y": 2}, "expect": {}}]}),
            ("run_steps", {"steps": [{"tool": "run_script", "args": {}}]}),
            ("run_steps", {"steps": [{"tool": [], "args": {}}]}),
            ("run_steps", {"steps": [{"tool": "click", "args": {"x": True, "y": 2}}]}),
            ("run_steps", {"steps": [{"tool": "click", "args": {"x": float("nan"), "y": 2}}]}),
            ("run_steps", {"steps": [{"tool": "scroll", "args": {"x": 1, "y": 2, "direction": "down", "amount": 51}}]}),
            ("run_steps", {"steps": [{"tool": "drag", "args": {"from_x": 1, "from_y": 2, "to_x": 3, "to_y": float("inf")}}]}),
            ("run_steps", {"steps": [{"tool": "click", "args": {"x": 1, "y": 2}}], "observe": {"target": {"kind": "desktop"}}}),
        ]
        for name, args in cases:
            with self.subTest(name=name, args=args), self.assertRaises(ValueError):
                headless.window_request(name, args, 100, 200)

    def test_invalid_identity_fails(self):
        for pid, window in ((0, 1), (True, 1), (1, -1), (1, "2")):
            with self.subTest(pid=pid, window=window), self.assertRaises(ValueError):
                headless.window_request("get_window_state", {}, pid, window)

    def test_right_click_is_an_explicit_exact_action(self):
        result = headless.window_request("run_steps", {"steps": [{"tool": "right_click", "args": {"x": 1, "y": 2}}]}, 100, 200)
        self.assertEqual(result["steps"], [{"tool": "click", "args": {"x": 1, "y": 2, "button": "right"}}])

    def test_right_click_rejects_non_exact_fields(self):
        cases = [
            {"x": 1, "y": 2, "button": "left"},  # the button is fixed by the action name
            {"x": 1},                             # y is required
            {"x": True, "y": 2},
            {"x": "1", "y": 2},
            {"x": 1, "y": 2, "scope": "desktop"},
        ]
        for args in cases:
            with self.subTest(args=args), self.assertRaises(ValueError):
                headless.window_request("run_steps", {"steps": [{"tool": "right_click", "args": args}]}, 100, 200)

    def test_click_cannot_smuggle_a_button(self):
        with self.assertRaises(ValueError):
            headless.window_request("run_steps", {"steps": [
                {"tool": "click", "args": {"x": 1, "y": 2, "button": "right"}}]}, 100, 200)

    def test_non_ascii_text_rejects_the_whole_batch(self):
        steps = [{"tool": "click", "args": {"x": 1, "y": 2}}, {"tool": "type_text", "args": {"text": "café"}}]
        with self.assertRaisesRegex(ValueError, "entire batch was rejected before input"):
            headless.window_request("run_steps", {"steps": steps}, 100, 200)
        for text in ("é", "日本語", "emoji 😀", "non-breaking space"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                headless.window_request("run_steps", {"steps": [{"tool": "type_text", "args": {"text": text}}]}, 100, 200)

    def test_text_and_batch_bounds(self):
        ok = headless.window_request("run_steps", {"steps": [{"tool": "type_text", "args": {"text": "hello"}}]}, 100, 200)
        self.assertEqual(ok["steps"], [{"tool": "type_text", "args": {"text": "hello"}}])
        rejected = [
            [{"tool": "type_text", "args": {"text": ""}}],
            [{"tool": "type_text", "args": {"text": "a" * 4097}}],
            [{"tool": "hotkey", "args": {"keys": ["ctrl"]}}],
            [{"tool": "hotkey", "args": {"keys": ["ctrl"] * 6}}],
            [{"tool": "press_key", "args": {"key": "enter"}}] * 17,
            [],
        ]
        for steps in rejected:
            with self.subTest(count=len(steps)), self.assertRaises(ValueError):
                headless.window_request("run_steps", {"steps": steps}, 100, 200)


class OwnershipTests(unittest.TestCase):
    def test_only_private_owned_socket_is_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Path(directory)
            path = runtime / "driver.sock"
            with socket.socket(socket.AF_UNIX) as listener:
                listener.bind(str(path))
                path.chmod(0o600)
                headless.validate_private_socket(runtime, path)
                with self.assertRaises(ValueError):
                    headless.validate_private_socket(runtime, runtime / "other.sock")
                path.chmod(0o666)
                with self.assertRaises(ValueError):
                    headless.validate_private_socket(runtime, path)
                path.chmod(0o600)
                runtime.chmod(0o755)
                with self.assertRaises(ValueError):
                    headless.validate_private_socket(runtime, path)


# A tree of real processes: an app, a child in its own session, and a grandchild.
# Every process marks itself non-dumpable, as a sandboxed Chrome process can. That
# makes /proc/<pid>/environ unreadable, so ownership must not depend on reading it.
TREE_HELPER = '''import ctypes, subprocess, sys, time
ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)  # PR_SET_DUMPABLE 0
role = sys.argv[1]
if role == "app":
    middle = subprocess.Popen([sys.executable, "-I", __file__, "middle"], start_new_session=True,
                              stdout=subprocess.PIPE, text=True)
    print(middle.pid, middle.stdout.readline().strip(), flush=True)
    time.sleep(60)
elif role == "middle":
    grand = subprocess.Popen([sys.executable, "-I", __file__, "sleep"])
    print(grand.pid, flush=True)
    time.sleep(60)
else:
    time.sleep(60)
'''


def kill_pid(pid):
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def environ_unreadable(pid):
    try:
        Path(f"/proc/{pid}/environ").read_bytes()
    except OSError:
        return True
    return False


def wait_until_unreadable(pids, seconds=5):
    """A child may print its PID before it has set itself non-dumpable, so poll briefly."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if all(environ_unreadable(pid) for pid in pids):
            return True
        time.sleep(0.05)
    return False


def sleeper(**options):
    return subprocess.Popen([sys.executable, "-I", "-c", "import time; time.sleep(60)"], **options)


class ProcessOwnershipTests(unittest.TestCase):
    def test_sandboxed_app_tree_is_owned_without_reading_environ(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Path(directory)
            helper = runtime / "tree.py"
            helper.write_text(TREE_HELPER)
            # No run marker in the environment: ownership comes from the tree, not from /proc/environ.
            app = subprocess.Popen([sys.executable, "-I", str(helper), "app"], env={"PATH": "/usr/bin:/bin"},
                                   stdout=subprocess.PIPE, text=True, start_new_session=True)
            pids = []
            try:
                middle, grandchild = map(int, app.stdout.readline().split())
                pids = [middle, grandchild]
                if not wait_until_unreadable((app.pid, middle, grandchild)):
                    self.skipTest("this kernel keeps the sandboxed environ readable; the case is not exercised")
                supervisor = headless.Supervisor(SimpleNamespace(), runtime)
                supervisor.app_pid = app.pid
                self.assertTrue(supervisor.owns_app_pid(app.pid))        # reserved app leader
                self.assertTrue(supervisor.owns_app_pid(middle))         # child in its own session
                self.assertTrue(supervisor.owns_app_pid(grandchild))     # two levels down
            finally:
                for pid in pids:
                    kill_pid(pid)
                kill_pid(app.pid)
                app.wait(timeout=5)
                app.stdout.close()

    def test_foreign_group_and_ancestry_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            supervisor = headless.Supervisor(SimpleNamespace(), Path(directory))
            app = sleeper(start_new_session=True)
            foreign = sleeper(start_new_session=True)  # own group, not a descendant of the app
            try:
                supervisor.app_pid = app.pid
                self.assertTrue(supervisor.owns_app_pid(app.pid))
                self.assertFalse(supervisor.owns_app_pid(foreign.pid))
                self.assertFalse(supervisor.owns_app_pid(os.getpid()))  # this test process
                self.assertFalse(supervisor.owns_app_pid(-1))
                self.assertFalse(supervisor.owns_app_pid(True))         # bool is not a PID
                self.assertFalse(supervisor.owns_app_pid("123"))
            finally:
                for process in (foreign, app):
                    kill_pid(process.pid)
                    process.wait(timeout=5)

    def test_process_in_the_app_group_is_owned_without_ancestry(self):
        with tempfile.TemporaryDirectory() as directory:
            supervisor = headless.Supervisor(SimpleNamespace(), Path(directory))
            # Its own group inside this session, so another process can join that group.
            app = sleeper(process_group=0)
            # Started by this test, not by the app, but joined to the app's process group.
            member = sleeper(process_group=app.pid)
            try:
                supervisor.app_pid = app.pid
                self.assertEqual(os.getpgid(member.pid), app.pid)
                self.assertTrue(supervisor.owns_app_pid(member.pid))
            finally:
                for process in (member, app):
                    kill_pid(process.pid)
                    process.wait(timeout=5)


class SupervisorTests(unittest.TestCase):
    def test_start_uses_no_bus_and_starts_devices_before_app(self):
        with tempfile.TemporaryDirectory() as directory:
            args = SimpleNamespace(cage="/cage", hyprland="/hypr", render_node="/dev/node",
                                   cage_library_path=None, cage_preload=None, plugin=None,
                                   virtual_devices="/devices", app_kind="custom",
                                   app_command=["/app", "--user-data-dir={profile}", "{work}"],
                                   project="/project", driver="/driver", timeout=1)
            supervisor = headless.Supervisor(args, Path(directory))
            observed = []
            def spawn(name, command, environment):
                observed.append((name, command, dict(environment)))
                return SimpleNamespace(pid=444)
            def wait_for(label, predicate):
                if label == "private Hyprland socket":
                    return {"wl_socket": "wayland-private", "instance": "private-instance"}
                if label == "application window on the private driver":
                    return {"window_id": 555}
                return True
            with mock.patch.object(supervisor, "spawn", side_effect=spawn), \
                 mock.patch.object(supervisor, "wait_for", side_effect=wait_for), \
                 mock.patch.object(supervisor, "hyprctl", return_value="ok"):
                supervisor.start()
            self.assertEqual([item[0] for item in observed], ["compositor", "virtual-devices", "app", "driver"])
            profile = Path(directory) / "profile"
            self.assertEqual(observed[2][1], ["/app", f"--user-data-dir={profile}", "/project"])
            for name, _, environment in observed:
                self.assertEqual(environment["DBUS_SESSION_BUS_ADDRESS"], f"unix:path={directory}/no-bus")
                self.assertNotIn("DISPLAY", environment)
                if name != "compositor":
                    self.assertEqual(environment["WAYLAND_DISPLAY"], "wayland-private")
                    self.assertEqual(environment["HYPRLAND_INSTANCE_SIGNATURE"], "private-instance")
            self.assertEqual(observed[2][2]["HYPRLAND_APP_TEST_RUN"], directory)
            self.assertNotIn("HYPRLAND_APP_TEST_RUN", observed[3][2])
            self.assertEqual((supervisor.app_pid, supervisor.window_id), (444, 555))

    def test_commands_target_private_socket_and_drop_cage_linker_overrides(self):
        args = SimpleNamespace(cage="/cage", hyprland="/hypr")
        command = headless.build_cage_command(args, Path("/tmp/z/config"), Path("/tmp/z/status"))
        self.assertEqual(command[:8], ["/cage", "-d", "--", "/usr/bin/env", "-u", "LD_PRELOAD", "-u", "LD_LIBRARY_PATH"])
        driver = headless.build_driver_command("/driver", Path("/tmp/z"), "get_window_state", {"pid": 1})
        self.assertEqual(driver[:5], ["/driver", "call", "--socket", "/tmp/z/driver.sock", "get_window_state"])

    def test_cleanup_only_signals_owned_groups_and_reports_crash(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Path(directory)
            (runtime / "hypr-exit.json").write_text('{"pid": 1, "returncode": -11}')
            supervisor = headless.Supervisor(SimpleNamespace(), runtime)
            processes = [mock.Mock(pid=101), mock.Mock(pid=202)]
            supervisor.processes = [("compositor", processes[0]), ("driver", processes[1])]
            with mock.patch.object(headless, "stop_group", side_effect=[(0, False), (0, False)]) as stop:
                with self.assertRaisesRegex(RuntimeError, "Hyprland exited with status -11"):
                    supervisor.cleanup()
            self.assertEqual(stop.call_args_list, [mock.call(processes[1]), mock.call(processes[0])])

    def test_missing_compositor_status_is_not_success(self):
        with tempfile.TemporaryDirectory() as directory:
            supervisor = headless.Supervisor(SimpleNamespace(), Path(directory))
            supervisor.processes = [("compositor", mock.Mock(pid=101))]
            with mock.patch.object(headless, "stop_group", return_value=(0, False)):
                with self.assertRaisesRegex(RuntimeError, "exit status unavailable"):
                    supervisor.cleanup()

    def test_stop_group_keeps_leader_until_group_signals(self):
        process = mock.Mock(pid=123)
        process.wait.return_value = 0
        events = []
        with mock.patch.object(headless.os, "killpg", side_effect=lambda pid, sig: events.append(("signal", pid, sig))), \
             mock.patch.object(headless, "exited_without_reaping", return_value=True), \
             mock.patch.object(headless, "group_has_live_members", return_value=False):
            self.assertEqual(headless.stop_group(process), (0, False))
        self.assertEqual(events, [("signal", 123, headless.signal.SIGTERM)])
        process.wait.assert_called_once_with(timeout=5)

    def test_cleanup_kills_owned_group_after_leader_exits(self):
        code = ("import subprocess,sys\n"
                "child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)'], "
                "stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)\n"
                "print(child.pid,flush=True)\n")
        process = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE,
                                   text=True, start_new_session=True)
        try:
            self.assertTrue(process.stdout.readline().strip().isdigit())
            for _ in range(100):
                if headless.exited_without_reaping(process):
                    break
                time.sleep(0.01)
            else:
                self.fail("test group leader did not exit")
            code, forced = headless.stop_group(process, timeout=2)
            self.assertEqual(code, 0)
            self.assertFalse(forced)
            self.assertFalse(headless.group_has_live_members(process.pid))
        finally:
            if process.returncode is None:
                headless.stop_group(process, timeout=1)
            process.stdout.close()

    def test_forced_cleanup_is_reported(self):
        process = mock.Mock(pid=123)
        process.wait.return_value = -headless.signal.SIGKILL
        with mock.patch.object(headless.os, "killpg") as kill, \
             mock.patch.object(headless, "exited_without_reaping", return_value=False):
            self.assertEqual(headless.stop_group(process, timeout=0), (-headless.signal.SIGKILL, True))
        self.assertEqual(kill.call_args_list, [mock.call(123, headless.signal.SIGTERM), mock.call(123, headless.signal.SIGKILL)])

    def test_rejects_desktop_and_requires_plugin_for_actions(self):
        with tempfile.TemporaryDirectory() as directory:
            driver = FakeDriver([{"pid": 123, "window_id": 456}])
            supervisor = supervise(directory, driver, plugin=None)
            with self.assertRaises(ValueError):
                supervisor.handle({"tool": "get_desktop_state", "arguments": {}})
            self.assertEqual(driver.calls, [])  # refused before any contact with Cua
            with self.assertRaisesRegex(ValueError, "requires --plugin"):
                supervisor.handle({"tool": "run_steps", "arguments": {"delivery_mode": "foreground", "steps": [{"tool": "click", "args": {"x": 1, "y": 2}}]}})

    def test_capture_is_bound_to_window_and_missing_file_is_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Path(directory)
            (runtime / "artifacts").mkdir()
            driver = FakeDriver([{"pid": 123, "window_id": 456}])
            supervisor = supervise(directory, driver)
            response = supervisor.handle({"tool": "get_window_state", "arguments": {"include_screenshot": True}, "screenshot": "before.png"})
            self.assertFalse(response["ok"])
            self.assertIn("did not write", response["error"])
            observations = [call for call in driver.calls if call[0] == "get_window_state"]
            self.assertEqual(observations, [("get_window_state",
                                             {"pid": 123, "window_id": 456, "session": "app-test-123", "include_screenshot": True},
                                             runtime / "artifacts" / "before.png")])
            with self.assertRaises(ValueError):
                supervisor.handle({"tool": "get_window_state", "arguments": {"include_screenshot": True}, "screenshot": "../bad.png"})

    def test_targets_only_windows_of_the_supervised_app(self):
        with tempfile.TemporaryDirectory() as directory:
            driver = FakeDriver([
                {"pid": 123, "window_id": 456, "title": "project", "secret": "not forwarded"},
                {"pid": 123, "window_id": 789, "title": "Settings"},
                {"pid": 124, "window_id": 790, "title": "child dialog"},   # owned by ancestry
                {"pid": 999, "window_id": 111, "title": "other app"},
            ])
            supervisor = supervise(directory, driver, owned=(123, 124))
            listed = supervisor.handle({"tool": "list_windows"})
            self.assertEqual([window["window_id"] for window in listed["windows"]], [456, 789, 790])
            self.assertEqual(listed["main_window_id"], 456)
            self.assertNotIn("secret", listed["windows"][0])
            supervisor.handle({"tool": "get_window_state", "arguments": {}, "window_id": 789})
            self.assertEqual(driver.calls[-1][1]["window_id"], 789)
            for window_id in (111, 0, "789"):
                with self.subTest(window_id=window_id), self.assertRaises(ValueError):
                    supervisor.handle({"tool": "get_window_state", "arguments": {}, "window_id": window_id})

    def test_non_ascii_batch_never_reaches_the_driver(self):
        with tempfile.TemporaryDirectory() as directory:
            driver = FakeDriver([{"pid": 123, "window_id": 456}])
            supervisor = supervise(directory, driver)
            with self.assertRaisesRegex(ValueError, "entire batch"):
                supervisor.handle({"tool": "run_steps", "arguments": {"steps": [
                    {"tool": "click", "args": {"x": 1, "y": 2}},
                    {"tool": "type_text", "args": {"text": "café"}},
                ]}})
            self.assertNotIn("run_steps", driver.tools())

    def test_stale_main_window_is_not_replaced_by_another_window(self):
        with tempfile.TemporaryDirectory() as directory:
            driver = FakeDriver([{"pid": 123, "window_id": 789, "title": "Settings"}])
            supervisor = supervise(directory, driver, window_id=456)
            with self.assertRaises(ValueError):
                supervisor.handle({"tool": "run_steps", "arguments": {"steps": [{"tool": "click", "args": {"x": 1, "y": 2}}]}})
            self.assertNotIn("run_steps", driver.tools())

    def test_explicit_stale_window_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            driver = FakeDriver([{"pid": 123, "window_id": 789, "title": "Settings"}])
            supervisor = supervise(directory, driver, window_id=456)
            with self.assertRaises(ValueError):
                supervisor.handle({"tool": "get_window_state", "arguments": {}, "window_id": 456})
            self.assertNotIn("get_window_state", driver.tools())


if __name__ == "__main__":
    unittest.main()
