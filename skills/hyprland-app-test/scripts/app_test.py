#!/usr/bin/env python3
"""Private Hyprland app sessions: setup, up, shot, type, key, click, act, windows, down."""
import argparse
import json
import os
from pathlib import Path
import re
import select
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from profiles import fixtures

CACHE = Path(os.environ.get("HYPRLAND_APP_TEST_CACHE") or Path.home() / ".cache/hyprland-app-test/v1")
RUNS = CACHE / "runs"
PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")


def start_id(pid):
    try:
        text = Path(f"/proc/{pid}/stat").read_text()
        fields = text[text.rfind(")") + 2:].split()
        return fields[19] if fields[0] != "Z" else None
    except (OSError, IndexError):
        return None


def run_folder(name):
    if not PATTERN.fullmatch(name):
        raise ValueError("session names use lowercase letters, numbers and hyphens (max 40)")
    return RUNS / name


def metadata(name):
    return json.loads((run_folder(name) / "session.json").read_text())


def is_active(info):
    stored = info.get("supervisor_start")
    return isinstance(stored, str) and bool(stored) and start_id(info["supervisor_pid"]) == stored


def executable(candidate):
    import shutil
    result = shutil.which(candidate) if "/" not in candidate else candidate
    if not result or not Path(result).is_file() or not os.access(result, os.X_OK):
        raise ValueError(f"app executable not found: {candidate}; pass --binary /absolute/path")
    return str(Path(result).resolve())


def app_command(kind, binary, custom):
    if custom:
        command = json.loads(custom)
        if not isinstance(command, list) or not command or any(not isinstance(x, str) for x in command):
            raise ValueError("--command must be a JSON argv array")
        command[0] = executable(command[0])
        return "custom", command
    if kind == "zed":
        choices = ([binary] if binary else [
            os.environ.get("ZED_BINARY"), "zed", "zeditor",
        ])
        found = None
        for path in filter(None, choices):
            try:
                found = executable(path)
                break
            except ValueError:
                continue
        if not found:
            raise ValueError("Zed was not found; pass --binary /path/to/zed")
        return kind, [found, "--user-data-dir", "{profile}", "{work}"]
    presets = {
        "chrome": ("google-chrome-stable", ["--ozone-platform=wayland", "--user-data-dir={profile}",
                   "--no-first-run", "--no-default-browser-check", "--disable-background-networking",
                   "--disable-sync", "file://{work}/test.html"]),
        "foot": ("foot", ["--title=Private foot test", "/bin/bash", "--noprofile", "--norc"]),
        "libreoffice": ("/usr/lib/libreoffice/program/soffice.bin",
                        ["-env:UserInstallation=file://{profile}", "--writer", "--nologo",
                         "--norestore", "--nofirststartwizard"]),
        "imv": ("imv", ["{work}/image-a.png", "{work}/image-b.png"]),
    }
    program, arguments = presets[kind]
    return kind, [executable(binary or program), *arguments]


def setup():
    result = subprocess.run([sys.executable, "-I", "-B", str(HERE / "bootstrap.py"), "setup"],
                            capture_output=True, text=True, timeout=240)
    if result.stderr:
        print(result.stderr, file=sys.stderr, end="")
    if result.returncode:
        raise RuntimeError("private harness setup failed; see diagnostics")
    return json.loads(result.stdout)


