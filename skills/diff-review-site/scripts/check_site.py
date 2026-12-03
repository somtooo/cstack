"""Checks a built site by measuring it, so nobody has to look at screenshots.

    python3 check_site.py <work>

Every page loads in headless Chromium, and a script measures the layout. Fails
on broken links, misaligned notes, overflowing content, failed diagrams,
unrendered Markdown and changed code with no note. Warns on notes much taller
than their code. Prints one problem per line; silence means it's fine.
"""
import base64, concurrent.futures, glob, html, json, os, re, shutil, subprocess, sys, tempfile
sys.dont_write_bytecode = True
from common import find_browser

TALL_NOTE_PX = 240
FAILS = {"broken-link", "overflow", "misaligned", "mermaid-failed", "markdown", "orphan-note", "no-note",
         "empty-chapter", "page-error"}

MEASURE = r"""<script>(() => {
  function report() {
    const issues = [];
    const add = (kind, where, detail) => issues.push({kind, where: where || "", detail: detail || ""});
    const root = document.documentElement;
    if (root.scrollWidth > root.clientWidth + 1) add("overflow", "", `page is ${root.scrollWidth - root.clientWidth}px too wide`);
    const main = document.querySelector("main");
    const mainRight = main.getBoundingClientRect().right;
    main.querySelectorAll("section.file, .prose > *").forEach(el => {
      if (el.getBoundingClientRect().right > mainRight + 1) add("overflow", el.id, `<${el.tagName.toLowerCase()}> runs past the page`);
    });
    document.querySelectorAll("nav.side a").forEach(link => {
      if (link.scrollWidth > link.clientWidth + 1) add("overflow", "", `sidebar link is cut off: ${link.textContent.trim().slice(0, 60)}`);
    });
    document.querySelectorAll(".seg").forEach(seg => {
      const code = seg.querySelector(".seg-code");
      const note = seg.querySelector(".note");
      const rows = code.querySelectorAll(".row");
      const anchor = code.querySelector(".row[id]")?.id || note?.id || "";
      const realNote = note && !note.classList.contains("empty");
      if (!rows.length && realNote && !seg.closest("section.file").querySelector(".seg-gap:only-of-type")) add("orphan-note", note.id, "note has no code beside it");
      const noteOptional = seg.closest("section.file").matches(".generated, :has(.status.s-D)");
      if (rows.length && !realNote && !noteOptional && code.querySelector(".row.add, .row.del")) add("no-note", anchor, "changed code has no note");
      if (rows.length && realNote) {
        if (Math.abs(note.getBoundingClientRect().top - code.getBoundingClientRect().top) > 2) add("misaligned", anchor, "note doesn't start level with its code");
        // The code column stretches to the note's height, so measure its rows.
        const rowsHeight = rows[rows.length - 1].getBoundingClientRect().bottom - rows[0].getBoundingClientRect().top;
        const blank = note.offsetHeight - rowsHeight;
        if (blank > %d) add("tall-note", anchor, `note is ${Math.round(blank)}px taller than its code`);
      }
      code.querySelectorAll(".code").forEach(el => {
        if (el.scrollWidth > el.clientWidth + 1) add("overflow", el.closest(".row").id, "code line overflows");
      });
    });
    document.querySelectorAll("pre.mermaid").forEach(el => {
      if (el.classList.contains("offline")) add("mermaid-offline", "", "diagrams couldn't load, so they're unchecked");
      else if (el.classList.contains("failed")) add("mermaid-failed", "", `${el.dataset.error || "diagram failed"}`.slice(0, 160));
      else if (!el.querySelector("svg")) add("mermaid-failed", "", "diagram didn't render");
    });
    const walker = document.createTreeWalker(main, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const parent = node.parentElement;
      if (parent.closest("code, pre, svg, .seg-code, figure")) continue;
      if (/\*\*|`|\]\(/.test(node.textContent)) add("markdown", parent.closest("[id]")?.id, `unrendered Markdown: ${node.textContent.trim().slice(0, 80)}`);
    }
    if (document.querySelector("h1 .num") && !document.querySelector("section.file, table.files, ol.review-list") && !document.querySelector(".prose")?.textContent.trim())
      add("empty-chapter", "", "chapter has no text and no code");
    const meta = document.createElement("meta");
    meta.id = "__report";
    meta.content = btoa(unescape(encodeURIComponent(JSON.stringify(issues))));
    document.head.appendChild(meta);
  }
  (function wait() {
    if (document.documentElement.dataset.mermaid) report();
    else setTimeout(wait, 50);
  })();
})()</script></body>""" % TALL_NOTE_PX


