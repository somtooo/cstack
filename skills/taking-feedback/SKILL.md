---
name: taking-feedback
description: Evaluate review feedback against the user's actual goal, choose the smallest complete repair, and verify both the repair and the behavior it must preserve. Use before acting on review findings, bug reports or QA results.
---

# Taking feedback

Fix the user's problem. Do not expand the product to satisfy a reviewer, a test,
or the architecture you already wrote. Prefer the simplest complete solution.
A rare supported failure still matters, especially when it can lose data.

This skill has two gates: **choose the right work**, then **verify that work**.
Passing tests cannot justify work the feature never needed. Scripts check records
and source changes; they cannot decide whether your reasoning is sound.

## 1. Return to the user outcome

Read the current requirements, exclusions and agreed design. Say in plain English:
what should a person do, what should happen, and what must remain unchanged?
Keep requirements separate from suggested mechanisms and invented guarantees.

Read the whole review, including design findings. Use `scripts/triage.py init`
from the [evidence guide](references/repair-gate.md) to retain every finding.
Check its extracted IDs by hand. A heading is not necessarily a distinct bug.
A finding can require repair without being a runtime bug: ownership, duplicated
test setup, stale guidance and missing cleanup can prevent the changed feature
from being PR-ready. Judge those claims from source and the agreed scope; do not
invent a user failure for them or dismiss them merely because behavior passes.

For each claim, trace the real entry point, complete owning function, affected
callers and cleanup. Establish the supported configuration and observable effect.
Compare with the pre-feature code when that helps establish the cause. Classify it:

- A failure introduced by the feature.
- An existing failure that must be fixed for the feature to meet its requirements.
- A separate problem or optional improvement.
- A claim whose reachability or expected behavior is still unverified.

An internal setter or hand-built state is not proof of ordinary user reachability.
Nor does an inherited bug excuse a broken promise the feature depends on. State
that dependency explicitly. Rank work by user consequence, likelihood and scope;
do not dismiss rare data loss or supported API contracts as weird edge cases.

For a user-visible bug report, first attempt the reported steps through the real
interface under the relevant configuration. Use a private display for UI claims
and the real public API or CLI for other reports. Record the expected result, why
the requirements or native behavior support it, and what actually happened. A
constructed failing test is not reproduction of the reported user interaction;
a passing repair test alone does not prove the user's problem is fixed. If the
real interaction works but the fixture fails, investigate the setup, dispatch and
lifecycle differences before changing production. Do not wait for the owner to
request that check.

An intermittent failure or source-proven contract violation can still be real when
local reproduction is unavailable. Distinguish reported, locally reproduced,
source-established and hypothetical claims; state the limits. A fixture failure,
an unhandled action or a test demanding a new policy does not prove a product
defect. Structural findings can be established from source. Retain the triage
verdicts `REAL`, `NOT-A-BUG`, `NOT-REPRODUCED`, `WONT-FIX` and `DUPLICATE`, with
reasons and uncertainty.

## 2. Choose the work before repairing it

Use [the decision guide](references/decision.md) and `scripts/decision.py`.
Make one short decision record for a coherent repair, not a form for every comment.
Record it **before production edits**. Diagnostic tests may already exist; say so.

First consider removing the unnecessary behavior or using the existing operation.
Then compare a local correction with rewriting the complete owner. A rewrite is
useful when the model is wrong; it is not permission to rebuild a shared subsystem.
Choose by requirements and total caller work, not by attachment to the current code.

Explain each new state, hook, guard, interface change and exception. What required
failure does it prevent? Why cannot the simpler option do that? “More robust,”
“centralized,” and “future-proof” are not answers. Keep the host application's
ordinary behavior unless the requirement or a necessary prerequisite demands a change.
A documented departure is a proposal to justify, not evidence it was a good choice.

If a repair removes its own new abstraction, adds another synchronization path,
or introduces the next bug, stop patching. Reconsider the user outcome and owner.
Do this even if the review's bug count is falling. Do not buy another review to
avoid making the design decision yourself. Respect the owner's edit/review budget.

## 3. Decide what deserves a test

Inventory the closest existing tests before adding one. Prefer strengthening or
rewriting them. Preserve useful setup differences and transition orderings, not
just assertion counts. For example, cleanup after removal does not test behavior
while the same object is still present.

Choose the interface that owns the promise. A faithful higher-level interaction
can cover several components without a unit test for every internal step. Keep a
narrower test only when it protects a distinct contract, failure mode or diagnostic
need; do not automatically duplicate both layers. Factor repeated construction
while leaving important scenario preconditions explicit. Use a focused regression
test to isolate an established cause, then repeat the reported interaction after
the repair when that is what establishes the user outcome.

