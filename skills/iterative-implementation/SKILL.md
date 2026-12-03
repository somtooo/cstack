---
name: iterative-implementation
description: Implement or refactor a feature in small end-to-end slices. Keep decisions tied to the user's goal, reuse the host application's behavior, check the agreed design, and review the combined result without growing an unnecessary system.
disable-model-invocation: true
---

# Iterative implementation — draft

This is a local draft, not an installed skill. Do not install it without permission.

Build the feature the user asked for. Do not solve neighboring problems merely
because the code makes them visible. Simple usually wins: reuse existing owners,
operations and behavior unless a stated requirement needs something different.
Correctness and data safety still come first. A smaller diff is not an excuse for
a broken requirement, and passing tests are not a reason to keep a needless design.

Unless the owner explicitly limits the task to a plan, investigation or intermediate
slice, finish with a PR-ready change. That includes the required design, test and
documentation cleanup, not just working runtime behavior or a completed review.
Do not wait for another owner prompt to finish authorized work. PR-ready does not
authorize committing, pushing or opening a PR.

The requested scope may be a complete feature or one named horizontal slice.
For a slice, reuse the existing plan and complete that slice's checks without
restarting planning or reviewing the whole feature. Section 8 applies only when
the requested scope is the complete feature.

## 1. Establish what success means

Read repository instructions, current requirements and the agreed design. Write a
short plan that says:

- What a user will do and what should happen.
- What must stay unchanged, including exclusions and compatibility constraints.
- Where the requirements came from and which expectations are only inferred.
- Which checkout and base commit define the work; what existing WIP must be preserved.
- Which edits, commits, reviewers and budgets the owner authorized.
- How to build, test and collect evidence within the actual resource limits.

Protect existing source and live data. Preserve mixed WIP before reorganizing it.
Use an isolated checkout when needed; do not reset someone else's work to create
one. Do not push, rewrite history or install skills merely because the task is done.
Ask only when an unavailable fact, scope change or real product tradeoff needs the owner.

## 2. Choose a small complete slice

Here, a **horizontal slice** is one narrow responsibility completed through its
owner, real callers, effects and tests. It is not all interfaces now and all tests
later. Each slice must work with the current feature and remove superseded paths.

| Slice | User outcome | Read/write scope | Depends on | Repair/preservation checks | Done when |
| --- | --- | --- | --- | --- | --- |

Order slices by dependency and risk. Do not add a cleanup phase to hide unfinished
ownership, competing writers or broken behavior. Reopen an earlier slice when the
next one invalidates it. A review of one delta does not certify the combined feature.

Before production edits, load `taking-feedback` and use its
`references/decision.md` / `scripts/decision.py` workflow. It also supports new
features with cause `user-request`. Record the outcome, exclusions, actual owner,
simpler option, allowed files and test plan. Prefer deletion or an existing operation
before new machinery. Explain any new state, callback, guard or shared-interface change.
A coherent rewrite may be simpler than another patch; decide from the whole operation.

## 3. Keep the agreed design current

Use the bundled [design-plan gate](README.md), implemented in
`scripts/plan_gate.py`. Paths in this skill resolve from this folder. Read the whole
agreed design, including naming and required deletions. Inventory each actionable
choice with a stable ID, source link and owning slice. The script cannot find an
obligation you never inventoried.

During implementation, compare discoveries with those choices. A departure must
explain the requirement it serves, why the simpler agreed approach fails, the
alternative, remaining caller work, maintenance cost and validation. Recording a
departure does not justify it. Do not change a product promise to rescue a mechanism.

Before review and slice exit, check the current slice and earlier completed slices:

- Did promised deletions actually happen? Did callers stop coordinating the rule?
- Do names describe what the code does, including actions and tests?
- Does the host still own its normal behavior? Did an integration become a subsystem?
- Does each extra obligation have a concrete reason in the requirements?
- Are the evidence and design dispositions still true for the current source?

Run the decision scope check and the plan gate's `ready` check. Keep both outputs.
A growing collection of hooks, mirrors or exceptions is a reason to reconsider the
owner, even if every recorded row and test passes. Remove unnecessary machinery;
do not merely move it into a feature-named file.

## 4. Implement, then try to disprove your own work

