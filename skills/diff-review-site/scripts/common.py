"""Helpers shared by the diff-review-site scripts."""
import json, os, re, shutil, subprocess, sys

GENERATED = re.compile(r"(\.lock|-lock\.json|-lock\.yaml|\.min\.js|\.snap|\.svg)$")
ITEM = re.compile(
    r"\s*(?:export\s+)?(?:default\s+)?(?:pub(?:\([\w:]+\))?\s+)?(?:unsafe\s+)?(?:async\s+)?(?:const\s+(?=fn\b))?(?:unsafe\s+)?"
    r"(?:fn|func(?:\s+\([^)]*\))?|function|def|class|struct|enum|trait|interface|type|const|static|mod|module)\s+([\w$]+)"
    r"|\s*(?:unsafe\s+)?impl(?:<[^>]*>)?\s+(?:([\w:]+)(?:<[^>]*>)?\s+for\s+)?([\w:]+)"
)


def item_name(line):
    match = ITEM.match(line)
    if not match:
        return None
    if match.group(1):
        return match.group(1)
    return f"{match.group(2)} for {match.group(3)}" if match.group(2) else match.group(3)


def macro_name(line):
    """The name of a top-level macro block such as `actions!(`."""
    match = re.match(r"([\w:]+!)\s*[(\[{]", line)
    return match.group(1) if match else None


def enclosing_item(lines, line):
    """The name of the top-level function or type that a line sits in."""
    for number in range(min(line, len(lines)), 0, -1):
        text = lines[number - 1]
        if len(text) - len(text.lstrip()) <= 4:
            name = item_name(text) or (macro_name(text) if not text[:1].isspace() else None)
            if name:
                return name
    return None


def hunk_summaries(rows):
    """For each run of shown lines: (first new line, last new line, new lines with changes)."""
    hunks, current = [], []
    for row in list(rows) + [("@", None)]:
        if row[0] != "@":
            current.append(row)
            continue
        news = [item[1] for item in current if item[1] is not None]
        if news:
            changes = []
            for index, item in enumerate(current):
                if item[0] in "+-":
                    # A removed line sits at the new line that follows it.
                    following = [other[1] for other in current[index:] if other[1] is not None]
                    changes.append(following[0] if following else news[-1])
            hunks.append((news[0], news[-1], changes))
        current = []
    return hunks


def git(repo, *args, check=True, env=None):
    result = subprocess.run(["git", "-C", repo, "-c", "core.quotePath=false", *args],
                            capture_output=True, text=True, errors="replace", env=env)
    if result.returncode:
        if check:
            sys.exit(f"git {' '.join(args)} failed: {result.stderr.strip()}")
        return ""
    return result.stdout


def changed_files(repo, base, head):
    files = []
    for line in git(repo, "diff", "-M", "--name-status", f"{base}..{head}").splitlines():
        fields = line.split("\t")
        status = fields[0][0]
        old_path, path = (fields[1], fields[2]) if status in "RC" else (fields[1], fields[1])
        files.append((status, path, old_path))
    return files


def file_stats(repo, base, head):
    stats = {}
    for line in git(repo, "diff", "-M", "--numstat", f"{base}..{head}").splitlines():
        added, removed, path = line.split("\t", 2)
        if " => " in path:
            path = re.sub(r"\{[^}]* => ([^}]*)\}", r"\1", path)
            path = path.split(" => ")[-1].replace("//", "/")
        stats[path] = (added, removed)
    return stats


def find_browser():
    for name in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "chrome"):
        path = shutil.which(name)
        if path:
            return path
    return None


def load_numbered(work):
    """Returns {path: [(marker, new line or None, code)]} from the exported diffs."""
    diff_dir = os.path.join(work, "diffs")
    diffs = {}
    for name in sorted(os.listdir(diff_dir)):
        with open(os.path.join(diff_dir, name)) as f:
            path = f.readline()[2:].strip()
            f.readline()
            rows = []
            for line in f:
                if "----- hunk -----" in line:
                    rows.append(("@", None, ""))
                    continue
                if line.startswith("(") or len(line) < 13:
                    continue
                new = line[6:11].strip()
                rows.append((line[12:13], int(new) if new.isdigit() else None, line[14:].rstrip("\n")))
            diffs[path] = rows
    return diffs


def load_batches(work):
    path = os.path.join(work, "batches.json")
    return json.load(open(path)) if os.path.exists(path) else []


