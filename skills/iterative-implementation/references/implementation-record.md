# Track implementation against the supplied design

Use [check_implementation_plan.py](../scripts/check_implementation_plan.py) to check that your implementation plan
covers the agreed decisions and still matches its source and evidence. It needs
Python 3.9+ and Git. Run the commands below from the skill folder, not `references/`.
Keep records outside tracked source or in a Git-ignored directory so recording
progress does not change the source fingerprint.

## Keep the supplied plan unchanged

The supplied architectural plan is an input, not your progress file. Preserve its
contents and hash. Create a separate `implementation-plan-r1.json` with the checker.
This is your implementation plan. It records slices, progress, deviations and evidence.
Make a new revision when those decisions change and retain earlier records.

Read the whole supplied plan, including names and deletions. The checker inventories
headings such as `### D1. One complete operation`; it cannot discover obligations
written only in ordinary prose. If decisions lack IDs, give them stable IDs in a
separate catalogue that links to the original plan. Include both files with repeated
`--source` arguments. Do not duplicate IDs or edit the supplied plan to add them.
Check by hand that the inventory covers every actionable decision.

Before production edits, follow [Choose the work before editing](../../taking-feedback/references/decision.md).
Use one decision for a coherent slice, with cause `user-request` for a new feature.
Set the implementation plan's `decision` to that pre-edit record's absolute
`{path, sha256}` descriptor. The CLI checks it before `ready` and `accepted`.
Do not manufacture a pre-edit record for work that already happened.

## Initialize and check

Replace these example paths with actual absolute paths. Add a second `--source`
only when a separate decision catalogue is needed.

```sh
python3 scripts/check_implementation_plan.py init --source /plans/feature-design.md --out /evidence/implementation-plan-r1.json
# Fill the slice assignments and record the pre-edit decision as described above.
python3 scripts/check_implementation_plan.py check /evidence/implementation-plan-r1.json --root /source/worktree --stage inventory
# Implement, test and commit slice A. Record the test runs with their actual source.
python3 scripts/check_implementation_plan.py snapshot --root /source/worktree --out /evidence/source-r1.json
# Copy that snapshot into the plan and record the source identity of each test run.
python3 scripts/check_implementation_plan.py digest /evidence/implementation-plan-r1.json --candidate
# Complete self-review and set self_review with this digest and source snapshot.
python3 scripts/check_implementation_plan.py check /evidence/implementation-plan-r1.json --root /source/worktree --stage ready --slice A
python3 scripts/check_implementation_plan.py digest /evidence/implementation-plan-r1.json
# After the independent review and triage:
python3 scripts/check_implementation_plan.py check /evidence/implementation-plan-r1.json --root /source/worktree --stage accepted --slice A --receipt /evidence/accepted-r1.json
```

When no review is due, add `--receipt /evidence/ready-r1.json` to `ready` and
continue to the next slice. This records self-verification, not independent
acceptance. The next review covers the cumulative change. Never use a `ready`
receipt to dismiss an open finding or claim delivery.

`init`, `snapshot` and receipts are write-once. `inventory` permits unfinished
work. It is not a completion check. For final delivery, add `--final` to the final
`ready` and `accepted` checks. This rejects all pending decisions, including those
assigned to later slices. A slice named `final` does not enable that check itself.

## Describe the work

`init` creates the source descriptors and inventory rows. Fill these fields:

| Field | What to record |
| --- | --- |
| `feature_base` | Full SHA immediately before the first feature commit. Preserve it across all slices. |
| `declared_slices` | Unique slice IDs, in the order supplied or explicitly revised. |
| `completed_slices` | Earlier verified slices whose obligations remain complete. |
| `items[].owner_slice` | The declared slice responsible for the decision. Do not leave `unassigned`. |
| `items[].status` | `pending`, `implemented`, `revised`, `removed` or `not-applicable`. |
| `items[].summary` | What the implementation actually does. |
| `items[].code` and `items[].evidence` | Nonempty lists of defining Markdown file links. Use `#L10` or `#L10-L20` anchors. |
| `items[].departure` | For revised, removed or inapplicable obligations: `reason`, `alternatives`, `caller_burden`, `maintenance`, `validation` and `authority`. |

