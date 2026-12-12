#!/usr/bin/env python3
"""Triage file tool for the taking-feedback skill.

  triage.py init REVIEW.md --out TRIAGE.md --round r13
  triage.py check TRIAGE.md --classes CLASSES.md
  triage.py gate TRIAGE.md --classes CLASSES.md --audit AUDIT.md --mutations LOG --prereview PRE.md

PRE.md is the triage of the fresh reviewer's review (independent repair review), in the same format, with two more
header lines: `review: <path to the reviewer's REVIEW.md>` and `reviewed: <commit it read>`.

Triage file: a header with `round: <id>` and `tests: <command>` lines (the full suite), then
one block per finding:

  ## <ID>: <title>
  - verdict: REAL | NOT-A-BUG | NOT-REPRODUCED | WONT-FIX | DUPLICATE
  - kind: behavior (default), structural or maintenance; see references/repair-gate.md
  - user sees: what a person using the product experiences
  - reproduced: the failing test or command and what it showed (or how you tried)
  - reachable: the public path that gets there
  - today: what the original product does in the same case
  - rule: one sentence a user would agree with
  - class: <tag in CLASSES.md>          (REAL: must exist in the registry)
  - reason: ...                         (required unless REAL)
  - fix: ...                            (REAL)
  - test: <test name>  or  none (glue|comment|build|platform): how it was checked   (REAL)
  - mutation: <id>[, <id>]              (REAL, unless test is none; KILLED in the log)
  - step back: ...                      (REAL whose class was seen in an earlier round)
  - escalation: ...                     (non-REAL whose class was rejected before)
"""

import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import classes as classes_mod  # noqa: E402
import audit as audit_mod  # noqa: E402

VERDICTS = {"REAL", "NOT-A-BUG", "NOT-REPRODUCED", "WONT-FIX", "DUPLICATE"}
ALWAYS = ["verdict", "rule", "class"]
KINDS = {"behavior", "structural", "maintenance"}
REAL_ONLY = ["reachable", "today", "fix", "test"]
NO_TEST = re.compile(r"^none \((glue|comment|build|platform)\):\s*\S")
PLACEHOLDER = re.compile(r"^\s*(|TODO|TBD|\?|\.\.\.|<.*>)\s*$", re.I)


def parse(path):
    header, findings, cur = {"tests": [], "round": ""}, [], None
    for raw in open(path, encoding="utf-8"):
        line = raw.rstrip("\n")
        m = re.match(r"^##\s+([^:]+?)\s*:\s*(.*)$", line)
        if m:
            cur = {"id": m.group(1).strip(), "title": m.group(2), "fields": {}}
            findings.append(cur)
            continue
        if cur is None:
            t = re.match(r"^tests:\s*(.+)$", line)
            if t:
                header["tests"].append(t.group(1).strip().strip("`"))
            for key in ("review", "reviewed"):
                k = re.match(rf"^{key}:\s*(\S+)", line)
                if k:
                    header[key] = k.group(1)
            r = re.match(r"^round:\s*(\S+)", line)
            if r:
                header["round"] = r.group(1)
            continue
        f = re.match(r"^- ([a-z ]+):\s*(.*)$", line)
        if f:
            cur["fields"].setdefault(f.group(1).strip(), []).append(f.group(2).strip())
    return header, findings


def field(f, name):
    vals = f["fields"].get(name, [])
    return vals[0] if vals else ""


def kind(finding):
    return field(finding, "kind").lower() or "behavior"


def filled(f, name):
    return any(not PLACEHOLDER.match(v) for v in f["fields"].get(name, []))


