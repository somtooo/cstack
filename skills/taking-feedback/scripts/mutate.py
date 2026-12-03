#!/usr/bin/env python3
"""Check that tests can fail: apply each mutation, run its test, restore the file.

  mutate.py mutations.json --log mutations.jsonl [--compile-error REGEX] [--timeout SEC]

mutations.json is a list of:
  {"id": "M1", "path": "src/x.zig", "old": "exact text", "new": "replacement",
   "cmd": "zig build test -Dtest-filter=foo", "cwd": "."}

`old` must occur exactly once. Each result is appended to the log as a JSON line with
`result` KILLED (test failed), SURVIVED (test passed: the test doesn't check the rule) or
COMPILE-ERROR (proves nothing; write a mutation that compiles) or TIMEOUT (a hang). Files are restored even on
Ctrl-C or SIGTERM, and checked byte for byte afterwards.
"""

import argparse
import hashlib
import json
import re
import signal
import subprocess
import sys
from process_runner import execute_command

DEFAULT_COMPILE_ERROR = r"(: error: |error\[E\d+\]|SyntaxError|error TS\d+)"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("spec")
    p.add_argument("--log", required=True)
    p.add_argument("--compile-error", default=DEFAULT_COMPILE_ERROR,
                   help="regex that marks a compile error in the test output")
    p.add_argument("--timeout", type=int, default=900,
                   help="seconds per mutation; a test that runs longer is a hang (bound its loops)")
    a = p.parse_args()
    muts = json.load(open(a.spec, encoding="utf-8"))
    ce = re.compile(a.compile_error)

    # Validate everything before touching any file.
    for m in muts:
        for k in ("id", "path", "old", "new", "cmd"):
            if k not in m:
                sys.exit(f"{m.get('id', '?')}: missing '{k}'")
        n = open(m["path"], encoding="utf-8").read().count(m["old"])
        if n != 1:
            sys.exit(f"{m['id']}: 'old' occurs {n} times in {m['path']}, needs exactly 1")
        if m["old"] == m["new"]:
            sys.exit(f"{m['id']}: 'old' and 'new' are the same")

    current = {}

    def restore(*_):
        for path, data in current.items():
            open(path, "wb").write(data)
        current.clear()

    def on_signal(signum, _frame):
        # The process runner must stop the test group before finally restores.
        sys.exit(128 + signum)

    signal.signal(signal.SIGINT, on_signal)
    signal.signal(signal.SIGTERM, on_signal)

    summary = []
    with open(a.log, "a", encoding="utf-8") as log:
        for m in muts:
            path = m["path"]
            orig = open(path, "rb").read()
            digest = hashlib.sha256(orig).hexdigest()
            current[path] = orig
            try:
                open(path, "w", encoding="utf-8").write(
                    orig.decode("utf-8").replace(m["old"], m["new"], 1))
                try:
                    rc, raw = execute_command(m["cmd"], a.timeout, shell=True, cwd=m.get("cwd", "."))
                    out = raw.decode(errors="replace")
                    if ce.search(out):
                        result = "COMPILE-ERROR"
                    elif rc != 0:
                        result = "KILLED"
                    else:
                        result = "SURVIVED"
                except subprocess.TimeoutExpired:
                    result, out = "TIMEOUT", ""
            finally:
                restore()
            if hashlib.sha256(open(path, "rb").read()).hexdigest() != digest:
                sys.exit(f"{m['id']}: {path} was NOT restored; fix it by hand")
            tail = [l for l in out.splitlines() if l.strip()][-3:]
            log.write(json.dumps({"id": m["id"], "result": result, "path": path,
                                  "cmd": m["cmd"], "tail": tail}) + "\n")
            log.flush()
            print(f"{m['id']}: {result}", flush=True)
            summary.append(result)
    bad = [r for r in summary if r != "KILLED"]
    print(f"{len(summary) - len(bad)}/{len(summary)} killed")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