def up(args):
    if not 1 <= args.timeout <= 120:
        raise ValueError("startup timeout must be between 1 and 120 seconds")
    folder = run_folder(args.name)
    old = folder / "session.json"
    if old.exists() and is_active(json.loads(old.read_text())):
        raise RuntimeError("session is active; use a new name or down this session first")
    # Retain old evidence rather than overwriting it on a reused name.
    if folder.exists():
        raise RuntimeError("name already has evidence; choose a new session name")
    kind, command = app_command(args.app, args.binary, args.command_json)
    try:
        folder.mkdir(parents=True, mode=0o700, exist_ok=False)
    except FileExistsError:
        raise RuntimeError("name already has evidence; choose a new session name")
    settings = setup()
    work = folder / "work"
    fixtures(work)
    argv = [sys.executable, "-I", "-B", str(HERE / "headless.py"), "run",
            "--acknowledge-isolated-test", "--keep", "--timeout", str(args.timeout),
            "--app-command", json.dumps(command), "--app-kind", kind, "--project", str(work)]
    for key in ("cage", "hyprland", "hyprctl", "driver", "virtual_devices",
                "render_node", "plugin", "cage_preload", "cage_library_path"):
        argv += ["--" + key.replace("_", "-"), settings[key]]
    # A short /tmp runtime is necessary for Cua's Unix socket limit. Persistent
    # fixtures and copied screenshots live on disk in the cache, not in tmpfs.
    argv += ["--temp-parent", "/tmp"]
    with (folder / "supervisor.err").open("w") as err:
        process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=err,
                                   text=True, start_new_session=True)
    try:
        if not select.select([process.stdout], [], [], args.timeout + 35)[0]:
            raise RuntimeError("startup timed out before a target window was discovered")
        line = process.stdout.readline()
        if not line:
            raise RuntimeError((folder / "supervisor.err").read_text()[-8000:])
        info = json.loads(line)
        info.update(supervisor_pid=process.pid, supervisor_start=start_id(process.pid),
                    app=kind, command=command, work=str(work), evidence=str(folder),
                    created_at=time.time())
        (folder / "session.json").write_text(json.dumps(info, indent=2) + "\n")
        print(json.dumps(info, indent=2))
    except BaseException:
        process.terminate()
        try:
            process.wait(timeout=35)
        except subprocess.TimeoutExpired:
            print(f"supervisor {process.pid} did not drain; see {folder}", file=sys.stderr)
        raise


def request(info, tool, payload, screenshot=None, window_id=None):
    if not is_active(info):
        raise RuntimeError("session is no longer active; refusing to use a stale PID")
    if screenshot and (Path(info["evidence"]) / screenshot).exists():
        return {"ok": False, "error": "evidence image already exists; choose a new label",
                "screenshot": None}
    argv = [sys.executable, "-I", "-B", str(HERE / "headless.py"), "call",
            "--runtime", info["runtime"], tool, json.dumps(payload)]
    if screenshot:
        argv += ["--screenshot", screenshot]
    if window_id is not None:
        argv += ["--window-id", str(window_id)]
    result = subprocess.run(argv, capture_output=True, text=True, timeout=70)
    try:
        response = json.loads(result.stdout)
    except ValueError:
        raise RuntimeError(f"supervisor call failed: {result.stderr or result.stdout}")
    if response.get("stderr"):
        print(response["stderr"], file=sys.stderr, end="")
    if response.get("screenshot"):
        # Preserve the capture when the short-lived runtime eventually disappears.
        import shutil
        source = Path(response["screenshot"])
        target = Path(info["evidence"]) / source.name
        if not source.is_file() or source.stat().st_size == 0:
            response.update(ok=False, error="capture is missing or empty")
        else:
            shutil.copy2(source, target)
            response["screenshot"] = str(target)
    return response


def observe(info, label, window_id=None):
    if not PATTERN.fullmatch(label):
        raise ValueError("evidence labels use lowercase letters, numbers and hyphens (max 40)")
    return request(info, "get_window_state", {"include_screenshot": True},
                   screenshot=label + ".png", window_id=window_id)


