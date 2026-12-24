---
name: taking-feedback
description: Investigate review findings, bug reports and failed checks. Decide what the requirements justify changing, fix the underlying problem and verify the result.
---

# Taking feedback

[Check project constraints](../principle-project-constraints/SKILL.md) before accepting a cost. A necessary outcome does not justify every mechanism in the proposed fix.

A report gives you an example to investigate. It may describe a real failure,
misidentify the cause and recommend a change the product doesn't need. Decide
those questions separately.

## 1. Establish what's wrong

Read the requirements, agreed design and entire report. Account for every finding,
but split claims that need different decisions. For each ask: **Is it true? Does
it belong in this change? Would the suggested fix help?** A real issue can be
unrelated, and a useful finding can come with a bad fix.

Group examples that share a cause. Explain what should happen, what happened
instead and why the difference matters. [Check the setup](../principle-experience-first/SKILL.md)
before accepting a counterexample. Trace the actions in order through the real
interface. Can this person take each step? What does each client know? A reviewer
can invent an unsupported case too. A design question asks you to investigate,
not to implement a particular answer.

A reviewer can identify a real cost without knowing a better design. Reconsider
the decision yourself. What would the next caller have to remember? Compare the
simplest alternative that preserves the contract with what you built. If you
keep the design, acknowledge the cost and explain what the trade-off buys here.
Don't dismiss an observation just because the feature works.

For a user report, [verify the behavior](../verify-behavior/SKILL.md) before editing.
If you discover a different failure, record it separately. For a design or maintenance
concern, show the problem in the code and explain its cost. Repeated setup can make
tests hard to maintain even when they all pass.

Decide whether the change introduced the problem, must fix an existing problem to
meet the requirements, or can leave it outside this work. Compare the same action
at the feature base before accepting a regression. For confusing interfaces,
[read related calls together](../principle-name-by-responsibility/SKILL.md).
Keep uncertainty visible.
A rare risk of data loss deserves investigation even if you can't reproduce it locally.

If asked only to investigate, report the diagnosis and limits without editing.

## 2. Find the rule behind the example

State the rule without using the reporter's particular inputs. Where should it apply,
and where should it stop? Read the complete operation, including what its callers do
before and after it runs. Find other paths that make the same decision. Look at what
a guard protects before widening or removing it.

Try to defeat your proposed fix **before writing it**. Choose another supported case
that should follow the rule but could bypass the fix, and a nearby case that must
behave as it does today. Explain why the same design handles both. If you cannot,
reconsider where the decision belongs rather than adding another exception.

For a maintenance finding, compare what would change with what must stay equivalent.
For example, check which scenarios a shared test helper would have to preserve.

## 3. Choose the repair

Before disagreeing, state the strongest argument that the objection is right.
Trace the actual caller or test the assumption. If a convention has an exception,
show why it applies here. An explanation of how the code works doesn't establish
why the system needs it. Keep the decision when the evidence supports it.

A design review is a conversation about a decision. Answer the reviewer in
terms they can check: “The trace shows a second charge. It doesn't tell us
which caller retried. Both proposals assume the client did. What distinguishes
that from a server retry?” If the answer would change the design, [take the
argument back to the reviewer](../iterative-implementation/references/slice-review.md)
before building on it. Test the premise, not the reviewer's authority.

When the architecture is challenged, stop before patching examples. Rerun
[Architect](../architect/SKILL.md) from the original source. For each disputed
responsibility, what breaks if you discard this part? Where could the original
system meet that need? Which other findings disappear with the code? Needing
some change here doesn't justify this particular change. Write the new design
before comparing it with repair. Ignore sunk effort. Keep the requirements,
useful tests and what you learned, even if you replace everything else. During
feature delivery, [record the comparison](../iterative-implementation/references/implementation-record.md)
before editing. Respond to the original reviewers by ID.

Even a local repair can create a new responsibility. Before adding state, a guard,
a hook or a caller obligation, [compare designs](references/decision.md). Would the
repair still be necessary if you changed the decision that caused the failure?
Compare complete ways to meet the original need, not a working patch against a
shortcut you already know fails.

First consider deleting unnecessary behavior or [reusing an existing operation](../principle-reuse-before-you-build/SKILL.md). A
local correction is enough if it enforces the rule wherever it applies. If callers
must coordinate to keep it true, use [architect](../architect/SKILL.md) to reconsider
who should own it. Prefer the simplest complete design, not the fewest changed lines.

Look at the repairs together, even if the number of findings is falling.
If they keep adding exceptions or moving the problem between callers,
[challenge the premise](../principle-attack-the-premise/SKILL.md) before patching again. Record what the earlier fix assumed and what disproved it.
Before reversing a decision, show which requirement or evidence changed. A new
reviewer's preference isn't evidence. If a claim is unclear, ask the reviewer to
show the missing step before writing a workaround.

During paired feature review, **every edit** goes back to both reviewers. The
shortcuts below concern separate repair checks, never that paired review.

If the report contains only rejected claims or mechanical cleanup, explain the
rejections, finish the cleanup and check that behavior stayed the same. Commit it
with the related work or separately if that work was already reviewed. No repair
review is needed. A new feature isn't a repair just because someone commented on it.

A local fix with a known cause, one owner and a direct before/after check can go
straight to step 4. Commit it after verification and report the evidence. No
separate repair review is needed. Treat changes to shared rules, ownership, data
safety or uncertain effects as substantive, even if the diff is small.

For substantive changes, follow [the evidence guide](references/repair-gate.md) from
the start. Capture the failing behavior **before editing**, or document the existing
responsibilities for a structural change. Check the [blast radius](../blast-radius/SKILL.md)
when the change can affect other parts of the system.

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

When a fix separates or joins things, check both directions. What does a
person consider one item? Can storage, rendering or transport split that item
into several pieces? Hold the content fixed and vary where those cuts occur.
For text, distinguish meaningful whitespace, empty lines and explicit breaks
from wrapping applied only for display. Check the actual representation before
assuming which boundaries carry meaning.

Inspect actual failures: a test that failed during setup never exercised the bug.
Share runs that genuinely cover several promises. For substantive changes, run
the decision check. Commit verified repairs locally unless instructed otherwise
and capture final evidence on that commit. Keep unrelated work out.

## 5. Finish the work

For substantive repairs, request a [repair and preservation review](references/repair-review-prompt.md)
on the exact revision. Return to the reviewer who raised the finding. Show the
changes, disagreements and evidence by finding ID. Ask them to inspect the repair
and what must still work. You run the checks; design reviewers read source only.
One review can cover both obligations when the owner authorized both purposes
and the reviewer receives them up front. If the owner reserved a review only
for final feature assessment, keep it in reserve. Ask whether to combine the
scopes or authorize a separate repair review. Leave the gate blocked until
permission and independent evidence are in place. Only the lead spends reviews.
Respect the budget. Missing permission blocks a required review; a waiver isn't a pass.
Investigate new findings and run the evidence guide's final check before acceptance.

Finish cleanup before the paired recheck. A one-line change to
behavior or ownership is not mechanical. Say which edits a review covered.

Account for every finding. Explain what you fixed, narrowed, rejected or couldn't
establish, with the evidence for each decision. Passing tests, a completed review
or a depleted budget are not reasons to dismiss work the feature still needs.
