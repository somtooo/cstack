"""Builds the review site from <work>/site.json and <work>/notes/*.json.

    python3 build.py <work-dir>

Writes the site to <work>/site/ and the review notes to
<work>/review-summary.md. Fails if a file has no chapter, if a notes file has
errors, or if any diff line would appear on a page other than exactly once.
Installs Pygments, the syntax highlighter, into its own environment on first use.
"""
import html, json, os, re, shutil, subprocess, sys
sys.dont_write_bytecode = True
from collections import defaultdict
import common


def use_own_environment():
    venv = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "diff-review-site", "venv")
    python = os.path.join(venv, "bin", "python")
    if os.environ.get("DIFF_REVIEW_REEXEC"):
        sys.exit("Pygments still isn't importable after installing it.")
    if not os.path.exists(python):
        subprocess.run([sys.executable, "-m", "venv", venv], check=True)
    subprocess.run([python, "-m", "pip", "install", "-q", "--disable-pip-version-check", "pygments"], check=True)
    os.environ["DIFF_REVIEW_REEXEC"] = "1"
    os.execv(python, [python, *sys.argv])


try:
    import pygments  # noqa: F401
except ImportError:
    use_own_environment()

from pygments.lexers import get_lexer_by_name, get_lexer_for_filename
from pygments.token import STANDARD_TYPES
from pygments.util import ClassNotFound

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.abspath(sys.argv[1])
CONFIG = json.load(open(os.path.join(WORK, "site.json")))
REPO, BASE, HEAD = CONFIG["repo"], CONFIG["base"], CONFIG["head"]
CONTEXT = CONFIG.get("context", 15)
OUT = os.path.join(WORK, "site")
MERMAID = "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs"


def git(*args):
    return common.git(REPO, *args)


def git_or_empty(*args):
    return common.git(REPO, *args, check=False)


# ---------------------------------------------------------------- highlighting

def css_class(token_type):
    while token_type not in STANDARD_TYPES:
        token_type = token_type.parent
    return STANDARD_TYPES[token_type]


def tokens_to_html(lexer, source):
    lines, current = [], []
    for token_type, value in lexer.get_tokens(source):
        cls = css_class(token_type)
        for index, part in enumerate(value.split("\n")):
            if index:
                lines.append("".join(current))
                current = []
            if part:
                escaped = html.escape(part)
                current.append(f'<span class="{cls}">{escaped}</span>' if cls else escaped)
    lines.append("".join(current))
    return lines


def highlight_lines(source, path):
    try:
        lexer = get_lexer_for_filename(path, stripnl=False, ensurenl=False)
    except ClassNotFound:
        lexer = None
    if lexer is None and path.endswith(".lock"):
        lexer = get_lexer_by_name("toml", stripnl=False, ensurenl=False)
    if lexer is None or len(source) > 3_000_000:
        return [html.escape(line) for line in source.split("\n")]
    return tokens_to_html(lexer, source)


def highlight_snippet(code, language):
    try:
        lexer = get_lexer_by_name(language, stripnl=False, ensurenl=False)
    except ClassNotFound:
        return html.escape(code)
    return "\n".join(tokens_to_html(lexer, code)).rstrip("\n")


# ---------------------------------------------------------------- markdown

def inline(text, link_fixer):
    codes, links = [], []

    def keep_code(match):
        codes.append(f"<code>{html.escape(match.group(1))}</code>")
        return f"\x00{len(codes) - 1}\x00"

    def keep_link(match):
        url = link_fixer(match.group(2))
        # Code spans in the label are still placeholders; they're restored last.
        label = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(match.group(1), quote=False))
        external = ' target="_blank" rel="noopener"' if url.startswith("http") else ""
        links.append(f'<a href="{html.escape(url, quote=True)}"{external}>{label}</a>')
        return f"\x01{len(links) - 1}\x01"

    text = re.sub(r"`([^`]+)`", keep_code, text)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", keep_link, text)
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", text)
    text = re.sub(r"\x01(\d+)\x01", lambda m: links[int(m.group(1))], text)
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], text)


