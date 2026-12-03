---
name: blast-radius
description: Investigate what a change or proposed design could break beyond its immediate code. Check the assumptions it depends on using source and targeted runs. Use for consequential dependencies or a small diff with wider effects.
disable-model-invocation: true
---

# Blast radius

Find consequences that reading the immediate diff or listing callers would miss.
For a proposal, investigate the existing behavior on which the design depends.
This is an investigation, not permission to repair product code.

## Investigate

1. Read the change or proposal and identify what would behave differently.
2. Find the assumptions that make it safe. Focus on the few facts that would
   change the design if they were false, not a long list of hypothetical failures.
3. Follow those dependencies beyond symbol references. Read relevant library
   contracts, pinned versions, data formats and code that consumes the results.
   Check timing and ordering when the design depends on them.
4. Test important assumptions with the smallest useful run against real code.
   For a user-facing claim, exercise the relevant user interaction when possible.
   An internal test alone does not establish that a user can reach the state.
5. Separate confirmed consequences, risks you checked and ruled out, and questions
   that remain unverified. Do not invent a caller or infer likelihood from a search.

## Report

Explain what changes, the assumptions you investigated, and what the evidence says.
Link source with line anchors. Include the command, observed result and required
result for executed checks. State whether each conclusion comes from source,
a targeted run or the running application, and explain its limits.

For a confirmed risk, explain how it happens and what it affects. For an unverified
risk, say what check is missing. Include the cheapest useful check to run before
merging. Do not describe a passing probe as proof of the entire design.

Use [technical-writing](../technical-writing/SKILL.md). Keep private information
out of any public report. Additional reviewers are optional and require the user's
permission and budget.
