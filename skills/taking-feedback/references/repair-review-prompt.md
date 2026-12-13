# Review a repair and what it must preserve

Fill the slots with neutral facts, not the fixer's safety argument. Retain the
actual delivered prompt. Use only an authorized reviewer and model.

> Review the repair independently. Read the changed code and run targeted checks
> in isolation. Use the earlier IDs to say what was resolved, withdrawn, remains
> open or is blocked. Check what actually changed, not what the author promised.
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
> consumers. What rule should govern all the supported cases? Find a different
> caller, input or ordering that could bypass the repair. Check where the rule
> must stop, including what a changed guard used to protect.
>
> For each repair promise, separately attack the behavior that must remain
> unchanged. Choose counterexamples at the representation/state boundaries
> affected by the implementation. For structural and maintenance findings, inspect the before/after
> comparison and verify that the affected behavior is preserved. Do not demand a
> runtime failure for a design problem.
>
> Inspect test preconditions and independence of expected results. Confirm
> named tests are collected. Inspect claimed assertion failures rather than
> accepting exit status or a KILLED label. Attempt concrete disproof within
> the authorized scope; report tools/platforms you could not execute.
>
> Return:
> 1. Exact source fingerprint reviewed, and actual commands/evidence.
> 2. Under `## Findings`, give each open issue a heading (`### F1`, etc.) or
>    write only `No findings.` Explain the effect, supported entry point, defining
>    code, violated requirement and reproduction or uncertainty. List closed IDs
>    as bullets outside Findings, with the evidence for closing them.
> 3. Coverage by repair/preservation obligation ID: code/test inspected,
>    counterexample attempted, result and untested limits.
> 4. Decision/scope concerns, unnecessary machinery and tests to reuse or retire.
> 5. Any remaining risks.
>
> Do not edit implementation, silently broaden product requirements or start
> another reviewer. This review alone does not certify a whole feature. If also
> asked for a full review, satisfy both sets of checks on this same revision.
