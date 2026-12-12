#!/usr/bin/env python3
"""Audit every change since the last review, for the taking-feedback skill.

  audit.py init BASE --out AUDIT.md [--exclude GLOB ...]   one block per changed hunk
  audit.py check AUDIT.md                                  every current hunk answered

BASE is the last commit a reviewer saw. Hunks are those of `git diff BASE` (the work tree,
including uncommitted changes). Each block has three answers:

  ## A3: src/terminal/block.zig `fn quickEnd(p: Pin, limit: Pin) ?Pin {` [4f2a9c1e]
  - reads: who reads what this hunk changes, and did you check each of them
  - inputs: which inputs reach it (outside input, range ends, empty, huge) and why it is safe
  - state: what state it adds or changes, and what keeps it true ("none" is an answer)

A hunk is identified by a hash of its changed lines, not its position. If you change the code
after answering, its hash changes and `check` asks again. `init` keeps the answers of hunks
that haven't changed, so run it again after each batch of edits. For tests, name the caller or contract,
how the scenario arises, and what outcome it protects. Refer to a recorded case if shared.
"""

import argparse
import fnmatch
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys

PLACEHOLDER = re.compile(r"^\s*(|TODO|TBD|test|\?|\.\.\.|<.*>)\s*$", re.I)
FIELDS = ["reads", "inputs", "state"]


def hunks(base, excludes):
    def git(*args, diff=False):
        r = subprocess.run(["git", *args], capture_output=True)
        if r.returncode not in ((0, 1) if diff else (0,)):
            sys.exit(f"git audit failed: {os.fsdecode(r.stderr).strip()}")
        return r.stdout

    # Enumerate names independently of patch headers: deletions have no +++
    # path, and ordinary git diff never includes untracked source files.
    tracked = set(git("diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--name-only", "-z", base, "--").split(b"\0")) - {b""}
    untracked = set(git("ls-files", "--others", "--exclude-standard", "-z").split(b"\0")) - {b""}
    out = []
    for name in sorted(tracked | untracked):
        path = os.fsdecode(name)
        if any(fnmatch.fnmatch(path, g) for g in excludes):
            continue
        options = ("--no-ext-diff", "--no-textconv", "--no-color", "--no-renames", "--binary", "-U0")
        if name in tracked:
            patch = git("diff", *options, base, "--", path)
        else:
            patch = git("diff", "--no-index", *options, "--", os.devnull, path, diff=True)
        lines = os.fsdecode(patch).splitlines()
        entries, cur = [], None
        for line in lines:
            if line.startswith("@@"):
                m = re.search(r"@@.*@@ ?(.*)$", line)
                cur = {"path": path, "context": (m.group(1) if m else "").strip(), "lines": []}
                entries.append(cur)
            elif cur is not None and (line[:1] in "+-" or line.startswith("\\ No newline")):
                cur["lines"].append(line)
        modes = [line for line in lines if line.startswith(("old mode ", "new mode ", "new file mode ", "deleted file mode "))]
        if entries and modes:
            entries.append({"path": path, "context": "file mode change", "lines": modes})
        if not entries:
            # Binary, mode-only, empty-file and other non-text changes still
            # require answers. Include all patch bytes in their identity.
            if not lines:
                p = Path(path)
                data = os.fsencode(os.readlink(p)) if p.is_symlink() else p.read_bytes()
                lines = [f"new file mode {p.lstat().st_mode:o}", hashlib.sha256(data).hexdigest()]
            entries.append({"path": path, "context": "whole-file or metadata change", "lines": lines})
        out.extend(entries)
    identities, totals, seen = [], {}, {}
    for h in out:
        body = os.fsencode("\n".join(h["lines"]))
        identity = os.fsencode(h["path"]) + b"\0" + os.fsencode(h["context"]) + b"\0" + body
        identities.append(identity)
        totals[identity] = totals.get(identity, 0) + 1
    for h, identity in zip(out, identities):
        seen[identity] = seen.get(identity, 0) + 1
        if totals[identity] > 1:
            # Equal edits at separate sites need separate answers. Changing
            # their multiplicity invalidates all ambiguous reused answers.
            identity += f"\0{seen[identity]}/{totals[identity]}".encode()
        h["hash"] = hashlib.sha256(identity).hexdigest()[:8]
        first = next((l[1:].strip() for l in h["lines"] if l.startswith("+") and l[1:].strip()),
                     next((l[1:].strip() for l in h["lines"] if l[1:].strip()), ""))
        h["title"] = (h["context"] or first)[:90]
    return out


def parse(path):
    blocks, cur = {}, None
    try:
        text = Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}, ""
    base = ""
    for line in text.splitlines():
        b = re.match(r"^base:\s*(\S+)", line)
        if b and cur is None:
            base = b.group(1)
        m = re.match(r"^## A\d+: .*\[([0-9a-f]{8})\]\s*$", line)
        if m:
            cur = {"hash": m.group(1), "fields": {}}
            blocks[cur["hash"]] = cur
            continue
        f = re.match(r"^- (reads|inputs|state):\s*(.*)$", line)
        if f and cur is not None:
            cur["fields"][f.group(1)] = f.group(2).strip()
    return blocks, base


def cmd_init(args):
    old, _ = parse(args.out)
    hs = hunks(args.base, args.exclude)
    lines = [f"# Audit of the changes since {args.base}", "", f"base: {args.base}",
             "exclude: " + " ".join(args.exclude), ""]
    kept = 0
    for i, h in enumerate(hs, 1):
        prev = old.get(h["hash"], {"fields": {}})["fields"]
        kept += bool(prev)
        lines.append(f"## A{i}: {h['path']} `{h['title']}` [{h['hash']}]")
        for l in h["lines"][:6]:
            lines.append(f"    {l[:110]}")
        if len(h["lines"]) > 6:
            lines.append(f"    ... {len(h['lines']) - 6} more lines")
        for name in FIELDS:
            lines.append(f"- {name}: {prev.get(name, '')}")
        lines.append("")
    Path(args.out).write_text("\n".join(lines), encoding="utf-8", errors="backslashreplace")
    print(f"{len(hs)} hunks written to {args.out} ({kept} answers kept)")


def exclusions(path):
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = re.match(r"^exclude:\s*(.*)$", line)
        if m:
            return m.group(1).split()
    return []


def check(path):
    blocks, base = parse(path)
    if not base:
        return [f"{path}: no 'base:' line (run audit.py init)"], 0
    excl = exclusions(path)
    errors = []
    hs = hunks(base, excl)
    for h in hs:
        b = blocks.get(h["hash"])
        if not b:
            errors.append(f"hunk not in the audit (new or changed since): {h['path']} `{h['title']}` [{h['hash']}]")
            continue
        for name in FIELDS:
            if PLACEHOLDER.match(b["fields"].get(name, "")):
                errors.append(f"[{h['hash']}] {h['path']} `{h['title'][:50]}`: '{name}' is empty or a placeholder")
    return errors, len(hs)


def cmd_check(args):
    errors, n = check(args.audit)
    for e in errors:
        print("FAIL", e)
    print(f"{n} hunks, {len(errors)} problems")
    sys.exit(1 if errors else 0)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init")
    i.add_argument("base")
    i.add_argument("--out", required=True)
    i.add_argument("--exclude", nargs="*", default=[])
    c = sub.add_parser("check")
    c.add_argument("audit")
    a = p.parse_args()
    {"init": cmd_init, "check": cmd_check}[a.cmd](a)


if __name__ == "__main__":
    main()
