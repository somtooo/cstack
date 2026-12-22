---
name: architect
description: Develop two architectural designs, investigate the assumptions that could make them fail, and recommend a solution based on the evidence. Use when planning a feature or reconsidering a design.
disable-model-invocation: true
---

# Architect

First [establish the project constraints](../principle-project-constraints/SKILL.md). Which decisions do they affect?
Use [how](../how/SKILL.md) if that understanding is missing.

When returning after implementation, start at the feature base, not the patch.
Read the original operations and their callers again. Bring the constraints,
observations and failed assumptions from the build. Set aside the first proposal
until you've worked out what you'd build now. A fresh design can replace the
whole feature or just one responsibility. Compare it with repairing what exists.
Write a new proposal; don't edit the old one or restart the review budget.

## 1. Establish what's missing

[Challenge the premise](../principle-attack-the-premise/SKILL.md) behind the proposed
change. What does the requirement actually demand beyond existing behavior?

[Start with the user's experience](../principle-experience-first/SKILL.md). Walk
through the actual interface. Which participant requests each effect, and what
can the others know? Separate what has to work from extra behavior your design
would introduce. Respect the project's stated maintenance constraints. For each
major responsibility, [find the closest existing operation](../principle-reuse-before-you-build/SKILL.md).
Trace a caller. Does the rule need to change, or just the conditions under which
it runs? Show the specific gap before proposing new machinery.

Spend the most time on the types and operations other code will depend on.
What must they guarantee so each caller doesn't have to enforce the same rule?
Try them from the callers that put the greatest strain on those guarantees.
Leave choices that are cheap to reverse to the engineer building the slice.

## 2. Design it twice

Start by seeing how far existing capabilities can take you. Compare that with a
genuinely different approach. Compare the strongest narrower design against
**the same outcomes**. If it misses one, investigate the smallest addition that
could close the gap. Don't use a partial fix as your competing design. For each
option show concrete pros and cons, who pays and which constraints matter.
Separate decisions that can change independently. If both designs assume the
same expensive step, try to disprove it before comparing them. Follow the same
action in the original system. Vary only the disputed decision in a trace or a
small experiment. A failure can establish a constraint without establishing
that either proposal is necessary. For both, show equally concrete sketches of the
proposed types, interfaces and function signatures, plus a short example of how
existing code would use them. [Read those calls together](../principle-name-by-responsibility/SKILL.md).
Explain the module boundaries and how the design
meets the requirements. Label sketches as proposed code, not implemented behavior.
Different names for the same structure do not count as different designs.
Do not assume the current structure must survive.

## 3. Find what could make them fail

For each design, identify the assumptions that would make it unworkable if false.
Choose the hardest realistic scenario it must support and follow it through the
proposed operations. Trace the call all the way back to its caller. At each step,
what does the caller still hold, and can the next operation reach it again? Cite
the definitions that make the call safe, not just its signature.

## 4. Investigate before choosing

When an important choice depends on behavior that reading the source cannot settle,
run a focused check against real code or a small prototype. Use
[Exhaust the design space](../principle-exhaust-the-design-space/SKILL.md) when
comparing prototypes would help. State the question and the observation that would
support or contradict the design before running the check.

Exercise the proposed mechanism under the conditions the claim depends on. For a
user-facing claim, [verify the behavior](../verify-behavior/SKILL.md). Do not add tests merely to
complete a checklist or invent a runtime failure to justify a structural choice.

Keep the check code, command, output and source revision. Explain what each result
establishes and what remains unknown. Keep prototypes isolated from production code.

## 5. Recommend a starting design

Compare the designs using the [design principles](../design-review/references/design-principles.md).
For any proposed exception or extra test scenario, [check its support](../taking-feedback/references/decision.md#check-what-justifies-an-addition)
with `decision.py scope`. Include cases added after feedback. If the only reason
is that a test can create the situation, drop it.

Take the strongest counterexample you found against your preferred design and
walk through it again. If it still breaks a requirement, revise the design or
reject it. A limitation shared by neighboring features is still a defect if it
breaks the promise you're making here.

[Check the comparison](../taking-feedback/references/decision.md#compare-designs-before-choosing)
with `decision.py compare` before recommending a design. Keep its descriptor with
the proposal for implementation. Recommend one design. Which limitation are you accepting, why does it fit
this system, and what would make you reconsider it? Distinguish
what the source shows from what you observed. Which uncertainties block safe
progress? Which can an early slice settle? For each, explain what result would
change your recommendation. Leave room for implementation to improve the design.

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