def markdown(source, link_fixer):
    lines = source.strip("\n").split("\n")
    out, index = [], 0
    block_start = r"\s*(```|#{1,6}\s|\||[-*]\s|\d+\.\s|---$)"
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            index += 1
            continue
        fence = re.match(r"```(\w*)", stripped)
        if fence:
            language, body = fence.group(1), []
            index += 1
            while index < len(lines) and not lines[index].strip().startswith("```"):
                body.append(lines[index])
                index += 1
            index += 1
            code = "\n".join(body)
            if language == "mermaid":
                out.append(f'<figure class="diagram"><pre class="mermaid">{html.escape(code)}</pre></figure>')
            else:
                out.append(f'<pre class="snippet"><code>{highlight_snippet(code, language or "text")}</code></pre>')
            continue
        if stripped == "---":
            out.append("<hr>")
            index += 1
            continue
        heading = re.match(r"(#{1,6})\s+(.*)", stripped)
        if heading:
            level = min(len(heading.group(1)) + 1, 6)
            out.append(f"<h{level}>{inline(heading.group(2), link_fixer)}</h{level}>")
            index += 1
            continue
        if stripped.startswith("|"):
            rows = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                rows.append([cell.strip() for cell in lines[index].strip().strip("|").split("|")])
                index += 1
            head = rows[0]
            body = [row for row in rows[1:] if not all(re.fullmatch(r":?-+:?", cell) for cell in row)]
            table = '<table class="prose-table"><thead><tr>'
            table += "".join(f"<th>{inline(cell, link_fixer)}</th>" for cell in head) + "</tr></thead><tbody>"
            for row in body:
                table += "<tr>" + "".join(f"<td>{inline(cell, link_fixer)}</td>" for cell in row) + "</tr>"
            out.append(table + "</tbody></table>")
            continue
        if re.match(r"\s*([-*]|\d+\.)\s+", line):
            ordered = re.match(r"\s*\d+\.", line) is not None
            items = []
            while index < len(lines):
                item = re.match(r"\s*([-*]|\d+\.)\s+(.*)", lines[index])
                if item and item.group(1)[0].isdigit() == ordered:
                    items.append(item.group(2))
                elif lines[index].startswith("  ") and lines[index].strip() and items and not item:
                    items[-1] += " " + lines[index].strip()
                else:
                    break
                index += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline(item, link_fixer)}</li>" for item in items) + f"</{tag}>")
            continue
        paragraph = [stripped]
        index += 1
        while index < len(lines) and lines[index].strip() and not re.match(block_start, lines[index]):
            paragraph.append(lines[index].strip())
            index += 1
        out.append(f"<p>{inline(' '.join(paragraph), link_fixer)}</p>")
    return "\n".join(out)


# ---------------------------------------------------------------- diffs

class Row:
    __slots__ = ("kind", "old", "new", "pos", "html", "gap")

    def __init__(self, kind, old=None, new=None, html_text="", gap=None):
        self.kind, self.old, self.new, self.html, self.gap = kind, old, new, html_text, gap
        self.pos = None


def load_file(status, path, old_path):
    old_source = "" if status == "A" else git_or_empty("show", f"{BASE}:{old_path}")
    new_source = "" if status == "D" else git_or_empty("show", f"{HEAD}:{path}")
    old_lines, new_lines = highlight_lines(old_source, old_path), highlight_lines(new_source, path)
    paths = [old_path, path] if old_path != path else [path]
    diff = git("diff", "-M", f"-U{CONTEXT}", f"{BASE}..{HEAD}", "--", *paths)
    rows, old, new, last_old_end, started = [], 0, 0, 0, False

    def pick(lines, number, text):
        return lines[number - 1] if 0 < number <= len(lines) else html.escape(text)

    for line in diff.splitlines():
        hunk = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
        if hunk:
            old, new, started = max(int(hunk.group(1)), 1), int(hunk.group(2)), True
            rows.append(Row("gap", gap=old - 1 - last_old_end))
            continue
        if not started or line.startswith("\\"):
            continue
        mark, text = line[:1], line[1:]
        if mark == " ":
            rows.append(Row("ctx", old, new, pick(new_lines, new, text)))
            old, new = old + 1, new + 1
        elif mark == "-":
            rows.append(Row("del", old, None, pick(old_lines, old, text)))
            old += 1
        elif mark == "+":
            rows.append(Row("add", None, new, pick(new_lines, new, text)))
            new += 1
        last_old_end = old - 1
    if not started:
        rows.append(Row("info", gap="Binary file, or a change with no text lines (mode or rename only)."))
    elif status not in "AD":
        rows.append(Row("gap", gap=max(old_source.count("\n") - last_old_end, 0)))
    # Removed lines and gaps sit at the new-file line that follows them.
    following = None
    for row in reversed(rows):
        if row.new is not None:
            following = row.new
        row.pos = following if following is not None else 10**9
    rows = [row for row in rows if not (row.kind == "gap" and not row.gap)]
    return rows, new_source.split("\n")


