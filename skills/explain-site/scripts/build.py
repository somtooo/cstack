#!/usr/bin/env python3
"""Build an explain-site page from a short Markdown-like source file.

Usage: python3 -I build.py <page.md> <out/index.html> [--root DIR] [--no-check]

The agent writes only the content (see assets/example.md for the format). This script
does everything else: the page layout, sidebar, numbering, ids, HTML escaping, code
extraction from files or git revisions, and then runs scripts/check.py.
"""

import argparse
import html
import re
import shlex
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent


class BuildError(Exception):
    pass


def attr(text):
    return html.escape(text, quote=True)


def slugify(text):
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:48].strip("-") or "section"


# ------------------------------------------------------------------ inline


def inline(text):
    codes = []

    def stash(match):
        codes.append(match.group(1))
        return f"\x00{len(codes) - 1}\x00"

    text = re.sub(r"`([^`]+)`", stash, text)
    text = html.escape(text, quote=False)
    text = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", lambda m: f'<dfn title="{m.group(2).replace(chr(34), "&quot;")}">{m.group(1)}</dfn>', text)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', text)
    text = re.sub(r"\{(yes|part|no)\|([^}]+)\}", r'<span class="pill \1">\2</span>', text)
    text = re.sub(r"\{(a|b|c)\|([^}]+)\}", r'<span class="tag \1">\2</span>', text)
    text = re.sub(r"\{tag\|([^}]+)\}", r'<span class="tag">\1</span>', text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<![\w*])\*(?![\s*])(.+?)(?<![\s*])\*(?![\w*])", r"<i>\1</i>", text)
    text = re.sub(r"\x00(\d+)\x00", lambda m: f"<code>{html.escape(codes[int(m.group(1))], quote=False)}</code>", text)
    return text


# ------------------------------------------------------------------ code


def parse_line_list(text):
    lines = []
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        start, _, end = part.partition("-")
        lines.extend(range(int(start), int(end or start) + 1))
    return lines


def read_source(path, rev, ctx):
    root = ctx["root"]
    if rev:
        result = subprocess.run(["git", "-C", str(root), "show", f"{rev}:{path}"], capture_output=True, text=True)
        if result.returncode != 0:
            raise BuildError(f"git show {rev}:{path} failed: {result.stderr.strip()}")
        return result.stdout.split("\n")
    file = (root / path)
    if not file.is_file():
        raise BuildError(f"source file not found: {file}")
    return file.read_text(encoding="utf-8").split("\n")


def extract(src, rev, ctx):
    """Return (lines, source line numbers) for src=path[:ranges], joining ranges with '...'."""
    path, _, ranges = src.partition(":")
    source = read_source(path, rev, ctx)
    numbers = parse_line_list(ranges) if ranges else list(range(1, len(source) + 1))
    chunks, current = [], []
    for number in numbers:
        if number < 1 or number > len(source):
            raise BuildError(f"{path} has {len(source)} lines, asked for line {number}")
        if current and number != current[-1] + 1:
            chunks.append(current)
            current = []
        current.append(number)
    if current:
        chunks.append(current)
    indents = [len(source[n - 1]) - len(source[n - 1].lstrip()) for chunk in chunks for n in chunk if source[n - 1].strip()]
    cut = min(indents) if indents else 0
    lines, mapping = [], []
    for index, chunk in enumerate(chunks):
        if index:
            lines.append("...")
            mapping.append(None)
        for number in chunk:
            lines.append(source[number - 1][cut:].rstrip())
            mapping.append(number)
    return lines, mapping


