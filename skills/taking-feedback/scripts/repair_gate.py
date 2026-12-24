#!/usr/bin/env python3
"""Revision-bound evidence on top of the existing review-feedback checks.

Run --help and read references/repair-gate.md. Receipts record work executed by
this script; they are not a security boundary against the agent editing them.
"""

import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import re
import runpy
import signal
import subprocess
import sys
import time

import triage
from process_runner import execute_command


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args])


def snapshot():
    """Include tracked edits, deletions, modes and nonignored new source files."""
    root = Path(git("rev-parse", "--show-toplevel").decode().strip())
    names = set(git("-C", str(root), "ls-files", "-z", "--cached",
                    "--others", "--exclude-standard").split(b"\0")) - {b""}
    files = []
    for name in sorted(names):
        path = root / os.fsdecode(name)
        if path.is_symlink():
            item = ["symlink", os.readlink(path)]
        elif path.is_file():
            item = ["file", path.stat().st_mode & 0o777, digest(path.read_bytes())]
        elif not path.exists():
            item = ["deleted"]
        else:
            raise ValueError(f"unsupported source entry (including submodule): {path}")
        files.append([os.fsdecode(name), item])
    return {"root": str(root), "head": git("rev-parse", "HEAD").decode().strip(),
            "tree": digest(json.dumps(files, ensure_ascii=True).encode())}


def load(path):
    return json.loads(Path(path).read_text())


