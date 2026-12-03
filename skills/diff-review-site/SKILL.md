---
name: diff-review-site
description: Build a static HTML site that explains a large code change, with the diff on the left and plain-English notes on the right, level with each block of code. Chapters walk the change from the top down, in the order the program runs. Use when someone wants to understand or review a big diff, branch, commit range, pull request or patch in depth, asks for an explained or annotated diff, a side-by-side code walkthrough, or "explain this PR block by block".
---

# Diff review site

This skill turns a code change into a small website for reading it closely. Each page is one chapter of the story. A chapter opens with a few paragraphs and maybe a diagram. Then comes the code that chapter is about, as a diff, with a note beside every block that says what it does and why. The reader never has to scroll away from the code to find its explanation.

A good site does four things:

- **It tells a story.** Chapters follow the order the program runs: startup or the entry point, then the main path, then each feature. Files aren't simply listed alphabetically.
- **It explains every block, not every file.** Functions, branches, loops and early returns each get their own note. In a long function, the `if` and the `else` get separate notes.
- **It shows the surroundings.** Each change keeps up to 15 untouched lines on either side, so the reader sees where it fits.
- **It leaves nothing out.** The build checks that every line of the diff lands on exactly one page.

You do this alone, without subagents. Your job is the judgment: understanding the code, planning the story and writing the explanations. The scripts do everything else, so don't redo their work by hand. `<skill>` below means this skill's folder.

## 1. Prepare

```sh
python3 <skill>/scripts/prepare.py <what> --repo <repo>
```

`<what>` is a branch, a commit, a range like `A..B`, `pr:123`, `patch:FILE` or `uncommitted`. The script pins the change to exact commits, so it stays fixed even if the branch moves. It prints the range it chose, the work folder, what it wrote to the repository and the notes batches. Check that the range is the one you meant. If a branch was compared with the wrong main line, run it again with `--target <ref>`.

The work folder defaults to `<repo>/.diff-review/<name>/`, which git ignores through one line in `info/exclude`. If someone else is working in the repository, or the user wants it elsewhere, pass `--work <dir>` with a folder outside the repository, and nothing in it is touched. (`pr:` also fetches a ref, and `patch:` stores a commit object.)

The folder now holds:

- `site.json`: the config you fill in.
- `outline.txt`: every changed file's functions, with line numbers and sizes.
- `diffs/`: one numbered diff per file.
- `briefs/`: a checklist for each batch of notes.

## 2. Read the change and plan the chapters

Start with `outline.txt`. It tells you what to read and saves you from opening whole files. Read the code from the entry points along the main path, using the diffs in `diffs/`. Find the one or two central ideas the rest depends on.

Then fill in `site.json`:

- **`title`** and **`overview`**: what the change is and why it exists, ideally with one mermaid diagram of how the pieces connect.
- **`chapters`**: a list of `{"title", "intro"}`, usually 3 to 20 depending on size. Each chapter answers one question a reader would ask, such as "What happens at startup?" or "What changed in shared code?". If a title needs a comma or an "and" to cover its content, it's probably two chapters. Write each intro now, in two to six paragraphs in the plain style that section 3 describes. Name the key functions and link to them with `[name](code:path#L120)`, and link to other chapters with `[text](chapter:3)`. Add a mermaid diagram when there's a flow, a sequence or a set of states to show.
- **`files`**: maps each path to `[first_new_line, chapter_number]` pairs, numbering chapters from 1. Each part runs until the next one starts, and a file's first part starts at line 1. Most files go whole into one chapter. Split a large file when its code belongs to different chapters, cutting at the start of a hunk, which `outline.txt` lists. Inside one long function, that's the only clean place to cut.

```json
"files": {
  "src/connection.rs": [[1, 4], [479, 9], [615, 7]],
  "src/client.rs": [[1, 3]]
}
```

The build adds two chapters at the end: Review notes, and Every changed file.

## 3. Write the notes

Notes are the heart of the site. Write all of them yourself. **Don't start subagents or helper agents for any part of this skill**, however large the change: one agent builds the whole site.

`prepare.py` splits the notes work into batches, so a large change comes in manageable pieces. `briefs/` has one checklist per batch. Work through them in order, `b01` first. Finish and check each batch before starting the next, so your notes stay consistent and the story builds as you go.

The reader sees a diff on the left and your notes on the right. Each note sits beside the block of code it explains, and stays in view while that block scrolls past. The reader can program, but may find this language hard to read. They want to understand the code and decide whether it's correct and well designed.

### Input

The numbered diffs are in `<work>/diffs/`. Each line reads:

```
old-line new-line marker code
```

`+` means added, `-` means removed, and a blank marker means untouched context. The brief says how to read more of a file when the diff doesn't show enough.

### Output

Write one JSON file per batch in `<work>/notes/`:

