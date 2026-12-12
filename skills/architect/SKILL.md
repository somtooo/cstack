---
name: architect
description: Develop two architectural designs, investigate the assumptions that could make them fail, and recommend a solution based on the evidence. Use when planning a feature or reconsidering a design.
disable-model-invocation: true
---

# Architect

Understand the requirements and affected systems before designing the change.
Use [how](../how/SKILL.md) if that understanding is missing.

## 1. Develop two designs

[Challenge the premise](../principle-attack-the-premise/SKILL.md) behind the proposed
change. What does the requirement actually demand beyond existing behavior?

Develop two genuinely different solutions. For each, show code sketches of the
proposed types, interfaces and function signatures, plus a short example of how
existing code would use them. Explain the module boundaries and how the design
meets the requirements. Label sketches as proposed code, not implemented behavior.
Different names for the same structure do not count as different designs.
Do not assume the current structure must survive.

## 2. Find what could make them fail

For each design, identify the assumptions that would make it unworkable if false.
Choose the hardest realistic scenario it must support and follow it through the
proposed operations. Read and cite the relevant definitions and callers. A function's
name or signature does not establish what it does or whether it can be used here.

## 3. Investigate before choosing

When an important choice depends on behavior that reading the source cannot settle,
run a focused check against real code or a small prototype. Use
[Exhaust the design space](../principle-exhaust-the-design-space/SKILL.md) when
comparing prototypes would help. State the question and the observation that would
support or contradict the design before running the check.

Exercise the proposed mechanism under the conditions the claim depends on. For a
user-facing claim, [verify the behavior](../verify-behavior/SKILL.md). Do not add tests merely to complete a checklist
or invent a runtime failure to justify a structural choice.

Keep the check code, command, output and source revision. Explain what each result
establishes and what remains unknown. Keep prototypes isolated from production code.

## 4. Revise and recommend

Compare the designs using the [design principles](../design-review/references/design-principles.md).
For any proposed exception or extra test scenario, [check its support](../taking-feedback/references/decision.md#check-what-justifies-an-addition)
with `decision.py scope`. Include cases added after feedback. If the only reason
is that a test can create the situation, drop it.
Take the strongest counterexample you found against your preferred design and
walk through it again. If it still breaks a requirement, revise the design or
reject it, even if the user could work around the problem.

Recommend one design and explain what you give up by choosing it. Distinguish
what the source shows from what you observed in an experiment. If an essential
assumption remains unverified, mark the proposal as provisional and explain
what would settle it.

## Supporting principles

Use these where they help answer the design question:

- [Redesign from first principles](../principle-redesign-from-first-principles/SKILL.md):
  consider what you would build if the requirement had existed from the start.
- [Foundational thinking](../principle-foundational-thinking/SKILL.md) and
  [Model the domain](../principle-model-the-domain/SKILL.md): choose the data
  structures and types before filling in the logic.
- [Minimize reader load](../principle-minimize-reader-load/SKILL.md): make the
  design easier to understand, not merely more divided into functions.
- [Subtract before you add](../principle-subtract-before-you-add/SKILL.md): look
  for code you can remove or reuse before adding a mechanism.


Do not add reviewers or competing implementation agents by default. Follow the
user's permissions and budget.