# ---------------------------------------------------------------- notes

def load_notes():
    notes = defaultdict(lambda: {"intro": "", "notes": []})
    notes_dir = os.path.join(WORK, "notes")
    for name in sorted(os.listdir(notes_dir)):
        if name.endswith(".json"):
            for path, entry in json.load(open(os.path.join(notes_dir, name)))["files"].items():
                if entry.get("intro"):
                    notes[path]["intro"] = entry["intro"]
                notes[path]["notes"].extend(entry.get("notes", []))
    for entry in notes.values():
        entry["notes"].sort(key=lambda note: note["line"])
    return notes


def is_lead_in(text, path):
    """Doc comments, attributes and decorators belong with the code below them."""
    stripped = text.strip()
    prefixes = ("//", "/*", "* ", "*/", "#[", "@")
    if not path.endswith((".md", ".markdown", ".txt", ".toml", ".lock", ".yml", ".yaml")):
        prefixes += ("# ", '"""')
    return stripped == "*" or stripped.startswith(prefixes)


def snap_up(line, new_text, taken, path):
    while line > 1 and line - 1 not in taken and line - 2 < len(new_text) and is_lead_in(new_text[line - 2], path):
        line -= 1
    return line


def part_label(rows, new_text):
    """Names a part after what its first change sits in, wherever the cut landed."""
    lines = [row.new for row in rows if row.kind == "add"] or [row.new for row in rows if row.new is not None]
    return common.enclosing_item(new_text, lines[0]) if lines else None


# ---------------------------------------------------------------- build