def write_new(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as out:
        out.write(json.dumps(value, indent=2) + "\n")


def artifact(path):
    p = Path(path).resolve()
    data = p.read_bytes()
    if not data.strip():
        raise ValueError(f"empty evidence: {p}")
    return {"path": str(p), "sha256": digest(data)}


def verify_artifact(value):
    if artifact(value["path"]) != value:
        raise ValueError(f"evidence changed: {value['path']}")


def evidence_outside_source(path):
    """Outputs must not invalidate their own source fingerprint."""
    root = Path(git("rev-parse", "--show-toplevel").decode().strip())
    p = Path(path).resolve()
    if p.is_relative_to(root):
        rel = str(p.relative_to(root))
        tracked = subprocess.run(["git", "ls-files", "--error-unmatch", "--", rel],
                                 capture_output=True).returncode == 0
        ignored = subprocess.run(["git", "check-ignore", "-q", "--", rel]).returncode == 0
        if tracked or not ignored:
            raise ValueError("put evidence outside the repo or in an ignored directory")


def run_receipt(command, out, expected, match, timeout, mutation=None):
    if not command or not match:
        raise ValueError("a command and a named assertion/test output regex are required")
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    evidence_outside_source(out)
    evidence_outside_source(str(out) + ".log")
    if Path(out).exists() or Path(str(out) + ".log").exists():
        raise ValueError("refusing to overwrite an existing receipt or log")
    before = snapshot()
    start = time.time()
    original = None
    if mutation:
        path = Path(mutation["path"]).absolute()
        root = Path(before["root"])
        if path.is_symlink() or not path.resolve().is_relative_to(root) or not path.is_file():
            raise ValueError("mutation must target a regular source file inside this repository")
        rel = str(path.relative_to(root))
        if subprocess.run(["git", "check-ignore", "-q", "--", rel]).returncode == 0:
            raise ValueError("ignored files cannot be mutated as fingerprinted source")
        original = path.read_bytes()
        old, new = mutation["old"].encode(), mutation["new"].encode()
        if old == new or not old or original.count(old) != 1:
            raise ValueError("mutation needs one exact old occurrence and a different replacement")
    try:
        if mutation:
            path.write_bytes(original.replace(old, new, 1))
        rc, output = execute_command(command, timeout)
    finally:
        if original is not None:
            path.write_bytes(original)
            if path.read_bytes() != original:
                raise ValueError("mutation restoration failed")
    after = snapshot()
    log = Path(str(out) + ".log")
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("xb") as dest:
        dest.write(output)
    text = output.decode(errors="replace")
    # An exit caused by a signal, shell failure or compile error is not an assertion.
    failed_assertion = (0 < rc < 125 and re.search(match, text, re.M) is not None
                        and re.search(r": error: |error\[E\d+\]|SyntaxError|"
                                      r"command not found|No such file or directory", text) is None)
    valid_exit = rc == 0 if expected == "pass" else failed_assertion
    ok = before == after and valid_exit and re.search(match, text, re.M) is not None
    receipt = {"version": 1, "snapshot": before, "after": after,
               "command": command, "cwd": str(Path.cwd()), "expected": expected,
               "match": match, "exit": rc, "started": start, "finished": time.time(),
               "log": artifact(log), "ok": ok, "mutation": mutation}
    write_new(out, receipt)
    if not ok:
        raise ValueError(f"command evidence failed (exit={rc}, unchanged={before == after}); read {log}")
    return receipt


def receipt(path, current=None, expected="pass", mutation=False):
    r = load(path)
    verify_artifact(r["log"])
    text = Path(r["log"]["path"]).read_text(errors="replace")
    if not r["ok"] or r["version"] != 1 or r["snapshot"] != r["after"]:
        raise ValueError(f"invalid command receipt: {path}")
    if r["expected"] != expected or bool(r["mutation"]) != mutation:
        raise ValueError(f"wrong receipt kind: {path}")
    if expected == "pass" and r["exit"] != 0:
        raise ValueError(f"nonpassing receipt: {path}")
    if expected == "fail" and not (0 < r["exit"] < 125):
        raise ValueError(f"not an assertion failure: {path}")
    if not re.search(r["match"], text, re.M):
        raise ValueError(f"named test/assertion missing: {path}")
    if current is not None and r["snapshot"] != current:
        raise ValueError(f"stale source evidence: {path}")
    return r


def same_test(left, right):
    if left["command"] != right["command"]:
        raise ValueError("mutation and reruns must use the same command")
    if Path(left["cwd"]).resolve() != Path(right["cwd"]).resolve():
        raise ValueError("mutation and reruns must use the same working directory")


def nonempty(value, name):
    if not isinstance(value, str) or triage.PLACEHOLDER.match(value):
        raise ValueError(f"missing {name}")


def accepted_exception(value):
    if value["category"] not in ("glue", "comment", "build", "platform"):
        raise ValueError("invalid no-test exception category")
    nonempty(value["reason"], "exception reason")
    verify_artifact(value["evidence"])
    verify_artifact(value["owner_acceptance"])


def check_baseline(repair, base, current):
    before = receipt(repair["before"], expected="fail")
    baseline = repair["baseline"]
    if baseline["snapshot"] != before["snapshot"] or before["snapshot"] == current:
        raise ValueError("before-fix receipt must match its recorded pre-fix source, not final source")
    if before["snapshot"]["root"] != current["root"]:
        raise ValueError("baseline belongs to another repository")
    # A regression introduced by an intermediate repair can fail there, not at
    # the original base. Keep the whole repair audit rooted at the original base.
    head = before["snapshot"]["head"]
    for older, newer in ((base, head), (head, current["head"])):
        subprocess.run(["git", "merge-base", "--is-ancestor", older, newer], check=True)
    for key in ("context", "delta"):
        verify_artifact(baseline[key])


def check_paired_review(review, current):
    report = Path(review["report"]["path"]).resolve()
    try:
        data = load(report)
    except ValueError:
        data = None
    paired = (isinstance(data, dict) and data.get("role") == "design" and "investigations" in data
              or report.parent.name == "design" and re.fullmatch(r"launch-\d+", report.parent.parent.name))
    if not paired and "review_history" not in review:
        return
    if not review.get("review_history"):
        raise ValueError("paired repairs need review_history")
    history = Path(review["review_history"]).resolve()
    launcher = Path(__file__).resolve().parents[2] / "design-review/review.py"
    result = runpy.run_path(str(launcher))["outcome"](history)
    folder = Path(result["design_folder"])
    if result["mode"] != "full" or any(
            Path(review[key]["path"]).resolve() != folder / filename
            for key, filename in (("prompt", "prompt"), ("report", "report.json"), ("trace", "trace.jsonl"))):
        raise ValueError("use the latest full pair's design prompt, report and trace")
    if (result["root"] != current["root"] or result["head"] != current["head"]
            or result["reviewer"] != review["session"]):
        raise ValueError("paired repair must match the current checkout and design session")


def check_manifest(path):
    m = load(path)
    current = snapshot()
    if m["version"] != 1 or m["snapshot"] != current:
        raise ValueError("manifest is not for the current HEAD and exact working tree")
    base = git("rev-parse", m["base"] + "^{commit}").decode().strip()
    subprocess.run(["git", "merge-base", "--is-ancestor", base, current["head"]], check=True)
    for name in ("triage", "classes", "audit", "mutations", "prereview"):
        if not Path(m[name]).is_file():
            raise ValueError(f"missing {name}: {m[name]}")
    _, audit_base = triage.audit_mod.parse(m["audit"])
    if git("rev-parse", audit_base + "^{commit}").decode().strip() != base:
        raise ValueError("audit base differs from repair base")
    if triage.audit_mod.exclusions(m["audit"]):
        raise ValueError("the final repair audit cannot exclude changed paths; include and answer every change")
    _, findings, errors = triage.check(m["triage"], m["classes"])
    pre_header, pre_findings, pre_check = triage.check(m["prereview"], m["classes"])
    errors += pre_check
    if pre_header.get("reviewed") != current["head"]:
        errors.append("pre-review must name the exact current HEAD, not an ancestor")
    audit_errors, _ = triage.audit_mod.check(m["audit"])
    errors += audit_errors
    if errors:
        raise ValueError("\n".join(errors))
    real = {}
    for finding in findings + pre_findings:
        if triage.field(finding, "verdict").upper() == "REAL":
            identifier = finding["id"]
            if real.setdefault(identifier, triage.kind(finding)) != triage.kind(finding):
                raise ValueError(f"{identifier}: conflicting finding kinds")
    repairs = m["repairs"]
    if len({r["id"] for r in repairs}) != len(repairs):
        raise ValueError("duplicate repair ids")
    if not real.keys() <= {r["id"] for r in repairs}:
        raise ValueError("every REAL finding needs a repair/preservation record")
    if not repairs:
        raise ValueError("a repair gate needs at least one repair record")
    obligations = set()
    for repair in repairs:
        identifier = repair["id"]
        kind = repair.get("kind", "behavior")
        if kind not in triage.KINDS or kind != real.get(identifier, "behavior"):
            raise ValueError(f"{identifier}: repair kind must match triage")
        if kind != "behavior":
            if any(key in repair for key in ("tests", "exception", "before", "baseline")):
                raise ValueError("record behavioral repairs separately from nonbehavioral findings")
            for key in ("rule", "change", "preserve"):
                nonempty(repair[key], key)
            verify_artifact(repair["comparison"])
            receipt(repair["check"], current)
            obligations.add(f"{identifier}/comparison")
            continue
        for key in ("rule", "entry", "consumers", "endings", "negative", "oracle"):
            nonempty(repair[key], key)
        if "exception" in repair:
            accepted_exception(repair["exception"])
            if repair.get("tests"):
                raise ValueError("use normal evidence for testable promises, not a whole-repair exception")
            continue
        check_baseline(repair, base, current)
        tests = repair["tests"]
        if not {"repair", "preserve"} <= {t["role"] for t in tests}:
            raise ValueError("each repair needs both repaired and preserved behavior tests")
        if len({t["id"] for t in tests}) != len(tests):
            raise ValueError("duplicate obligation ids")
        for test in tests:
            for key in ("promise", "contrast"):
                nonempty(test[key], key)
            clean = receipt(test["pass"], current)
            killed = receipt(test["mutation"], current, expected="fail", mutation=True)
            same_test(clean, killed)
            post = receipt(test["restored"], current)
            same_test(clean, post)
            if post["started"] < killed["finished"]:
                raise ValueError("rerun the same passing test after restoring the mutation")
    review = m["review"]
    if review["snapshot"] != current:
        raise ValueError("independent repair review is stale")
    for key in ("reviewer", "session", "scope"):
        nonempty(review[key], key)
    if review["scope"] != "repair-and-preservation":
        raise ValueError("review must inspect repair diff AND preservation obligations")
    for key in ("prompt", "report", "trace"):
        verify_artifact(review[key])
    check_paired_review(review, current)
    if "decision" in review:
        import decision
        verify_artifact(review["decision"])
        decision.check(load(review["decision"]["path"]), current["root"], delivery=True)
    obligations.update(r["id"] + "/" + t["id"] for r in repairs for t in r.get("tests", []))
    obligations |= {r["id"] + "/exception" for r in repairs if "exception" in r}
    if set(review["covered"]) != obligations:
        raise ValueError("fresh review must address every repair/preservation obligation or exception")
    if set(review["findings"]) != {f["id"] for f in pre_findings}:
        raise ValueError("fresh review findings and its triage IDs differ")
    if Path(pre_header.get("review", "")).resolve() != Path(review["report"]["path"]).resolve():
        raise ValueError("pre-review triage does not refer to the recorded report")
    if not m["suites"]:
        raise ValueError("final suites are required")
    for suite in m["suites"]:
        receipt(suite, current)
    return m


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    s = sub.add_parser("snapshot")
    s.add_argument("--out", required=True)
    for action in ("run", "mutation"):
        r = sub.add_parser(action)
        r.add_argument("--out", required=True)
        r.add_argument("--match", required=True)
        r.add_argument("--timeout", type=int, default=900)
        if action == "run":
            r.add_argument("--expect", choices=("pass", "fail"), default="pass")
        else:
            r.add_argument("--spec", required=True, help="one {path,old,new} object")
        r.add_argument("command", nargs=argparse.REMAINDER)
    for action in ("check", "gate"):
        c = sub.add_parser(action)
        c.add_argument("manifest")
        if action == "gate":
            c.add_argument("--decision", required=True, help="pre-edit decision receipt, also bound in review.decision")
    a = p.parse_args()
    if a.action == "snapshot":
        evidence_outside_source(a.out)
        write_new(a.out, snapshot())
    elif a.action in ("run", "mutation"):
        command = a.command[1:] if a.command[:1] == ["--"] else a.command
        run_receipt(command, a.out, a.expect if a.action == "run" else "fail",
                    a.match, a.timeout, load(a.spec) if a.action == "mutation" else None)
    else:
        m = check_manifest(a.manifest)
        if a.action == "gate":
            import decision
            decision_artifact = artifact(a.decision)
            if m["review"].get("decision") != decision_artifact:
                raise ValueError("fresh review must bind the exact decision receipt")
            decision.check(load(a.decision), m["snapshot"]["root"], delivery=True, require_changes=True)
            before = snapshot()
            # Keep the original class/history/hunk/mutation/full-suite checks.
            args = argparse.Namespace(**{k: m[k] for k in
                                      ("triage", "classes", "audit", "mutations", "prereview")})
            output = io.StringIO()
            try:
                with contextlib.redirect_stdout(output):
                    triage.cmd_gate(args)
            except SystemExit as result:
                if result.code:
                    print(output.getvalue(), end="")
                    raise ValueError("legacy checks failed; repair gate is blocked")
            # Do not print the old unqualified success before the final recheck.
            print(output.getvalue().replace("GATE PASSED", "Legacy checks passed"), end="")
            if snapshot() != before:
                raise ValueError("source changed while the gate ran")
            check_manifest(a.manifest)
            verify_artifact(decision_artifact)
            decision.check(load(a.decision), m["snapshot"]["root"], delivery=True, require_changes=True)
            limitations = any("exception" in r for r in m["repairs"])
            print("REPAIR GATE PASSED" + (" WITH ACCEPTED LIMITATIONS" if limitations else "") +
                  " (mechanical evidence; read the independent review)")
        else:
            print("REPAIR EVIDENCE CHECKED (not a final gate pass)")


if __name__ == "__main__":
    def terminated(signum, _frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, terminated)
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as error:
        print(f"REPAIR GATE BLOCKED: {error}", file=sys.stderr)
        sys.exit(1)
