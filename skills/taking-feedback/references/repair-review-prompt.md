# Fresh repair-and-preservation review prompt

Fill the slots with neutral facts, not the fixer's safety argument. Retain the
actual delivered prompt. Use only an authorized reviewer and model.

> Review the repair independently, before its submission for final review.
>
> Requirements: [authoritative paths]
> Reviewed base: [full commit]
> Repaired checkout: [path, full HEAD and repair_gate.py snapshot result]
> Repair diff: [base to exact checkout; include new source/test files]
> Required scope and exclusions: [owner's actual instructions]
> Decision records (claims to challenge, not approval): [latest pre-edit receipt
> and earlier decisions retained after replanning]
> Neutral obligations and fixtures: [repair IDs, repair/preservation promises,
> test entry points and fixture inputs; no fixer's verdicts or approval]
>
> Start from the user's outcome. Does the repair add behavior, state or coordination
> the product never needed? Could deletion or the host's existing operation satisfy
> the requirement more simply? Challenge the decision's scope and simpler-option
> reasoning. Candidate tests are evidence to inspect, not product requirements.
>
> Inspect the repair diff as new code, not only whether the reported symptoms
> disappeared. Follow changed operations to lower-level helpers and unchanged
> consumers. Identify assumptions about trimming, splitting, boundaries,
> identity, cleanup, no-result outcomes, invalidation and failure ordering.
>
> For each repair promise, separately attack the behavior that must remain
> unchanged. Choose counterexamples at the representation/state boundaries
> affected by the implementation. If data is split or joined, test the same
> logical content with different storage cuts and semantic boundaries,
> including meaningful empty content. Do not assume passing existing tests
> proves preservation.
>
> Inspect test preconditions and independence of expected results. Confirm
> named tests are collected. Inspect claimed assertion failures rather than
> accepting exit status or a KILLED label. Attempt concrete disproof within
> the authorized scope; report tools/platforms you could not execute.
>
> Return:
> 1. Exact source fingerprint reviewed, and actual commands/evidence.
> 2. Each distinct finding: observable effect, supported entry point, defining
>    code, violated requirement and reproduction or explicit uncertainty.
> 3. Coverage by repair/preservation obligation ID: code/test inspected,
>    counterexample attempted, result and untested limits.
> 4. Decision/scope concerns, unnecessary machinery and tests to reuse or retire.
> 5. Explicit remaining risks, or an explicit zero-findings statement.
>
> Do not edit implementation, silently broaden product requirements or start
> another reviewer. This is the repair gate, not a substitute for a later
> clean-room whole-feature review.
