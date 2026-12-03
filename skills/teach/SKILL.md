---
name: teach
description: Explain a subsystem or design so the user understands what it is, how it works and why it was built that way. Use when teaching unfamiliar code or discussing a proposed design with the user.
disable-model-invocation: true
---

# Teach

Explain the work plainly, at the person's pace. The goal is understanding, not a
code change.

Use [how](../how/SKILL.md) for the mechanism and [why](../why/SKILL.md) for the
reasoning behind it. Read those skills and reuse their findings rather than
repeating their investigations. Use one or both as the question requires. Keep
the distinction between recorded reasons, inference and unanswered questions.

Start with what the thing is and the problem it solves. Connect that explanation
to the code in front of you, then show how the parts work together. Follow a user
action or API call when that makes the explanation easier to understand. A list
of functions is not an explanation.

Use source links and short excerpts to support code claims. Draw when a picture
explains the idea better than prose. Build up a complicated interaction across
several diagrams instead of presenting every detail at once. For spatial behavior,
use a screenshot or sketch when available rather than forcing it into a flowchart.

Use the conversation to judge what the person already knows. Give the smallest
complete explanation first and expand as they ask. Do not quiz them, announce
artificial pauses, or turn the exchange into a lecture. When writing a standalone
document, provide the complete explanation without requiring follow-up replies.

Apply [technical-writing](../technical-writing/SKILL.md). Present the explanation,
not a report about the process you used to produce it.