Read complete owning functions, callers, sibling branches, writers and ending paths.
Trace failure, cancellation, cleanup, restoration and no-result behavior where they
matter. Check immediate/back-to-back changes before observers or queued work run.
Give lower-level owners the information they need; do not make them inspect concrete
higher-level consumers just to enforce a feature policy.

Assume your change can break ordinary daily use. Before asking a reviewer, attack
one or two credible failure paths and the neighboring behavior your repair could
disturb. Explain what those checks actually establish and what remains unknown.
Do not use the reviewer as the first person to think hard about the design.

Inventory existing tests. Strengthen or rewrite the closest useful test rather than
adding one per comment. Keep distinct preconditions when rewriting. Remove tests
for retired mechanisms, redundant setups or unsupported guarantees, with a reason.
Do not delete genuine requirements or rare high-impact coverage to improve line counts.
Keep temporary probes outside permanent feature code. Track production, test and
fixture growth separately; counts are a prompt to inspect, not a quality score.
Choose the interface that owns the promise before choosing a test type. One faithful
higher-level test can replace repeated assertions about internal steps. Retain a
narrower test only for a distinct contract, failure mode or useful diagnosis. Factor
repeated construction without hiding the preconditions that make scenarios different.

Execute targeted checks and affected existing tests. A behavior repair needs a
matched failing-before case and passing repair/preservation evidence. Build success,
a selected UI handle and a test count do not establish usable input or GUI behavior.
For a reported user-visible failure, attempt the reported steps through the real
interface before accepting a constructed test as reproduction or choosing a repair.
Use the project's private-display skill for UI claims; use the relevant public API
or CLI for other reports. If it works there but fails in the fixture, investigate
that difference rather than making production satisfy the fixture. State source-
established defects and unavailable or intermittent reproduction honestly. Never
use live user data or call an internal test a GUI test.

## 5. Review the slice, not the world

Use the authorized CLI, exact model and effort. Inspect its help and available models
rather than guessing options. Preserve a committed checkpoint when authorized;
otherwise record HEAD plus the complete patch/new-source fingerprint honestly.
Freeze source, the ledger and every file its code/evidence links name during review.
Retain the linked-file hashes and plan digest before launch; recompute both after
completion. A source-only check misses changes to external evidence or local workflow
files. If those changed, preserve the report but mark plan acceptance stale. Do not
refresh its digest. Give the reviewer:

- Current requirements and exclusions, not only a description of the patch.
- Exact base/candidate, slice boundary and cumulative feature comparison.
- The decision record, agreed-design inventory and departures as claims to challenge.
- Neutral repair/preservation promises, relevant fixtures and deliberate later slices.

For intermediate slices, use the prompt below, not the full `design-review` skill.
The reviewer is read-only, may run targeted tests, must not delegate or run full suites.
Keep prompt, report, actual session/trace, source identity, commands and limitations.
Do not treat a smaller diff, more tests or an empty response as approval.

> Review this small end-to-end slice for bugs and design quality. Follow its real
> callers and the bodies of operations it skips. Check the cumulative interactions.
> Start from the user's outcome: does this implementation do work the feature never
> needed? Could deletion or an existing operation satisfy it with fewer obligations?
> Challenge the supplied decision, omitted design-plan obligations and recorded
> departures. Check ownership, lifecycle, dependency direction, naming and ordinary behavior.
> Do not make candidate tests into product requirements. Distinguish reachable
> failures, necessary prerequisites, inherited unrelated issues and uncertain claims.
> Return findings with concrete user routes, defining code, the violated promise,
> executed checks and limits. Do not edit source or broaden the task.

Give reviews finite budgets and reserve time for delivery/cleanup. Run long work as
bounded jobs that survive a progress question. Check actual process/service state,
not only a stale `running` receipt. Preserve timeouts, killed compilations and partial
reports honestly. Confirm workers stopped before another workload or mutation.
Do not restart investigation or raise resource limits automatically to obtain a pass.

## 6. Handle feedback without growing the feature

Load the latest `taking-feedback` before triage or repair. Use its decision step
before its execution evidence. A reproduced assertion does not establish that the
assertion describes required behavior. Reconsider the complete owner and compare
removal, reuse, a local correction and a rewrite. Preserve user behavior, not the
architecture or tests you happened to write first.

