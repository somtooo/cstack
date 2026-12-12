---
title: How this page is built from a short source file
nav_title: Example page
subtitle: Every feature of the explain-site format
lede: This example shows every piece of syntax the build script understands. Each section is written the way a real page should read, so you can copy any part of it.
section_label: Section
footer: Built from assets/example.md with scripts/build.py.
---

## intro: The big picture || The big picture

> Front matter sets the title and the sidebar. Each `## ` heading becomes one card.

A heading that starts with `intro:` goes under "Start here" in the sidebar. A heading that starts with `end:` goes under "Finish". Every other heading is numbered. Text after ` || ` is a shorter name for the sidebar, and `{#some-id}` sets the link target.

::: mock
Before: the selected row is the second one {sel=2}
After: the selected row moved down {sel=3 main=2}
:::

## intro: Words used on this page {#words}

| Term | What it means |
|---|---|
| **Card** | One white box on the page. Each `## ` heading makes one. |
| **Directive** | A block that starts with `:::name` and ends with `:::`. It draws something richer than text. |

Inline extras: a [[hover term|A one-line explanation that shows on hover]], a pill {yes|Settled}, {part|Open} or {no|Missed}, a tag {a|Option A}, `inline code`, **bold**, *italic* and [a link](#words).

## Code comes straight from the source || Code snippets

> A code fence can pull exact lines from a file or a git revision, so snippets are never retyped.
tags: Applies to: {a|Files} {b|Git}

The build script turns a heading into an id with this function. The fence below names the file and the lines, and the script copies them. `hl=` uses the file's own line numbers.

```python src=scripts/build.py:30-32 hl=31
```

Two ranges are joined with a `...` line, and `before`/`after` colour the caption:

```python before src=scripts/build.py:26-27,30-32 "Two pieces of build.py"
```

Plain fences still work, and the script escapes `<` and `&` for you:

```rust after "Typed by hand" hl=2
fn first<'a>(items: &'a [String]) -> Option<&'a String> {
    items.first() // the line that matters
}
```

## Diagrams, only where they help || Diagrams

> Draw a diagram when the point is about shape: who owns what, or where data goes.

:::: columns
::: flow bad "Today"
Settings file | settings.json
-> copied later, by a callback
bad: A stale copy | read by everyone
->! and the copy can disagree with the file
:::
::: flow good "Recommended"
Settings file | settings.json
~>
good: One owner | always current
~>
Panels || Tabs || Pop-ups
:::
::::

::: stack "What a card is made of"
a: **3. Frame**, drawn last: the outline and the shadow.
good: **2. Surface**: the rounded card that holds the content.
b: **1. Backdrop**, drawn first: the background under the card.
caption: The order matters, so one function draws all three.
:::

Use a step-by-step diagram only when the order of events is the point:

::: steps "What happens after a save"
- The user saves | settings.json :: The user changes a setting and saves the file.
- The store reloads | one owner :: The settings store notices the change and reads the file again.
- good: Screens redraw | read the new value :: Every part of the screen reads the new value.
:::

## end: Options, recommendations and decisions || Options and decisions

::: options
@ a Option A | Copy the value
Keep a copy and update it after each change.
= Simple, but the copy is late.
@ b chosen Option B | Read the owner directly
Every reader asks the one owner.
= Always current. This is the one we pick.
@ c Option C | Pass it everywhere
Each caller passes the value down.
= Correct, but every caller must remember.
:::

::: compare
```rust before src=scripts/build.py:30-32 rev=- label="Before"
```
```rust after label="After"
let id = slugify(title);
```
:::

::: recommend
**Read the owner directly.** Nobody has to remember to update a copy.
:::

::: decision
Should the choice reset when the feature is turned off? I would keep it.
:::

::: warn "Careful"
A trap the reader would fall into without this warning.
:::

> A blockquote anywhere else becomes a quiet note.

::: html
<p>Raw HTML passes through unchanged, for example an inline <code>&lt;svg&gt;</code> diagram.</p>
:::
