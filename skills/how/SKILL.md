---
name: how
description: Explain how a codebase or subsystem works, including its architecture, execution flow and module boundaries. Use before changing unfamiliar code or answering where a responsibility belongs. Use why for historical motivation.
disable-model-invocation: true
---

# How

Explore the codebase and explain it to an engineer unfamiliar with the area.
They should understand the architecture well enough to work in it confidently.
Leave the project and user data unchanged. First [check what constrains the work](../principle-project-constraints/SKILL.md).

## Use the system

When you can do so safely, [try the closest existing workflow](../verify-behavior/SKILL.md).
How do people start, finish and recover when something goes wrong? For a library
or service, make a representative call through its public interface. Notice what
already works and what a change must preserve.

## Connect the behavior to the code

Use what you observed to choose what to read. If you couldn't run the system,
start with its documentation and relevant entry points.
Follow a representative action through the components that perform it. Read the
important definitions and their callers, not just search matches. Explain which
component is responsible for each part, how data moves between them, and what
constraints shape the interaction.

Look beyond the way today's caller uses an operation. What other inputs does
it accept? Which guarantees belong to the operation and which depend on the
caller? Use what you find to decide what to try next.

Keep the investigation proportionate to the question. If its scope is ambiguous,
state your interpretation and proceed. Use other agents only when allowed and
when an independent investigation would help; delegation is not required.

Present a connected explanation with source links and line anchors. Use focused
code excerpts or diagrams where they make the mechanism clearer. Distinguish facts
from inference and state what you could not establish. Use [why](../why/SKILL.md)
when the question is about the reasons behind the design.