def output(info, label, response):
    if not PATTERN.fullmatch(label):
        raise ValueError("invalid evidence label")
    path = Path(info["evidence"]) / (label + ".json")
    if path.exists():
        raise ValueError("evidence label already exists; choose a new label")
    path.write_text(json.dumps(response, indent=2) + "\n")
    summary = {"ok": response.get("ok"), "screenshot": response.get("screenshot"), "record": str(path)}
    observed = response.get("observation", response)
    try:
        state = json.loads(observed.get("stdout", "{}"))
    except (ValueError, TypeError):
        state = {}
    if state:
        summary["window"] = {key: state.get(key) for key in
                             ("pid", "window_id", "window_title", "window_bounds",
                              "screenshot_width", "screenshot_height")}
        if state.get("tree_markdown"):
            summary["tree"] = state["tree_markdown"][:4000]
    action = response.get("delivery")
    if action:
        try:
            detail = json.loads(action.get("stdout", "{}"))
        except (ValueError, TypeError):
            detail = {}
        summary["delivery"] = {"ok": action.get("ok"), "error": action.get("error"),
                               "executed": detail.get("executed"), "failed_step": detail.get("failed_step"),
                               "steps": [{key: step.get(key) for key in ("tool", "ok", "code", "message")}
                                         for step in detail.get("steps", [])]}
    if not response.get("ok"):
        summary["error"] = response.get("error") or observed.get("error") or "Inspect the full record; input was not automatically retried."
    summary["verification"] = response.get("verification", "Inspect this fresh screenshot; an input acknowledgement is not proof of effect.")
    print(json.dumps(summary, indent=2))
    return 0 if response.get("ok") else 1


def call(args):
    info = metadata(args.name)
    if args.action == "windows":
        response = request(info, "list_windows", {})
        print(json.dumps(response, indent=2))
        return 0 if response.get("ok") else 1
    if not PATTERN.fullmatch(args.label):
        raise ValueError("evidence labels use lowercase letters, numbers and hyphens (max 40)")
    if any((Path(info["evidence"]) / (args.label + suffix)).exists() for suffix in (".json", ".png")):
        raise ValueError("evidence label already exists; choose a new label before acting")
    if args.action == "shot":
        return output(info, args.label, observe(info, args.label, args.window_id))
    if args.action == "act":
        steps = json.loads(args.steps)
    elif args.action == "type":
        text = Path(args.file).read_text() if args.file else args.text
        steps = [{"tool": "type_text", "args": {"text": text}}]
    elif args.action == "key":
        keys = args.key.lower().split("+")
        aliases = {"control": "ctrl", "esc": "escape", "return": "enter"}
        keys = [aliases.get(key, key) for key in keys]
        steps = [{"tool": "hotkey", "args": {"keys": keys}}] if len(keys) > 1 else [
            {"tool": "press_key", "args": {"key": keys[0]}}]
    else:
        tool = "right_click" if args.button == "right" else "click"
        steps = [{"tool": tool, "args": {"x": args.x, "y": args.y}}]
    action = request(info, "run_steps", {"delivery_mode": "foreground", "steps": steps,
                                        "observe": {"include_screenshot": False}},
                     window_id=args.window_id)
    # Input acknowledgements are not application verification. Always observe
    # afterward, including a partial/refused batch; never automatically replay.
    time.sleep(0.25)
    try:
        observation = observe(info, args.label, args.window_id)
    except Exception as error:
        observation = {"ok": False, "error": str(error)}
    response = {"ok": bool(action.get("ok") and observation.get("ok")),
                "delivery": action, "observation": observation,
                "screenshot": observation.get("screenshot"),
                "verification": "Inspect the fresh screenshot or saved file. Delivery is not proof of effect."}
    return output(info, args.label, response)