def render_code(info, body, ctx):
    tokens = shlex.split(info)
    language = tokens[0] if tokens else "text"
    tone, caption_words, options = "", [], {}
    for token in tokens[1:]:
        if token in ("before", "after"):
            tone = token
        elif "=" in token and token.split("=", 1)[0] in ("src", "rev", "hl", "gitdiff", "label"):
            key, value = token.split("=", 1)
            options[key] = value
        else:
            caption_words.append(token)
    caption = " ".join(caption_words)
    mapping = None
    if "gitdiff" in options:
        span, _, path = options["gitdiff"].partition(":")
        old, _, new = span.partition("..")
        result = subprocess.run(["git", "-C", str(ctx["root"]), "diff", old, new or "HEAD", "--", path], capture_output=True, text=True)
        if result.returncode != 0:
            raise BuildError(f"git diff failed: {result.stderr.strip()}")
        lines = result.stdout.split("\n")
        first = next((i for i, line in enumerate(lines) if line.startswith("@@")), 0)
        lines = [line for line in lines[first:] if line != ""]
        language = "diff"
        caption = caption or path
    elif "src" in options:
        rev = options.get("rev", ctx["rev"])
        if rev == "-":
            rev = None
        lines, mapping = extract(options["src"], rev, ctx)
        caption = caption or options["src"].split(":")[0]
    else:
        lines = body
    highlight = ""
    if "hl" in options:
        wanted = parse_line_list(options["hl"])
        if mapping is not None:
            shown = [index + 1 for index, number in enumerate(mapping) if number in wanted]
        else:
            shown = wanted
        highlight = f' data-highlight="{",".join(map(str, shown))}"'
    code = html.escape("\n".join(lines).strip("\n"), quote=False)
    figcaption = f"<figcaption>{inline(caption)}</figcaption>" if caption or tone else ""
    tone_class = f" {tone}" if tone else ""
    figure = f'<figure class="code{tone_class}">{figcaption}<pre data-lang="{attr(language)}"{highlight}><code>{code}</code></pre></figure>'
    label = options.get("label") or (tone.capitalize() if tone else "")
    return figure, label


# ------------------------------------------------------------------ directives


def box(spec, extra=""):
    tone = ""
    match = re.match(r"(good|bad|focus):\s*(.*)", spec)
    if match:
        tone, spec = match.group(1), match.group(2)
    text, _, small = spec.partition(" | ")
    small_html = f"<small>{inline(small)}</small>" if small else ""
    tone_class = f" {tone}" if tone else ""
    return f'<div class="box{tone_class}"{extra}>{inline(text)}{small_html}</div>'


def directive_args(rest):
    words = shlex.split(rest)
    flags = {word for word in words if word in ("good", "bad", "chosen")}
    title = " ".join(word for word in words if word not in flags)
    return flags, title


def render_flow(rest, body):
    flags, title = directive_args(rest)
    tone = " good" if "good" in flags else " bad" if "bad" in flags else ""
    parts, caption = [], ""
    for line in body:
        line = line.strip()
        if not line:
            continue
        if line.startswith("caption:"):
            caption = line[8:].strip()
        elif line.startswith("->!"):
            parts.append(f'<div class="arrow bad">{inline(line[3:].strip())}</div>')
        elif line.startswith("->"):
            parts.append(f'<div class="arrow">▼ {inline(line[2:].strip())}</div>')
        elif line.startswith("~>"):
            label = line[2:].strip()
            parts.append('<div class="wire"></div>' + (f'<div class="arrow">{inline(label)}</div>' if label else ""))
        else:
            boxes = [box(spec.strip()) for spec in line.split(" || ")]
            parts.append(boxes[0] if len(boxes) == 1 else f'<div class="row">{"".join(boxes)}</div>')
    title_html = f'<div class="title">{inline(title)}</div>' if title else ""
    caption_html = f'<div class="caption">{inline(caption)}</div>' if caption else ""
    return f'<div class="diagram{tone}">{title_html}<div class="flow">{"".join(parts)}</div>{caption_html}</div>'


def render_steps(rest, body):
    _, title = directive_args(rest)
    stage, captions, step = [], [], 0
    for line in body:
        line = line.strip()
        if not line.startswith("- "):
            continue
        step += 1
        spec, _, caption = line[2:].partition(" :: ")
        if step > 1:
            stage.append(f'<div class="wire" data-show="{step}"></div>')
        stage.append(box(spec.strip(), f' data-show="{step}" data-active="{step}"'))
        captions.append(f"<li>{inline(caption.strip() or spec)}</li>")
    if not step:
        raise BuildError("::: steps needs lines like '- Box text | small :: caption'")
    title_html = f'<div class="title">{inline(title)}</div>' if title else ""
    return (f'<div class="diagram stepper">{title_html}<div class="stage"><div class="flow">{"".join(stage)}</div></div>'
            f'<ol class="step-captions">{"".join(captions)}</ol></div>')


def render_stack(rest, body):
    _, title = directive_args(rest)
    layers, caption = [], ""
    for line in body:
        line = line.strip()
        if not line:
            continue
        if line.startswith("caption:"):
            caption = line[8:].strip()
            continue
        match = re.match(r"(a|b|good):\s*(.*)", line)
        tone, text = (match.group(1), match.group(2)) if match else ("", line)
        layers.append(f'<div class="layer {tone}">{inline(text)}</div>')
    title_html = f'<div class="title">{inline(title)}</div>' if title else ""
    caption_html = f'<div class="caption">{inline(caption)}</div>' if caption else ""
    return f'<div class="diagram">{title_html}<div class="stack">{"".join(layers)}</div>{caption_html}</div>'