def cmd_init(args):
    text = open(args.review, encoding="utf-8").read()
    ids, seen = [], set()
    pat = re.compile(r"^(?:#+\s*|\s*[-*]\s*\*\*|\*\*|\s*\d+\.\s*\*\*)\s*\(?((?:[A-Z]{1,4}-?)\d+(?:\.\d+)?)\)?\b[\s:.\-—*)]*(.*)$", re.M)
    for m in pat.finditer(text):
        fid = m.group(1)
        if fid in seen:
            continue
        seen.add(fid)
        ids.append((fid, m.group(2).strip(" *:")[:100]))
    if not ids:
        sys.exit("no finding ids found; write the blocks by hand")
    out = ["# Triage of " + args.review, "", f"round: {args.round}",
           "tests: <full test command; one line per suite>", ""]
    for fid, title in ids:
        out += [f"## {fid}: {title}"] + [f"- {n}: " for n in
                ["verdict", "kind", "user sees", "reproduced", "reachable", "today", "rule", "class",
                 "reason", "fix", "test", "mutation"]] + [""]
    open(args.out, "w", encoding="utf-8").write("\n".join(out))
    print(f"{len(ids)} findings written to {args.out}. Check the list against the review.")


def seen_before(entries, rnd):
    """Registry 'seen'/'rejected' entries from rounds before `rnd`. The entries are listed
    in order, oldest first, so they are the ones before the first entry of `rnd` (all of
    them if `rnd` has none yet)."""
    out = []
    for v in entries:
        for item in re.split(r",\s*", v):
            item = item.strip()
            if not item or PLACEHOLDER.match(item):
                continue
            if item.lower().startswith(rnd.lower() + " "):
                return out
            out.append(item)
    return out


def check(path, classes_path):
    header, findings = parse(path)
    errors = []
    if not header["round"]:
        errors.append("header needs 'round: <id>'")
    reg = {}
    if classes_path:
        cls, cerr = classes_mod.check(classes_path)
        errors += ["CLASSES " + e for e in cerr]
        reg = {c["tag"]: c for c in cls}
    else:
        errors.append("--classes CLASSES.md is required")
    for f in findings:
        w = f["id"]
        verdict = field(f, "verdict").upper()
        if verdict not in VERDICTS:
            errors.append(f"{w}: verdict must be one of {sorted(VERDICTS)}")
        if kind(f) not in KINDS or len(f["fields"].get("kind", [])) > 1:
            errors.append(f"{w}: specify one kind: behavior, structural or maintenance")
        behavioral = kind(f) == "behavior"
        for name in ALWAYS + (["user sees", "reproduced"] if behavioral else ["impact", "source"]):
            if not filled(f, name):
                errors.append(f"{w}: '{name}' is empty")
        if verdict and verdict != "REAL" and not filled(f, "reason"):
            errors.append(f"{w}: a {verdict} needs a 'reason' about the user or product")
        tag = field(f, "class").lower()
        c = reg.get(tag)
        if verdict == "REAL":
            for name in (REAL_ONLY if behavioral else ["fix", "verification"]):
                if not filled(f, name):
                    errors.append(f"{w}: REAL needs '{name}'")
            if reg and not c:
                errors.append(f"{w}: class '{tag}' is not in the registry; add it (rule, search, sites)")
            test = field(f, "test")
            if behavioral and test.startswith("none") and not NO_TEST.match(test):
                errors.append(f"{w}: 'test: none' must be 'none (glue|comment|build|platform): how checked'")
            if behavioral and not test.startswith("none") and not filled(f, "mutation"):
                errors.append(f"{w}: REAL with a test needs 'mutation'")
            if c:
                prior = seen_before(c["fields"].get("seen", []), header["round"])
                if prior and not filled(f, "step back"):
                    errors.append(f"{w}: class '{tag}' was fixed before ({', '.join(prior)}); "
                                  "fill 'step back': where is the rule enforced once?")
                if not any(f["id"] in s for s in c["fields"].get("seen", [])):
                    errors.append(f"{w}: add '{header['round']} {f['id']}' to class '{tag}' seen:")
        elif c:
            prior = seen_before(c["fields"].get("rejected", []), header["round"])
            if prior and not filled(f, "escalation"):
                errors.append(f"{w}: class '{tag}' was rejected before ({', '.join(prior)}); "
                              "re-read from scratch and fill 'escalation'")
            elif len(prior) >= 2 and "owner" not in field(f, "escalation").lower():
                errors.append(f"{w}: rejected {len(prior)} times before; ask the owner")
    return header, findings, errors


