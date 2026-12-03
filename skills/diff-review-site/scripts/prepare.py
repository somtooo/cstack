"""Does all the setup for a review site in one command.

    python3 prepare.py <what> [--repo DIR] [--work DIR] [--target REF]
                       [--context 15] [--batch-lines 2500] [--remote origin]

<what> is one of:
    a branch            compared with the closest main line (or --target)
    a commit            that commit alone
    A..B or A...B       a range
    pr:123              fetches the pull request (compared like a branch)
    patch:FILE          FILE applied on top of --target (default HEAD)
    uncommitted         tracked changes in the working folder, against HEAD

It pins the change to exact commits and writes, in the work folder:
    site.json    the config to fill in (run again to refresh; your edits stay)
    diffs/       one numbered diff per changed file
    outline.txt  every changed file's functions, with lines and sizes
    batches.json and briefs/   the notes work, in batches to do one after another
"""
import argparse, json, os, re, subprocess, sys, tempfile
sys.dont_write_bytecode = True
from common import GENERATED, changed_files, file_stats, git, hunk_summaries, item_name, macro_name

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGETS = ["origin/HEAD", "main", "master", "develop", "origin/main", "origin/master", "origin/develop",
           "upstream/main", "upstream/master"]


def verify(repo, ref):
    return git(repo, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}", check=False).strip()


def against_main_line(repo, head, label, target):
    """Returns (base, head, description) for a branch-like head."""
    if target:
        sha = verify(repo, target)
        if not sha:
            raise SystemExit(f"--target {target} isn't a known ref")
        base = git(repo, "merge-base", sha, head).strip()
        ahead = git(repo, "rev-list", "--count", f"{base}..{head}").strip()
        return base, head, f"{label} against {target} ({ahead} commits ahead)"
    candidates = []
    seen = set()
    for name in TARGETS:
        sha = verify(repo, name)
        if not sha or sha in seen:
            continue
        seen.add(sha)
        ahead = int(git(repo, "rev-list", "--count", f"{sha}..{head}").strip())
        if ahead:
            candidates.append((ahead, name, sha))
    if not candidates:
        raise SystemExit(f"Couldn't find a main line for {label}. Pass --target <ref>.")
    candidates.sort(key=lambda item: item[0])
    ahead, name, sha = candidates[0]
    description = f"{label} against {name} (closest main line, {ahead} commits ahead)"
    if len(candidates) > 1:
        description += f"; next closest is {candidates[1][1]} ({candidates[1][0]} ahead). Use --target to change"
    return git(repo, "merge-base", sha, head).strip(), head, description


def resolve(repo, what, args):
    if what == "uncommitted":
        head = git(repo, "stash", "create").strip()
        if not head:
            raise SystemExit("There are no uncommitted changes to tracked files.")
        untracked = git(repo, "ls-files", "--others", "--exclude-standard").splitlines()
        note = f"; {len(untracked)} untracked files left out" if untracked else ""
        return verify(repo, "HEAD"), head, f"uncommitted changes against HEAD{note}"
    if what.startswith("pr:"):
        number = what[3:]
        ref = f"refs/diff-review/pr-{number}"
        git(repo, "fetch", "-q", args.remote, f"+pull/{number}/head:{ref}")
        return against_main_line(repo, verify(repo, ref), f"pull request {number}", args.target)
    if what.startswith("patch:"):
        patch = os.path.abspath(what[6:])
        base = verify(repo, args.target or "HEAD")
        if not base:
            raise SystemExit(f"{args.target} isn't a known ref")
        # A temporary index applies the patch without touching any working files.
        with tempfile.TemporaryDirectory() as folder:
            env = dict(os.environ, GIT_INDEX_FILE=os.path.join(folder, "index"))
            git(repo, "read-tree", base, env=env)
            git(repo, "apply", "--cached", patch, env=env)
            tree = git(repo, "write-tree", env=env).strip()
        head = git(repo, "commit-tree", tree, "-p", base, "-m", "diff-review patch").strip()
        return base, head, f"{os.path.basename(patch)} applied on {base[:10]}"
    range_match = re.fullmatch(r"(.+?)(\.\.\.?)(.+)", what)
    if range_match:
        left, dots, right = range_match.groups()
        base, head = verify(repo, left), verify(repo, right)
        if not base or not head:
            raise SystemExit(f"{what} isn't a known range")
        if dots == "...":
            base = git(repo, "merge-base", base, head).strip()
        return base, head, f"range {what}"
    head = verify(repo, what)
    if not head:
        raise SystemExit(f"{what} isn't a branch, commit or range in {repo}")
    full_name = git(repo, "rev-parse", "--symbolic-full-name", what, check=False).strip()
    if full_name.startswith(("refs/heads/", "refs/remotes/")) or what == "HEAD":
        return against_main_line(repo, head, f"branch {what}", args.target)
    return verify(repo, f"{head}^"), head, f"commit {what}"