def render_mock(body):
    mocks = []
    for line in body:
        line = line.strip()
        if not line:
            continue
        options = dict(re.findall(r"(\w+)=(\d+)", " ".join(re.findall(r"\{([^}]*)\}", line))))
        label = re.sub(r"\s*\{[^}]*\}", "", line)
        selected = int(options.get("sel", 0))
        side = "".join(f'<div class="line{" sel" if i == selected else ""}"></div>' for i in range(1, int(options.get("side", 4)) + 1))
        main = '<div class="line"></div>' * int(options.get("main", 3))
        mocks.append(f'<div><div class="mock"><div class="bar"></div><div class="body"><div class="side">{side}</div>'
                     f'<div class="main">{main}</div></div></div><div class="mock-label">{inline(label)}</div></div>')
    return f'<div class="mock-pair">{"".join(mocks)}</div>'


def render_options(body, ctx):
    cards, current = [], None

    def flush():
        if current:
            content = render_blocks(current["body"], ctx)
            verdict = f'<div class="verdict">{inline(" ".join(current["verdict"]))}</div>' if current["verdict"] else ""
            cards.append(f'<div class="option {current["tone"]}{" chosen" if current["chosen"] else ""}"><div class="who">{inline(current["who"])}</div>'
                         f'<h4>{inline(current["title"])}</h4>{content}{verdict}</div>')

    for line in body:
        if line.startswith("@ "):
            flush()
            head = line[2:].split()
            tone = head.pop(0) if head and head[0] in ("a", "b", "c", "-") else "-"
            chosen = bool(head) and head[0] == "chosen"
            if chosen:
                head.pop(0)
            who, _, title = " ".join(head).partition(" | ")
            current = {"tone": "" if tone == "-" else tone, "chosen": chosen, "who": who, "title": title, "body": [], "verdict": []}
        elif current is None:
            if line.strip():
                raise BuildError("::: options content must start with '@ <a|b|c> [chosen] Who | Title'")
        elif line.startswith("= "):
            current["verdict"].append(line[2:])
        else:
            current["body"].append(line)
    flush()
    return f'<div class="options">{"".join(cards)}</div>'


def render_compare(body, ctx):
    panes, count = [], 0
    for kind, payload in split_blocks(body):
        if kind != "fence":
            if "".join(payload).strip():
                raise BuildError("::: compare may only contain code fences")
            continue
        info, lines = payload
        count += 1
        figure, label = render_code(info, lines, ctx)
        panes.append(f'<div class="compare-pane" data-label="{attr(label or f"View {count}")}">{figure}</div>')
    return f'<div class="compare">{"".join(panes)}</div>'


CALLOUT_LABELS = {"recommend": "What I recommend", "decision": "Your decision", "warn": "Watch out", "note": ""}


def render_directive(name, rest, body, ctx):
    if name in CALLOUT_LABELS:
        label = rest.strip().strip('"') or CALLOUT_LABELS[name]
        who = f'<div class="who">{inline(label)}</div>' if label else ""
        return f'<div class="callout {name}">{who}{render_blocks(body, ctx)}</div>'
    if name == "flow":
        return render_flow(rest, body)
    if name == "steps":
        return render_steps(rest, body)
    if name == "stack":
        return render_stack(rest, body)
    if name == "mock":
        return render_mock(body)
    if name == "options":
        return render_options(body, ctx)
    if name == "compare":
        return render_compare(body, ctx)
    if name == "columns":
        return f'<div class="columns">{render_blocks(body, ctx)}</div>'
    if name == "html":
        return "\n".join(body)
    raise BuildError(f"unknown directive ':::{name}'")


# ------------------------------------------------------------------ blocks

FENCE = re.compile(r"^```(.*)$")
DIRECTIVE = re.compile(r"^(:{3,})\s*([a-z]+)\s*(.*)$")