A planned deletion that was completed is `implemented`. `removed` means retiring
the proposed obligation itself, which needs an explanation. If existing code already
meets the requirement, link that operation and the check that proves it. Retire the
redundant mechanism, not the promise. An engineering choice within the user's
constraints can cite that scope as its `authority`; it doesn't require new approval. A departure must explain the
discovery, why the agreed approach no longer fits, the alternative chosen, its
costs, validation and the authority to make that choice. Recording it does not
make it justified or authorize changing a product requirement.

Write a complete Markdown link such as `[submit](../orders.py#L6)`, not just the
path. Paths resolve relative to the plan. Check that the referenced line exists;
when a range adds nothing, link the first relevant line. For deleted code, link the
surviving operation and a retained deletion diff. Retain remote evidence locally;
the checker does not certify remote URLs.

## Preserve progress when the design changes

Before starting the next slice, copy the implementation plan to a new revision.
Keep the previous `ready` or `accepted` receipt, set `previous` to its `{path, sha256}` descriptor,
and copy its completed slice list into `completed_slices`. Clear `snapshot`,
`self_review` and the prior reply, triage and disposition. Keep `review.reconsiderations`
and the evidence for disagreements. Record the next
slice's pre-edit decision before changing its code.

Checks compare slice assignments and completed history against the previous receipt.
Without a previous receipt, the first checked slice must be the first declared one,
and no earlier completed history may be claimed.

If an obligation changes slices or earlier work is reopened, add a `replanning`
entry with a substantive `reason` and `validation`. Keys are `owner:D1:A->C`,
`reopen:A`, or `slices`, depending on the change. This records the decision; it
cannot justify deferring a regression. Ready and accepted checks reject pending
work in the selected slice or any earlier completed slice.

When adopting this process mid-project, start with a reconciliation slice. Keep
historical reviews historical; do not backfill acceptance records. Record discoveries
in your implementation plan without rewriting the original design inputs.

## Bind checks and self-review to the source

Copy the snapshot object into top-level `snapshot`. Its fields are the absolute
source `root`, full `head`, and content/mode digest `tree`. The digest covers tracked
and nonignored untracked files, deletions, symlinks and modes. Submodules are rejected.
Ignored source, generated or external inputs, and concurrent writers are not covered.
Make required inputs visible to fingerprinting or report the missing coverage.

Read new names at their callers as part of self-review. The naming reviewer owns the declaration inventory.

Generate `{path, sha256}` pairs from the actual files rather than typing hashes.
When writing the plan with Python from the skill folder, use
`from scripts.check_implementation_plan import descriptor` and call
`descriptor(path)` on each new artifact. Never regenerate an old descriptor to
silence a mismatch; first establish whether its contents changed.

Add shared execution records to `evidence_runs`. Each has an `artifact` descriptor
and the exact source `snapshot` it checked. Reuse one execution across obligations
when it really covers them. Older evidence needs a substantive `reuse_reason`
explaining why the relevant contract is unchanged or the claim is narrower.
Do not relabel an old run as a test of changed code.

`init` sets `review_history` to a `reviews` directory beside the plan. Use a separate
plan directory for each feature. If planning already used a review, set `review_history`
to that same directory before the first slice. Keep it across revisions and use its
absolute path for `reserve --history`. For an older plan without this field, set it
to the existing launch directory before self-review. The directory contents stay outside
the digest so recording a launch does not change the plan the reviewer received.

After settling decisions, names and execution records, compute:

```sh
python3 scripts/check_implementation_plan.py digest /evidence/implementation-plan-r1.json --candidate
```

Set `self_review` to an `artifact` descriptor, the checked `snapshot`, and that
`candidate_digest`. The artifact should explain which complete operations and callers
you inspected, what credible failures you tried, what the design simplified, remaining
costs, naming decisions, and executed checks or limits. Self-review and review fields
are excluded from the candidate digest to avoid circular hashing.

## Record the independent review

Freeze the plan and linked evidence. Follow [the launch guide](slice-review.md).
The runner binds the plan digest, slice, source snapshot and range before launch.
Keep the returned reply descriptor. After investigating the findings, set `review`
to an object with `reply` (that descriptor), `triage` (a descriptor for your
resolution notes) and `disposition` (`no-blocking-findings` only when true).

### When a reviewer challenges the architecture

