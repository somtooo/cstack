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
`self_review` and `review` until the new work has been checked. Record the next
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

Add `naming_audit` rows for surviving feature names raised by the design and new or
changed identifiers with a durable responsibility. Each row needs `name`, an honest
`description`, a `decision` explaining rename, removal or retention, and an `evidence`
link. Do not rename unrelated symbols merely to follow a historical suggestion.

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
to the existing launch directory before self-review. Keep the same cycle label for unresolved work. The directory contents stay outside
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

Run `ready` before launching the reviewer. Freeze the source, implementation plan
and all linked code and evidence files, including files outside the checkout.
Save the checker's `digest` output before launch and recompute it afterward. The
digest includes the implementation plan and the contents of every linked code and
evidence file. If it changed, keep the report but do not accept it for the changed plan.

Give the reviewer requirements and recorded deviations as claims to challenge,
not prior approval. Follow [the review launch guide](slice-review.md), then investigate
its findings through [taking-feedback](../../taking-feedback/SKILL.md). Add `review`
only after that review actually ran and the findings were resolved. Copy `prompt`,
`trace`, `report` and `session` from the recorded reply. The runner binds those
files to the request, mode and revision even when there are no findings.

```json
{
  "slice": "A",
  "mode": "focused",
  "launch": {"path": "/evidence/reviews/launch-0001.json", "sha256": "actual hash"},
  "snapshot": {"root": "/source/worktree", "head": "full SHA", "tree": "content digest"},
  "plan_digest": "digest saved before review",
  "reviewer": "actual model and effort",
  "session": "actual execution/session reference",
  "disposition": "no-blocking-findings",
  "prompt": {"path": "/review/.design-review/draft.prompt", "sha256": "actual hash"},
  "report": {"path": "/review/design-review.md", "sha256": "actual hash"},
  "trace": {"path": "/review/.design-review/defense.jsonl", "sha256": "actual hash"},
  "triage": {"path": "/evidence/triage.md", "sha256": "actual hash"},
  "execution": {"path": "/evidence/review-status.json", "sha256": "actual hash"}
}
```

Copy `cycle` and `round` from the reserved launch into the execution JSON. Record
`mode` as `focused`, `repair` or `full` in the review. For a `full` review use `accepted --final`
with the last slice ID. No separate focused acceptance is needed. The execution
JSON must include `base` equal to
`feature_base` and `commit` equal to the clean candidate HEAD. Set `report` to the
review checkout's `design-review.md`. Final acceptance reruns the bundled design
checker there against that range. Keep the review checkout separate so its files
don't alter the candidate. If commits are forbidden and the candidate isn't already
committed, report that full review is blocked rather than reviewing an older HEAD.

The execution JSON needs `status: complete`, `exit_code: 0`, the same `session`,
and identical `before`/`after` source snapshots matching the candidate. Record actual
runner output, not predictions. A source-only comparison misses changes to external
linked evidence. Retain the plan digest from before and after the review as well.
A timeout, empty report or unresolved preservation failure cannot support acceptance.

In the triage file, give each finding from this conversation one line, including
those closed in earlier rounds. Use the IDs printed by `record` (`F-1` becomes
`F1`). Use `verified`, `rejected`, `withdrawn` or
`mechanical` and cite the evidence. In final triage prefix the earlier reviewer's
IDs with `iterative.` so the two reviewers can both use `F1`. For example:

```text
iterative.F1: verified The new caller uses the shared operation; see repair.diff:27.
F1: rejected Both base and candidate reject that input; see comparison.log:9.
```

A promise to fix something is not verification. Leave unresolved items open;
they block acceptance. With no findings, say so. Reuse this triage in the repair
record when it also contains the required repair details.

For substantive repairs, update the implementation plan and point `decision` to the
latest pre-edit repair record; give the reviewer earlier decisions too. Run `ready`
and save its digest before asking for a recheck. One review can cover the repair
and the slice or whole feature if requested up front. Preserve both snapshot
formats. Never backfill a broader scope into an earlier review.

When only permitted mechanical fixes remain, accept the revision actually reviewed
before making those fixes. Record and validate the cleanup in a new plan revision,
and let the next planned review cover it. Do not pass `accepted` with a stale review
record or add a paid round solely for that cleanup.

If this is the final handover and no later review is planned, retain `accepted --final`
for the reviewed revision and run `ready --final` with current self-review and checks
after the mechanical cleanup. Report exactly which edits were not independently
reviewed. This policy does not waive fresh review for substantive changes.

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
