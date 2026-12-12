# How to write the explanations

The reader is a smart engineer who doesn't know this codebase, this language or this field. They are reading in order to understand something well enough to make a decision about it. Write for that person.

## The rules

1. **Short, whole sentences.** One idea per sentence. Each sentence has a subject and a verb. Don't use notes, fragments, slash lists or arrows in prose ("cache → stale → rebuild").
2. **Say who does what.** Name the actor and the action. "The workspace copies the setting into the shared crate" is better than "setting propagation occurs via the shared crate".
3. **Explain every term the first time it appears.** Do it in the same sentence or the next one, and tie it to the example you are already using. If a term is used three or more times, also add it to the "Words used on this page" table. If a term isn't needed, drop it.
4. **Start from something concrete.** Open each section with what the user sees or what happens, then show the code, then give the general rule. Don't start with the abstraction.
5. **Connect paragraphs.** Each paragraph builds on the one before. When the topic changes, say why ("That copy causes four problems."). Never drop in a definition with no link to what came before.
6. **Show where it helps.** A claim about code should have the code beside it. Add a diagram, mockup or animation only when it makes the point clearer than a sentence can.
7. **Be honest about certainty.** Say "I tested this", "I read this but didn't run it", or "I don't know yet". Don't make things sound more certain than they are.
8. **Keep it short, but complete.** Cut repetition and throat-clearing. Don't cut the step that makes the reasoning follow. A section should usually fit in two or three screens.
9. **No robot voice.** Don't use labels instead of sentences ("Root cause:", "Impact:") as a way to avoid writing. Don't use filler ("It's worth noting that", "In order to", "leverage", "utilize", "robust", "seamless"). Don't overuse bold. Use bold to mark the one key phrase in a paragraph, not for decoration.
10. **Use the reader's words.** If the user asked "why does the panel go blank", the section is titled "Why the panel goes blank", not "Render invalidation lifecycle".

## Before and after

**Compressed:**
> Flag copied into global post-settings-observer; readers diverge, theme double-built.

**Clear:**
> The workspace copies the setting into a shared place after every settings change. Until that copy happens, the shared place still holds the old value. So for a moment, two parts of the program disagree about whether the feature is on, and the theme gets built twice: once wrongly and then again correctly.

**Unexplained jargon:**
> GPUI enforces a single hover style per element, so the helper can't compose with upstream.

**Explained:**
> The UI framework allows only one hover style per element. A hover style is the look an element takes when the mouse is over it. Many rows already set one in the original code, so a shared helper can't simply add its own on top.

**Abstract label:**
> Expansion policy leaks into consumers.

**Plain:**
> Too many callers have to understand how the panel decides to grow.

**Disconnected:**
> The panel keeps its share as the window resizes.
>
> "Flex weight" means a relative share, not pixels.

**Connected:**
> Suppose two panels should each take half the width. With 1,200 pixels, each gets 600. If the window shrinks to 800, each gets 400. The layout code stores that "half each" as a number called a flex weight. Giving both panels a weight of 1 keeps the split equal as the window changes size.

## Code snippets

- Show the smallest piece of code that proves the point, usually 3 to 20 lines. Pull it with `src=path:lines`; to skip lines in between, give two ranges and the script inserts `...` between them.
- The caption defaults to the file path. Replace it only when a plain description helps more.
- Point at the line that matters with `hl=`. If the reader needs a comment to understand a line, say it in the sentence before the snippet, because pulled code can't be annotated.
- "Before" code is always pulled from the source. "After" code may be a sketch you type by hand, and the page must say that it is a sketch.
- Say in a sentence what the snippet shows, before it or right after it.

## Diagrams and animation

Use a diagram when the point is about **shape**: who calls whom, what order things happen in, what is inside what, or where data travels. Use a mockup when the point is about **what the user sees**. Use a step-by-step animated diagram when the point is about **order over time**, so the reader can step through it at their own pace. If a sentence explains it just as well, don't draw it. Never use animation as decoration. Every diagram has a title or a caption that says what to notice.
