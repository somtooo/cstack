#!/usr/bin/env python3
"""Check implementation-plan coverage and evidence freshness, not claim correctness."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import stat
import subprocess
import sys
from urllib.parse import unquote, urlparse


HEADING = re.compile(r"^#{2,6}\s+([A-Z][A-Z0-9_-]*\d+)\.\s+(.+)$", re.MULTILINE)
STATUSES = {"pending", "implemented", "revised", "removed", "not-applicable"}
DEPARTURE_FIELDS = ("reason", "alternatives", "caller_burden", "maintenance", "validation", "authority")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def substantive(value):
    return (isinstance(value, str) and len(value.strip()) >= 12
            and not re.search(r"^\s*(TODO|TBD)\b|^\s*(placeholder|none|n/a|<fill[^>]*>)\s*$", value, re.I))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git(root, *arguments):
    return subprocess.check_output(["git", "--no-pager", *arguments], cwd=root)


def snapshot(root):
    root = Path(root).resolve()
    require(Path(os.fsdecode(git(root, "rev-parse", "--show-toplevel")).strip()).resolve() == root,
            "--root must be the worktree root")
    staged = git(root, "ls-files", "--stage", "-z").split(b"\0")
    require(not any(row.startswith(b"160000 ") for row in staged), "submodules are not fingerprinted")
    paths = sorted(set(git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z").split(b"\0")) - {b""})
    hasher = hashlib.sha256()
    for name in paths:
        path = root / os.fsdecode(name)
        hasher.update(len(name).to_bytes(8, "big") + name)
        if not path.exists() and not path.is_symlink():
            hasher.update(b"deleted")
        else:
            mode = path.lstat().st_mode
            require(stat.S_ISREG(mode) or stat.S_ISLNK(mode), f"unsupported source file: {path}")
            hasher.update(str(stat.S_IMODE(mode)).encode() + b"\0")
            content = os.fsencode(os.readlink(path)) if path.is_symlink() else path.read_bytes()
            hasher.update(b"link\0" if path.is_symlink() else b"file\0")
            hasher.update(hashlib.sha256(content).digest())
    return {"root": str(root), "head": git(root, "rev-parse", "HEAD").decode().strip(), "tree": hasher.hexdigest()}


def descriptor(path):
    return {"path": str(Path(path).resolve()), "sha256": digest(path)}


def artifact(item):
    require(isinstance(item, dict), "artifact needs path and sha256")
    path = Path(item.get("path", ""))
    require(path.is_absolute() and path.is_file(), f"missing absolute artifact: {path}")
    require(path.read_bytes().strip(), f"empty artifact: {path}")
    require(item.get("sha256") == digest(path), f"changed artifact: {path}")
    return path


def headings(path):
    result = []
    fence = None
    for number, line in enumerate(path.read_text().splitlines(), 1):
        marker = re.match(r"^\s{0,3}(`{3,}|~{3,})", line)
        if marker:
            token = marker.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence) and not line[marker.end():].strip():
                fence = None
            continue
        match = HEADING.fullmatch(line) if fence is None else None
        if match:
            identifier, title = match.groups()
            result.append((identifier, title, str(path) + f"#L{number}"))
    return result


def linked_files(manifest, directory):
    links = [link for item in manifest.get("items", [])
             for link in item.get("code", []) + item.get("evidence", [])]
    links.extend(entry.get("evidence") for entry in manifest.get("naming_audit", []))
    return {str(path): digest(path) for path in (check_link(link, directory) for link in links)}


def candidate_digest(manifest, directory):
    # Receipt fields are excluded so a self-review can bind the candidate without a cycle.
    payload = {key: value for key, value in manifest.items() if key not in ("review", "self_review")}
    payload["linked_file_hashes"] = linked_files(manifest, directory)
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def plan_digest(manifest, directory):
    payload = {"candidate": candidate_digest(manifest, directory), "self_review": manifest.get("self_review")}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def continuity(manifest, stage, selected_slice, final):
    slices = manifest.get("declared_slices")
    require(isinstance(slices, list) and slices and all(isinstance(value, str) and value for value in slices)
            and len(slices) == len(set(slices)), "declare unique ordered slices")
    require(stage == "inventory" or selected_slice in slices, "selected slice is undeclared")
    completed = manifest.get("completed_slices", [])
    require(isinstance(completed, list) and set(completed) <= set(slices), "invalid completed_slices")
    owners = {item["id"]: item.get("owner_slice") for item in manifest["items"]}
    require(all(owner in slices for owner in owners.values()), "decision assigned to undeclared slice")
    previous = manifest.get("previous")
    if previous:
        receipt = json.loads(artifact(previous).read_text())
        require(isinstance(receipt, dict), "previous receipt must be an object")
        require(receipt.get("status") in ("ready", "accepted"), "previous slice was not verified")
        if receipt.get("feature_base"):
            require(receipt["feature_base"] == manifest.get("feature_base"), "feature base changed")
        if receipt.get("review_history"):
            require(receipt["review_history"] == manifest.get("review_history"), "review history changed")
        changes = []
        if receipt.get("declared_slices") != slices:
            changes.append("slices")
        for identifier, owner in receipt.get("owners", {}).items():
            if owners.get(identifier) != owner:
                changes.append(f"owner:{identifier}:{owner}->{owners.get(identifier)}")
        for old_slice in set(receipt.get("completed_slices", [])) - set(completed):
            changes.append(f"reopen:{old_slice}")
        replanning = manifest.get("replanning", {})
        for change in changes:
            record = replanning.get(change, {})
            require(isinstance(record, dict), f"invalid replanning record: {change}")
            require(substantive(record.get("reason")) and substantive(record.get("validation")), f"unexplained replanning: {change}")
    else:
        require(not completed, "completed history requires previous receipt")
        require(stage == "inventory" or selected_slice == slices[0], "later slice requires previous receipt")
    if final:
        require(all(item.get("status") != "pending" for item in manifest["items"]), "final gate has pending decisions")


def check_link(link, directory):
    require(isinstance(link, str), "evidence must be a Markdown link")
    match = re.fullmatch(r"\[[^\]]+\]\((.+)\)", link)
    require(match, f"not a Markdown link: {link}")
    target = unquote(match.group(1))
    parsed = urlparse(target)
    if parsed.scheme in ("https", "http"):
        raise ValueError("remote evidence is not checked; retain a local copy and cite it")
    require(parsed.scheme in ("", "file"), f"unsupported link: {link}")
    path = Path(parsed.path)
    path = path if path.is_absolute() else directory / path
    require(path.is_file(), f"missing linked file: {path}")
    if parsed.fragment:
        lines = re.fullmatch(r"L(\d+)(?:-L(\d+))?", parsed.fragment)
        require(lines, f"use defining line anchors, not unchecked heading fragments: {link}")
        start = int(lines.group(1))
        end = int(lines.group(2) or start)
        require(1 <= start <= end <= len(path.read_text().splitlines()), f"invalid line range: {link}")
    return path.resolve()


def validate_snapshot(value):
    require(isinstance(value, dict) and set(value) == {"root", "head", "tree"}, "snapshot needs source identity")
    require(isinstance(value["root"], str) and Path(value["root"]).is_absolute(), "snapshot root must be absolute")
    require(isinstance(value["head"], str) and re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", value["head"]), "snapshot needs full HEAD")
    require(isinstance(value["tree"], str) and re.fullmatch(r"[0-9a-f]{64}", value["tree"]), "snapshot needs content digest")


def reviewer_role(mode):
    return 'final' if mode == 'full' else 'iterative'


def review_reply(launch_path):
    return launch_path.with_name(launch_path.name.replace('launch-', 'reply-'))


def interrupted_session(trace, incomplete):
    with trace.open() as stream:
        first = stream.readline()
        try:
            start = json.loads(first) if first else {}
        except json.JSONDecodeError:
            start = {}
        session = start.get('conversation_id') if start.get('event') == 'init' else None
        last = None
        for line in stream:
            if line.strip():
                last = line
    try:
        end = json.loads(last) if last else {}
        result = end.get('result', {}) if end.get('event') == 'result' else {}
    except json.JSONDecodeError:
        result = {}  # An interrupted stream can end halfway through a line.
    require(result.get('status') != 'SUCCESS' or substantive(incomplete),
            'record the completed review or explain why it is incomplete')
    return session


def record_reply(launch_path, trace=None, result=None, incomplete=None):
    """Only the reviewer decides which artifacts constitute a completed review."""
    require(re.fullmatch(r'launch-\d{4,}\.json', launch_path.name), 'expected a reserved launch')
    launch = json.loads(launch_path.read_text())
    require(launch['mode'] != 'challenge', 'a proposal is not an implementation review')
    require((trace is None) != (result is None), 'provide a completion or an interrupted trace')
    expected = launch.get('resume')
    reply = {'launch': descriptor(launch_path)}
    if result is not None:
        require(not incomplete, 'cannot mark a completed review incomplete')
        reviewer = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'design-review/review.py'))
        mode = 'full' if launch['mode'] == 'full' else 'focused'
        record = reviewer['read_completion'](result, launch_path, mode)
        session = record['session']
        reply.update(record['files'], completion=descriptor(result), findings=record['findings'],
                     base=record['base'], commit=record['commit'])
    else:
        session = interrupted_session(trace, incomplete)
        reply.update(trace=descriptor(trace), incomplete=incomplete or 'Interrupted stream')
    reply['session'] = expected or session
    if session and ((expected and session != expected) or session == launch.get('independent_of')):
        reply.pop('findings', None)
        reply.update(session=expected, wrong_session=session)
        write_once(review_reply(launch_path), reply)
        raise ValueError('wrong reviewer session; attempt spent, do not accept this report')
    write_once(review_reply(launch_path), reply)
    return reply


def previous_replies(paths):
    for path in paths:
        launch = json.loads(path.read_text())
        if launch['mode'] == 'challenge':
            continue
        record = review_reply(path)
        require(record.is_file(), f'record the result of {path.name} before continuing')
        reply = json.loads(record.read_text())
        require(reply['launch'] == descriptor(path), 'review launch changed after reply')
        require(digest(reply['trace']['path']) == reply['trace']['sha256'], 'review trace changed after reply')
        for field in ('completion', 'prompt', 'report', 'draft', 'draft_trace', 'defense_prompt'):
            if field in reply:
                artifact(reply[field])
        yield reviewer_role(launch['mode']), reply


def check_resolutions(launch_path, review, base):
    history = sorted(launch_path.parent.glob('launch-*.json'))
    require(history and launch_path == history[-1], 'accept only the latest review')
    replies = list(previous_replies(history))
    role, reply = replies[-1]
    require('completion' in reply and 'wrong_session' not in reply and reply['prompt'] == review['prompt']
            and reply['report'] == review['report'] and reply['trace'] == review['trace']
            and reply['session'] == review['session'], 'review must match recorded reply, session and trace')
    require(reply['commit'] == review['snapshot']['head'] and reply['base'] == base,
            'review completion covers a different revision')
    # IDs belong to a conversation. A fresh final reviewer may also use F1.
    expected = {key if owner == role else f'{owner}.{key}'
                for owner, turn in replies if 'wrong_session' not in turn for key in turn.get('findings', [])}
    triage = artifact(review['triage']).read_text()
    decisions = re.findall(r'^((?:iterative\.)?F[1-9]\d*): (\S+) (.+)$', triage, re.M)
    require(len(decisions) == len(expected) and {key for key, _, _ in decisions} == expected,
            f'account for each finding once: {sorted(expected)}')
    for key, verdict, evidence in decisions:
        require(verdict in ('verified', 'withdrawn', 'rejected', 'mechanical') and substantive(evidence),
                f'{key}: unresolved finding or missing evidence')


def reserve_review(directory, cycle, mode, reason, limit=None, reassessment=None, progress=None, preservation=None):
    """One write-once record per launch, including interrupted attempts."""
    require(cycle.strip() and reason.strip(), "identify the unresolved work and why it needs review")
    directory.mkdir(parents=True, exist_ok=True)
    history = sorted(directory.glob("launch-*.json"))
    require(all(path.name == f"launch-{index:04d}.json" for index, path in enumerate(history, 1)),
            "incomplete review launch history")
    previous = [json.loads(path.read_text()) for path in history]
    if previous and previous[-1].get("limit") is not None:
        prior_limit = previous[-1]["limit"]
        require(limit is None or limit <= prior_limit, "cannot raise a recorded review limit")
        limit = prior_limit if limit is None else limit
    require(limit is None or len(history) < limit, "user review limit reached")
    cycle = cycle.strip()
    if mode == "challenge":
        require(not any(row["mode"] == "challenge" for row in previous),
                "this feature already used its design challenge")
    # Scope labels describe the work, not an entitlement to another set of reviews.
    number = 1 if mode == 'challenge' else 1 + sum(row['mode'] != 'challenge' for row in previous)
    require(number <= 4, "no fifth review; ask the user how to proceed")
    record = {"cycle": cycle, "round": number, "mode": mode, "reason": reason}
    if limit is not None:
        record["limit"] = limit
    if number == 3:
        require(reassessment and substantive(reassessment), "round 3 needs a design reassessment")
        record["reassessment"] = reassessment
    if number == 4:
        require(substantive(progress) and substantive(preservation),
                "round 4 needs evidence of progress and preservation")
        record.update(progress=progress, preservation=preservation)
    if mode != 'challenge':
        sessions = {role: turn['session'] for role, turn in previous_replies(history) if turn['session']}
        role = reviewer_role(mode)
        require(role == 'final' or not any(row['mode'] == 'full' for row in previous),
                        'continue corrections with the final reviewer')
        if role in sessions:
            record['resume'] = sessions[role]
        if role == 'final' and 'iterative' in sessions:
            record['independent_of'] = sessions['iterative']
    path = directory / f"launch-{len(history) + 1:04d}.json"
    write_once(path, record)
    return descriptor(path)


def check_full_review(manifest, root, review, execution):
    base = manifest.get("feature_base")
    head = manifest["snapshot"]["head"]
    require(base != head, "full review needs a feature commit after the base")
    require(execution.get("base") == base and execution.get("commit") == head,
            "full review execution must match feature base and candidate commit")
    require(not git(root, "status", "--porcelain", "--untracked-files=all"),
            "full review needs a clean committed candidate; isolate unrelated work")
    report = artifact(review["report"])
    require(report.name == "design-review.md", "use the full review checkout's design-review.md")
    checker = Path(__file__).resolve().parents[2] / "design-review/check-design-review.py"
    subprocess.run([sys.executable, str(checker), "--root", str(report.parent),
                    "--commit", head, "--base", base], check=True)


def check(manifest, path, root, stage, selected_slice, final=False):
    require(isinstance(manifest, dict), "ledger must be an object")
    for field in ("sources", "items", "naming_audit", "evidence_runs"):
        require(isinstance(manifest.get(field), list) and all(isinstance(row, dict) for row in manifest[field]), f"{field} must contain objects")
    require(isinstance(manifest.get("replanning", {}), dict), "replanning must be an object")
    require(manifest.get("version") == 1, "unsupported ledger version")
    expected = {}
    require(manifest.get("sources"), "no authoritative design sources")
    for source in manifest["sources"]:
        source_path = artifact(source)
        for identifier, title, location in headings(source_path):
            require(identifier not in expected, f"duplicate source ID: {identifier}; use globally unique IDs")
            expected[identifier] = (title, location)
    require(expected, "no design/naming headings found; inventory must not be empty")
    items = manifest.get("items", [])
    actual = [item.get("id") for item in items]
    require(len(actual) == len(set(actual)), "duplicate ledger IDs")
    require(set(actual) == set(expected), f"inventory mismatch: missing={set(expected)-set(actual)}, extra={set(actual)-set(expected)}")
    continuity(manifest, stage, selected_slice, final)
    required_slices = set(manifest.get("completed_slices", [])) | {selected_slice}
    for item in items:
        identifier = item["id"]
        require((item.get("title"), item.get("source")) == expected[identifier], f"source mapping changed for {identifier}")
        require(isinstance(item.get("owner_slice"), str) and item["owner_slice"].strip() and item["owner_slice"] != "unassigned", f"{identifier}: assign an owner slice")
        status = item.get("status")
        require(status in STATUSES, f"{identifier}: unknown status")
        if status == "pending":
            require(stage == "inventory" or item["owner_slice"] not in required_slices, f"{identifier}: unfinished in current/previously completed slice")
            continue
        require(substantive(item.get("summary")), f"{identifier}: explain actual disposition")
        for field in ("code", "evidence"):
            require(isinstance(item.get(field), list) and item[field], f"{identifier}: missing {field}")
            for link in item[field]:
                check_link(link, path.parent)
        if status in ("revised", "removed", "not-applicable"):
            departure = item.get("departure", {})
            require(isinstance(departure, dict), f"{identifier}: departure must be an object")
            for field in DEPARTURE_FIELDS:
                require(substantive(departure.get(field)), f"{identifier}: departure needs {field}")
    if stage == "inventory":
        return
    require(manifest.get("snapshot") == snapshot(root), "source snapshot is stale; reconcile and capture current source")
    require(manifest["snapshot"]["root"] == str(Path(root).resolve()), "wrong source root")
    base = manifest.get("feature_base")
    require(isinstance(base, str) and re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", base),
            "set feature_base to the full commit SHA before the first slice")
    git(root, "merge-base", "--is-ancestor", base, manifest["snapshot"]["head"])
    names = manifest.get("naming_audit")
    require(isinstance(names, list) and names, "missing current naming audit")
    seen_names = set()
    for entry in names:
        require(isinstance(entry.get("name"), str) and entry["name"].strip(), "missing audited name")
        require(entry["name"].strip() not in seen_names, "duplicate naming-audit entry")
        seen_names.add(entry["name"].strip())
        require(substantive(entry.get("description")) and substantive(entry.get("decision")), f"incomplete naming audit: {entry['name']}")
        check_link(entry.get("evidence"), path.parent)
    for run in manifest.get("evidence_runs", []):
        artifact(run.get("artifact"))
        validate_snapshot(run.get("snapshot"))
        require(run["snapshot"] == manifest["snapshot"] or substantive(run.get("reuse_reason")), "older execution evidence needs justified reuse")
    require(manifest.get("evidence_runs"), "record shared executed evidence and its source identity")
    review = manifest.get("self_review")
    require(isinstance(review, dict), "missing self-review")
    artifact(review.get("artifact"))
    require(review.get("snapshot") == manifest["snapshot"], "self-review is stale")
    require(review.get("candidate_digest") == candidate_digest(manifest, path.parent), "self-review decisions/evidence are stale")
    if stage == "accepted":
        review = manifest.get("review")
        require(isinstance(review, dict), "missing independent review")
        for field in ("prompt", "report", "trace"):
            artifact(review.get(field))
        require(review.get("snapshot") == manifest["snapshot"], "independent review is stale")
        require(review.get("plan_digest") == plan_digest(manifest, path.parent), "review does not match current decisions/evidence")
        require(review.get("slice") == selected_slice, "independent review covers another slice")
        require(substantive(review.get("reviewer")) and substantive(review.get("session")), "missing reviewer identity/session")
        require(review.get("disposition") == "no-blocking-findings", "review triage has unresolved blockers")
        artifact(review.get("triage"))
        execution = json.loads(artifact(review.get("execution")).read_text())
        require(isinstance(execution, dict), "review execution must be an object")
        require(execution.get("status") == "complete" and execution.get("exit_code") == 0
                and execution.get("session") == review["session"]
                and execution.get("before") == manifest["snapshot"] == execution.get("after"),
                "review execution incomplete or mismatched")
        if final:
            require(review.get("mode") == "full", "final acceptance needs a full design review")
        launch_path = artifact(review.get("launch"))
        require(str(launch_path.resolve().parent) == manifest.get("review_history")
                and re.fullmatch(r"launch-[0-9]{4,}[.]json", launch_path.name),
                "use the launch from this feature's review history")
        launch = json.loads(launch_path.read_text())
        require(isinstance(launch, dict), "invalid review launch")
        require(launch.get("mode") in ("focused", "repair", "full") and launch["mode"] == review.get("mode"),
                "review mode differs from the recorded launch")
        require(launch.get("cycle") and launch["cycle"] == execution.get("cycle")
                and launch.get("round") == execution.get("round") in range(1, 5),
                "review execution differs from the reserved cycle or round")
        check_resolutions(launch_path, review, manifest.get("feature_base"))
        if launch['mode'] == 'full':
            require(final, 'use --final to accept a full review')
            check_full_review(manifest, root, review, execution)


def write_once(path, value):
    with Path(path).open("x") as output:
        json.dump(value, output, indent=2)
        output.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    initialize = commands.add_parser("init")
    initialize.add_argument("--source", action="append", required=True)
    initialize.add_argument("--out", required=True)
    capture = commands.add_parser("snapshot")
    capture.add_argument("--root", required=True)
    capture.add_argument("--out", required=True)
    inspect = commands.add_parser("check")
    inspect.add_argument("manifest", type=Path)
    inspect.add_argument("--root", required=True)
    inspect.add_argument("--stage", choices=("inventory", "ready", "accepted"), default="ready")
    inspect.add_argument("--slice")
    inspect.add_argument("--final", action="store_true")
    inspect.add_argument("--receipt", help="write-once ready or accepted receipt for the next ledger revision")
    decision_script = Path(__file__).resolve().parents[2] / "taking-feedback/scripts/decision.py"
    inspect.add_argument("--decision-script", default=str(decision_script),
                         help="shared decision checker (bundled by default; explicit override wins)")
    reserve = commands.add_parser("reserve", help="record one authorized review before launch")
    reserve.add_argument("--history", type=Path, required=True)
    reserve.add_argument("--cycle", required=True)
    reserve.add_argument("--mode", choices=("challenge", "focused", "repair", "full"), required=True)
    reserve.add_argument("--reason", required=True)
    reserve.add_argument("--limit", type=int, help="total authorized launches for this feature")
    reserve.add_argument("--reassessment")
    reserve.add_argument("--progress")
    reserve.add_argument("--preservation")
    reply = commands.add_parser('record', help='record a completed review or interrupted attempt')
    reply.add_argument('--launch', type=Path, required=True)
    outcome = reply.add_mutually_exclusive_group(required=True)
    outcome.add_argument('--result', type=Path)
    outcome.add_argument('--trace', type=Path, help='interrupted attempt only')
    reply.add_argument('--incomplete', help='why a successful CLI exit did not produce a usable review')
    binding = commands.add_parser("digest")
    binding.add_argument("manifest", type=Path)
    binding.add_argument("--candidate", action="store_true", help="digest without self-review receipt")
    arguments = parser.parse_args()
    try:
        if arguments.command == 'record':
            print(json.dumps(record_reply(arguments.launch, arguments.trace, arguments.result, arguments.incomplete)))
        elif arguments.command == "reserve":
            print(json.dumps(reserve_review(arguments.history, arguments.cycle, arguments.mode,
                                            arguments.reason, arguments.limit, arguments.reassessment,
                                            arguments.progress, arguments.preservation)))
        elif arguments.command == "init":
            sources = [descriptor(source) for source in arguments.source]
            items = [{"id": identifier, "title": title, "source": location, "owner_slice": "unassigned", "status": "pending", "summary": "", "code": [], "evidence": []}
                     for source in sources for identifier, title, location in headings(Path(source["path"]))]
            require(items, "source has no stable ID headings (for example D1. or R1.)")
            write_once(arguments.out, {
                "version": 1,
                "sources": sources,
                "feature_base": None,
                "review_history": str(Path(arguments.out).resolve().parent / "reviews"),
                "declared_slices": [],
                "completed_slices": [],
                "previous": None,
                "replanning": {},
                "snapshot": None,
                "items": items,
                "naming_audit": [],
                "evidence_runs": [],
                "self_review": None,
                "decision": None,
            })
        elif arguments.command == "snapshot":
            write_once(arguments.out, snapshot(arguments.root))
        elif arguments.command == "digest":
            calculate = candidate_digest if arguments.candidate else plan_digest
            print(calculate(json.loads(arguments.manifest.read_text()), arguments.manifest.parent))
        else:
            manifest = json.loads(arguments.manifest.read_text())
            if arguments.stage != "inventory":
                decision_path = artifact(manifest.get("decision"))
                subprocess.run([sys.executable, arguments.decision_script, "check", str(decision_path),
                                "--root", arguments.root, "--delivery"], check=True)
            check(manifest, arguments.manifest, arguments.root, arguments.stage, arguments.slice, arguments.final)
            if arguments.receipt:
                require(arguments.stage != 'inventory', 'inventory cannot issue a receipt')
                write_once(arguments.receipt, {
                    "status": arguments.stage,
                    "feature_base": manifest.get("feature_base"),
                    "review_history": manifest["review_history"],
                    "manifest": descriptor(arguments.manifest),
                    "snapshot": manifest["snapshot"],
                    "plan_digest": plan_digest(manifest, arguments.manifest.parent),
                    "declared_slices": manifest["declared_slices"],
                    "completed_slices": sorted(set(manifest["completed_slices"]) | {arguments.slice}),
                    "owners": {item["id"]: item["owner_slice"] for item in manifest["items"]},
                })
            print(f"PASS: {arguments.stage}; coverage/freshness only, not semantic correctness")
        return 0
    except (ValueError, OSError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        print(f"BLOCKED: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
