# Keep a review conversation going

Only the lead launches reviews. Check permission, the user's spending limit,
`agy --help` and `agy models` first. Don't substitute a model silently. Give the
reviewer an isolated checkout, access to history and a shell, disposable test data
and somewhere to write evidence. Confirm they can actually run targeted checks.

## Choose the reviewer

- **Focused:** When an early decision affects later work, ask one reviewer to
  [review the cumulative change](../../design-review/SKILL.md) in focused mode.
  Resume that conversation for later checkpoints. Don't buy a round per commit.
- **Repair:** For a substantive correction, include the [repair questions](../../taking-feedback/references/repair-review-prompt.md)
  in the next review. Use `repair` only for a separate intermediate recheck.
- **Full:** Start a new conversation for the complete feature, even if you skipped
  intermediate reviews. Request [full design review](../../design-review/SKILL.md)
  on a clean checkout. Resume this reviewer in `full` mode for final corrections.
  Keep each revision's checkout and evidence separate.

Give both reviewers the request and exclusions, original design, implementation
plan and deviations, repository guidance, original feature base, exact candidate,
tests, known limits and any extra questions. Explain what's intentionally unfinished.
For the first full review, ask the reviewer to form their own judgment before
reading earlier verdicts. Then reconcile the decisions. On follow-up, show the
changes since the last turn and respond to each objection with evidence.

## Spend a round only when it can change the decision

Keep one `review_history` directory for the feature. A proposal challenge uses
`--cycle proposal --mode challenge` once, before implementation. Follow the
planning brief. It counts against the user's total, not the four code reviews.

Count every substantive review attempt, including interrupted launches, across
all slices, labels and modes. Drafting and checking the same report on unchanged
code are one round, but can cost two CLI calls. Respect limits on both; don't
start if you can't afford the correction. Save room for final review. After two attempts,
return to the requirements and [rethink the disputed design](../../architect/SKILL.md).
Before round three record what you learned with `--reassessment`. Stop after three
if stuck. Round four needs both `--progress` and `--preservation`: what improved,
and which check shows earlier fixes still hold? Never launch a fifth. If blocked,
show the user what remains and recommend a way forward.

After `ready`, save the plan digest. From the implementation skill directory,
reserve immediately before launch. Add `--limit N` for a user-specified total;
the limit persists. If reservation fails, don't launch.

```sh
python3 scripts/check_implementation_plan.py reserve --history /evidence/reviews --cycle feature --mode focused --reason 'Check the shared operation before migrating callers'
```

Keep the returned descriptor for `review.launch`. From the implementation skill
folder, run the [reviewer](../../design-review/review.py) with a separate checkout
and the brief. Pass the plan's `feature_base` as `--base` for every recorded
review, including follow-ups. Pass `--conversation ID` for the launch's `resume` and
`--independent-of ID` for `independent_of` when present. Use `--mode full` for
final review. For `repair`, use focused mode with the repair questions.

```sh
python3 ../design-review/review.py --root /review --brief /evidence/brief.txt --mode focused --base BASE_SHA --request /evidence/reviews/launch-0001.json
```

The runner uses `agy --model gemini-4-neon-high --effort high --mode auto --sandbox --output-format stream-json`.
It asks the same reviewer to defend or withdraw findings before returning the
report. Keep both prompts and traces in the checkout's `.design-review/` folder.
Monitor progress without imposing a default deadline. Check the exit status,
source and plan digest. Only use the returned report, never the draft.

Record the returned `result` before reserving another round. Only a successful
run produces this record. Keep it with its checkout; don't copy reports between runs.

```sh
python3 scripts/check_implementation_plan.py record --launch /evidence/reviews/launch-0001.json --result /review/.design-review/completed.json
```

Without findings the runner uses `draft.jsonl` and skips the second call.
For an interrupted run, replace `--result` with `--trace PATH` to retain the
failed stream, even if empty.
If the second call failed before producing a session ID, use the first trace
with `--incomplete` so the reviewer can be resumed. If the CLI reported success
without a usable report, give the reason with `--incomplete` instead. Neither
case counts as acceptance.
Follow the [implementation record](implementation-record.md) to resolve findings.

A clarification asks about existing evidence on unchanged code. Resume the same
session, keep the exchange and respect spending limits. It cannot certify new
work. A new assessment counts as a round, whatever you call it.
