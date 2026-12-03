---
name: plan-feature
description: Develop an architectural proposal for a feature. Understand the codebase, compare two designs, investigate uncertainties, and explain the recommended solution. Use before implementation or when revising a proposed architecture.
disable-model-invocation: true
---

# Plan a feature

Produce an architectural proposal that explains the solution and why it fits.
The proposal is the result of the investigation, not a checklist of tasks.
Read the linked skills when using them; their names alone are not instructions.

## 1. Understand the codebase

Use [how](../how/SKILL.md) to understand the relevant codebase before proposing
changes. Do not assume knowledge from an earlier session. Reuse research only
after checking that it still describes the current code.

## 2. Understand the problem

Read the feature description and earlier decisions. Explain the intended result,
what must keep working, and what is out of scope. Separate requirements from your
assumptions and proposed mechanisms. A test or workaround is not a requirement.

Use [teach](../teach/SKILL.md) when discussing the code and design choices with
the user. Record important assumptions. Ask about goals or tradeoffs the research
cannot settle, or when a necessary decision is not yours to make.

## 3. Design it twice

Use [architect](../architect/SKILL.md) to develop two genuinely different designs
and recommend one. For consequential assumptions about effects elsewhere in the
system, use [blast-radius](../blast-radius/SKILL.md).

## 4. Write the proposal

Follow [the document guide](references/planning.md) and
[technical-writing](../technical-writing/SKILL.md). Every proposal must be readable
without the investigation chat. Present the proposed design before discussing
alternatives, and include an implementation outline of horizontal slices.

Update an existing proposal rather than creating a competing one. Deliver the
proposal with any unresolved decisions. This skill produces the design document;
it does not implement or publish the change.
