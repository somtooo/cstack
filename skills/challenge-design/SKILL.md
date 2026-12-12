---
name: challenge-design
description: Independently challenge an architectural proposal before implementation. Find where its decisions could fail and check whether the evidence supports them.
disable-model-invocation: true
---

# Challenge a design

Read the requirements first. Use [how](../how/SKILL.md) to understand the existing
system before reading the proposal. Then treat the proposal's decisions as claims
to investigate, not instructions to follow.

## What would have to be true?

Identify the assumptions behind the important decisions. Start with the ones that
would be most expensive to discover were wrong after implementation. Use the
[design principles](../design-review/references/design-principles.md) to help
spot responsibilities the proposal leaves to someone else.

## Try to disprove them

Try removing each proposed exception. Can you show a supported action or contract
that would break? Check the author's citations against the actual preconditions.
Apply the same standard to your own counterexamples.

Find realistic circumstances in which the design could fail. Follow them through
existing callers and the proposed interfaces. Check whether the author's evidence
actually settles the question. Run a small experiment where it would help.
Consider whether a rejected alternative avoided the problem at a lower cost.

## Report what you found

For each consequential objection, name the decision, show the counterexample and
explain why it matters to the requirements. Cite the source or experiment. Say
what would resolve the objection. Distinguish a demonstrated problem from a risk
that still needs checking.

If a decision survives a serious challenge, say so. Don't invent objections or
rewrite the proposal.