def main():
    errors, warnings = common.check_all_notes(WORK)
    if errors:
        sys.exit("Notes problems:\n  " + "\n  ".join(errors))
    files = common.changed_files(REPO, BASE, HEAD)
    file_ids = {path: f"f{index:02d}" for index, (_, path, _) in enumerate(files, 1)}
    numstat = common.file_stats(REPO, BASE, HEAD)

    chapters = {}
    for number, chapter in enumerate(CONFIG["chapters"], 1):
        slug = re.sub(r"[^a-z0-9]+", "-", chapter["title"].lower()).strip("-")[:60]
        chapters[number] = {"title": chapter["title"], "slug": slug, "intro": chapter.get("intro", ""), "parts": []}
    review_number, files_number = len(chapters) + 1, len(chapters) + 2
    chapters[review_number] = {"title": "Review notes", "slug": "review-notes", "intro": "", "parts": []}
    chapters[files_number] = {"title": "Every changed file", "slug": "all-files", "intro": "", "parts": []}

    problems = []
    for _, path, _ in files:
        cuts = CONFIG["files"].get(path)
        if not cuts:
            problems.append(f"{path}: not in site.json files")
        elif any(not isinstance(number, int) or not 1 <= number < review_number for _, number in cuts):
            problems.append(f"{path}: has a chapter that isn't 1-{review_number - 1}")
    if problems:
        sys.exit("site.json problems:\n  " + "\n  ".join(problems))

    notes = load_notes()
    line_page, file_first, file_parts = {}, {}, defaultdict(list)
    coverage_problems = []

    for status, path, old_path in files:
        rows, new_text = load_file(status, path, old_path)
        file_notes = notes[path]["notes"]
        note_lines = {note["line"] for note in file_notes}
        cuts = sorted((snap_up(start, new_text, note_lines - {start}, path) if start > 1 else 1, number)
                      for start, number in CONFIG["files"][path])
        snapped, taken = [], set()
        for note in file_notes:
            start = snap_up(note["line"], new_text, (note_lines - {note["line"]}) | taken, path)
            taken.add(start)
            snapped.append(dict(note, start=start))
        placed = [0] * len(rows)
        for part_index, (start, number) in enumerate(cuts):
            end = cuts[part_index + 1][0] if part_index + 1 < len(cuts) else 10**9 + 1
            indices = [i for i, row in enumerate(rows) if start <= row.pos < end]
            if not indices:
                continue
            for i in indices:
                placed[i] += 1
            part_rows = [rows[i] for i in indices]
            label = "top of file" if start == 1 else part_label(part_rows, new_text)
            part = {"path": path, "status": status, "old_path": old_path, "rows": part_rows, "start": start,
                    "end": end, "number": number, "label": label, "notes": snapped}
            chapters[number]["parts"].append(part)
            file_parts[path].append(part)
            for row in part_rows:
                if row.new is not None:
                    line_page[(path, row.new)] = number
            file_first.setdefault(path, (number, start))
        if any(count != 1 for count in placed):
            coverage_problems.append(path)
    if coverage_problems:
        sys.exit("Some diff lines aren't in any chapter, because the first part of a file starts too late. "
                 f"In site.json, start its first part at line 1: {coverage_problems}")
    for parts in file_parts.values():
        parts.sort(key=lambda part: part["start"])

    def page_name(number):
        return f"{number:02d}-{chapters[number]['slug']}.html"

    def fix_link(url):
        if url.startswith(("http://", "https://", "#", "mailto:")):
            return url
        chapter = re.fullmatch(r"chapter:(\d+)", url)
        if chapter and int(chapter.group(1)) in chapters:
            return page_name(int(chapter.group(1)))
        code = re.fullmatch(r"code:([^#]+)(?:#L(\d+))?", url)
        if code:
            path, line = code.group(1), code.group(2)
            if line and (path, int(line)) in line_page:
                return f"{page_name(line_page[(path, int(line))])}#{file_ids[path]}-L{line}"
            if path in file_first:
                number, start = file_first[path]
                return f"{page_name(number)}#{file_ids[path]}-part-{start}"
        print(f"  unresolved link: {url}")
        return url

    review_notes = []

    def render_note(note, path):
        review = note.get("kind") == "review"
        head = f'<span class="where">L{note["line"]}</span>'
        head += '<span class="badge review">Review</span>' if review else ""
        anchor = f' id="{file_ids[path]}-N{note["line"]}"'
        return (f'<aside class="note{" review" if review else ""}"{anchor}><div class="note-head">{head}</div>'
                f'{markdown(note["text"], fix_link)}</aside>')

    def render_rows(rows, path):
        out = []
        for row in rows:
            mark = {"add": "+", "del": "−", "ctx": ""}[row.kind]
            row_id = f' id="{file_ids[path]}-L{row.new}"' if row.new is not None else ""
            out.append(f'<div class="row {row.kind}"{row_id}><span class="ln">{row.old or ""}</span>'
                       f'<span class="ln">{row.new or ""}</span><span class="mk">{mark}</span>'
                       f'<span class="code">{row.html or " "}</span></div>')
        return "".join(out)

    def render_part(part):
        path, rows = part["path"], part["rows"]
        inside = [note for note in part["notes"] if part["start"] <= note["start"] < part["end"]]
        pending = list(inside)
        body, hunk = [], []

        def flush_hunk():
            # A note covers lines up to the next note, and never past skipped
            # lines. Context before a hunk's first note reads best with that note.
            if not hunk:
                return
            segments = []
            for row in hunk:
                if pending and row.pos >= pending[0]["start"]:
                    note = pending.pop(0)
                    leading = segments.pop()[1] if segments and segments[-1][0] is None else []
                    segments.append((note, leading))
                elif not segments:
                    segments.append((None, []))
                segments[-1][1].append(row)
                while pending and row.pos >= pending[0]["start"]:
                    segments.append((pending.pop(0), []))
            for note, segment_rows in segments:
                if note and note.get("kind") == "review":
                    review_notes.append((part["number"], path, note))
                note_html = render_note(note, path) if note else '<aside class="note empty"></aside>'
                body.append(f'<div class="seg"><div class="seg-code">{render_rows(segment_rows, path)}</div>'
                            f'<div class="seg-note">{note_html}</div></div>')
            hunk.clear()

        for row in rows:
            if row.kind == "gap":
                flush_hunk()
                plural = "s" if row.gap != 1 else ""
                body.append(f'<div class="seg-gap">⋯ {row.gap} unchanged line{plural} not shown</div>')
            elif row.kind == "info":
                body.append(f'<div class="seg-gap">{html.escape(row.gap)}</div>')
            else:
                hunk.append(row)
        flush_hunk()
        for note in pending:
            if note.get("kind") == "review":
                review_notes.append((part["number"], path, note))
            body.append(f'<div class="seg"><div class="seg-code"></div>'
                        f'<div class="seg-note">{render_note(note, path)}</div></div>')

        added = sum(1 for row in rows if row.kind == "add")
        removed = sum(1 for row in rows if row.kind == "del")
        new_lines = [row.new for row in rows if row.new is not None]
        span = f"lines {min(new_lines)}–{max(new_lines)}" if new_lines else "no new lines"
        file_added, file_removed = numstat.get(path, ("?", "?"))
        whole = (f'<span class="plus">+{file_added}</span> <span class="minus">−{file_removed}</span>'
                 if file_added != "-" else "binary")
        status_label = {"A": "new file", "M": "modified", "D": "deleted", "R": "renamed", "C": "copied"}.get(
            part["status"], part["status"])
        renamed = f' <span class="dim">from {html.escape(part["old_path"])}</span>' if part["old_path"] != path else ""
        header = (f'<header class="file-head" id="{file_ids[path]}-part-{part["start"]}">'
                  f'<div class="file-path"><span class="status s-{part["status"]}">{status_label}</span>'
                  f'<code>{html.escape(path)}</code>{renamed}</div>'
                  f'<div class="file-meta">{span} · this part <span class="plus">+{added}</span> '
                  f'<span class="minus">−{removed}</span> · whole file {whole}</div></header>')
        elsewhere = ""
        if len(file_parts[path]) > 1:
            chips = []
            for other in file_parts[path]:
                text = f'{html.escape(other["label"] or "part")} <span class="dim">ch. {other["number"]}</span>'
                if other is part:
                    chips.append(f'<span class="chip here">{text}</span>')
                else:
                    chips.append(f'<a class="chip" href="{page_name(other["number"])}#{file_ids[path]}-part-'
                                 f'{other["start"]}">{text}</a>')
            elsewhere = ('<div class="file-elsewhere"><span>This file is split by topic. All its parts, '
                         f'in file order:</span>{"".join(chips)}</div>')
        intro = ""
        if file_first[path] == (part["number"], part["start"]) and notes[path]["intro"]:
            intro = f'<div class="file-intro">{markdown(notes[path]["intro"], fix_link)}</div>'
        new_class = " new" if part["status"] == "A" else ""
        new_class += " generated" if common.GENERATED.search(path) else ""
        return f'<section class="file{new_class}">{header}{elsewhere}{intro}<div class="segs">{"".join(body)}</div></section>'

    order = sorted(chapters)
    rendered = {number: "".join(render_part(part) for part in chapters[number]["parts"])
                for number in order if number < review_number}

    def nav(current):
        items = []
        for number in order:
            chapter = chapters[number]
            active = ' class="active"' if number == current else ""
            items.append(f'<li{active}><a href="{page_name(number)}"><span class="num">{number}</span>'
                         f'{html.escape(chapter["title"])}</a>')
            if number == current and chapter["parts"]:
                sub = ""
                for part in chapter["parts"]:
                    name = html.escape(part["path"].split("/")[-1])
                    if len(file_parts[part["path"]]) > 1:
                        name += f' <span class="dim">· {html.escape(part["label"] or "part")}</span>'
                    sub += f'<li><a href="#{file_ids[part["path"]]}-part-{part["start"]}">{name}</a></li>'
                items.append(f'<ul class="sub">{sub}</ul>')
            items.append("</li>")
        title = html.escape(CONFIG.get("title") or "Change review")
        return (f'<nav class="side"><a class="home" href="index.html">{title}</a><ol>{"".join(items)}</ol>'
                '<div class="keys"><kbd>j</kbd> <kbd>k</kbd> next / previous note<br>'
                '<kbd>[</kbd> <kbd>]</kbd> previous / next chapter</div></nav>')

    def page(title, current, content):
        index = order.index(current) if current in order else -1
        if index > 0:
            previous = order[index - 1]
            prev_link = (f'<a class="prev" href="{page_name(previous)}">← {previous}. '
                         f'{html.escape(chapters[previous]["title"])}</a>')
        elif index == 0:
            prev_link = '<a class="prev" href="index.html">← Overview</a>'
        else:
            prev_link = ""
        following = order[index + 1] if index + 1 < len(order) else None
        next_link = (f'<a class="next" href="{page_name(following)}">{following}. '
                     f'{html.escape(chapters[following]["title"])} →</a>') if following else ""
        pager = f'<div class="pager">{prev_link}<span></span>{next_link}</div>'
        site_title = html.escape(CONFIG.get("title") or "Change review")
        return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} · {site_title}</title>
