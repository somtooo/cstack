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


runner = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'design-review/review.py'))


def binding(manifest, directory, selected_slice, *, before=None):
    decisions = (manifest.get('review') or {}).get('reconsiderations', {})
    prior = {key: value for key, value in decisions.items()
             if before is None or int(key.partition('@')[2]) < before}
    return {'plan': plan_digest(manifest, directory), 'slice': selected_slice, 'snapshot': manifest['snapshot'],
            'reconsiderations': prior,
            'code': {item['id']: [str(check_link(link, directory)) for link in item.get('code', [])]
                     for item in manifest['items']},
            'sources': manifest['sources'], 'requirements': requirements(manifest)}


def requirements(manifest):
    if manifest.get('decision'):
        return json.loads(artifact(manifest['decision']).read_text())['decision']['requirements']


def check_reconsideration(manifest, key, decision, responsibilities):
    require(isinstance(decision, dict), f'{key}: expected an architecture decision')
    for field in ('learned', 'replacement', 'repair', 'rationale', 'counterargument'):
        require(substantive(decision.get(field)), f'{key}: explain {field}')
    require(decision.get('choice') in ('retain', 'replace'), f'{key}: record the choice')
    artifact(decision.get('evidence'))
    parts = decision.get('responsibilities')
    require(isinstance(parts, dict) and parts.keys() == responsibilities,
            f'{key}: examine each challenged responsibility: {sorted(responsibilities)}')
    for name, part in parts.items():
        require(isinstance(part, dict), f'{name}: missing base investigation')
        for field in ('lost', 'existing', 'eliminated'):
            require(substantive(part.get(field)), f'{name}: explain {field}')
        anchors = part.get('base')
        require(isinstance(anchors, list) and anchors, f'{name}: cite the original operation or caller')
        for anchor in anchors:
            require(isinstance(anchor, str), 'expected a base source anchor')
            runner['checker']['check_anchor'](manifest['snapshot']['root'], manifest['feature_base'], anchor)


def reviewed_history(manifest, manifest_dir=None, *, replan_from=None):
    directory = Path(manifest['review_history']).resolve()
    manifest_dir = manifest_dir or replan_from or directory.parent
    challenged = {}
    history, sessions, findings = runner['records'](directory, architecture=challenged)
    for launch in history:
        if launch['mode'] == 'challenge':
            continue
        require(launch.get('format') == runner['FORMAT'], 'review predates required design assessment')
        original = launch.get('binding')
        require(original and launch['root'] == manifest['snapshot']['root']
                and original['sources'] == manifest['sources'][:len(original['sources'])]
                and launch['base'] == manifest['feature_base'] and original['requirements'] == requirements(manifest),
                'keep the original plan sources, requirements and feature base')
    if replan_from is not None:
        require(history and history[-1].get('complete'), 'finish the review pair before replanning')
        latest = history[-1]['binding']
        require(latest == binding(manifest, replan_from, latest['slice'], before=len(history)),
                'replan from the reviewed ledger')
        runner['check_discussion'](directory, len(history), history[-1])
    review = manifest.get('review') or {}
    require(isinstance(review, dict), 'invalid review record')
    decisions = review.get('reconsiderations', {})
    require(isinstance(decisions, dict) and decisions.keys() == challenged.keys(),
            f'reconsider each architecture objection: {sorted(challenged)}')
    for index, launch in enumerate(history, 1):
        if launch.get('binding'):
            prior = {key: value for key, value in decisions.items() if int(key.partition('@')[2]) < index}
            require(launch['binding']['reconsiderations'] == prior, 'keep previously reviewed comparisons intact')
    proposals = {}
    proposal_hashes = {}
    for key, (head, responsibilities) in challenged.items():
        decision = decisions[key]
        check_reconsideration(manifest, key, decision, responsibilities)
        number = int(key.partition('@')[2])
        proposal = artifact(decision.get('proposal')).resolve()
        if 'original' in history[number-1]:
            agreed = runner['check_discussion'](directory, number, history[number-1])
            require(agreed and proposal.read_text() == agreed['plan'],
                    'replan with the exact proposal approved by both participants')
        sources = history[number-1]['binding']['sources']
        content = decision['proposal']['sha256']
        require(all(proposal != artifact(source).resolve() and content != source['sha256'] for source in sources)
                and proposals.setdefault(proposal, number) == number
                and proposal_hashes.setdefault(content, number) == number,
                'write a new proposal; preserve earlier designs')
        require(Path(manifest['snapshot']['root']) not in proposal.parents, 'keep proposals outside the checkout')
        if decision['choice'] == 'replace':
            require(headings(proposal), f'{key}: give replacement decisions stable IDs')
            if replan_from is not None and number == len(history):
                continue
            require(decision['proposal'] in manifest['sources'], f'{key}: inventory the replacement proposal')
            # Later redesigns may delete the entire replacement. Check its first candidate, not today's links.
            root = manifest['snapshot']['root']
            ids = {identifier for identifier, _, _ in headings(proposal)}
            if number < len(history):
                candidate = history[number]['binding']
                revision = candidate['snapshot']['head']
                cited = {Path(path) for identifier in ids for path in candidate['code'].get(identifier, [])}
            else:
                revision = manifest['snapshot']['head']
                cited = {check_link(link, manifest_dir) for item in manifest['items'] if item['id'] in ids
                         for link in item.get('code', [])}
            previous = {Path(path) for paths in history[number-1]['binding']['code'].values() for path in paths}
            changed = {Path(root, os.fsdecode(name)) for name in
                       git(root, 'diff', '--name-only', '--no-renames', '-z', head, revision).split(b'\0') if name}
            require(changed & cited or any(not git(root, 'ls-tree', revision, '--', str(path))
                                           for path in changed & previous),
                    f'{key}: replacement requires a changed candidate touching the cited code')
    # Freeze decisions before edits. Later rounds may supersede but cannot rewrite them.
    for number in sorted({int(key.partition('@')[2]) for key in challenged}):
        path = directory / f'replan-{number:04d}.json'
        record = {key: value for key, value in decisions.items() if key.endswith(f'@{number:04d}')}
        if replan_from is not None and number == len(history):
            runner['clean'](manifest['snapshot']['root'], history[-1]['head'])
            write_once(path, record)
        else:
            require(path.is_file() and json.loads(path.read_text()) == record,
                    f'run replan before edits and retain {path.name}')
    if replan_from is not None:
        require(len(history) in proposals.values(), 'no new architecture question to replan')
    return history, sessions, findings