def split_blocks(lines):
    """Yield ('fence', (info, lines)), ('directive', (name, rest, lines)) or ('text', lines)."""
    index, text = 0, []
    while index < len(lines):
        line = lines[index]
        fence = FENCE.match(line.strip())
        directive = DIRECTIVE.match(line.strip())
        if fence:
            if text:
                yield "text", text
                text = []
            body, index = [], index + 1
            while index < len(lines) and lines[index].strip() != "```":
                body.append(lines[index])
                index += 1
            if index >= len(lines):
                raise BuildError(f"code fence '{line.strip()}' is never closed")
            yield "fence", (fence.group(1).strip(), body)
        elif directive:
            if text:
                yield "text", text
                text = []
            colons, name, rest = directive.groups()
            body, index, in_fence = [], index + 1, False
            while index < len(lines):
                stripped = lines[index].strip()
                if stripped.startswith("```"):
                    in_fence = not in_fence
                if not in_fence and stripped == colons:
                    break
                body.append(lines[index])
                index += 1
            if index >= len(lines):
                raise BuildError(f"'{line.strip()}' is never closed with '{colons}'")
            yield "directive", (name, rest, body)
        else:
            text.append(line)
        index += 1
    if text:
        yield "text", text


def render_text(lines):
    out, index = [], 0
    paragraph = []

    def flush():
        if paragraph:
            out.append(f"<p>{inline(' '.join(paragraph))}</p>")
            paragraph.clear()

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            flush()
        elif stripped.startswith("#### "):
            flush()
            out.append(f"<h4>{inline(stripped[5:])}</h4>")
        elif stripped.startswith("### "):
            flush()
            out.append(f"<h3>{inline(stripped[4:])}</h3>")
        elif stripped.startswith("|"):
            flush()
            rows = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                rows.append(lines[index].strip())
                index += 1
            index -= 1
            out.append(render_table(rows))
        elif re.match(r"^([-*]|\d+\.)\s+", stripped):
            flush()
            ordered = bool(re.match(r"^\d+\.", stripped))
            items = []
            while index < len(lines):
                current = lines[index]
                marker = re.match(r"^\s*([-*]|\d+\.)\s+(.*)$", current)
                if marker:
                    items.append(marker.group(2))
                elif current.strip() and current.startswith((" ", "\t")) and items:
                    items[-1] += " " + current.strip()
                else:
                    break
                index += 1
            index -= 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline(item)}</li>" for item in items) + f"</{tag}>")
        elif stripped.startswith(">"):
            flush()
            quote = []
            while index < len(lines) and lines[index].strip().startswith(">"):
                quote.append(lines[index].strip()[1:].strip())
                index += 1
            index -= 1
            out.append(f'<div class="callout note"><p>{inline(" ".join(quote))}</p></div>')
        elif stripped.startswith("<"):
            flush()
            raw = []
            while index < len(lines) and lines[index].strip():
                raw.append(lines[index])
                index += 1
            out.append("\n".join(raw))
        else:
            paragraph.append(stripped)
        index += 1
    flush()
    return "".join(out)


def render_table(rows):
    def cells(row):
        return [cell.strip() for cell in row.strip("|").split("|")]

    header = None
    if len(rows) > 1 and re.match(r"^\|?\s*:?-{2,}", rows[1]):
        header, rows = cells(rows[0]), rows[2:]
    head = "<tr>" + "".join(f"<th>{inline(cell)}</th>" for cell in header) + "</tr>" if header else ""
    body = "".join("<tr>" + "".join(f"<td>{inline(cell)}</td>" for cell in cells(row)) + "</tr>" for row in rows)
    return f"<table>{head}{body}</table>"


def render_blocks(lines, ctx):
    out = []
    for kind, payload in split_blocks(lines):
        if kind == "text":
            out.append(render_text(payload))
        elif kind == "fence":
            out.append(render_code(payload[0], payload[1], ctx)[0])
        else:
            out.append(render_directive(*payload, ctx))
    return "".join(out)


# ------------------------------------------------------------------ page


def parse_front_matter(lines):
    meta = {}
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
        if end is None:
            raise BuildError("front matter starting with '---' is never closed")
        for line in lines[1:end]:
            if ":" in line:
                key, _, value = line.partition(":")
                meta[key.strip()] = value.strip()
        lines = lines[end + 1:]
    return meta, lines


def split_sections(lines):
    sections, current, in_fence, colons = [], {"heading": None, "body": []}, False, []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
        elif not in_fence:
            directive = DIRECTIVE.match(stripped)
            if directive:
                colons.append(directive.group(1))
            elif colons and stripped == colons[-1]:
                colons.pop()
        if not in_fence and not colons and line.startswith("## "):
            sections.append(current)
            current = {"heading": line[3:].strip(), "body": []}
        else:
            current["body"].append(line)
    sections.append(current)
    return sections


