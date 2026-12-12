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

Keep shared design decisions with the lead agent. If parallel work is authorized,
give each worker a self-contained task with [separate outputs](../principle-separate-before-serializing-shared-state/SKILL.md).
Integrate and check the result yourself.

## 3. Let implementation improve the design

Compare what you found with what the proposal assumed. When a simple operation
needs another flag, callback, exception or calculation, ask why. Does the rule
belong elsewhere? [Can an existing operation do the work?](../principle-reuse-before-you-build/SKILL.md)

Use the simpler complete solution when the evidence supports it. Record significant
changes and revisit earlier slices they affect. Use [architect](../architect/SKILL.md)
to reconsider consequential choices. Ask with a recommendation only when the user's
answer matters and guessing would be costly or unsafe.

## 4. Verify and commit

[Verify the behavior](../verify-behavior/SKILL.md) and choose [tests worth keeping](../principle-test-behavior-not-implementation/SKILL.md).
Read the complete operations and callers against the [design principles](../design-review/references/design-principles.md).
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

## 5. Review the slice and resolve findings

Run `ready`. As the lead agent, you alone manage review spending. Follow the
[review launch guide](references/slice-review.md) for every launch, including repairs
and retries. Use [design-review](../design-review/SKILL.md) in focused mode on the
cumulative change. Use `agy --model gemini-4-neon-high --effort high` with
`--mode plan --sandbox` for reviewers or `--mode auto` for authorized implementation
workers. Check availability first. Never silently substitute.

Use [taking-feedback](../taking-feedback/SKILL.md) for reports, failed checks and
review findings. Commit verified repairs separately. One fresh repair review may
also cover the slice if requested up front. Run `accepted` only on the revision
actually reviewed. For mechanical cleanup, accept that revision first, then commit
and check the cleanup yourself. Let the next planned review cover it.

Continue with the next slice unless you have completed the requested scope. If the
user requested just one slice, report its result and what remains.

## 6. Reconsider the finished feature

Read the entire diff from the original base against the requirements. Knowing
what you know now, would you still build it this way? Look for temporary decisions
that became permanent and rules several callers have to remember.

Finish necessary cleanup, including tests, names, documentation and obsolete code. Run integration checks and
`ready --final`. Request one independent **full** design review of that entire range.
Use the same launch policy and resolve its findings. Renew affected checks and
reviews for substantive repairs. Run `accepted --final` on the reviewed source.

If only mechanical edits follow, keep that acceptance and run `ready --final` on the
cleaned source. Identify exactly what was self-reviewed. Report commits, decisions,
checks and remaining limits. A blocked required check is not a pass. Push or open
PRs only when authorized.