def disagreement_replies(review, findings):
    replies = {}
    known = {identifier for rows in findings.values() for identifier in rows}
    disagreements = review.get('disagreements', {})
    require(isinstance(disagreements, dict), 'expected disagreements by ID')
    for key, record in disagreements.items():
        require(key in known and isinstance(record, dict), f'unknown disagreement: {key}')
        artifact(record.get('evidence'))
        fields = ('objection', 'counterargument', 'checked', 'decision')
        require(all(substantive(record.get(field)) for field in fields), f'{key}: investigate the objection')
        role = 'naming' if key.startswith('N') else 'design'
        replies.setdefault(role, {})[key] = {field: record[field] for field in fields}
    for key, record in review.get('reconsiderations', {}).items():
        replies.setdefault('design', {})[key] = {field: record[field] for field in
                                                ('counterargument', 'replacement', 'repair', 'choice', 'rationale', 'responsibilities')}
    return {role: '\nAuthor responses to check against source:\n' + json.dumps(items) for role, items in replies.items()}


def check_resolutions(manifest, directory, selected_slice, final):
    review = manifest.get('review')
    require(isinstance(review, dict), 'missing independent review')
    history = Path(manifest['review_history']).resolve()
    launches, _, findings = reviewed_history(manifest, directory)
    require(launches and launches[-1]['mode'] == ('full' if final else 'focused'), 'wrong review scope')
    launch = launches[-1]
    require(launch.get('format') == runner['FORMAT'], 'review predates required design assessment')
    require(launch['binding'] == binding(manifest, directory, selected_slice, before=len(launches))
            and launch['base'] == manifest['feature_base'] and launch['head'] == manifest['snapshot']['head'],
            'stale review or wrong slice')
    path = artifact(review.get('reply'))
    require(path == history / f'reply-{len(launches):04d}.json', 'use latest reply from this feature')
    require(launch['complete'], 'incomplete review')
    agreement = runner['check_discussion'](history, len(launches), launch)
    if 'original' in launch:
        runner['check_delivery'](launch, agreement)
    expected = {key: status for rows in findings.values() for key, status in rows.items()}
    disagreement_replies(review, findings)
    triage = artifact(review.get('triage')).read_text()
    decisions = re.findall(r'^([ND][1-9]\d*): (\S+) (.+)$', triage, re.M)
    require(len(decisions) == len(expected) and {key for key, _, _ in decisions} == set(expected),
            f'account for each finding once: {sorted(expected)}')
    require(review.get('disposition') == 'no-blocking-findings', 'unresolved blockers')
    for key, verdict, evidence in decisions:
        status, revision, observation = expected[key]
        if verdict == 'withdrawn':
            require(status == 'withdrawn', f'{key}: reviewer has not withdrawn this finding')
        if verdict == 'verified':
            require(status == 'resolved' and revision == launch['head'], f'{key}: not resolved by the reviewer')
        if verdict in ('rejected', 'deferred'):
            record = review.get('disagreements', {}).get(key, {})
            require((record.get('launch') == len(launches) and record.get('objection') == observation) or
                    any(name.startswith(f'review.{key}@') for name in review.get('reconsiderations', {}))
                    and key in launch.get('active_architecture', []),
                f'{key}: document the disagreement')
        require(verdict in ('verified', 'withdrawn', 'rejected', 'deferred') and substantive(evidence),
                f'{key}: unresolved finding or missing evidence')