Before changing the reviewed commit, rerun [Architect](../../architect/SKILL.md).
Read the actual base with `git show BASE:path`. For each disputed responsibility,
compare a design starting at that code with repairing the implementation. Address
the same outcomes and constraints. Write a fresh proposal outside the checkout,
with new decision IDs (for example `## R1. ...`). Use one complete proposal
for all objections in that pair. Follow [discussion and approval](slice-review.md)
before `replan`. Use the exact approved file. Keep earlier proposals intact.
Retaining one architectural choice can still require other changes. Use
`Action: retain` only when the entire reviewed revision can stand unchanged.

In a copy of the reviewed ledger add `review.reconsiderations` entries keyed by
`review.D2@0001` for D2 in the first completed pair (use the **launch number
that completed the pair**, including after retries). Reopening an objection or changing its evidence or responsibilities
requires a fresh entry. An identical, still-open objection keeps its comparison.
Keep earlier entries. Each contains:

- `proposal` and `evidence`: absolute `{path, sha256}` descriptors for the fresh
  plan and supporting observation, comparison or test.
- `counterargument`, `learned`, `replacement`, `repair`, `choice` (`retain` or
  `replace`) and `rationale`. Explain the strongest objection and compare ongoing
  costs. In `counterargument`, challenge the strongest assumption both options
  share. In `learned`, explain what you checked, what it rules out and what is
  still unknown. If the reviewer challenged your reasoning, answer that point.
  Retaining a design is valid; explain why the evidence supports it.
- `responsibilities`: an object keyed by each exact `responsibility` linked to
  this ID in the design report's `concepts`. For each, give `base` (a nonempty
  list of `path#L23` references in the feature base), `lost` (the requirement
  that would fail without this part), `existing` (how far the original operation
  and callers take you), and `eliminated` (which findings disappear, or why none).
  Use a sentence for each explanation. Cite a real base caller or integration
  point even if the responsibility is new.

```sh
python3 scripts/check_implementation_plan.py replan /evidence/plan-r2.json --root /source/worktree
```

This freezes the comparison in the review history. It checks source references,
not the quality of the design. For `replace`, append the proposal to `sources`,
inventory its new decisions in `items`, mark superseded ones revised or removed,
reopen affected slices and record a new pre-edit decision. Rebuild, test and
commit. At least one file cited by the replacement decisions must change
relative to the challenged commit, or the replacement must delete a previously
cited file. Keep original requirements and prior decisions in separate files. Repeat
this process for later challenges. `ready` checks the record even if no further
review is affordable. Readiness is not acceptance.

### Resolve the findings

Use one line per published ID, including closures, in the triage artifact:

    N1: verified The reviewer confirmed the changed name at the call.
    D1: rejected The two paths delegate to the same operation; see checks.md:17.

Use `verified` for reviewer-confirmed resolutions and `withdrawn` for reviewer
withdrawals. Use `rejected` for a disagreement or `deferred` only for nonblocking
product questions or unrelated work. For both, before returning to the reviewers
or accepting, add `review.disagreements` keyed by ID. Give `launch` (the integer
launch number completing the pair), `objection` (the exact `evidence` text
from the corresponding finding in `report.json`, followed by any public `detail`,
`reply` and `question`, in order, separated by single spaces; omit the `Architecture:` label),
`counterargument` (strongest case for it), `checked`, `decision` and `evidence`
(an artifact descriptor). Related IDs can cite the same investigation. An
architecture comparison already covers that ID. Revisit a disagreement if
the next pair still objects; don't reuse a response to an earlier version. Keep evidence shareable: the
launcher sends the explanations to the corresponding reviewer on recheck, not
the evidence files. No extra round is needed for an unchanged, justified decision.

Keep unresolved blockers open. Update affected decisions before substantive
repairs, repeat the checks and keep [repair evidence](../../taking-feedback/references/repair-gate.md).
After **any** source change, including mechanical cleanup, both reviewers must
see the new commit before acceptance. Never substitute a standalone review.

## What these checks establish

The script checks populated records, file scope, continuity and evidence freshness.
It cannot establish that the inventory is complete, a departure is sensible, tests
actually ran, a reviewer was independent, or the design is good. Read the records
and reports. Do not refresh hashes just to silence failures; reconcile the changes
and repeat the affected work.

The decision checker is shared with taking-feedback. The CLI uses the adjacent
`taking-feedback/scripts/decision.py`. Use
`--decision-script` for an explicit override; tests support `DECISION_SCRIPT`.

Run the existing regression tests from the skill folder:

```sh
python3 -B -m unittest discover -s scripts -p 'test_*.py' -v
```
