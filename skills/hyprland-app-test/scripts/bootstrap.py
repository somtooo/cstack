#!/usr/bin/env python3
"""Prepare the private Hyprland tools that the app test harness needs.

  bootstrap.py setup    build or fetch what is missing; print paths as JSON on stdout
  bootstrap.py doctor   report what is present and what is missing; build nothing

Setup needs no GUI. It prepares three things in the cache:
  - a private Cage 0.3.1 with its wlroots 0.20 and libliftoff libraries, unpacked
    from pinned Arch packages (checksums checked before unpacking);
  - the virtual keyboard and pointer device helper;
  - the patched Cua Hyprland plugin, built for the installed Hyprland.
Nothing is installed system-wide and no desktop setting changes.

Output: setup prints one JSON object on stdout. Every diagnostic goes to stderr.
Doctor prints a JSON report on stdout and exits 1 if a check fails.

Environment:
  HYPRLAND_APP_TEST_CACHE       cache directory (default ~/.cache/hyprland-app-test/v1)
  HYPRLAND_APP_TEST_SEED_CACHE  optional cache in the same layout, from an earlier
                                build. Its Cage, virtual-devices and plugin files are
                                copied only when their stamps or names match what this
                                skill needs. It is read, never written.

Requires Hyprland 0.56.2, the version the vendored plugin is qualified for.
"""

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

# Keep __pycache__ out of the skill directory.
sys.dont_write_bytecode = True

SCRIPTS = Path(__file__).resolve().parent
SKILL = SCRIPTS.parent
VENDOR = SKILL / "vendor"
PLUGIN_SOURCE = VENDOR / "cua-hyprland-plugin"
# Only these paths change the built plugin. The README, LICENSE and patches are provenance.
PLUGIN_BUILD_INPUTS = ("CMakeLists.txt", "cmake", "include", "src")
CAGE_SHIM = VENDOR / "cage-xdg-v6.c"
VIRTUAL_DEVICES_SOURCE = VENDOR / "virtual-devices.c"
VENDORED_FILES = (PLUGIN_SOURCE / "CMakeLists.txt", PLUGIN_SOURCE / "LICENSE.md", CAGE_SHIM, VIRTUAL_DEVICES_SOURCE)

# The vendored plugin is qualified only for this Hyprland release.
HYPRLAND_VERSION = "0.56.2"

# Cage 0.3.1 needs wlroots 0.20, which Omarchy doesn't install. These exact Arch
# packages are unpacked into the cache; nothing is installed system-wide.
ARCH_ARCHIVE = "https://archive.archlinux.org/packages"
CAGE_PACKAGES = (
    ("c/cage", "cage-0.3.1-1-x86_64.pkg.tar.zst",
     "d8a8a33d864b8aa85b63990ffd1956be20d56df2f50acde1713fd820d60f61a0"),
    ("w/wlroots0.20", "wlroots0.20-0.20.2-1-x86_64.pkg.tar.zst",
     "8b1da3fbf29cc45908d8de771bd22a5813b298a9049462df5b8952f23c3ffb8f"),
    ("l/libliftoff", "libliftoff-0.5.0-1-x86_64.pkg.tar.zst",
     "59cf08c21500673a14287b83b89b6db5389134cc24c97d9222c7cddefa639ccf"),
)

# Command name -> Arch package that provides it.
TOOLS = {"cc": "gcc", "g++": "gcc", "cmake": "cmake", "pkg-config": "pkgconf", "curl": "curl",
         "tar": "tar", "zstd": "zstd", "ldd": "glibc", "Hyprland": "hyprland", "hyprctl": "hyprland"}


class Failure(Exception):
    pass


def say(message):
    print(message, file=sys.stderr, flush=True)


def cache_dir():
    configured = os.environ.get("HYPRLAND_APP_TEST_CACHE")
    path = os.path.expanduser(configured) if configured else os.path.expanduser("~/.cache/hyprland-app-test/v1")
    return Path(os.path.abspath(path))


def seed_dir():
    configured = os.environ.get("HYPRLAND_APP_TEST_SEED_CACHE")
    return Path(os.path.abspath(os.path.expanduser(configured))) if configured else None


CACHE = cache_dir()
SEED = seed_dir()


