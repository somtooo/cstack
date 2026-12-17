#!/usr/bin/env python3
"""Check Cstack's package layout and local links, not agent judgment or adherence."""

import argparse
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlparse


PLAYBOOKS = {"investigation.md", "bug-fix.md", "feature-delivery.md", "refactoring.md", "evaluation.md"}
ENTRY_SKILLS = (
    "cstack", "plan-feature", "iterative-implementation", "taking-feedback",
    "design-review", "hyprland-app-test", "split-to-prs", "diff-review-site",
)
PLANNING_SKILLS = (
    "how", "why", "teach", "architect", "technical-writing", "unslop", "blast-radius",
    "explain-site", "challenge-design", "principle-attack-the-premise",
    "principle-redesign-from-first-principles", "principle-foundational-thinking",
    "principle-model-the-domain", "principle-minimize-reader-load",
    "principle-subtract-before-you-add", "principle-exhaust-the-design-space",
    "principle-project-constraints", "principle-experience-first", "principle-reuse-before-you-build", "principle-name-by-responsibility",
)
IMPLEMENTATION_SKILLS = (
    "verify-behavior", "principle-sequence-verifiable-units",
    "principle-test-behavior-not-implementation",
    "principle-separate-before-serializing-shared-state",
)
SUPPORTING_SKILLS = PLANNING_SKILLS + IMPLEMENTATION_SKILLS
REQUIRED_SKILLS = ENTRY_SKILLS + SUPPORTING_SKILLS
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def metadata(text):
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        raise ValueError("missing YAML frontmatter")
    try:
        end = lines.index("---", 1)
    except ValueError as error:
        raise ValueError("unclosed YAML frontmatter") from error
    values = {}
    index = 1
    while index < end:
        line = lines[index]
        match = re.match(r"^([a-z-]+):\s*(.*)$", line)
        if not match:
            index += 1
            continue
        key, value = match.groups()
        if value in (">", ">-", "|", "|-"):
            parts = []
            index += 1
            while index < end and (not lines[index] or lines[index][0].isspace()):
                parts.append(lines[index].strip())
                index += 1
            value = " ".join(parts).strip()
        else:
            index += 1
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        values[key] = value
    return values


def local_targets(document):
    fence = None
    for line in document.read_text().splitlines():
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            current = marker.group(1)
            if fence is None:
                fence = current
            elif current[0] == fence[0] and len(current) >= len(fence):
                fence = None
            continue
        if fence is not None:
            continue
        prose = re.sub(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)", "", line)
        for target in LINK.findall(prose):
            parsed = urlparse(target)
            if not parsed.scheme and parsed.path:
                yield (document.parent / unquote(parsed.path)).resolve()


def check(root):
    root = root.resolve()
    errors = []
    skills = root / "skills"
    for name in REQUIRED_SKILLS:
        if not (skills / name / "SKILL.md").is_file():
            errors.append(f"{name}: required skill package is missing")
    installed = root / "SKILL.md"
    entries = sorted(skills.glob("*/SKILL.md"))
    for entry in [installed, *entries]:
        try:
            values = metadata(entry.read_text())
            name = values.get("name", "")
            if name == 'cstack' and values.get('disable-model-invocation') == 'true':
                errors.append('cstack: allow agents to discover the entry skill by name')
            expected = 'cstack' if entry == installed else entry.parent.name
            if not NAME.fullmatch(name) or len(name) > 64 or name != expected:
                errors.append(f"{entry.relative_to(root)}: name must match its package directory")
            if not 1 <= len(values.get("description", "")) <= 1024:
                errors.append(f"{name}: description must contain 1–1024 characters")
            if values.get("disable-model-invocation", "false") not in ("true", "false"):
                errors.append(f"{name}: disable-model-invocation must be true or false")
        except (OSError, UnicodeError, ValueError) as error:
            errors.append(f"{entry.relative_to(root)}: {error}")
    playbooks = skills / "cstack/playbooks"
    present = {path.name for path in playbooks.glob("*.md")}
    for name in sorted(PLAYBOOKS - present):
        errors.append(f"cstack: missing playbook {name}")
    for name in sorted(present - PLAYBOOKS):
        errors.append(f"cstack: unexpected playbook {name}")
    documents = [root / "README.md", installed, *entries]
    documents += sorted(playbooks.glob("*.md"))
    documents += sorted((skills / "cstack").glob("philosophy.md"))
    documents += sorted((skills / "taking-feedback/references").glob("*.md"))
    documents += sorted((skills / "plan-feature/references").glob("*.md"))
    documents += sorted((skills / "design-review/references").glob("*.md"))
    documents += sorted((skills / "iterative-implementation/references").glob("*.md"))
    documents += sorted((skills / "explain-site/references").glob("*.md"))
    links = {}
    for document in documents:
        if not document.is_file():
            errors.append(f"{document.relative_to(root)}: missing document")
            continue
        try:
            if re.search(r"~/\.agents/skills/[a-z0-9-]+/[^\s`]+[.]py", document.read_text()):
                errors.append(f"{document.relative_to(root)}: use the bundled script, not a global installation")
            links[document] = set(local_targets(document))
            for target in links[document]:
                if not target.is_relative_to(root):
                    errors.append(f"{document.relative_to(root)}: local link escapes the collection: {target}")
                elif not target.exists():
                    errors.append(f"{document.relative_to(root)}: broken local link: {target.relative_to(root)}")
        except (OSError, UnicodeError) as error:
            errors.append(f"{document.relative_to(root)}: {error}")
    entry = skills / "cstack/SKILL.md"
    if entry.resolve() not in links.get(installed, set()):
        errors.append("SKILL.md: link to the bundled Cstack guide")
    if entry.is_file():
        targets = links.get(entry, set())

        for name in sorted(PLAYBOOKS & present):
            if (playbooks / name).resolve() not in targets:
                errors.append(f"cstack: no link to playbook {name}")
        for name in ENTRY_SKILLS[1:]:
            if (skills / name / "SKILL.md").resolve() not in targets:
                errors.append(f"cstack: no declared route to {name}")
        reached = set()
        pending = [entry]
        while pending:
            document = pending.pop()
            if document in reached:
                continue
            reached.add(document)
            pending.extend(links.get(document, set()) - reached)
        for name in SUPPORTING_SKILLS:
            if (skills / name / "SKILL.md").resolve() not in reached:
                errors.append(f"cstack: no linked path to supporting skill {name}")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    arguments = parser.parse_args()
    errors = check(arguments.root)
    for error in errors:
        print("FAIL:", error)
    if errors:
        print(f"Scaffold check failed: {len(errors)} problem(s)")
        return 1
    print(f"PASS: {len(REQUIRED_SKILLS)} required skill packages, {len(PLAYBOOKS)} playbooks, metadata and local routes/links")
    print("This validates packaging, not agent behavior or software design quality.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
