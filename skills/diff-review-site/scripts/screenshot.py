"""Screenshots a built page, for checking how it looks.

    python3 screenshot.py <page.html> <anchor> <out.png> [height]

<anchor> is a line anchor such as f03-L120 (file 3, new line 120). The shot
starts at that block, with everything above it removed, because headless
Chromium draws a blank frame for a page scrolled to an anchor. Use `top` to
shoot the page from its start, with its text and diagrams.
"""
import os, subprocess, sys, tempfile
sys.dont_write_bytecode = True
from common import find_browser

page, anchor, out = sys.argv[1:4]
height = sys.argv[4] if len(sys.argv) > 4 else "1400"
browser = find_browser()
if not browser:
    sys.exit("No Chromium or Chrome found.")
source = open(page).read()
if anchor != "top" and f'id="{anchor}"' not in source:
    folder = os.path.dirname(os.path.abspath(page))
    pages = [name for name in sorted(os.listdir(folder))
             if name.endswith(".html") and f'id="{anchor}"' in open(os.path.join(folder, name)).read()]
    hint = f"It's on {os.path.join(folder, pages[0])}." if pages else "No page has it."
    sys.exit(f"{os.path.basename(page)} has no anchor {anchor}. {hint}")
trim = """<script>(() => {
const target = document.getElementById('%s');
const seg = target.closest('.seg');
const file = seg.closest('section.file');
for (const child of [...seg.parentElement.children]) { if (child === seg) break; child.remove(); }
document.querySelectorAll('section.file').forEach(other => { if (other !== file && (other.compareDocumentPosition(file) & Node.DOCUMENT_POSITION_FOLLOWING)) other.remove(); });
document.querySelector('main .prose')?.remove();
document.querySelectorAll('main > h1, main > .pager').forEach(element => element.remove());
file.querySelector('.file-intro')?.remove();
})()</script></body>""" % anchor
copy = os.path.join(os.path.dirname(os.path.abspath(page)), "_shot.html")
if os.path.exists(out):
    os.remove(out)
try:
    with open(copy, "w") as f:
        f.write(source if anchor == "top" else source.replace("</body>", trim))
    with tempfile.TemporaryDirectory(prefix="diff-review-profile-") as profile:
        result = subprocess.run(
            [browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--virtual-time-budget=8000",
             f"--user-data-dir={profile}", f"--window-size=1700,{height}", f"--screenshot={out}", f"file://{copy}"],
            capture_output=True, text=True, errors="replace")
finally:
    if os.path.exists(copy):
        os.remove(copy)
if not os.path.exists(out):
    sys.exit(f"Chromium wrote no screenshot (exit {result.returncode}): {result.stderr[-400:]}")
print(out)
