#!/usr/bin/env python3
"""Class registry tool for the taking-feedback skill.

  classes.py check CLASSES.md      every class's searches re-run; every hit listed and
                                   annotated; no listed site that no longer exists
  classes.py sites CLASSES.md      append unlisted hits to each class as TODO sites

CLASSES.md format, one block per class:

  ## <class-tag>
  - rule: one sentence a user would agree with
  - search: `rg -n 'pattern' src`          (one or more; rg, grep or git grep)
  - seen: r11 B4, r13 B8                    (rounds and findings where it was REAL)
  - rejected: r10 B3                        (optional: rounds where it was rejected)
  - sites:
    - path/to/file.zig | <trimmed line text> | fixed
    - path/to/file.zig | <trimmed line text> | ok: why this use is right

Sites are matched by file and line text, not line number, so they don't go stale when other
lines move. The same text twice in a file is listed as "text" and "text [2]", in file order. A changed line shows up as unlisted (the new text) and vanished (the old text).
A class with no search lists its sites by hand (entry points, for example); those are only
checked for an annotation.
"""

import argparse
import re
import shlex
import subprocess
import sys

PLACEHOLDER = re.compile(r"^\s*(|TODO|TBD|\?|\.\.\.|<.*>)\s*$", re.I)
STATUS = re.compile(r"^(fixed(:\s*\S.*)?|ok:\s*\S.*)$")


def parse(path):
    """Return a list of classes: {tag, fields{name: [values]}, sites[(file, text, status)]}."""
    classes, cur, in_sites = [], None, False
    for raw in open(path, encoding="utf-8"):
        line = raw.rstrip("\n")
        m = re.match(r"^##\s+(\S+)\s*$", line)
        if m:
            cur = {"tag": m.group(1).lower(), "fields": {}, "sites": [], "bad": []}
            classes.append(cur)
            in_sites = False
            continue
        if cur is None:
            continue
        f = re.match(r"^- ([a-z ]+):\s*(.*)$", line)
        if f:
            name, val = f.group(1).strip(), f.group(2).strip()
            cur["fields"].setdefault(name, []).append(val)
            in_sites = name == "sites"
            continue
        s = re.match(r"^\s{2,}- (.+)$", line)
        if s and in_sites:
            site = parse_site(s.group(1))
            if site:
                cur["sites"].append(site)
            else:
                cur["bad"].append(s.group(1))
            continue
        if line.strip() and not line.startswith(" "):
            in_sites = False
    return classes


def parse_site(text):
    """'file | line text | status' -> (file, text, status)."""
    parts = text.split(" | ")
    if len(parts) < 3:
        return None
    return parts[0].strip(), " | ".join(parts[1:-1]).strip(), parts[-1].strip()


def run_search(cmd):
    """Return ({(file, trimmed text)}, error)."""
    parts = shlex.split(cmd.strip().strip("`"))
    if not parts or parts[0] not in ("rg", "grep", "git"):
        return None, f"search must be rg, grep or git grep: {cmd}"
    if parts[0] == "git":
        if len(parts) < 2 or parts[1] != "grep":
            return None, f"only git grep is a search: {cmd}"
        parts[2:2] = ["--line-number", "--full-name", "--null", "--color=never"]
        separator = b"\0"
    else:
        flags = ["--with-filename", "--line-number", "--color=never"]
        flags += ["--null", "--no-heading"] if parts[0] == "rg" else ["--null"]
        parts[1:1] = flags
        separator = b":"
    r = subprocess.run(parts, capture_output=True)
    if r.returncode not in (0, 1):
        return None, f"search failed ({r.returncode}): {cmd}: {r.stderr.decode(errors='replace').strip()[:200]}"
    hits, count = set(), {}
    rows = []
    data = r.stdout
    while data:
        filename, nul, rest = data.partition(b"\0")
        number, sep, rest = rest.partition(separator)
        text, newline, data = rest.partition(b"\n")
        if not nul or not sep or not number.isdigit():
            return None, f"search output is not filename/line/text; remove output-suppressing or context flags: {cmd}"
        rows.append((filename.decode(errors="surrogateescape").removeprefix("./"),
                     int(number), text.decode(errors="surrogateescape").strip()))
        if not newline:
            break
    if r.returncode == 0 and not rows:
        return None, f"search succeeded without readable hits; remove output-suppressing flags: {cmd}"
    # The same line text twice in a file is two sites: the second is
    # listed as "text [2]", in file order.
    for f, _, t in sorted(rows):
        n = count[(f, t)] = count.get((f, t), 0) + 1
        hits.add((f, t if n == 1 else f"{t} [{n}]"))
    return hits, None