def check_links(site):
    pages = {os.path.basename(path): open(path).read() for path in glob.glob(os.path.join(site, "*.html"))}
    ids = {name: set(re.findall(r'id="([^"]+)"', text)) for name, text in pages.items()}
    issues = []
    for name, text in pages.items():
        for href in re.findall(r'href="([^"]+)"', text):
            href = html.unescape(href)
            if href.startswith(("http://", "https://", "mailto:")) or href == "style.css":
                continue
            page, _, anchor = href.partition("#")
            target = page or name
            if target not in pages or (anchor and anchor not in ids[target]):
                issues.append((name, {"kind": "broken-link", "where": "", "detail": href}))
    return issues


def measure(browser, site, name):
    source = open(os.path.join(site, name)).read()
    temp_page = os.path.join(site, f"_check_{name}")
    profile = tempfile.mkdtemp(prefix="diff-review-profile-")
    try:
        with open(temp_page, "w") as f:
            f.write(source.replace("</body>", MEASURE))
        result = subprocess.run(
            [browser, "--headless=new", "--disable-gpu", f"--user-data-dir={profile}", "--window-size=1500,1200",
             "--virtual-time-budget=30000", "--dump-dom", f"file://{temp_page}"],
            capture_output=True, text=True, errors="replace", timeout=240)
    except subprocess.TimeoutExpired:
        return [(name, {"kind": "page-error", "where": "", "detail": "timed out"})]
    finally:
        if os.path.exists(temp_page):
            os.remove(temp_page)
        shutil.rmtree(profile, ignore_errors=True)
    match = re.search(r'<meta id="__report" content="([^"]*)"', result.stdout)
    if not match:
        return [(name, {"kind": "page-error", "where": "", "detail": "the page never finished loading"})]
    return [(name, issue) for issue in json.loads(base64.b64decode(match.group(1)).decode())]


def main():
    site = os.path.join(os.path.abspath(sys.argv[1]), "site")
    if not os.path.isdir(site):
        sys.exit(f"{site} doesn't exist. Run build.py first.")
    names = sorted(os.path.basename(path) for path in glob.glob(os.path.join(site, "*.html")))
    issues = check_links(site)
    browser = find_browser()
    if browser:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            for result in pool.map(lambda name: measure(browser, site, name), names):
                issues.extend(result)
    else:
        print("WARN no Chromium or Chrome found, so only links were checked")

    by_kind = {}
    for page, issue in issues:
        by_kind.setdefault(issue["kind"], []).append((page, issue))
    fails = warns = 0
    for kind, found in sorted(by_kind.items(), key=lambda item: (item[0] not in FAILS, item[0])):
        level = "FAIL" if kind in FAILS else "WARN"
        fails, warns = (fails + len(found), warns) if kind in FAILS else (fails, warns + len(found))
        print(f"{level} {kind}: {len(found)}")
        for page, issue in found[:8]:
            where = f"#{issue['where']}" if issue["where"] else ""
            print(f"  {page}{where}  {issue['detail']}")
        if len(found) > 8:
            print(f"  ... and {len(found) - 8} more")
    print(f"site check: {len(names)} pages, {fails} failure(s), {warns} warning(s)")
    sys.exit(1 if fails else 0)


main()