<link rel="stylesheet" href="style.css">
</head><body>
<div class="layout">{nav(current)}
<main>{pager}{content}{pager}</main></div>
<script src="site.js"></script>
<script type="module">
try {{
  const diagrams = [...document.querySelectorAll("pre.mermaid")];
  if (diagrams.length) {{
    const {{ default: mermaid }} = await import("{MERMAID}");
    mermaid.initialize({{ startOnLoad: false, theme: "dark", themeVariables: {{ fontSize: "15px" }} }});
    for (const element of diagrams) {{
      try {{
        await mermaid.run({{ nodes: [element] }});
      }} catch (error) {{
        element.classList.add("failed");
        element.dataset.error = String(error.message || error);
        document.querySelectorAll('[id^="dmermaid"]').forEach(leftover => leftover.remove());
      }}
    }}
  }}
}} catch (error) {{
  document.querySelectorAll("pre.mermaid").forEach(element => element.classList.add("offline"));
}} finally {{
  document.documentElement.dataset.mermaid = "done";
}}
</script>
</body></html>"""

    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    for asset in ("style.css", "site.js"):
        shutil.copy(os.path.join(SKILL, "assets", asset), OUT)

    for number in order:
        chapter = chapters[number]
        if number == review_number:
            items = []
            for chapter_number, path, note in sorted(review_notes, key=lambda item: (item[0], item[1], item[2]["line"])):
                href = f'{page_name(chapter_number)}#{file_ids[path]}-N{note["line"]}'
                items.append(f'<li><a class="review-link" href="{href}"><code>{html.escape(path)}:{note["line"]}</code>'
                             f'<span class="dim"> · ch. {chapter_number}</span></a>{markdown(note["text"], fix_link)}</li>')
            empty = "<p>No review notes.</p>" if not items else ""
            content = (f'<h1><span class="num">{number}</span>Review notes</h1><div class="prose">'
                       '<p>Every note marked <span class="badge review">Review</span>, in chapter order. Each is a '
                       'concern found while explaining the code, not a confirmed bug. Click a location to see the '
                       f'note beside its code.</p>{empty}<ol class="review-list">{"".join(items)}</ol></div>')
        elif number == files_number:
            table_rows = []
            for status, path, _ in files:
                added, removed = numstat.get(path, ("?", "?"))
                links = " ".join(f'<a href="{page_name(part["number"])}#{file_ids[path]}-part-{part["start"]}">'
                                 f'{part["number"]}</a>' for part in file_parts[path])
                file_notes = notes[path]["notes"]
                reviews = sum(1 for note in file_notes if note.get("kind") == "review")
                table_rows.append(f'<tr><td><code>{html.escape(path)}</code></td><td>{status}</td>'
                                  f'<td class="plus">+{added}</td><td class="minus">−{removed}</td><td>{links}</td>'
                                  f'<td>{len(file_notes)}</td><td>{reviews or ""}</td></tr>')
            content = (f'<h1><span class="num">{number}</span>Every changed file</h1><div class="prose">'
                       f'<p>All {len(files)} files in the change. The build checks that every diff line appears on '
                       'exactly one page, so nothing is left out. The chapter links jump to each part of a file.</p>'
                       '</div><table class="files"><thead><tr><th>File</th><th></th><th>Added</th><th>Removed</th>'
                       f'<th>Chapters</th><th>Notes</th><th>Review</th></tr></thead><tbody>{"".join(table_rows)}'
                       '</tbody></table>')
        else:
            intro = markdown(chapter["intro"], fix_link) if chapter["intro"] else ""
            content = (f'<h1><span class="num">{number}</span>{html.escape(chapter["title"])}</h1>'
                       f'<div class="prose">{intro}</div>{rendered[number]}')
        with open(os.path.join(OUT, page_name(number)), "w") as f:
            f.write(page(chapter["title"], number, content))

    chapter_list = []
    for number in order:
        names = sorted({part["path"].split("/")[-1] for part in chapters[number]["parts"]})
        shown = ", ".join(names[:6]) + (f" and {len(names) - 6} more" if len(names) > 6 else "")
        chapter_list.append(f'<li><a href="{page_name(number)}"><span class="num">{number}</span>'
                            f'{html.escape(chapters[number]["title"])}</a><span class="dim">{html.escape(shown)}</span></li>')
    total_added = sum(int(added) for added, _ in numstat.values() if added.isdigit())
    total_removed = sum(int(removed) for _, removed in numstat.values() if removed.isdigit())
    how_to = (
        "## How to read this site\n\n"
        "Each chapter starts with a short explanation, then shows the code it is about. The diff is on the left. "
        "The note on the right explains the block of code beside it, and stays in view while that block scrolls "
        "past. Hover over either side to see which code a note covers.\n\n"
        "- Green lines were added. Red lines were removed. Plain lines are untouched code, shown for context: up "
        f"to {CONTEXT} lines before and after each change.\n"
        "- Big files are split by topic and appear in more than one chapter. Each part links to the others.\n"
        f"- A note marked **Review** is a concern worth checking. Chapter {review_number} collects them all.\n"
        "- Press `j` and `k` to step through notes, and `[` and `]` to change chapter."
    )
    head_short = git("rev-parse", "--short", HEAD).strip()
    content = (f'<h1>{html.escape(CONFIG.get("title") or "Change review")}</h1>'
               f'<p class="stats">{len(files)} files · <span class="plus">+{total_added}</span> '
               f'<span class="minus">−{total_removed}</span> · <code>{BASE[:10]}</code> → '
               f'<code>{head_short}</code> · {html.escape(CONFIG.get("base_label", ""))}</p><div class="prose">'
               f'{markdown(CONFIG.get("overview", ""), fix_link)}{markdown(how_to, fix_link)}'
               f'<h2>Chapters</h2><ol class="chapters">{"".join(chapter_list)}</ol></div>')
    with open(os.path.join(OUT, "index.html"), "w") as f:
        f.write(page("Overview", 0, content))

    summary = [f"# Review notes ({len(review_notes)})\n"]
    for chapter_number, path, note in sorted(review_notes, key=lambda item: (item[0], item[1], item[2]["line"])):
        summary.append(f"## {path}:{note['line']} (chapter {chapter_number})\n\n{note['text']}\n")
    with open(os.path.join(WORK, "review-summary.md"), "w") as f:
        f.write("\n".join(summary))

    note_count = sum(len(entry["notes"]) for entry in notes.values())
    print(f"built {len(order) + 1} pages in {OUT}")
    print(f"pinned to {BASE[:10]}..{HEAD[:10]}: {CONFIG.get('base_label', '')}")
    if CONFIG.get("ref"):
        current = common.git(REPO, "rev-parse", "--verify", "-q", f"{CONFIG['ref']}^{{commit}}", check=False).strip()
        if current and current != HEAD:
            print(f"WARN {CONFIG['ref']} has moved to {current[:10]}. This site doesn't cover the newer commits. "
                  "Say so in the hand-over.")
    print(f"{review_number - 1} chapters, {len(files)} files, {note_count} notes, {len(review_notes)} review notes, every diff line placed once")
    print(f"review notes: {os.path.join(WORK, 'review-summary.md')}")
    sample = next((part for number in order for part in chapters[number]["parts"]
                   if part["status"] == "M" and any(row.kind == "add" for row in part["rows"])), None)
    if sample:
        line = next(row.new for row in sample["rows"] if row.kind == "add")
        print(f"to look at a block: python3 {os.path.join(SKILL, 'scripts', 'screenshot.py')} "
              f"{os.path.join(OUT, page_name(sample['number']))} {file_ids[sample['path']]}-L{line} /tmp/shot.png")
    for message in warnings:
        print("WARN", message)
    if not review_notes:
        print("WARN no review notes. That's fine if you found no real concerns.")
    for path, parts in file_parts.items():
        for part in parts:
            changed = sum(1 for row in part["rows"] if row.kind in ("add", "del"))
            if changed > 300 and len(CONFIG["chapters"]) > 1 and not common.GENERATED.search(path):
                print(f"WARN {path} has {changed} changed lines in one part (chapter {part['number']}). "
                      "Split it, so each chapter shows the code it talks about.")
    for number, chapter in enumerate(CONFIG["chapters"], 1):
        if not chapters[number]["parts"]:
            print(f"WARN chapter {number} shows no code. Assign the code it talks about in site.json.")
        words = len(chapter.get("intro", "").split())
        if words < 60:
            print(f"WARN chapter {number}'s intro has only {words} words. Explain how its code works and why.")


main()
