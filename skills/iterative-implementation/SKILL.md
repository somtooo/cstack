---
name: iterative-implementation
description: Take an accepted design through implementation, local commits, verification and independent review. Use for one horizontal slice or the complete feature.
disable-model-invocation: true
---

# Iterative implementation

Build what the user asked for. The proposal reflects what was known before the
work began. Keep the original document so another engineer can see what you
learned and why you changed course. Resume the separate implementation plan
when work continues in another session.

## 1. Establish the starting point

Read the requirements, design, repository guidance and relevant code. Use [how](../how/SKILL.md)
for unfamiliar areas. Record the checkout and the commit before the feature began.
Protect unrelated changes. Use an isolated checkout if you cannot keep them out of
the work, and isolate test data separately.

Follow the [implementation-plan guide](references/implementation-record.md) to map
the decisions, required names, removals and checks to horizontal slices. Record a
pre-edit decision for each slice before changing it. Use the original request and
public contracts to justify additions, not the design's choice of mechanism.

## 2. Complete one horizontal slice

Follow [sequence work into verifiable units](../principle-sequence-verifiable-units/SKILL.md).
Finish one responsibility through its callers and checks. Choose an early slice
that tests the most consequential assumption you can settle by building.

Keep one problem in one session. Separate files don't make tasks independent.
Delegate only authorized work that can proceed without deciding how the rest
of the system should work. Agree on the interface, give each worker [separate outputs](../principle-separate-before-serializing-shared-state/SKILL.md)
and return corrections to the same worker when possible. Use `agy --model gemini-4-neon-high --effort high --mode auto --sandbox`.
Integrate and check the result yourself.

## 3. Let implementation improve the design

Try the slice through a real caller. [Trace each new effect](../principle-experience-first/SKILL.md)
back to the person or client requesting it. Can they actually take those steps
in that order? Did you add behavior that now needs machinery of its own?
Recheck the [project constraints](../principle-project-constraints/SKILL.md). Is the accepted cost still worth it? If new evidence changes the comparison, record the difference and revisit the choice.
If each correction adds another exception or another place to keep state in sync,
stop patching. Who should own the rule? [Can an existing operation enforce it?](../principle-reuse-before-you-build/SKILL.md)

Ask what you would build now. Use [architect](../architect/SKILL.md) to reconsider
consequential choices. If a simpler or safer design emerges, replace the affected
work rather than preserving it because you already wrote it. Keep the original
requirements, useful checks and unrelated work. Record what changed your mind
and recheck earlier slices that depended on the old design. Ask the user only
when their answer matters and guessing would be costly or unsafe.

## 4. Verify and commit

[Verify the behavior](../verify-behavior/SKILL.md) and choose [tests worth keeping](../principle-test-behavior-not-implementation/SKILL.md).
Read the complete operations and callers against the [design principles](../design-review/references/design-principles.md).
[Read related names together](../principle-name-by-responsibility/SKILL.md) at the call sites.
Compare the diff with the decision. Would removing any new guard or test cost
users or clients anything? Look for a path that bypasses the new rule and a nearby
case it should leave alone.

For ordinary feature work, record the checks that answer those questions. Reserve
the full repair procedure for substantive fixes, not every new slice.

**Make one local commit per verified horizontal slice** unless the user or repository
requires otherwise. Include its callers, tests and documentation. Combine slices that
only work together; split independent changes that deserve separate review. Record
the revised boundaries. Keep unrelated work out. Capture the committed source before
review and preserve the actual revision of each test run.

## 5. Review decisions while they can still change the work

Run `ready` for each slice. If the feature is complete, go straight to step 6.
Otherwise, ask for a focused [design review](../design-review/SKILL.md) when a
mistake now would be expensive to undo later. One review can cover several commits.
If the user requested only part of a feature, review that part before handing it over.

As lead, follow the [review guide](references/slice-review.md) for every launch.
Keep one conversation per role during implementation. Use [taking-feedback](../taking-feedback/SKILL.md)
to investigate each finding. Tell the reviewer what changed, what you disagree
with and why. Commit verified repairs and return to that conversation for rechecks.
A new, reopened or materially changed `Architecture:` question means stop
before repairs. Keep the prior comparison for an unchanged objection.
Rerun [Architect](../architect/SKILL.md) for each fresh challenge
from the feature base. [Discuss the revised plan](references/slice-review.md)
with the same design reviewer within the authorized budget, then
[record the resulting proposal](references/implementation-record.md)
with `replan`. You may discard every part of the implementation. If you do,
replace it in the same checkout and review history, preserving unrelated work,
the requirements and useful tests. Repeat when another decision is challenged.
Run `accepted` only on the revision actually reviewed.

## 6. Reconsider the finished feature

Read the entire diff from the original base against the requirements. Knowing
what you know now, would you still build it this way? Look for temporary decisions
that became permanent and rules several callers have to remember.

Finish necessary cleanup, including tests, names, documentation and obsolete code.
Run integration checks and `ready --final`. Start an independent **full** review
of the entire range. Use the same two sessions if a checkpoint already ran.
After any edit, even a rename, verify and commit the change and resume both
reviewers in parallel. If nothing changed, resolve disagreements on the evidence
and run `accepted --final` on the exact reviewed source. If four rounds finish
without acceptance, report what remains, including any unreviewed changes.

Report commits, decisions,
checks and remaining limits. A blocked required check is not a pass. Push or open
PRs only when authorized.
