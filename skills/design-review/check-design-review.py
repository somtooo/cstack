#!/usr/bin/env python3
"""Validate project research and feature design-review artifacts and citations."""
import argparse
import hashlib
import json
import re
import tempfile
import subprocess
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlsplit

PROJECT_SECTIONS = (
    "Project structure",
    "Existing patterns",
    "Execution and lifecycle",
    "Validation workflow",
    "Constraints and unknowns",
)
REVIEW_FILES = {
    "log": ("Scope", "Coverage", "Concept map", "Name audit", "Findings", "Checks"),
    "design": ("Precedents", "Alternatives", "Design", "Design stress-test", "Refutations", "Remaining checks"),
}
CLAIM_SECTIONS = ("Defining evidence", "Attempted counterexample", "Observed result", "Verdict")
FINAL_SECTIONS = ("Findings", "Recommended design", "Validation")
CRITIQUE_AXES = (
    "Caller burden",
    "Dependency direction",
    "Module depth",
    "Lifecycle & invariants",
    "Consistency & scope",
    "Eliminated obligations",
    "Surviving obligations",
    "Hardest transition",
)
OBSERVED_CLASSIFICATIONS = (
    "reproduced & fixed",
    "non-regression",
    "source-established",
)
IDENTIFIER = r"[FT][1-9][0-9]*"
RECORD_ID = re.compile(rf"^({IDENTIFIER})(?=$|[ .:—-])")
TAG_ID = re.compile(rf"(?<![\w<\[])\[({IDENTIFIER})\](?![\w>\]])")
BARE_FINDING_ID = re.compile(r"(?<![A-Za-z0-9_])(F[1-9][0-9]*)(?![A-Za-z0-9_])")
INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`)(.*?)(?<!`)\1(?!`)", re.DOTALL)
LINK = re.compile(r"\]\(([^\n)]+)\)")
LINE_RANGE = re.compile(r"L([1-9][0-9]*)(?:-L([1-9][0-9]*))?")
TABLE_SEPARATOR = re.compile(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?$")


def visible_lines(text):
    lines = []
    fence = None
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            marker = stripped[:3]
            if fence is None:
                fence = marker
            elif fence == marker:
                fence = None
            lines.append("")
        else:
            lines.append(line if fence is None else "")
    return lines


def sections(text, level):
    lines = text.splitlines()
    entries = []
    for index, line in enumerate(visible_lines(text)):
        match = re.fullmatch(r"(#{1,6}) (.+)", line)
        if match:
            entries.append((index, len(match[1]), match[2]))
    result = []
    for offset, (start, depth, title) in enumerate(entries):
        if depth == level:
            end = next((index for index, following_depth, _ in entries[offset + 1:] if following_depth <= depth), len(lines))
            result.append((title, "\n".join(lines[start + 1:end]).strip()))
    return result


def prose(text):
    return INLINE_CODE.sub("", "\n".join(visible_lines(text)))


def identifiers(text):
    result = set(TAG_ID.findall(prose(text)))
    for title, _ in sections(text, 3):
        match = RECORD_ID.match(title)
        if match:
            result.add(match[1])
    return result


def table_rows(text):
    """Extract markdown table data rows (excluding header and separator rows)."""
    lines = [line.strip() for line in visible_lines(text)]
    rows = []
    index = 0
    while index < len(lines) - 1:
        if "|" in lines[index] and TABLE_SEPARATOR.match(lines[index + 1]):
            index += 2
            while index < len(lines) and lines[index] and "|" in lines[index]:
                raw = lines[index].strip("|")
                cells = [cell.strip() for cell in raw.split("|")]
                if any(cells):
                    rows.append(cells)
                index += 1
        else:
            index += 1
    return rows


def require_sections(text, names, level, location, errors):
    entries = sections(text, level)
    counts = Counter(title for title, _ in entries)
    available = dict(entries)
    for name in names:
        if counts[name] != 1 or not available.get(name, "").strip():
            errors.append(f"{location}: requires one populated {chr(35) * level} {name}")
    return available


def finding_records(text, location, errors, no_records):
    if text.strip() == no_records:
        return {}
    entries = sections(text, 3)
    records = {}
    if not entries:
        errors.append(f"{location}: requires ### F1/T1 records or {no_records}")
    for title, body in entries:
        match = RECORD_ID.match(title)
        if not match or not body:
            errors.append(f"{location}: invalid or empty claim record {title}")
            continue
        identifier = match[1]
        if identifier in records:
            errors.append(f"{location}: duplicate claim record {identifier}")
        records[identifier] = body
    return records


def check_citations(evidence, document, root, location, errors, require_at_least_one=True, revision=None):
    found = False
    for match in LINK.finditer(prose(evidence)):
        url = urlsplit(match[1])
        if url.scheme not in ("", "file") or not url.fragment:
            continue
        line_range = LINE_RANGE.fullmatch(url.fragment)
        if not line_range:
            errors.append(f"{location}: local defining citations require #L10 or #L10-L20")
            continue
        found = True
        raw_path = Path(unquote(url.path))
        candidates = [raw_path] if raw_path.is_absolute() else [document.parent / raw_path, root / raw_path]
        contents = None
        if url.scheme != "file" or url.netloc in ("", "localhost"):
            for candidate in candidates:
                target = candidate.resolve()
                if not target.is_relative_to(root):
                    continue
                if revision:
                    result = subprocess.run(
                        ["git", "--no-pager", "-C", str(root), "show", f"{revision}:{target.relative_to(root).as_posix()}"],
                        capture_output=True,
                        text=True,
                    )
                    if result.returncode == 0:
                        contents = result.stdout
                        break
                elif target.is_file():
                    try:
                        contents = target.read_text()
                    except (OSError, UnicodeError) as error:
                        errors.append(f"{location}: unreadable citation: {error}")
                    break
        if contents is None:
            errors.append(f"{location}: invalid citation file {url.path}")
            continue
        first = int(line_range[1])
        last = int(line_range[2] or line_range[1])
        count = len(contents.splitlines())
        if first > last or last > count:
            errors.append(f"{location}: citation line range is outside {url.path}")
    if require_at_least_one and not found:
        errors.append(f"{location}: requires a local defining file/line link")


def resolve_base(root, commit, base, errors):
    reference = base or f"{commit}^"
    result = subprocess.run(
        ["git", "--no-pager", "-C", str(root), "rev-parse", "--verify", f"{reference}^{{commit}}"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        errors.append(f"git: unable to resolve review base {reference}; supply --base for a non-default base")
        return None
    return result.stdout.strip()


def check_project_understanding(root, commit=None, base=None):
    errors = []
    relative = "project-understanding.md"
    path = root / relative
    if not path.is_file() or path.is_symlink():
        return [f"{relative}: missing regular project research file; complete Stage 1 before reviewing the feature"]
    text = path.read_text()
    visible = "\n".join(visible_lines(text))
    statuses = re.findall(r"^Status: (complete|blocked)$", visible, re.MULTILINE)
    if statuses != ["complete"]:
        errors.append(f"{relative}: requires one Status: complete; finish project research before Stage 2")
    sources = re.findall(r"^Source commit: (\S+)$", visible, re.MULTILINE)
    if len(sources) != 1:
        errors.append(f"{relative}: requires one Source commit: <full-base-SHA> line")
    revision = resolve_base(root, commit, base, errors) if commit else None
    if revision and sources != [revision]:
        errors.append(f"{relative}: Source commit must match pinned base {revision}")
    parts = require_sections(text, PROJECT_SECTIONS, 2, relative, errors)
    for name in PROJECT_SECTIONS[:3]:
        if parts.get(name):
            check_citations(parts[name], path, root, f"{relative} / {name}", errors, revision=revision)
    for name in PROJECT_SECTIONS[3:]:
        if parts.get(name):
            check_citations(parts[name], path, root, f"{relative} / {name}", errors, require_at_least_one=False, revision=revision)
    return errors


def check_coverage_section(body, document, root, location, commit, errors, base=None):
    rows = table_rows(body)
    if not rows:
        errors.append(f"{location}: ## Coverage requires a populated markdown table")
        return
    for row_index, cells in enumerate(rows, start=1):
        if len(cells) < 3 or not cells[0] or not cells[1] or not cells[2]:
            errors.append(f"{location}: ## Coverage row {row_index} requires 3 populated columns (area/requirement, linked code, verdict)")
            continue
        verdict = cells[2]
        has_finding = bool(BARE_FINDING_ID.search(verdict))
        clean_match = re.match(r"^clean\b(.*)", verdict.strip(), re.IGNORECASE)
        has_clean_reason = bool(clean_match and re.sub(r"^[\s:—–-]+", "", clean_match.group(1)).strip())
        if not (has_finding or has_clean_reason):
            errors.append(
                f"{location}: ## Coverage row {row_index} verdict must cite an F# finding or 'Clean' with a brief justification"
            )
    check_citations(body, document, root, f"{location} / Coverage", errors, require_at_least_one=False)
    if commit:
        check_commit_file_coverage(body, root, location, commit, errors, base=base)


def check_commit_file_coverage(coverage_body, root, location, commit, errors, base=None):
    revision = resolve_base(root, commit, base, errors)
    if revision is None:
        return
    result = subprocess.run(
        ["git", "--no-pager", "-C", str(root), "diff", "--name-only", "-z", revision, commit, "--"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        errors.append(f"{location}: unable to read changed files for commit {commit}: {result.stderr.strip()}")
        return
    normalized_body = unquote(coverage_body)
    changed_files = [name for name in result.stdout.split("\0") if name]
    for changed in changed_files:
        if changed not in normalized_body:
            errors.append(f"{location}: ## Coverage missing changed file from {commit}: {changed}")


def check_git_clean_at_commit(root, commit, errors):
    head = subprocess.run(["git", "--no-pager", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True)
    target = subprocess.run(["git", "--no-pager", "-C", str(root), "rev-parse", f"{commit}^{{commit}}"], capture_output=True, text=True)
    if head.returncode != 0 or target.returncode != 0:
        errors.append(f"git: unable to resolve HEAD or commit {commit}")
        return
    if head.stdout.strip() != target.stdout.strip():
        errors.append(f"git: HEAD ({head.stdout.strip()}) does not match reviewed commit {commit} ({target.stdout.strip()})")
    status = subprocess.run(
        ["git", "--no-optional-locks", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
        capture_output=True,
        text=True,
    )
    if status.returncode != 0:
        errors.append(f"git: unable to check working tree status: {status.stderr.strip()}")
    elif status.stdout.strip():
        errors.append(f"git: tracked files are modified; use a clean review checkout at {commit}, never reset user work")


def check_concept_map_section(body, document, root, location, errors):
    rows = table_rows(body)
    if not rows:
        errors.append(f"{location}: ## Concept map requires a populated markdown table")
        return
    for row_index, cells in enumerate(rows, start=1):
        if len(cells) < 3 or not cells[0] or not cells[1] or not cells[2]:
            errors.append(
                f"{location}: ## Concept map row {row_index} requires 3 populated columns (concept, sibling fields/mechanisms/entry points, verdict)"
            )
            continue
        verdict = cells[2]
        has_finding = bool(BARE_FINDING_ID.search(verdict))
        clean_match = re.match(r"^clean\b(.*)", verdict.strip(), re.IGNORECASE)
        has_clean_reason = bool(clean_match and re.sub(r"^[\s:—–-]+", "", clean_match.group(1)).strip())
        if not (has_finding or has_clean_reason):
            errors.append(
                f"{location}: ## Concept map row {row_index} verdict must cite an F# finding or 'Clean' with a brief justification"
            )
    check_citations(body, document, root, f"{location} / Concept map", errors, require_at_least_one=False)


def check_name_audit_section(body, location, errors, root, commit, base):
    rows = table_rows(body)
    if not rows and body.strip() != "No new or modified identifiers.":
        errors.append(f"{location}: ## Name audit requires a populated markdown table or 'No new or modified identifiers.'")
    for row in rows:
        if len(row) < 5 or not all(row[:5]):
            errors.append(f"{location}: give each name its caller expectation, behavior, cost and decision")
    if not commit:
        return
    revision = resolve_base(root, commit, base, errors)
    if not revision:
        return
    # A lower bound, not a parser: only unambiguous, single-line declaration starts.
    diff = subprocess.run(["git", "--no-pager", "diff", "--no-ext-diff", "-U0", revision, commit,
                           "--", "*.rs", "*.py"], cwd=root, capture_output=True, text=True, errors="replace")
    if diff.returncode:
        errors.append(f"{location}: cannot inventory declarations: {diff.stderr}")
        return
    added = re.findall(r"^\+[ \t]*(?:pub(?:\([^)]*\))?\s+)?(?:(?:async|unsafe|const)\s+)*(?:fn|def)\s+(\w+)",
                       diff.stdout, re.MULTILINE)
    audited = {row[0].strip(' `').split('(')[0].split('::')[-1].split('.')[-1] for row in rows if row}
    missing = sorted(set(added) - audited)
    if missing:
        errors.append(f"{location}: give each added operation a separate name audit row: {', '.join(missing)}")


def record_check(root, commit, base, command):
    errors = check_project_understanding(root, commit, base)
    check_git_clean_at_commit(root, commit, errors)
    if errors:
        raise ValueError('; '.join(errors))
    folder = root / '.design-review'
    if folder.is_symlink():
        raise ValueError('use a local .design-review directory')
    folder.mkdir(exist_ok=True)
    revision = resolve_base(root, commit, base, errors)
    head = subprocess.check_output(['git', '--no-pager', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    with tempfile.NamedTemporaryFile(dir=folder, prefix='check-', suffix='.log', delete=False) as output:
        result = subprocess.run(command, cwd=root, stdout=output, stderr=subprocess.STDOUT)
    path = Path(output.name)
    check_git_clean_at_commit(root, head, errors)
    content = path.read_bytes()
    record = dict(command=command, commit=head, base=revision, exit_code=result.returncode,
                  clean=not errors, sha256=hashlib.sha256(content).hexdigest())
    with path.with_suffix('.json').open('x') as receipt:
        json.dump(record, receipt, indent=2)
    print(content.decode(errors='replace'))
    print(f'Review check: {path.stem}.json')
    if errors:
        raise ValueError('; '.join(errors))
    return result.returncode


def check_execution(root, commit, base, checks, errors):
    revision = resolve_base(root, commit, base, errors)
    head = subprocess.run(['git', '--no-pager', 'rev-parse', '--verify', f'{commit}^{{commit}}'],
                          cwd=root, capture_output=True, text=True)
    folder = root / '.design-review'
    successful = False
    for name in sorted(set(re.findall(r'\bcheck-[\w-]+\.json\b', checks))):
        path = folder / name
        output = path.with_suffix('.log')
        if folder.is_symlink() or any(p.is_symlink() or not p.is_file() for p in (path, output)):
            errors.append(f'missing check record or output: {name}')
            continue
        try:
            run = json.loads(path.read_text())
            content = output.read_bytes()
        except (OSError, ValueError) as error:
            errors.append(f'{name}: {error}')
            continue
        if (not isinstance(run, dict) or not run.get('command') or not revision or head.returncode
                or run.get('base') != revision or run.get('commit') != head.stdout.strip()
                or run.get('clean') is not True or run.get('sha256') != hashlib.sha256(content).hexdigest()):
            errors.append(f'{name}: invalid or stale check record or output')
        elif run.get('exit_code') == 0 and content.strip():
            successful = True
    if not successful:
        errors.append('## Checks: cite a successful --run-check record with output for this exact range')


def check_clean_slate_responsibilities(design_body, location, errors):
    subsections = dict(sections(design_body, 3))
    body = subsections.get("Clean-slate responsibilities", "").strip()
    if not body:
        errors.append(f"{location}: ## Design requires a populated ### Clean-slate responsibilities table")
        return
    rows = table_rows(body)
    if not rows:
        errors.append(f"{location}: ### Clean-slate responsibilities requires a populated markdown table")
        return
    for row_index, cells in enumerate(rows, start=1):
        if len(cells) < 4 or not all(cells[:4]):
            errors.append(
                f"{location}: ### Clean-slate responsibilities row {row_index} requires 4 populated columns (responsibility, owner, trigger/boundary, candidate disposition)"
            )


def check_design_stress_test(body, location, errors):
    rows = table_rows(body)
    if not rows:
        errors.append(f"{location}: ## Design stress-test requires a populated markdown table")
        return
    for row_index, cells in enumerate(rows, start=1):
        if len(cells) < 4 or not all(cells[:4]):
            errors.append(
                f"{location}: ## Design stress-test row {row_index} requires 4 populated columns (rule claimed, main code path, riskiest other caller/timing, result)"
            )
            continue
        if cells[1].strip().lower() == cells[2].strip().lower():
            errors.append(
                f"{location}: ## Design stress-test row {row_index} must test a different caller or timing than the main code path"
            )


def check_design_critique(design_body, finding_ids, location, errors):
    subsections = dict(sections(design_body, 3))
    critique = subsections.get("Design critique", "").strip()
    if not critique:
        errors.append(f"{location}: ## Design requires a populated ### Design critique subsection")
        return
    lowered = critique.lower()
    for axis in CRITIQUE_AXES:
        pattern = re.compile(rf"(?i){re.escape(axis)}[^\n]*[:—–-]\s*\S|\b{re.escape(axis)}\b[\s\S]{{1,80}}\n\s*\S")
        if axis.lower() not in lowered or not pattern.search(critique):
            errors.append(f"{location}: ### Design critique missing populated '{axis}' check")
    mentioned_findings = set(BARE_FINDING_ID.findall("\n".join(visible_lines(critique))))
    missing_findings = sorted(finding_ids - mentioned_findings)
    if missing_findings:
        errors.append(
            f"{location}: ### Design critique missing finding-closure accounting for {missing_findings}"
        )


def check_one_round_refutation_fields(fields, location, errors):
    observed = fields.get("Observed result", "").lower()
    if not any(label in observed for label in OBSERVED_CLASSIFICATIONS):
        errors.append(
            f"{location}: #### Observed result must classify evidence as one of {', '.join(OBSERVED_CLASSIFICATIONS)}"
        )
    verdict = fields.get("Verdict", "").lower()
    if "decision" not in verdict:
        errors.append(f"{location}: #### Verdict must include an explicit Decision")
    if "preconditions & uncovered cases" not in verdict and "preconditions and uncovered cases" not in verdict:
        errors.append(f"{location}: #### Verdict must include Preconditions & uncovered cases")


def check_review(root, commit=None, base=None, draft=False):
    errors = check_project_understanding(root, commit=commit, base=base)
    log_ids = set()
    declared_ids = set()
    refutation_ids = set()

    log_relative = ".design-review/log.md"
    log_path = root / log_relative
    if not log_path.is_file() or log_path.is_symlink():
        errors.append(f"{log_relative}: missing regular artifact file")
    else:
        text = log_path.read_text()
        statuses = re.findall(r"^Status: (complete|blocked)$", "\n".join(visible_lines(text)), re.MULTILINE)
        if statuses != ["complete"]:
            errors.append(f"{log_relative}: requires one Status: complete; blocked means stop, not bypass")
        parts = require_sections(text, REVIEW_FILES["log"], 2, log_relative, errors)
        if parts.get("Coverage", "").strip():
            check_coverage_section(parts["Coverage"], log_path, root, log_relative, commit, errors, base=base)
        if parts.get("Concept map", "").strip():
            check_concept_map_section(parts["Concept map"], log_path, root, log_relative, errors)
        if parts.get("Name audit", "").strip():
            check_name_audit_section(parts["Name audit"], log_relative, errors, root, commit, base)
        if commit:
            check_execution(root, commit, base, parts.get('Checks', ''), errors)
        records = finding_records(parts.get("Findings", ""), log_relative, errors, "No findings.")
        log_ids = set(records) | identifiers(parts.get("Findings", ""))

    design_relative = ".design-review/design.md"
    design_path = root / design_relative
    if not design_path.is_file() or design_path.is_symlink():
        errors.append(f"{design_relative}: missing regular artifact file")
    else:
        text = design_path.read_text()
        statuses = re.findall(r"^Status: (complete|blocked)$", "\n".join(visible_lines(text)), re.MULTILINE)
        if statuses != ["complete"]:
            errors.append(f"{design_relative}: requires one Status: complete; blocked means stop, not bypass")
        parts = require_sections(text, REVIEW_FILES["design"], 2, design_relative, errors)
        alternatives_text = parts.get("Alternatives", "").strip()
        alternatives = sections(alternatives_text, 3)
        no_redesign = alternatives_text == "No structural redesign required."
        populated_alternatives = [(title, body) for title, body in alternatives if body]
        if len(populated_alternatives) < 2 and not no_redesign:
            errors.append(
                f"{design_relative}: ## Alternatives requires two populated ### candidates or No structural redesign required."
            )
        finding_ids_only = {identifier for identifier in log_ids if identifier.startswith("F")}
        if not no_redesign and len(finding_ids_only) >= 3:
            finding_option_counts = Counter()
            for title, body in populated_alternatives:
                mentioned = set(BARE_FINDING_ID.findall(title + "\n" + "\n".join(visible_lines(body))))
                for finding_id in mentioned & finding_ids_only:
                    finding_option_counts[finding_id] += 1
            weighed_findings = sorted(fid for fid, count in finding_option_counts.items() if count >= 2)
            if len(weighed_findings) < 2:
                errors.append(
                    f"{design_relative}: ## Alternatives only weighs competing options for {len(weighed_findings)} finding(s) ({weighed_findings}) out of {len(finding_ids_only)}; compare genuine alternatives for at least 2 major findings"
                )
        if finding_ids_only or not no_redesign:
            check_clean_slate_responsibilities(parts.get("Design", ""), design_relative, errors)
            check_design_critique(parts.get("Design", ""), finding_ids_only, design_relative, errors)
            if parts.get("Design stress-test", "").strip():
                check_design_stress_test(parts["Design stress-test"], design_relative, errors)
        declared_ids = set().union(*(identifiers(body) for name, body in parts.items() if name != "Refutations"))
        records = finding_records(parts.get("Refutations", ""), design_relative, errors, "No surviving claims.")
        refutation_ids = set(records)
        for identifier, body in records.items():
            location = f"{design_relative} / {identifier}"
            fields = require_sections(body, CLAIM_SECTIONS, 4, location, errors)
            check_citations(fields.get("Defining evidence", ""), design_path, root, location, errors)
            check_one_round_refutation_fields(fields, location, errors)

    missing = (log_ids | declared_ids) - refutation_ids
    if missing:
        errors.append(f"review: missing refutation records for {sorted(missing)}")

    final = root / "design-review.md"
    # Draft links must still resolve from the eventual report's location.
    source = root / '.design-review/draft.md' if draft else final
    if not source.is_file() or source.is_symlink():
        errors.append(f'{source.name}: missing regular final review file')
    else:
        text = source.read_text()
        parts = require_sections(text, FINAL_SECTIONS, 2, final.name, errors)
        top = sections(text, 2)
        if not top or top[0][0] != "Findings" or [name for name, _ in top if name in FINAL_SECTIONS] != list(FINAL_SECTIONS):
            errors.append("design-review.md: required final sections must occur once in the specified order")
        records = finding_records(parts.get("Findings", ""), final.name, errors, "No findings.")
        final_ids = set(records) | identifiers(parts.get("Findings", "")) | identifiers(parts.get("Recommended design", ""))
        missing_final = final_ids - refutation_ids
        if missing_final:
            errors.append(f"design-review.md: IDs lack refutations: {sorted(missing_final)}")
        check_citations(text, final, root, final.name, errors, require_at_least_one=False)

    if commit:
        check_git_clean_at_commit(root, commit, errors)

    return errors


def check(root, one_round=True, commit=None, base=None, project_only=False, draft=False):
    root = Path(root).resolve()
    if project_only:
        return check_project_understanding(root, commit=commit, base=base)
    return check_review(root, commit=commit, base=base, draft=draft)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Repository to check; defaults to the working directory")
    parser.add_argument("--one-round", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--commit", default=None, help="Reviewed feature commit; verify its base, changed-file coverage, and clean tracked tree")
    parser.add_argument("--base", default=None, help="Explicit review base; defaults to the feature commit's first parent")
    parser.add_argument("--project-only", action="store_true", help="Validate Stage 1 project-understanding.md before starting the feature review")
    parser.add_argument('--draft', action='store_true', help='validate .design-review/draft.md before delivery')
    parser.add_argument('--run-check', nargs=argparse.REMAINDER, help='record a targeted command and output after project research')
    arguments = parser.parse_args()
    if not arguments.root.is_dir():
        parser.error("--root must be an existing directory")
    if arguments.base and not arguments.commit:
        parser.error("--base requires --commit")
    if not arguments.project_only and not arguments.commit:
        parser.error('full review requires --commit to verify coverage and executed checks')
    if arguments.draft and (arguments.project_only or arguments.run_check is not None):
        parser.error('--draft checks the complete draft only')
    if arguments.run_check is not None:
        if not arguments.run_check or not arguments.commit or arguments.project_only:
            parser.error('--run-check requires --commit and a command after project research')
        try:
            return record_check(arguments.root.resolve(), arguments.commit, arguments.base, arguments.run_check)
        except (OSError, ValueError) as error:
            parser.error(str(error))
    errors = check(arguments.root, commit=arguments.commit, base=arguments.base,
                   project_only=arguments.project_only, draft=arguments.draft)
    if errors:
        print("Design review gate FAILED:", file=sys.stderr)
        for error in errors:
            print("- " + error, file=sys.stderr)
        return 1
    if arguments.draft:
        print('Draft validated. This does not certify the final report.')
    elif arguments.project_only:
        print("Project research gate passed: project-understanding.md is complete, structured, and cited.")
    else:
        print("Design review gate passed: project research, review artifacts, coverage, critique, IDs, and citations.")
    print("This validates records, not whether definitions were read or conclusions are correct.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
