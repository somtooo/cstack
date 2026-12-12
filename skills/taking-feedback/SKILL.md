---
name: taking-feedback
description: Investigate review findings, bug reports and failed checks. Decide what the requirements justify changing, fix the underlying problem and verify the result.
---

# Taking feedback

A report gives you an example to investigate. It may describe a real failure,
misidentify the cause and recommend a change the product doesn't need. Decide
those questions separately.

## 1. Establish what's wrong

Read the requirements, agreed design and entire report. Keep every finding using
[the evidence guide](references/repair-gate.md), but group examples that share a
cause. Explain what should happen, what happened instead and why the difference matters.

For a user report, [verify the behavior](../verify-behavior/SKILL.md) before editing.
If you discover a different failure, record it separately. For a design or maintenance
concern, show the problem in the code and explain its cost. Repeated setup can make
tests hard to maintain even when they all pass.

Decide whether the change introduced the problem, must fix an existing problem to
meet the requirements, or can leave it outside this work. Keep uncertainty visible.
A rare risk of data loss deserves investigation even if you can't reproduce it locally.

## 2. Find the rule behind the example

State the rule without using the reporter's particular inputs. Where should it apply,
and where should it stop? Read the complete operation, including what its callers do
before and after it runs. Find other paths that make the same decision. Look at what
a guard protects before widening or removing it.

Try to defeat your proposed fix **before writing it**. Choose another supported case
that should follow the rule but could bypass the fix, and a nearby case that must
behave as it does today. Explain why the same design handles both. If you cannot,
reconsider where the decision belongs rather than adding another exception.

## 3. Choose the repair

First consider deleting unnecessary behavior or reusing an existing operation. A
local correction is enough if it enforces the rule wherever it applies. If callers
must coordinate to keep it true, use [architect](../architect/SKILL.md) to reconsider
who should own it. Prefer the simplest complete design, not the fewest changed lines.

If the problem recurs or a repair causes another failure, [challenge the premise](../principle-attack-the-premise/SKILL.md)
before patching again. Record what the earlier fix assumed and what disproved it.

For a change with wider effects, check its [blast radius](../blast-radius/SKILL.md).
Use [the decision guide](references/decision.md) before production edits. Record
one decision per coherent repair, including the rule, affected paths, counterexample
and behavior to preserve. If the scope changes, retain the old decision and record
the new one before proceeding.

## 4. Check the repair yourself

After editing, follow the affected paths again. Check the original example, the
case that could bypass the fix and the case that should stay unchanged. For a user
report, repeat the same interaction. Use [test behavior, not implementation](../principle-test-behavior-not-implementation/SKILL.md)
to decide which checks belong in the permanent suite. A useful investigation need
not leave a new test for every example.

Run the decision check. Commit verified repairs locally unless instructed otherwise,
keeping unrelated work out. Capture final evidence on that commit. For substantive repairs, follow [the evidence guide](references/repair-gate.md)
through the final check. Inspect actual failures: a test that failed during setup
never exercised the bug. Share runs that genuinely cover several promises.

## 5. Finish the work

Substantive repairs require a fresh [repair and preservation review](references/repair-review-prompt.md)
on the exact repair, separate from a final whole-feature review. Follow the agreed
review budget. Tell the person or agent managing the work what needs review and why.
Only the one managing the budget launches reviews, including retries. When working
alone, that responsibility is yours. If permission is missing, report the blocker; a waiver isn't a pass.
Read the report and evidence yourself. Investigate new findings before accepting it.

Unless asked only to investigate, finish necessary cleanup too. Check mechanical
changes yourself without buying another review when policy permits. A one-line
change to behavior or ownership is not mechanical. Say which edits a review covered.

Account for every finding. Explain what you fixed, narrowed, rejected or couldn't
establish, with the evidence for each decision. Passing tests, a completed review
or a depleted budget are not reasons to dismiss work the feature still needs.