def check_file_notes(path, entry, rows, first, last, errors, warnings):
    visible = {new for _, new, _ in rows if new is not None}
    notes = entry.get("notes", [])
    lines = [note["line"] for note in notes]
    for note in notes:
        if note["line"] not in visible:
            errors.append(f"{path}: line {note['line']} isn't shown in the diff")
        if not first <= note["line"] <= last:
            errors.append(f"{path}: line {note['line']} is outside this batch's range {first}-{last}")
        if note.get("kind") not in (None, "review"):
            errors.append(f"{path}: line {note['line']} has unknown kind {note.get('kind')!r}")
        words = len(note["text"].split())
        if words > 160:
            warnings.append(f"{path}: note at line {note['line']} has {words} words")
    if lines != sorted(set(lines)):
        errors.append(f"{path}: note lines aren't ascending, or repeat")
    # A note never carries past skipped lines, so each hunk needs its own.
    if not GENERATED.search(path):
        for start, end, changes in hunk_summaries(rows):
            first_change = changes[0] if changes else None
            if first_change is None or not first <= first_change <= last:
                continue
            if not any(start <= line <= first_change + 5 for line in lines):
                errors.append(f"{path}: the change at line {first_change} has no note of its own. "
                              f"Add one between lines {max(start, first)} and {first_change}")
    starts, run, run_start, in_tests = set(lines), 0, None, False
    for mark, new, code in rows:
        if new in starts:
            run, run_start = 0, new
        if re.match(r"\s*mod tests\b", code):
            in_tests = True
        in_range = new is None or first <= new <= last
        if mark == "+" and code.strip() and not in_tests and in_range:
            run += 1
            if run == 40:
                where = f"line {run_start}" if run_start else f"the start of the range ({first})"
                warnings.append(f"{path}: 40+ added lines without a note after {where}")


def check_batch(work, batch_id):
    batch = next((item for item in load_batches(work) if item["id"] == batch_id), None)
    if batch is None:
        return [f"no batch named {batch_id}"], []
    notes_path = os.path.join(work, "notes", f"{batch_id}.json")
    if not os.path.exists(notes_path):
        return [f"{notes_path} doesn't exist yet"], []
    data = json.load(open(notes_path))["files"]
    diffs = load_numbered(work)
    errors, warnings = [], []
    owned = {item["path"]: item for item in batch["files"]}
    for path in data:
        if path not in owned:
            errors.append(f"{path}: not in batch {batch_id}")
    for path, item in owned.items():
        rows = diffs[path]
        entry = data.get(path)
        has_new_lines = any(new is not None for _, new, _ in rows)
        if entry is None:
            # A binary or rename-only file has no lines to explain.
            if rows:
                errors.append(f"{path}: has no entry")
            continue
        if has_new_lines and not entry.get("notes"):
            errors.append(f"{path}: has no notes")
        if item.get("needs_intro") and not entry.get("intro"):
            errors.append(f"{path}: has no intro")
        check_file_notes(path, entry, rows, item.get("from") or 1, item.get("to") or 10**9, errors, warnings)
    return errors, warnings


def check_all_notes(work):
    """Checks every notes file together, as the build will merge them."""
    diffs = load_numbered(work)
    merged = {}
    notes_dir = os.path.join(work, "notes")
    errors, warnings = [], []
    for name in sorted(os.listdir(notes_dir)) if os.path.isdir(notes_dir) else []:
        if not name.endswith(".json"):
            continue
        try:
            data = json.load(open(os.path.join(notes_dir, name)))["files"]
        except (ValueError, KeyError) as error:
            errors.append(f"notes/{name}: {error}")
            continue
        for path, entry in data.items():
            target = merged.setdefault(path, {"intro": "", "notes": []})
            target["intro"] = target["intro"] or entry.get("intro", "")
            target["notes"].extend(entry.get("notes", []))
    for path, entry in merged.items():
        if path not in diffs:
            errors.append(f"{path}: not a changed file")
            continue
        entry["notes"].sort(key=lambda note: note["line"])
        check_file_notes(path, entry, diffs[path], 1, 10**9, errors, warnings)
    for path, rows in diffs.items():
        if path in merged:
            if not merged[path]["intro"]:
                warnings.append(f"{path}: no intro")
        elif rows:
            warnings.append(f"{path}: no notes")
    return errors, warnings
