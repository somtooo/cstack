---
name: explain-site
description: Turn "explain this" into one beautiful, self-contained HTML page that explains code, a design, a change, a review, a system or an idea to a smart beginner in plain, simple English, adding code snippets, before/after comparisons, diagrams or animations only where they help the reader understand. Use when the request calls for an HTML explanation.
disable-model-invocation: true
metadata:
  opencode/autoinvoke: false
---

# Explain site

The user asks you to explain something. You write the **content only**, in a short Markdown-like file. A script turns that file into a finished page and checks it. The script handles the layout, design, sidebar, numbering, HTML escaping and screenshots. It also copies existing code snippets straight from files or git revisions, so you do not retype them. Proposed code can be written as a clearly labelled sketch. Spend your effort on understanding the subject and writing clearly.

The reader is an engineer who is a beginner in this subject. They may not know the language, the framework or the codebase, but they do understand good design and clear reasoning. Never talk down to them, and never assume knowledge they don't have.

`<skill>` below means this skill's folder.

## 1. Understand and gather

- Work out the **subject** (files, a commit, a diff, earlier discussion in the chat, documents or a URL) and the **reader's goal** (to understand, to decide, to review or to learn). Only ask a question if the subject is truly unclear.
- Read the real material. For existing code, note the file path and the line numbers of each snippet you'll show. The script copies those lines for you. Label proposed code as a sketch and say whether it was compiled or exercised. If you claim behaviour you could cheaply confirm by running a test or a command, run it, and say on the page whether you did. Do not present invented code as existing source or fabricate numbers or results.
- When you compare options or opinions, present each one fairly. Then give your own recommendation and say why.

## 2. Write the source file

Before writing, read [references/writing.md](references/writing.md). Its rules are the most important part of this skill. Then read [assets/example.md](assets/example.md). It is the format reference and demonstrates every feature. Write `<out-folder>/page.md`. The default `<out-folder>` is `<cwd>/<short-topic>-explained/`, unless the user gave a path.

The story usually runs like this:
1. An `intro:` section with the big picture: one concrete example.
2. An `intro:` section with the words the page uses, as a table.
3. One numbered section for each idea, problem or step. Each section builds on the one before.
4. `end:` sections with a summary, any decisions left for the reader, and what is known and what isn't.

Add a visual only when the reader will understand better with it than without it. "It looks nicer" is not a reason. Good prose with no diagrams beats a page full of decoration. Show code when the point is what the code does. Draw a diagram when the point is how things connect. Use `steps` only when the order of events is the point and a paragraph can't make it clear; most pages need none. Use `compare` only to compare two versions of the same code.

Syntax at a glance (the full version is in the example):

| Write | You get |
| --- | --- |
| Front matter: `title`, `nav_title`, `subtitle`, `lede`, `footer`, `section_label`, `rev`, `root` | The page heading and sidebar. `rev` is the default git revision for `src=`. |
| `## Title`, `## intro: Title`, `## end: Title`, `... \|\| Nav name {#id}` | A card. Numbered by default, or grouped under "Start here" or "Finish". |
| A `> ` line straight after a heading, then an optional `tags:` line | The section's summary and its tags. |
| ```` ```lang [before\|after] src=path:10-20,30-35 [rev=REV\|-] hl=12 "caption" ```` | A snippet copied from the file. `hl` uses the file's own line numbers. Leave the fence body empty. |
| ```` ```diff gitdiff=A..B:path ```` | The real diff of that file. |
| A plain fenced block with `hl=2` | Code you typed yourself. The script escapes it for you. |
| `::: flow [good\|bad] "Title"` | Boxes written as `good: Text \| small`, side by side with `A \|\| B`, joined by `-> label`, `->! label` or `~>` (a moving line), plus `caption:`. |
| `::: steps "Title"` | A step-through animation, from lines like `- Box \| small :: caption`. |
| `::: stack`, `::: mock`, `:::: columns` | Layers, window mockups ({sel=2 side=4 main=3}), and two diagrams side by side. |
| `::: options` | Cards from `@ a\|b\|c [chosen] Who \| Title`, then the body, then `= verdict`. |
| `::: compare` | Before/after tabs, made from the code fences inside. |
| `::: recommend`, `::: decision`, `::: warn`, `::: note`, with an optional `"Label"` | Callouts. |
| `::: html` | Raw HTML, for example a custom SVG that uses `var(--ink)` and the other theme colours. |
| `[[term\|hover text]]`, `{yes\|Done}`, `{part\|..}`, `{no\|..}`, `{a\|Tag}`, `**bold**`, `*italic*`, `` `code` ``, `[link](url)`, tables, lists | Inline text and tables. |

## 3. Build and check

```sh
python3 -I <skill>/scripts/build.py <out-folder>/page.md <out-folder>/index.html --root <repo-or-folder-that-src-paths-are-relative-to>
```

The script prints a build error with the cause if the source file is wrong. Otherwise it writes the page and checks it. The check looks for anything loaded from the internet, broken links, sideways overflow on a phone, and whether the page's script ran. It then prints the paths of full-page desktop and phone screenshots. **Look at both screenshots**, fix anything that looks wrong in `page.md`, and build again. Never edit `index.html` by hand.

Then reread your prose against the writing rules. Look especially for terms you haven't explained, sentence fragments, and paragraphs that don't connect to the one before.

## 4. Hand it over

Give the **full absolute path** to `index.html`. Add two or three sentences on what the page covers and anything you couldn't confirm. Don't repeat the page's content in the chat.