def down(args):
    info = metadata(args.name)
    if is_active(info):
        os.kill(info["supervisor_pid"], signal.SIGTERM)
        deadline = time.monotonic() + 40
        while is_active(info) and time.monotonic() < deadline:
            time.sleep(0.1)
        if is_active(info):
            raise RuntimeError("cleanup exceeded 40 seconds; no unverified-PID kill attempted")
    runtime = Path(info["runtime"])
    saved_cleanup = Path(info["evidence"]) / "cleanup.json"
    if not runtime.exists() and saved_cleanup.is_file():
        response = json.loads(saved_cleanup.read_text())
        print(json.dumps(response, indent=2))
        return 0 if response.get("ok") else 1
    status_file = runtime / "hypr-exit.json"
    status = json.loads(status_file.read_text()) if status_file.exists() else None
    cleanup_path = runtime / "cleanup.json"
    cleanup = json.loads(cleanup_path.read_text()) if cleanup_path.exists() else None
    log = (Path(info["evidence"]) / "supervisor.err").read_text()
    ok = bool(status and status.get("returncode") == 0 and "cleanup failed" not in log
              and (cleanup is None or cleanup.get("ok") is True))
    response = {"ok": ok, "hyprland_exit": status, "supervisor_log": log,
                "evidence": info["evidence"], "runtime_retained": str(runtime)}
    response["process_cleanup"] = cleanup
    if runtime.is_dir():
        import shutil
        log_folder = Path(info["evidence"]) / "runtime-logs"
        log_folder.mkdir(exist_ok=True)
        for filename in ("app.log", "driver.log", "compositor.log", "virtual-devices.log",
                         "discovery.json", "hypr-exit.json", "cleanup.json", "hyprland.lua"):
            source = runtime / filename
            target = log_folder / filename
            if source.is_file() and not target.exists():
                shutil.copy2(source, target)
    (Path(info["evidence"]) / "cleanup.json").write_text(json.dumps(response, indent=2) + "\n")
    print(json.dumps(response, indent=2))
    return 0 if ok else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("setup")
    commands.add_parser("doctor")
    start = commands.add_parser("up")
    start.add_argument("name")
    launch = start.add_mutually_exclusive_group(required=True)
    launch.add_argument("--app", choices=("zed", "chrome", "foot", "libreoffice", "imv"),
                        help="optional launch preset")
    start.add_argument("--binary")
    launch.add_argument("--command", dest="command_json", help="application JSON argv, no shell")
    start.add_argument("--timeout", type=float, default=35)
    for action in ("shot", "act", "type", "key", "click", "windows", "down", "status"):
        command = commands.add_parser(action)
        command.add_argument("name")
        if action not in ("windows", "down", "status"):
            command.add_argument("label")
            command.add_argument("--window-id", type=int)
        if action == "act":
            command.formatter_class = argparse.RawDescriptionHelpFormatter
            command.epilog = (
                'Each step: {"tool": NAME, "args": FIELDS}; 1–16 steps.\n'
                'click / double_click / right_click: {"x": 120, "y": 80}\n'
                'type_text: {"text": "ASCII text"}\n'
                'press_key: {"key": "enter"}\n'
                'hotkey: {"keys": ["ctrl", "s"]}\n'
                'scroll: {"x": 120, "y": 80, "direction": "down", "amount": 3}\n'
                'drag: {"from_x": 10, "from_y": 20, "to_x": 80, "to_y": 90}\n'
                'Coordinates are relative to the freshly observed target window.\n'
            )
            command.add_argument("steps", help="JSON action array")
        elif action == "type":
            text = command.add_mutually_exclusive_group(required=True)
            text.add_argument("--text")
            text.add_argument("--file")
        elif action == "key":
            command.add_argument("key", help="enter, escape, ctrl+s, ctrl+shift+p, ...")
        elif action == "click":
            command.add_argument("x", type=float)
            command.add_argument("y", type=float)
            command.add_argument("--button", choices=("left", "right"), default="left")
    args = parser.parse_args()
    if args.action in ("setup", "doctor"):
        if args.action == "setup":
            print(json.dumps(setup(), indent=2))
            return 0
        return subprocess.run([sys.executable, "-I", "-B", str(HERE / "bootstrap.py"), "doctor"]).returncode
    if args.action == "up":
        up(args)
        return 0
    if args.action == "down":
        return down(args)
    if args.action == "status":
        info = metadata(args.name)
        print(json.dumps({**info, "active": is_active(info)}, indent=2))
        return 0
    return call(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(json.dumps({"ok": False, "error": str(error)}), file=sys.stderr)
        sys.exit(1)