def ignore_work_folder(repo, work):
    relative = os.path.relpath(work, repo)
    if relative.startswith(".."):
        return "nothing"
    if subprocess.run(["git", "-C", repo, "check-ignore", "-q", relative + "/"]).returncode == 0:
        return "nothing"
    exclude = git(repo, "rev-parse", "--git-path", "info/exclude").strip()
    exclude = exclude if os.path.isabs(exclude) else os.path.join(repo, exclude)
    os.makedirs(os.path.dirname(exclude), exist_ok=True)
    with open(exclude, "a") as f:
        f.write(f"/{relative}/\n")
    return f"one line added to {exclude} (shared by all worktrees of this repository)"


def export_diffs(repo, base, head, files, work, context):
    """Writes the numbered diffs and returns {path: (file name, rows)}."""
    diff_dir = os.path.join(work, "diffs")
    os.makedirs(diff_dir, exist_ok=True)
    for name in os.listdir(diff_dir):
        os.remove(os.path.join(diff_dir, name))
    exported = {}
    for index, (status, path, old_path) in enumerate(files, 1):
        paths = [old_path, path] if old_path != path else [path]
        diff = git(repo, "diff", "-M", f"-U{context}", f"{base}..{head}", "--", *paths)
        lines, rows, old, new, started = [], [], 0, 0, False
        for line in diff.splitlines():
            hunk = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
            if hunk:
                old, new, started = int(hunk[1]), int(hunk[2]), True
                lines.append(f"{'':>5} {'':>5}   ----- hunk -----")
                rows.append(("@", None))
                continue
            if not started or line.startswith("\\"):
                continue
            mark, text = line[:1], line[1:]
            if mark == " ":
                lines.append(f"{old:>5} {new:>5}   {text}")
                rows.append((" ", new))
                old, new = old + 1, new + 1
            elif mark == "-":
                lines.append(f"{old:>5} {'':>5} - {text}")
                rows.append(("-", None))
                old += 1
            elif mark == "+":
                lines.append(f"{'':>5} {new:>5} + {text}")
                rows.append(("+", new))
                new += 1
        if not lines:
            lines.append("(binary file, or a change with no text lines)")
        name = f"{index:02d}-" + path.replace("/", "-") + ".txt"
        with open(os.path.join(diff_dir, name), "w") as f:
            f.write(f"# {path}\n# columns: old-line new-line marker code\n" + "\n".join(lines) + "\n")
        exported[path] = (name, rows)
    return exported


def file_items(repo, head, path, status):
    """Top-level items of a file, and those one level in, as (line, name, size)."""
    if status == "D" or GENERATED.search(path):
        return []
    lines = git(repo, "show", f"{head}:{path}", check=False).split("\n")
    items = []
    for number, line in enumerate(lines, 1):
        indent = len(line) - len(line.lstrip())
        name = None
        if path.endswith((".md", ".markdown")):
            heading = re.match(r"#{1,3}\s+(.*)", line)
            name = heading.group(1) if heading else None
        elif indent <= 4 and "\t\t" not in line:
            name = item_name(line)
            if not name and indent == 0:
                name = macro_name(line)
        if name:
            items.append((number, name))
    return [(line, name, (items[i + 1][0] if i + 1 < len(items) else len(lines)) - line)
            for i, (line, name) in enumerate(items)]