A finding need not describe a runtime bug to require work. Resolve ownership,
maintainability, test duplication, stale documentation and required deletions in the
changed feature before declaring it ready. Do not label needed cleanup optional
merely because behavior passes, the owner did not repeat the request, or doing it
changes the reviewed snapshot. Rejection still needs evidence tied to the agreed
requirements; genuinely unrelated improvements stay out of scope.

Follow the owner's review policy. If small mechanical or fixture feedback may be
fixed and carried into the next cumulative review, do that after self-review and
focused tests. State that the old review did not see the fixes. Substantive behavior
or ownership repairs require the skill's fresh repair-and-preservation review and
scripted gate. Never use the final whole-feature review as a substitute for that gate.

Stop a repair loop when the last repair creates another bug, a known class returns,
or another flag/hook is needed to sustain the mechanism. Return to the goal and
choose a simpler complete operation. Do not keep buying reviews until one approves.

For substantive slice repairs, prepare both gates before the fresh repair review.
Update the design ledger and point its `decision` to the latest repair receipt;
give the reviewer earlier decisions too. Run `ready`, save the plan digest, and
include the ledger/departures with the repair-review prompt. Capture real execution
status and unchanged before/after snapshots. That one fresh repair review may
satisfy both the repair gate and slice acceptance; the final whole-feature review
remains separate. Do not backfill review scope or execution after the fact.

After triage, bind the real review to its exact source and plan, then run the plan
`accepted` gate. Read the reports too: a checker accepts structured records, not the
truth of their claims. Pending checks or preservation conflicts still block completion.
Preserve earlier receipts; never refresh their hashes to make stale evidence pass.

## 7. Delegate only genuinely independent work

Honor the owner's delegation limits. Different edited files are not enough: parallel
implementation needs disjoint read and write scopes and no shared ownership decisions.
Otherwise do it serially. Independent review can still be delegated when authorized.
Give any eligible agent the full requirements, boundaries, evidence and resource limits.
Keep aggregate build resources within the owner's ceiling. Never mutate source while
another agent is editing or validating it.

## 8. Finish the combined feature, ready for a PR

Reconcile every design obligation and name against the final source. Run the plan
check with `--final`, the decision scope check and agreed integration validation.
Only after slices finish their applicable gates, run the full `design-review` skill
on a pinned complete feature commit and base, in an isolated review checkout.

The full reviewer must follow that skill's research, tests, artifacts and checker.
Require a provisional report before substantial experiments and reserve delivery time.
Treat returned recommendations as feedback to verify, not replacement code to adopt.
If review execution or required evidence remains incomplete, report a blocked gate.
Do not fill a reviewer's missing refutations or relabel a timeout as approval.

Receiving the full report is not the finish line. Read it and its working evidence,
triage every finding against the requirements, and complete justified repairs and
cleanup. Verify the final result through the applicable feedback and plan gates.
Small authorized fixture or documentation cleanup needs focused validation and
self-review, not an automatic new paid review. Substantive behavior or ownership
changes still require the agreed fresh review. Respect the review budget; if a
required gate is unavailable, report that specific blocker rather than silently
waiving it or buying another round.

Before delivery, inspect the complete proposed PR diff, not only the last repair:

- Every required behavior and actionable design obligation is complete, or a genuine
  blocker or explicit owner-approved deferral is named.
- Each review finding has an evidence-backed disposition. A non-runtime label or a
  passing checker is not a reason to leave necessary maintenance unfinished.
- Production code, test setup and documentation are coherent; superseded paths,
  temporary probes and internal scratchpads are removed from the deliverable.
  Preserve useful investigation history separately when needed.
- Tests cover distinct promises at appropriate interfaces without redundant internal
  matrices. Required comments, names, formatting and repository hygiene are finished.
- Validation matches the final source. Preserve earlier receipts as historical;
  do not claim an earlier review or acceptance covered later edits.

Do the remaining authorized work instead of presenting a cleanup to-do list as a
finished feature. Stop only at the requested boundary, a genuine blocker or a
material decision that needs the owner. Summarize what users get, what stayed
unchanged, deliberate design departures, tests rewritten/removed, actual checks
and remaining limits. A successful workflow means the feature is ready for the
owner's PR review—not that every script printed PASS.