Each retained scenario must protect a requirement or realistic preservation risk.
A candidate test is not a requirement. Remove or rewrite tests for retired mechanisms,
unreachable states or redundant cases, and record why no useful promise was lost.
Keep temporary probes and mutation machinery in evidence, not permanent feature tests.
Do not expand a matrix just because another combination can be written.

Before editing, name both promises: what must become correct, and what must stay
correct. Expected output must not repeat the implementation's policy. Follow the
real callers through the proposed replacement, including no-result, repeated-action,
failure and cleanup paths. A visible bug fix that silently changes neighboring
behavior is not complete.

## 4. Implement and challenge the result yourself

Read changed functions as new code. Check ownership, dependency direction, names,
all writers/readers, ending paths and unchanged consumers. Does the repair eliminate
the cause, or merely add another branch? What can bypass it? What previously ignored
request now changes state? What caller still has to remember an extra step?

Run `decision.py check` after the edits. It flags changed requirements, unplanned
files and unfinished answers. If the boundary changed, stop and record a new decision
before continuing; keep the earlier record. Do not rewrite history to pass a gate.

Reuse the existing [evidence workflow](references/repair-gate.md) for substantive
behavior or ownership changes. It requires failing-before evidence, named repair
and preservation checks, compiling mutations, recurring-class checks and a complete
current hunk audit. Keep the class inventory across rounds. A recurring class needs
a new explanation of why the old owner was incomplete, not another local exception.

Share executions across promises when they really exercise both. A mutation must
fail at the intended assertion, not compilation or fixture setup. Stop its workers
before restoring source. Respect repository commands, resources and platform limits.
Do not turn an unavailable check into a pass. Genuine exceptions need owner acceptance
and must remain visible as limitations.

## 5. Get independent scrutiny in proportion to the change

Honor the agreed review policy. If the owner allows fixing small fixture, wording
or mechanical issues and advancing, do that after focused validation and self-review.
Do not call it a full repair-gate pass or claim the earlier review covered later edits.
A short patch changing focus, persistence, ownership or concurrency is not mechanical.

Substantive repairs require the authorized fresh repair-and-preservation review,
separate from any final whole-feature review. Use the [review prompt](references/repair-review-prompt.md).
Give neutral requirements, exact source, boundaries, promises and fixtures. Include
the decision as a claim to challenge, not an argument for approval. Ask whether the
repair does work the product never needed as well as whether it breaks anything.

If review permission is absent or ambiguous, ask rather than launch an unauthorized
reviewer or substitute self-review. A failed round does not authorize another.
Report an explicit owner waiver as a missing gate, not a pass.

Give the reviewer a finite budget with time reserved for delivery and cleanup.
Preserve the actual prompt, report, session and trace. An empty response or timeout
is not successful execution. Do not restart broad investigation automatically.
Triage new findings independently. Do not repeat reviews merely to obtain approval.

## 6. Finish the requested work, ready for a PR

Unless the owner requested only an investigation, plan or bounded intermediate
stage, continue until the change is PR-ready. Read and disposition every finding,
including final-review feedback, and finish required design, test and documentation
cleanup within the authorized scope. Do not treat non-runtime findings as optional
by default, or defer necessary maintenance just to preserve a reviewed snapshot.
`WONT-FIX` needs a concrete product/scope reason or an explicit owner decision—not
merely passing tests, limited reviewer credits or the absence of another reminder.
Genuinely unrelated improvements remain separate; PR-readiness is not permission
to broaden the feature or implement every reviewer proposal.

For substantive repairs, freeze the final source, run the agreed validation through
the evidence runner, and run `scripts/repair_gate.py gate` as the guide specifies. Also retain the passing
decision check. Evidence and independent review must match the exact source submitted.
Source edits after review make affected evidence stale.

Read the reports and their working records, not just checker output. A complete
status alongside pending checks, blocked verdicts or unexplained preservation failures
is incomplete. Never fill in a reviewer's missing reasoning on their behalf.

Inspect the complete proposed PR diff before delivery. Remove superseded code,
temporary probes and internal scratchpads from the deliverable, preserve useful
history separately, and finish names, repeated test setup, docs and formatting that
the agreed change needs. Do small authorized mechanical cleanup after focused
validation and self-review rather than waiting for another owner prompt or buying
an unnecessary review. Keep substantive-review requirements intact and describe
exactly which later edits the earlier review did not cover.

Report the revision, distinct confirmed issues, required behavior restored, tests
changed or removed, checks actually executed and remaining limits. Stop only at the
requested boundary, a genuine blocker or a material owner decision; a missing
required gate is a blocker, not a pass. Do not hand back a known required cleanup
list as completed work. PR-ready does not authorize installing skills, committing,
pushing or opening a PR without permission.