def tail(path, lines=25):
    try:
        return "\n".join(Path(path).read_text(errors="replace").splitlines()[-lines:])
    except OSError:
        return f"({path} is unreadable)"


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for block in iter(lambda: source.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


@contextlib.contextmanager
def cache_lock():
    CACHE.mkdir(parents=True, exist_ok=True)
    with open(CACHE / ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def command_output(command, **options):
    """Run a program with an argument list. No shell is involved."""
    try:
        result = subprocess.run(command, capture_output=True, text=True, stdin=subprocess.DEVNULL, **options)
    except OSError as error:
        raise Failure(f"cannot run {command[0]}: {error}") from error
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()[-2000:]
        raise Failure(f"{shlex.join(map(str, command))} failed (status {result.returncode}):\n{detail}")
    return result.stdout


def missing_tools():
    return sorted({package for tool, package in TOOLS.items() if not shutil.which(tool)})


def require_tools():
    missing = missing_tools()
    if missing:
        raise Failure(f"missing tools; install these packages: {' '.join(missing)}")


def which_absolute(tool):
    found = shutil.which(tool)
    if not found:
        raise Failure(f"{tool} is not on PATH")
    return os.path.abspath(found)


def driver_path():
    found = shutil.which("cua-driver") or str(Path.home() / ".local/bin/cua-driver")
    if not os.access(found, os.X_OK):
        raise Failure("cua-driver is not installed (expected on PATH or at ~/.local/bin/cua-driver)")
    return os.path.abspath(found)


def render_node():
    for node in sorted(Path("/dev/dri").glob("renderD*")):
        if os.access(node, os.R_OK | os.W_OK):
            return str(node)
    raise Failure("no readable and writable /dev/dri/renderD* GPU render node")


def hyprland_version():
    return command_output(["pkg-config", "--modversion", "hyprland"]).strip()


def compiler_line():
    return (command_output(["g++", "--version"]).splitlines() or ["unknown g++"])[0]


def check_version(version):
    if version != HYPRLAND_VERSION:
        raise Failure(
            f"Hyprland {version} is installed, but the vendored Cua plugin is qualified only for "
            f"Hyprland {HYPRLAND_VERSION}. Install Hyprland {HYPRLAND_VERSION}, or update the plugin "
            "as described in vendor/cua-hyprland-plugin/README.md.")


def publish(source, target, copy):
    """Replace target with source. A copy leaves source alone; otherwise source is moved."""
    staged = CACHE / f".staged-{target.name}"
    shutil.rmtree(staged, ignore_errors=True)
    if copy:
        shutil.copytree(source, staged, symlinks=True)
    else:
        source.rename(staged)
    shutil.rmtree(target, ignore_errors=True)
    staged.rename(target)


# Cage: private, unpacked from pinned Arch packages.

def cage_paths(root):
    return {"cage": root / "usr/bin/cage", "cage_library_path": root / "usr/lib", "cage_preload": root / "xdg-v6.so"}


def cage_stamp():
    pins = "".join(sha256 for _, _, sha256 in CAGE_PACKAGES)
    return hashlib.sha256((pins + file_sha256(CAGE_SHIM)).encode()).hexdigest()


def cage_ready(root, want):
    stamp = root / "stamp"
    return stamp.is_file() and stamp.read_text() == want and all(p.exists() for p in cage_paths(root).values())


def check_cage_links(root):
    linked = command_output(["ldd", str(root / "usr/bin/cage")],
                            env={**os.environ, "LD_LIBRARY_PATH": str(root / "usr/lib")})
    if "not found" in linked:
        raise Failure(f"private Cage is missing libraries:\n{linked.strip()}")


def build_cage(want):
    work = Path(tempfile.mkdtemp(prefix="cage-", dir=CACHE))
    try:
        unpacked = work / "root"
        unpacked.mkdir()
        for directory, filename, sha256 in CAGE_PACKAGES:
            archive = work / filename
            command_output(["curl", "-sSfL", "--proto", "=https", "--retry", "3", "-o", str(archive),
                            f"{ARCH_ARCHIVE}/{directory}/{filename}"])
            if file_sha256(archive) != sha256:
                raise Failure(f"{filename} does not match its pinned checksum; nothing was unpacked")
            command_output(["tar", "-xf", str(archive), "-C", str(unpacked), "usr"])
        command_output(["cc", "-shared", "-fPIC", "-O2", "-Wall", "-o", str(unpacked / "xdg-v6.so"),
                        str(CAGE_SHIM), "-ldl"])
        check_cage_links(unpacked)
        publish(unpacked, CACHE / "cage", copy=False)
        (CACHE / "cage" / "stamp").write_text(want)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def ensure_cage():
    want = cage_stamp()
    target = CACHE / "cage"
    if cage_ready(target, want):
        return cage_paths(target)
    if SEED and cage_ready(SEED / "cage", want):
        try:
            check_cage_links(SEED / "cage")
            say("setup: reusing the private Cage from the seed cache")
            publish(SEED / "cage", target, copy=True)
            return cage_paths(target)
        except Failure as error:
            say(f"setup: the seed Cage is unusable, so it will be rebuilt: {error}")
    say("setup: preparing private Cage (pinned Arch packages, about 2 MB)")
    build_cage(want)
    return cage_paths(target)


# Virtual input devices: one small C helper, compiled once per source hash.

def virtual_devices_ready(output, stamp, want):
    return output.is_file() and stamp.is_file() and stamp.read_text() == want


def ensure_virtual_devices():
    output = CACHE / "bin/virtual-devices"
    stamp = CACHE / "bin/virtual-devices.stamp"
    want = file_sha256(VIRTUAL_DEVICES_SOURCE)
    if virtual_devices_ready(output, stamp, want):
        return output
    seed_output, seed_stamp = (SEED / "bin/virtual-devices", SEED / "bin/virtual-devices.stamp") if SEED else (None, None)
    if seed_output and virtual_devices_ready(seed_output, seed_stamp, want):
        say("setup: reusing the virtual input devices from the seed cache")
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(seed_output, output)
        stamp.write_text(want)
        return output
    say("setup: building the virtual input devices")
    output.parent.mkdir(parents=True, exist_ok=True)
    stamp.unlink(missing_ok=True)
    flags = command_output(["pkg-config", "--cflags", "--libs", "wayland-client", "xkbcommon"]).split()
    command_output(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", str(VIRTUAL_DEVICES_SOURCE),
                    "-o", str(output), *flags])
    stamp.write_text(want)
    return output


# Cua plugin: built against the installed Hyprland, keyed by its build inputs.

def plugin_build_files():
    files = []
    for name in PLUGIN_BUILD_INPUTS:
        path = PLUGIN_SOURCE / name
        if path.is_file():
            files.append(path)
        elif path.is_dir():
            files.extend(sorted(p for p in path.rglob("*") if p.is_file()))
        else:
            raise Failure(f"the vendored plugin source is missing {name}")
    return files


def plugin_key(version, compiler):
    digest = hashlib.sha256()
    for path in plugin_build_files():
        digest.update(str(path.relative_to(PLUGIN_SOURCE)).encode() + b"\0" + path.read_bytes() + b"\0")
    digest.update(f"{version}\0{compiler}".encode())
    return digest.hexdigest()[:16]


def plugin_output(key):
    return CACHE / "plugin" / f"cua-hyprland-plugin-{key}.so"


def build_plugin(version, output):
    build = Path(tempfile.mkdtemp(prefix="plugin-", dir=CACHE))
    log = CACHE / "logs" / "plugin-build.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    try:
        commands = (
            ["cmake", "-S", str(PLUGIN_SOURCE), "-B", str(build / "out"), "-DCMAKE_BUILD_TYPE=Release",
             "-DCMAKE_CXX_COMPILER=" + which_absolute("g++"), "-DCUA_HYPRLAND_BUILD_PLUGIN=ON",
             f"-DCUA_HYPRLAND_EXPECTED_VERSION={version}", "-DCUA_HYPRLAND_INPUT=ON",
             "-DCUA_HYPRLAND_TEST_INPUT=OFF", "-DCUA_HYPRLAND_INPUT_TRACE=OFF", "-DBUILD_TESTING=OFF"],
            ["cmake", "--build", str(build / "out"), "-j", str(os.cpu_count() or 4)],
        )
        with open(log, "w") as log_file:
            for command in commands:
                if subprocess.run(command, stdout=log_file, stderr=subprocess.STDOUT,
                                  stdin=subprocess.DEVNULL).returncode:
                    raise Failure(f"the Cua plugin failed to build (full log: {log})\n{tail(log)}")
        built = build / "out/cua-hyprland-plugin.so"
        if not built.is_file():
            raise Failure(f"the build finished but produced no plugin at {built}")
        output.parent.mkdir(parents=True, exist_ok=True)
        for old in output.parent.glob("*.so"):
            old.unlink()
        shutil.copy2(built, output)
    finally:
        shutil.rmtree(build, ignore_errors=True)


def ensure_plugin(version, compiler):
    output = plugin_output(plugin_key(version, compiler))
    if output.is_file():
        return output
    seeded = SEED / "plugin" / output.name if SEED else None
    if seeded and seeded.is_file():
        say("setup: reusing the patched Cua plugin from the seed cache")
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(seeded, output)
        return output
    say(f"setup: building the patched Cua plugin for Hyprland {version} (about a minute)")
    build_plugin(version, output)
    return output


# Entry points

def setup():
    require_tools()
    version = hyprland_version()
    check_version(version)
    say(f"setup: Hyprland {version}; cache {CACHE}")
    compiler = compiler_line()
    with cache_lock():
        cage = ensure_cage()
        virtual_devices = ensure_virtual_devices()
        plugin = ensure_plugin(version, compiler)
    return {
        "hyprland": which_absolute("Hyprland"),
        "hyprctl": which_absolute("hyprctl"),
        "driver": driver_path(),
        "plugin": str(plugin),
        "virtual_devices": str(virtual_devices),
        "render_node": render_node(),
        "cage": str(cage["cage"]),
        "cage_library_path": str(cage["cage_library_path"]),
        "cage_preload": str(cage["cage_preload"]),
    }


def check_vendor():
    missing = [str(path.relative_to(SKILL)) for path in VENDORED_FILES if not path.is_file()]
    if missing:
        raise Failure("missing vendored files: " + ", ".join(missing))
    return "plugin, licence, Cage shim and virtual-devices source present"


def check_tools():
    missing = missing_tools()
    if missing:
        raise Failure(f"missing tools; install these packages: {' '.join(missing)}")
    return "all required tools on PATH"


def check_hyprland():
    version = hyprland_version()
    check_version(version)
    return f"Hyprland {version}"


def check_cage():
    root = CACHE / "cage"
    if not cage_ready(root, cage_stamp()):
        raise Failure("not built; run setup")
    return str(cage_paths(root)["cage"])


def check_virtual_devices():
    output = CACHE / "bin/virtual-devices"
    if not virtual_devices_ready(output, CACHE / "bin/virtual-devices.stamp", file_sha256(VIRTUAL_DEVICES_SOURCE)):
        raise Failure("not built, or its source hash is stale; run setup")
    return str(output)


def check_plugin():
    version = hyprland_version()
    output = plugin_output(plugin_key(version, compiler_line()))
    if not output.is_file():
        raise Failure(f"no plugin built for Hyprland {version} and the current sources; run setup")
    return str(output)


def doctor():
    results = []
    probes = (("vendor", check_vendor), ("tools", check_tools), ("hyprland", check_hyprland),
              ("driver", driver_path), ("render_node", render_node), ("cage", check_cage),
              ("virtual_devices", check_virtual_devices), ("plugin", check_plugin))
    for name, probe in probes:
        try:
            result = {"name": name, "ok": True, "detail": probe()}
        except (Failure, OSError) as error:
            result = {"name": name, "ok": False, "detail": str(error)}
        results.append(result)
        say(f"{'ok  ' if result['ok'] else 'FAIL'} {name}: {result['detail']}")
    ok = all(result["ok"] for result in results)
    print(json.dumps({"ok": ok, "cache": str(CACHE), "checks": results}, indent=2), flush=True)
    return 0 if ok else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description="Prepare the private Hyprland test tools. See the module docstring.")
    parser.add_argument("command", choices=("setup", "doctor"))
    args = parser.parse_args(argv)
    try:
        if args.command == "doctor":
            return doctor()
        print(json.dumps(setup(), indent=2), flush=True)
        return 0
    except (Failure, OSError) as error:
        say(f"error: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
