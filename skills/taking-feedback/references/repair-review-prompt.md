# Review a repair without taking over the repair

A naming concern is a prompt for the author to investigate, not proof of a bug.
The naming reader sees the revised list first. The launcher supplies source only
to investigate flagged names. Send explanations and repair obligations to the
software design reader, not the naming reader.

For a [design recheck](../../iterative-implementation/references/slice-review.md),
send only that reader's IDs and the author's reply. Give the revised commit,
what changed or why it stayed, and the contract to preserve. Ask:

> Follow the affected callers again. Which earlier concerns does the code now
> settle? What still depends on an assumption the implementation doesn't enforce?
> Check the consequences of the repair against the brief. Keep the same IDs and
> report observations only. No recommendations. Read tests as source. Don't run them.

For a paired bug fix, provide the original `--request` separately from `--brief`
and select the authorized `--reader`. Reread the request at every decision.
For essential findings and material design decisions, settle the design
before paying for another implementation. During paired review follow the
[plan discussion](../../iterative-implementation/references/slice-review.md)
and its ledger rules. For a standalone repair use that same proposal format
and stopping rule in the existing authorized reviewer conversation, without
creating a paired history. Ask the reader to check the choice that makes the
later coordination necessary against the original behavior and callers.
Retain the versions and outcome with the repair decision. A plan discussion
cannot verify the repaired source or satisfy the repair gate. Require the
author's `--approve` on the exact V2 after reviewer agreement. Run `--outcome`
on the paired history before reporting delivery. Include accepted limitations,
their impact, evidence and rationale. Report outstanding work separately.

The author runs and records the behavioral checks. A separate substantive
[repair gate](repair-gate.md) also needs independent inspection of specific
obligations. Include neutral obligation IDs and preservation promises in scope
before launch if one reader can cover them. Ask for a `repair_coverage` section in the
report mapping each ID to source and test assertions inspected, counterexample
considered, result and limits. Don't infer coverage from silence. Keep the actual
prompt, trace and report. Include `review.review_history` for paired repairs.
For a JSON report write the repair triage blocks by
hand from `findings`; don't feed it to the Markdown heading extractor.

For a standalone repair assessment, supply the exact snapshot, original base,
requirements, exclusions, neutral obligations and fixtures. Inspect the author's
recorded failures and checks, including whether assertions exercised the intended
path. Report unresolved risks and coverage per ID. Don't change code, prescribe a
solution, launch another reviewer or claim this certifies the whole feature.
