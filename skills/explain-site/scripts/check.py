#!/usr/bin/env python3
"""Check an explain-site page and take screenshots of it.

Usage: python3 -I check.py <path/to/index.html> [--shots <dir>]

Checks that the page is self-contained, that every sidebar link has a target, and that
code blocks are HTML-escaped. Then it loads
the page in headless Chromium, confirms the scripts ran, and saves a desktop and a phone
screenshot for you to look at. Exits 1 if any check fails.
"""

import argparse
import html as html_lib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path



def find_browser():
    for name in ["chromium", "google-chrome-stable", "google-chrome", "brave", "chromium-browser"]:
        path = shutil.which(name)
        if path:
            return path
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("page")
    parser.add_argument("--shots", default=None, help="folder for screenshots (default: ~/.cache/explain-site/shots/<page folder>)")
    args = parser.parse_args()

    page = Path(args.page).resolve()
    html = page.read_text(encoding="utf-8")
    problems = []

    for pattern in [r'<script[^>]+src=["\']https?:', r'<link[^>]+href=["\']https?:', r"@import\s+url\(\s*['\"]?https?:", r'<img[^>]+src=["\']https?:']:
        if re.search(pattern, html, re.I):
            problems.append(f"loads something from the internet ({pattern}); the page must work offline")

    ids = set(re.findall(r'\bid="([^"]+)"', html))
    for target in re.findall(r'<a[^>]+href="#([^"]+)"', html):
        if target not in ids:
            problems.append(f'link to "#{target}" has no element with that id')

    for block in re.findall(r"<pre[^>]*>\s*<code[^>]*>(.*?)</code>\s*</pre>", html, re.S):
        stray = re.search(r"<(?!/?span\b)[A-Za-z/!]", block)
        if stray:
            snippet = block[max(0, stray.start() - 30): stray.start() + 30].replace("\n", " ")
            problems.append(f"unescaped '<' inside a code block (write &lt;): ...{snippet}...")

    browser = find_browser()
    if not browser:
        problems.append("no Chromium-family browser found, so the page was not rendered")
    else:
        shots = Path(args.shots) if args.shots else Path.home() / ".cache" / "explain-site" / "shots" / page.parent.name
        shots.mkdir(parents=True, exist_ok=True)
        # A hidden copy of the page reports its own height, so each screenshot shows the whole page.
        probe = page.parent / ".explain-site-probe.html"
        probe_script = ("<script>addEventListener('load',()=>setTimeout(()=>{document.title=JSON.stringify({"
                        "height:document.documentElement.scrollHeight,"
                        "overflow:document.documentElement.scrollWidth>innerWidth+1,"
                        "highlighted:!!document.querySelector('.ln')})},300))</script>")
        probe.write_text(html.replace("</body>", probe_script + "</body>"), encoding="utf-8")
        try:
            for name, width in [("desktop", 1440), ("phone", 420)]:
                dom = subprocess.run(
                    [browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--window-size={width},900",
                     "--virtual-time-budget=3000", "--dump-dom", probe.as_uri()],
                    capture_output=True, text=True, timeout=90,
                ).stdout
                found = re.search(r"<title>(\{.*?\})</title>", dom)
                if not found:
                    problems.append(f"{name}: the page did not finish loading in the browser")
                    continue
                facts = json.loads(html_lib.unescape(found.group(1)))
                if "<pre" in html and not facts["highlighted"]:
                    problems.append("the page's script did not run (code was not highlighted); check the browser console")
                if facts["overflow"]:
                    problems.append(f"{name}: the page is wider than the screen, so something overflows sideways")
                height = min(int(facts["height"]) + 40, 16000)
                out = shots / f"{name}.png"
                subprocess.run(
                    [browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--window-size={width},{height}",
                     "--virtual-time-budget=3000", f"--screenshot={out}", page.as_uri()],
                    capture_output=True, timeout=90,
                )
                print(f"screenshot ({name}, full page): {out}" if out.exists() else f"screenshot failed: {name}")
        finally:
            probe.unlink(missing_ok=True)

    words = len(re.sub(r"<[^>]+>", " ", re.sub(r"<(style|script)\b.*?</\1>", " ", html, flags=re.S)).split())
    print(f"page: {page}")
    print(f"about {words} words, about {round(words / 230)} minutes to read")
    if problems:
        print("\nProblems:")
        for problem in problems:
            print(f"- {problem}")
        sys.exit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