```json
{
  "files": {
    "src/service.rs": {
      "intro": "Two to four sentences: what this file is for and how to read it.",
      "notes": [
        {"line": 1, "text": "What the imports bring in."},
        {"line": 7, "text": "..."},
        {"line": 52, "kind": "review", "text": "A concern the reviewer should check."}
      ]
    }
  }
}
```

- `line` is a line number in the new file (the second column). A note covers that line and everything after it, up to the next note. It never carries past a stretch of skipped lines, so **each hunk (run of shown lines) needs its own note**, at or before its first change. The untouched lines just before a change appear beside that change's note automatically, so don't write notes only to cover them.
- To start a note at removed lines, use the new line number of the first line after them.
- Use only lines that appear in the numbered diff.
- Keep notes in ascending order, with no repeats.
- Set `"kind": "review"` only for a real concern, such as a likely bug, a race, a swallowed error, a misleading comment, dead code, or a design smell. Say what is wrong and what to check. Don't invent problems.
- To link to code, write `[name](code:path#L120)`. To link to a chapter, write `[text](chapter:3)`.
- A deleted file has no new lines, so give it an intro and no notes.

Each batch's brief gives the command that checks its notes. Run it before you move on, and fix everything it reports.

### Where notes go

- Put a note at every type, trait, impl block, class and function.
- In a function longer than about 25 lines, add a note at each important block: each branch of an `if`/`else`, each `match` or `switch` (say what each arm handles), each loop, early return, spawned task, and lock or borrow scope.
- Never leave more than about 40 changed lines without a note. The checker warns at 40.
- Use `hunks` in `<work>/outline.txt` to see where each change is, by new line number.
- In a modified file, put a note at every change. Say what was there before and what changed, and describe the untouched code only as much as the change needs.
- Give each test a note saying what it proves. A group of tiny related tests can share one, and a test longer than about 40 lines gets a note per stage.
- Give imports one short note.

### How to write

- Write plain, fluent English, in short sentences with one idea each. The sentences should flow into each other, as a person would explain things across a desk.
- Start with what the block does, then say why it's written that way.
- Explain the intent, the edge case and the reason. Don't read the code back word for word.
- Explain language features the first time they matter. In Rust, that means things like `Rc` and `RefCell`, `Weak` and `upgrade`, `?`, `Option` and `Result` helpers, `async move`, and borrow scopes. Other languages have their own equivalents, such as Go's `defer`, Python's decorators, or TypeScript's narrowing.
- Explain jargon the first time you use it.
- Leave out filler and praise.
- Keep notes short. Most should be one to five sentences. A key block can take up to about 120 words. A note much taller than its code looks wrong on the page.
- Use Markdown sparingly: `code` for names, **bold** rarely, lists with `- `, and a blank line (`\n\n` in JSON) between paragraphs.
- Use they/them for any person.

## 4. Build and check

```sh
python3 <skill>/scripts/build.py <work>
python3 <skill>/scripts/check_site.py <work>
```

The build installs its syntax highlighter on first use, in its own environment under `~/.cache/diff-review-site/`, so that first run needs network access. It stops if a file has no chapter, if a note is invalid, or if any diff line would appear other than exactly once. It also warns about thin chapter intros, chapters that show no code, huge unsplit parts, unresolved links, no review notes and a branch that has moved on, and writes every review note to `<work>/review-summary.md`.

`check_site.py` loads each page in headless Chromium and measures it. It reports broken links, notes out of line with their code, overflow, failed diagrams, unrendered Markdown, notes much taller than their code, and changed code with no note. Fix every failure and rebuild. Fix warnings too, unless you have a good reason not to.

Measurements can't judge how a page reads, so finish by looking at one screenshot of a modified file:

```sh
python3 <skill>/scripts/screenshot.py <work>/site/<chapter-page>.html <anchor> /tmp/shot.png
```

The build prints a ready-made command for this. Anchors look like `f03-L120`, meaning file 3, new line 120. The screenshot starts at that block and leaves out everything above it. To see a page's text and diagrams instead, use `top` as the anchor. Take more only when you need to see something. Check that each note really explains the code beside it, which no script can judge.

## 5. Hand it over

Tell the user:

- **Where it is:** the `file://` path to `index.html`.
- **What's in it:** the build's counts of chapters, files, notes and review notes, the commits it's pinned to, and that every diff line is covered. If the build warned that the branch has moved, say so.
- **What to check first:** read `review-summary.md`, and give the concerns most worth their time, one line each. Say plainly that these are concerns, not confirmed bugs, and that you changed no code.
- **What it needs:** diagrams load mermaid from a CDN, so they need internet. Without it, the diagram source shows instead.

## Things that go wrong

- **The code changes after the notes are written.** Notes use line numbers from the pinned commit. To update, run `prepare.py` again, then fix what `check_notes.py <work>` reports. Your `site.json` edits are kept.
- **Wordy notes.** A note taller than its code block pushes the layout apart. Cut it down.
- **Made-up concerns.** A review note must point at something real in the code. A wrong review note costs the reader more time than a missing one.
