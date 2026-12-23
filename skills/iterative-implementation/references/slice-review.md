# Keep a review conversation going

Only the lead spends reviews. Confirm permission, `agy --help`, `agy models`,
the user's limits and room for the final pair. Use one history directory outside
the source tree from planning through delivery. Never reset it to get another turn.

## One review is two readers

Launch naming and design in parallel. Keep both conversations from the first
checkpoint through final acceptance. A focused checkpoint is optional when a
mistake would be expensive to undo. Otherwise go straight to `--final`. Both
read the cumulative change; the final review covers every delivered slice.

The implementation launcher includes the original requirements from the checked
slice decision separately. Keep that file limited to the shareable request and
clarifications, without secrets, unrelated history or evaluator notes. Write
the author brief separately: approved decisions, constraints,
exclusions, what this revision promises and what is deferred. No conversation
history, other verdicts, author ledger or proposal. Include design passages only
when asked to check conformance. The runner pins the original base and candidate.

## Launch

From iterative-implementation, after author verification and local commits:

```sh
python3 scripts/check_implementation_plan.py review /evidence/plan.json --root /source --slice A --brief /evidence/brief.md --reason 'Check the whole feature' --final
```

The command repeats readiness and checks the range. The software design reader
gets a standalone clone and the brief. Its private map accounts for every changed
operation and file. The first turn records concerns. The second investigates
them without deciding which costs the author should accept.
The naming reader starts with only names and declaration kinds.
The launcher validates and saves that reading before resuming the same session
with a clone and the brief to investigate flagged names and verify possible accessors. On later revisions it
removes the clone for the first pass, but the session remembers earlier turns.
Inspect unsupported files yourself. Use a clean author checkout from the start;
isolate unrelated files rather than deleting them. Keep evidence outside the
checkout. Both roles need `uv` for
[the pinned parsers](../../design-review/inventory.py). The runner uses
`agy --model gemini-4-neon-high --effort high --mode auto --sandbox --output-format stream-json`
and adds `--conversation ID` on rechecks. Each role has a stable working directory.
The launcher passes recorded disagreements to their original readers. Naming
sees the explanation only after its independent first reading, during source
investigation. Use `--design-reply FILE` for additional design evidence.

## Count completed pairs

The default maximum is four completed rounds. `--limit` can lower it. A planning
challenge is separate: reserve one if authorized using
`python3 scripts/check_implementation_plan.py reserve --mode challenge --history /evidence/reviews --reason 'Check a costly assumption'`.
There is no separate call budget. Individual investigations are part of a round.

If either reader fails, the pair is unfinished. Don't edit the candidate or
act on the other reader's report yet. Resolve any provider failure first.
Repeat the identical command
on the same candidate, ledger, brief and replies. The launcher keeps completed
work and resumes only unfinished readers. If investigation failed, the reader
continues from the frozen first reading. Read the reports from all attempts
in that round. If the launcher died before saving its reply, confirm both workers
stopped and run `python3 ../design-review/review.py --recover /evidence/reviews`
first. Never reset history to get more rounds. Finish older histories using their
original launcher; they cannot certify this format.

## Talk through a consequential decision before editing

Check the [reconsideration rules](implementation-record.md) after the pair.
For an identical open objection, retain its comparison and respond on recheck.
For new or reopened objections and changes to the evidence or responsibilities,
write the fresh Architect proposal before editing. Send the same design reviewer the actual plan file.
Identify the disputed IDs. Trace a real caller in the base and reviewed code,
then show proposed interfaces, caller code and the order of operations for
each serious alternative. Label sketches. Explain ownership, failure and
interruption, which work disappears, remaining costs and how to verify behavior.
Separate user requirements and platform constraints from choices you can change.
Omit secrets, private notes and unrelated history. Within the authorized model
budget, run from the design-review skill:

```sh
python3 review.py --history /evidence/reviews --discuss /evidence/proposal-v1.md
```

The [reviewer](../../design-review/references/discussion.md) checks your argument
against the same commit. Read the printed answer. Investigate any remaining
question. If new evidence changes the argument, send a new complete version
with the same command, explaining what changed. Preserve each version. Aim
for agreement before coding. Stop when settled, when neither side has new
evidence, or after three successful exchanges per pair. The history retains
`discussion-NNNN/answer.json`, then sibling folders ending in `-2` and `-3`.
Retry interrupted exchanges on the unchanged checkout.

Record the outcome and any remaining disagreement in the final proposal for
`replan`. With no discussion budget, record the limit and test the strongest
objection yourself. The author owns the decision. Escalate unresolved product
choices to the user when guessing would be costly. Discussion never closes
findings, involves the naming reader or spends another implementation round.
Only a new paired review can assess changed code.

## Respond and recheck

Read both `concerns.md` files. Respond to observations, not private notes.
[Investigate feedback](../../taking-feedback/SKILL.md) and follow the
[implementation record](implementation-record.md), including `replan` for
fresh challenges before editing. Commit verified changes, then return to
both readers. This includes renames. If nothing changed, account for all IDs and
check acceptance against the reviewed revision. After four rounds report open
issues and unreviewed changes rather than asking for a fifth or claiming success.

For an assessment without a delivery plan, [review.py](../../design-review/review.py)
accepts `--root`, `--history`, `--base`, `--brief` and `--reason`. Include the
user request in the brief. This cannot resume a plan-bound history or certify delivery.