def check(manifest, path, root, stage, selected_slice, final=False):
    require(isinstance(manifest, dict), "ledger must be an object")
    for field in ("sources", "items", "evidence_runs"):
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
    if final:
        runner['eligible'](root, base, manifest['snapshot']['head'])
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
    if stage == 'accepted':
        check_resolutions(manifest, path.parent, selected_slice, final)
    else:
        reviewed_history(manifest, path.parent)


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
    reserve = commands.add_parser('reserve', help='reserve a planning challenge')
    reserve.add_argument('--history', type=Path, required=True)
    reserve.add_argument('--mode', choices=('challenge',), required=True)

    reserve.add_argument('--reason', required=True)
    replan = commands.add_parser('replan', help='freeze a fresh design before changing the reviewed source')
    replan.add_argument('manifest', type=Path)
    replan.add_argument('--root', required=True)
    launch = commands.add_parser('review', help='verify readiness and launch authorized reviewers')
    launch.add_argument('manifest', type=Path)
    launch.add_argument('--root', required=True)
    launch.add_argument('--slice', required=True)
    launch.add_argument('--final', action='store_true')
    launch.add_argument('--reason', required=True)
    launch.set_defaults(stage='ready', decision_script=str(decision_script), receipt=None)
    runner['options'](launch)
    digest_command = commands.add_parser("digest")
    digest_command.add_argument("manifest", type=Path)
    digest_command.add_argument("--candidate", action="store_true", help="digest without self-review receipt")
    arguments = parser.parse_args()
    try:
        if arguments.command == 'reserve':
            print(json.dumps(runner['launch_review'](arguments.history, 'challenge', arguments.reason)))
        elif arguments.command == 'replan':
            manifest = json.loads(arguments.manifest.read_text())
            require(manifest['snapshot'] == snapshot(arguments.root), 'replan from the reviewed source')
            for source in manifest['sources']:
                artifact(source)
            reviewed_history(manifest, replan_from=arguments.manifest.parent)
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
                                "--root", arguments.root, "--delivery"], check=True,
                                                               stdout=sys.stderr if arguments.command == 'review' else None)
            check(manifest, arguments.manifest, arguments.root, arguments.stage, arguments.slice, arguments.final)
            if arguments.command == 'review':
                launches, _, findings = reviewed_history(manifest, arguments.manifest.parent)
                requirements = json.loads(Path(decision_path).read_text())['decision']['requirements']
                original = Path(artifact(requirements)).read_text()
                result = runner['run'](arguments, Path(manifest['review_history']),
                                       'full' if arguments.final else 'focused', manifest['feature_base'],
                                       manifest['snapshot']['head'], binding(manifest, arguments.manifest.parent, arguments.slice),
                                       requirements=original, reviewed_count=len(launches),
                                       responses=disagreement_replies(manifest.get('review') or {}, findings))
                print(json.dumps(result))
                return 0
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