def runs_text(numbers):
    """Formats 4, 5, 6, 9 as `4-6 9`."""
    runs = []
    for number in sorted(set(numbers)):
        if runs and number == runs[-1][1] + 1:
            runs[-1][1] = number
        else:
            runs.append([number, number])
    return " ".join(f"{first}-{last}" if first != last else str(first) for first, last in runs)


def write_outline(work, files, stats, exported, items):
    out = []
    for status, path, _ in files:
        added, removed = stats.get(path, ("?", "?"))
        rows = exported[path][1]
        changed = {new for mark, new in rows if mark == "+"}
        shown = {new for _, new in rows if new is not None}
        out.append(f"== {path}  [{status} +{added} -{removed}]")
        if status != "A":
            shown_runs = ", ".join(f"{start}-{end}" + (f" (changes {runs_text(changes)})" if changes else "")
                                   for start, end, changes in hunk_summaries(rows))
            if shown_runs:
                out.append(f"  hunks: {shown_runs}")
        for line, name, size in items[path]:
            span = range(line, line + size)
            is_changed = any(number in changed for number in span)
            if status != "A" and not any(number in shown for number in span):
                continue
            out.append(f"  L{line:<6}{'*' if is_changed and status != 'A' else ' '} {name}  ({size} lines)")
    with open(os.path.join(work, "outline.txt"), "w") as f:
        f.write("Functions and types in each changed file, with new-file line numbers. In modified files, "
                "`hunks` lists the runs of lines the diff shows, and each needs a note at or before its "
                "first change. Only items near a change are listed, and * marks those with changed lines.\n\n" + "\n".join(out) + "\n")


def split_file(path, rows, items, limit):
    """Cuts one big file into ranges of about `limit` changed lines, at item starts."""
    starts = {line for line, _, _ in items}
    ranges, first, count = [], 1, 0
    for mark, new in rows:
        if new in starts and count >= limit:
            ranges.append((first, new - 1, count))
            first, count = new, 0
        if mark in "+-":
            count += 1
    ranges.append((first, None, count))
    return ranges


def plan_batches(files, stats, exported, items, limit):
    def weight(path):
        added, removed = stats.get(path, ("0", "0"))
        total = sum(int(value) for value in (added, removed) if value.isdigit())
        return min(total, 20) if GENERATED.search(path) else total

    batches, current, current_lines = [], [], 0

    def close():
        nonlocal current, current_lines
        if current:
            batches.append({"files": current, "lines": current_lines})
        current, current_lines = [], 0

    for _, path, _ in files:
        lines = weight(path)
        if lines > limit:
            close()
            for index, (first, last, count) in enumerate(split_file(path, exported[path][1], items[path], limit)):
                entry = {"path": path, "from": first, "to": last, "needs_intro": index == 0}
                batches.append({"files": [entry], "lines": count})
            continue
        previous_folder = current[-1]["path"].split("/")[:2] if current else None
        new_folder = previous_folder is not None and previous_folder != path.split("/")[:2]
        if current_lines + lines > limit or (new_folder and current_lines > limit * 0.6):
            close()
        current.append({"path": path, "needs_intro": True})
        current_lines += lines
    close()
    for index, batch in enumerate(batches, 1):
        batch["id"] = f"b{index:02d}"
    return batches