def build(source_path, root):
    meta, lines = parse_front_matter(source_path.read_text(encoding="utf-8").split("\n"))
    ctx = {"root": Path(meta.get("root") or root).expanduser().resolve(), "rev": meta.get("rev") or None}
    label = meta.get("section_label", "Section")
    sections = split_sections(lines)
    preamble = sections.pop(0)["body"]
    groups = {"intro": [], "main": [], "end": []}
    cards, used_ids, number = [], {"overview"}, 0

    for section in sections:
        heading = section["heading"]
        kind = "main"
        match = re.match(r"^(intro|end):\s*(.*)$", heading)
        if match:
            kind, heading = match.group(1), match.group(2)
        heading, _, explicit_id = heading.partition("{#")
        explicit_id = explicit_id.rstrip("}").strip()
        title, _, nav_title = heading.partition(" || ")
        title, nav_title = title.strip(), (nav_title.strip() or title.strip())
        section_id = explicit_id or slugify(nav_title)
        base, suffix = section_id, 2
        while section_id in used_ids:
            section_id, suffix = f"{base}-{suffix}", suffix + 1
        used_ids.add(section_id)

        body = section["body"]
        while body and not body[0].strip():
            body = body[1:]
        summary, tags = "", ""
        if body and body[0].strip().startswith("> "):
            quote = []
            while body and body[0].strip().startswith(">"):
                quote.append(body.pop(0).strip()[1:].strip())
            summary = f'<p class="summary">{inline(" ".join(quote))}</p>'
            while body and not body[0].strip():
                body = body[1:]
        if body and body[0].strip().startswith("tags:"):
            tags = f'<div class="tags">{inline(body.pop(0).strip()[5:].strip())}</div>'

        content = render_blocks(body, ctx)
        if kind == "main":
            number += 1
            eyebrow = f'<div class="eyebrow">{html.escape(label)} {number}</div>'
            cards.append(f'<section class="card" id="{section_id}">{eyebrow}<h2>{inline(title)}</h2>{summary}{tags}{content}</section>')
            groups["main"].append(f'<a href="#{section_id}"><span class="n">{number}</span>{inline(nav_title)}</a>')
        else:
            cards.append(f'<section class="card" id="{section_id}"><h3>{inline(title)}</h3>{summary}{tags}{content}</section>')
            groups[kind].append(f'<a href="#{section_id}">{inline(nav_title)}</a>')

    nav = [f'<div class="brand">{inline(meta.get("nav_title", meta.get("title", "")))}</div>']
    if meta.get("subtitle"):
        nav.append(f'<div class="brand-sub">{inline(meta["subtitle"])}</div>')
    for key, default in (("intro", "Start here"), ("main", "Sections"), ("end", "Finish")):
        if groups[key]:
            nav.append(f'<div class="group">{inline(meta.get(key + "_group", default))}</div>' + "".join(groups[key]))

    hero = f'<header class="hero" id="overview"><h1>{inline(meta.get("title", ""))}</h1>'
    if meta.get("lede"):
        hero += f'<p class="lede">{inline(meta["lede"])}</p>'
    hero += render_blocks(preamble, ctx) + "</header>"
    footer = f"<footer>{inline(meta['footer'])}</footer>" if meta.get("footer") else ""
    css = (SKILL / "assets" / "style.css").read_text(encoding="utf-8")
    js = (SKILL / "assets" / "page.js").read_text(encoding="utf-8")
    page_title = re.sub(r"<[^>]+>", "", inline(meta.get("title", "Explained")))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{page_title}</title>
<style>
{css}</style>
</head>
<body>
<div id="progress"></div>
<div class="layout">
<nav class="sidebar">{"".join(nav)}</nav>
<main>
{hero}
{"".join(cards)}
{footer}
</main>
</div>
<script>
{js}</script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("out")
    parser.add_argument("--root", default=".", help="folder that src= paths and git commands are relative to")
    parser.add_argument("--no-check", action="store_true", help="skip check.py and screenshots")
    parser.add_argument("--shots", default=None, help="folder for check.py screenshots")
    args = parser.parse_args()
    try:
        page = build(Path(args.source), Path(args.root))
    except BuildError as error:
        print(f"build error: {error}", file=sys.stderr)
        sys.exit(2)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(f"wrote {out.resolve()}", flush=True)
    if not args.no_check:
        command = [sys.executable, "-I", str(SKILL / "scripts" / "check.py"), str(out)]
        if args.shots:
            command += ["--shots", args.shots]
        sys.exit(subprocess.run(command).returncode)


if __name__ == "__main__":
    main()
