---
name: plan-feature
description: Develop an architectural proposal for a feature. Understand the codebase, compare two designs, investigate uncertainties, and explain the recommended solution. Use before implementation or when revising a proposed architecture.
disable-model-invocation: true
---

# Plan a feature

Produce an architectural proposal that explains the solution and why it fits.
Give the engineer a sound place to start and explain what building it should teach them.
Read the linked skills when using them; their names alone are not instructions.

## 1. Understand the codebase

Use [how](../how/SKILL.md) to understand the relevant codebase before proposing
changes. Do not assume knowledge from an earlier session. Reuse research only
after checking that it still describes the current code.

## 2. Understand the problem

Preserve the original requirements and clarifications separately from your interpretation. [Check the project constraints](../principle-project-constraints/SKILL.md) against project sources. Explain the intended result,
what must keep working, and what is out of scope. Separate requirements from your
assumptions and proposed mechanisms. A test or workaround is not a requirement.

Use [teach](../teach/SKILL.md) when discussing the code and design choices with
the user. When the evidence points to a good answer, choose it and explain why.
Ask only when the answer would materially change the outcome and guessing would
be costly or unsafe. Bring a recommendation.

## 3. Design it twice

Use [architect](../architect/SKILL.md) to develop two genuinely different designs
and recommend one. For consequential assumptions about effects elsewhere in the
system, use [blast-radius](../blast-radius/SKILL.md).

## 4. Challenge costly decisions

If a wrong assumption would force a redesign or put user data at risk, the lead
agent may spend one authorized review on [challenge-design](../challenge-design/SKILL.md).
Skip it for routine work. [Record the launch](../iterative-implementation/references/slice-review.md)
separately from the four implementation rounds. Use a fresh session, preferably a different model.

Give the challenger the original request, constraints and source revision first.
Ask them to trace the existing behavior before you send the draft and experiment
results. Don't send your preferred verdict or other reviews.

Back in the original session, use [taking-feedback](../taking-feedback/SKILL.md)
to investigate objections, not to start repairs. Revise the draft where warranted
and explain which decisions changed or held up. Run the same [scope check](../taking-feedback/references/decision.md#check-what-justifies-an-addition)
on any new exception or test. You decide; no approval round.

## 5. Write the proposal

Follow [the document guide](references/planning.md) and
[technical-writing](../technical-writing/SKILL.md). Every proposal must be readable
without the investigation chat. Present the proposed design before discussing
alternatives, and include an implementation outline of horizontal slices.

When planning with a human, use [explain-site](../explain-site/SKILL.md) to present
the final design for review. Show the proposed types, interfaces, signatures and
caller examples beside their explanations. Hand over the checked HTML page.

Improve an existing draft in place. Preserve an accepted proposal; describe any
necessary revisions separately. Identify decisions that still prevent implementation.
Stop at the proposal.