def class_hits(c):
    hits, errors = set(), []
    for cmd in c["fields"].get("search", []):
        if PLACEHOLDER.match(cmd):
            continue
        h, err = run_search(cmd)
        if err:
            errors.append(f"{c['tag']}: {err}")
        else:
            hits |= h
    return hits, errors


def check_class(c):
    errors = []
    tag = c["tag"]
    rule = c["fields"].get("rule", [""])[0]
    if PLACEHOLDER.match(rule):
        errors.append(f"{tag}: needs a 'rule'")
    for b in c["bad"]:
        errors.append(f"{tag}: site '{b}' should be 'file | line text | fixed or ok: why'")
    for f, text, status in c["sites"]:
        if not STATUS.match(status):
            errors.append(f"{tag}: site {f} | {text[:60]} needs 'fixed' or 'ok: why', has '{status}'")
    searches = [s for s in c["fields"].get("search", []) if not PLACEHOLDER.match(s)]
    if not searches:
        if not c["sites"]:
            errors.append(f"{tag}: needs a 'search' or hand-listed sites (entry points)")
        return errors
    hits, errs = class_hits(c)
    errors += errs
    listed = {(f, t) for f, t, _ in c["sites"]}
    for f, t in sorted(hits - listed):
        errors.append(f"{tag}: search hit not listed: {f} | {t[:100]}")
    for f, t in sorted(listed - hits):
        errors.append(f"{tag}: listed site no longer found (changed or removed): {f} | {t[:100]}")
    return errors


def check(path):
    classes = parse(path)
    errors = []
    seen = set()
    for c in classes:
        if c["tag"] in seen:
            errors.append(f"{c['tag']}: defined twice")
        seen.add(c["tag"])
        errors += check_class(c)
    return classes, errors


def cmd_check(args):
    classes, errors = check(args.classes)
    for e in errors:
        print("FAIL", e)
    print(f"{len(classes)} classes, {len(errors)} problems")
    sys.exit(1 if errors else 0)


def cmd_sites(args):
    lines = open(args.classes, encoding="utf-8").read().split("\n")
    classes = parse(args.classes)
    added = 0
    out, cur = [], None
    pending = {}
    for c in classes:
        hits, errs = class_hits(c)
        for e in errs:
            print("FAIL", e)
        listed = {(f, t) for f, t, _ in c["sites"]}
        pending[c["tag"]] = sorted(hits - listed)
    i = 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        m = re.match(r"^##\s+(\S+)\s*$", line)
        if m:
            cur = m.group(1).lower()
        if cur and re.match(r"^- sites:\s*$", line):
            # Copy the existing sites, then add the new ones.
            j = i + 1
            while j < len(lines) and re.match(r"^\s{2,}- ", lines[j]):
                out.append(lines[j])
                j += 1
            for f, t in pending.get(cur, []):
                out.append(f"  - {f} | {t} | TODO")
                added += 1
            pending[cur] = []
            i = j
            continue
        i += 1
    # Classes without a sites line get one at the end of their block.
    if any(pending.values()):
        text = "\n".join(out)
        for tag, hits in pending.items():
            if not hits:
                continue
            block = "\n".join(["- sites:"] + [f"  - {f} | {t} | TODO" for f, t in hits])
            text = re.sub(rf"(^##\s+{re.escape(tag)}\s*$.*?)(?=^## |\Z)",
                          lambda m: m.group(1).rstrip("\n") + "\n" + block + "\n\n",
                          text, count=1, flags=re.M | re.S | re.I)
            added += len(hits)
        out = text.split("\n")
    open(args.classes, "w", encoding="utf-8").write("\n".join(out))
    print(f"{added} sites added as TODO")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("check", "sites"):
        s = sub.add_parser(name)
        s.add_argument("classes")
    a = p.parse_args()
    {"check": cmd_check, "sites": cmd_sites}[a.cmd](a)


if __name__ == "__main__":
    main()