def write_briefs(work, repo, head, batches, exported):
    folder = os.path.join(work, "briefs")
    os.makedirs(folder, exist_ok=True)
    for name in os.listdir(folder):
        os.remove(os.path.join(folder, name))
    check = os.path.join(SKILL, "scripts", "check_notes.py")
    for batch in batches:
        listing = []
        for item in batch["files"]:
            scope = ""
            if item.get("from"):
                scope = f", new lines {item['from']} to {item.get('to') or 'the end'} only"
            intro = "" if item.get("needs_intro", True) else " (another batch writes this file's intro, so leave yours empty)"
            listing.append(f"- `{item['path']}`: `{work}/diffs/{exported[item['path']][0]}`{scope}{intro}")
        text = f"""# Notes brief {batch['id']}

Write the explanation notes for this batch of the change. Do it yourself; don't start other agents.

1. Follow section 3 of `{SKILL}/SKILL.md` exactly.
2. For the story, read `"overview"` and the chapter titles in `{work}/site.json`.
3. Write notes for these files (about {batch['lines']} changed lines):

{chr(10).join(listing)}

4. Write the result to `{work}/notes/{batch['id']}.json`.
5. Run `python3 {check} {work} --batch {batch['id']}`, and fix everything it reports.

To read more of a file than its diff shows, use `git -C {repo} show {head}:<path>`. The working folder may not match this change. Don't edit any other file, and don't run git commands that change anything.

When the check passes, move on to the next batch.
"""
        with open(os.path.join(folder, f"{batch['id']}.md"), "w") as f:
            f.write(text)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("what")
    parser.add_argument("--repo", default=".")
    parser.add_argument("--work")
    parser.add_argument("--target")
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--context", type=int, default=15)
    parser.add_argument("--batch-lines", type=int, default=2500)
    args = parser.parse_args()

    repo = git(os.path.abspath(args.repo), "rev-parse", "--show-toplevel").strip()
    base, head, description = resolve(repo, args.what, args)
    if not base:
        raise SystemExit(f"{args.what} has no parent to compare with. Use a range instead.")
    files = changed_files(repo, base, head)
    if not files:
        raise SystemExit(f"No changes in {description}.")
    name = re.sub(r"[^\w.-]+", "-", args.what).strip("-.")[:50] or "change"
    work = os.path.abspath(args.work) if args.work else os.path.join(repo, ".diff-review", name)
    os.makedirs(os.path.join(work, "notes"), exist_ok=True)
    repo_changes = ignore_work_folder(repo, work)

    stats = file_stats(repo, base, head)
    exported = export_diffs(repo, base, head, files, work, args.context)
    items = {path: file_items(repo, head, path, status) for status, path, _ in files}
    write_outline(work, files, stats, exported, items)
    batches = plan_batches(files, stats, exported, items, args.batch_lines)
    with open(os.path.join(work, "batches.json"), "w") as f:
        json.dump(batches, f, indent=1)
    write_briefs(work, repo, head, batches, exported)

    config_path = os.path.join(work, "site.json")
    config = {"title": "", "overview": "", "chapters": [], "files": {}}
    if os.path.exists(config_path):
        config = json.load(open(config_path))
    previous_files = config["files"]
    config.update(repo=repo, base=base, head=head, base_label=description, context=args.context)
    is_ref = git(repo, "rev-parse", "--symbolic-full-name", args.what, check=False).strip().startswith("refs/")
    config["ref"] = args.what if is_ref else None
    config["files"] = {path: previous_files.get(path, [[1, None]]) for _, path, _ in files}
    with open(config_path, "w") as f:
        json.dump(config, f, indent=1)

    added = sum(int(a) for a, _ in stats.values() if a.isdigit())
    removed = sum(int(r) for _, r in stats.values() if r.isdigit())
    print(f"Change: {description}")
    print(f"Pinned: {base[:10]}..{head[:10]}  {len(files)} files  +{added} -{removed}")
    print(f"Work folder: {work}")
    print(f"Written to the repository: {repo_changes}")
    print("Wrote: site.json, diffs/, outline.txt, batches.json, briefs/")
    print(f"Notes work: {len(batches)} batch(es)")
    for batch in batches:
        print(f"  {batch['id']}: {batch['lines']} changed lines, {len(batch['files'])} file(s), "
              f"starting at {batch['files'][0]['path']}")


main()