def confirmed(findings):
    return sum(1 for f in findings if field(f, "verdict").upper() == "REAL")


def cmd_check(args):
    _, findings, errors = check(args.triage, args.classes)
    for e in errors:
        print("FAIL", e)
    print(f"{len(findings)} findings, {confirmed(findings)} REAL, {len(errors)} problems")
    sys.exit(1 if errors else 0)


def prereview_errors(path, classes_path):
    """The pre-review happened, on code in this branch, and every finding is triaged.
    Returns (errors, findings)."""
    if not os.path.exists(path):
        return [f"pre-review triage {path} not found (independent repair review: a fresh reviewer goes over the change)"], []
    header, findings, errors = check(path, classes_path)
    errors = ["PRE " + e for e in errors if not e.startswith("CLASSES ")]
    rev = header.get("review", "")
    if not rev or not os.path.exists(rev) or os.path.getsize(rev) == 0:
        errors.append("PRE header needs 'review: <path>' to the fresh reviewer's REVIEW.md (it must exist)")
    elif not findings:
        errors.append("PRE has no findings; triage every finding in the review (or one block saying it found none)")
    sha = header.get("reviewed", "")
    if not sha:
        errors.append("PRE header needs 'reviewed: <commit the reviewer read>'")
    elif subprocess.run(["git", "merge-base", "--is-ancestor", sha, "HEAD"],
                        capture_output=True).returncode != 0:
        errors.append(f"PRE reviewed {sha}, which is not in this branch: pre-review the code you are sending")
    return errors, findings


def cmd_gate(args):
    header, findings, errors = check(args.triage, args.classes)
    pre_errors, pre_findings = prereview_errors(args.prereview, args.classes)
    errors += pre_errors
    aerr, n = audit_mod.check(args.audit)
    errors += ["AUDIT " + e for e in aerr]
    results = {}
    try:
        for line in open(args.mutations, encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                results[r["id"]] = r["result"]
    except FileNotFoundError:
        errors.append(f"mutation log {args.mutations} not found (run mutate.py)")
    for f in findings + pre_findings:
        if kind(f) != "behavior" or field(f, "verdict").upper() != "REAL" or field(f, "test").startswith("none"):
            continue
        for mid in re.split(r"[,\s]+", field(f, "mutation")):
            if mid and not PLACEHOLDER.match(mid) and results.get(mid) != "KILLED":
                errors.append(f"{f['id']}: mutation {mid} is {results.get(mid) or 'not in the log'}, needs KILLED")
    if not header["tests"] or any(PLACEHOLDER.match(t) for t in header["tests"]):
        errors.append("header needs 'tests: <command>' lines (the full suite)")
    elif not errors:
        for t in header["tests"]:
            print("running:", t, flush=True)
            if subprocess.run(t, shell=True).returncode != 0:
                errors.append(f"tests failed: {t}")
    for e in errors:
        print("FAIL", e)
    print(f"confirmed issues: {confirmed(findings)}; audited hunks: {n}")
    print("GATE PASSED" if not errors else f"GATE FAILED ({len(errors)} problems)")
    sys.exit(1 if errors else 0)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init")
    i.add_argument("review")
    i.add_argument("--out", required=True)
    i.add_argument("--round", required=True)
    c = sub.add_parser("check")
    c.add_argument("triage")
    c.add_argument("--classes", required=True)
    g = sub.add_parser("gate")
    g.add_argument("triage")
    g.add_argument("--classes", required=True)
    g.add_argument("--audit", required=True)
    g.add_argument("--mutations", required=True)
    g.add_argument("--prereview", required=True)
    a = p.parse_args()
    {"init": cmd_init, "check": cmd_check, "gate": cmd_gate}[a.cmd](a)


if __name__ == "__main__":
    main()
