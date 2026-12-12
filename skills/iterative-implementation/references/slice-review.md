# Launch an independent review

The lead agent decides whether to spend a review, records the launch and starts the
reviewer. Other agents return findings; they never start another review. Check
model availability before reserving a launch. Respect any tighter user limits. A failed
attempt does not authorize a retry. Do not pay just to approve mechanical cleanup.

## Before implementation

For an optional design challenge, use the reservation command below with
`--cycle proposal --mode challenge` before sending the first message. Use the
budget for the whole feature. Keep the same history directory for implementation.
Only one challenge is allowed. It needs no code or `ready` check and cannot count
as a review of the implementation. Follow the planning instructions for the
brief and model, not the code review instructions below.

## Before spending a round

Use the plan’s `review_history` directory for the whole feature, including after
resuming. Give the same unresolved work the same `--cycle` across fixes, slice
names and reviewers. A genuinely separate review of the finished feature can start
its own cycle; renaming an unresolved problem cannot. All cycles share the user's
total limit. Count attempts, including empty responses and interrupted launches.

- Before round 3, return to the requirements. Use [architect](../../architect/SKILL.md)
  to reconsider why the first two rounds failed. Record the conclusion with
  `--reassessment` before trying again.
- After round 3, stop and ask the user if the same problems recur or the fixes
  introduce new failures. Only spend a fourth round if `--progress` identifies a
  material improvement and `--preservation` cites evidence that earlier fixes hold.
- There is no fifth round. If still blocked, explain the remaining problem and
  recommend what to do. A clean result needs no retry.

After `ready`, save the plan digest. Immediately before each authorized launch,
run this from the implementation skill folder, substituting the real values:

```sh
python3 scripts/check_implementation_plan.py reserve --history /evidence/reviews --cycle order-validation --mode focused --reason 'Check submission and import together' --limit 3
```

`--limit` is the user's total authorized launch count, not a default of three.
Omit it if no numeric limit applies. A recorded limit persists across cycles;
omitting it later cannot increase the budget. A blocked reservation means **do not launch**.
Keep the returned descriptor for `review.launch`. The script records an attempt;
it cannot grant permission, recognize relabeled work or judge the evidence.

## Give the reviewer the context another engineer would need

Supply the feature brief and exclusions, original design, initial and current
implementation plans, deviations and reasons, earlier findings and fixes, repository
guidance and checks. Specify the original feature base and exact candidate. Show
the cumulative diff, what remains deliberately unfinished and any extra requests
such as bug finding. Ask the reviewer to read the existing code before judging it.

- `focused`: give [design-review](../../design-review/SKILL.md) and request focused
  mode explicitly. For slice B include A and B together.
- `repair`: use the [repair prompt](../../taking-feedback/references/repair-review-prompt.md).
  If this review should also accept the slice, include its focused scope and evidence.
- `full`: give design-review in full mode, a separate clean checkout at the exact
  candidate commit and the explicit original base. Keep that checkout and its
  reports available for final acceptance. Never substitute the last slice's parent.

Check `agy --help` and `agy models`. Use `agy --model gemini-4-neon-high --effort high --mode plan --sandbox`. Monitor
progress without giving the reviewer a default deadline. Keep the prompt, trace,
session, report and execution record. An empty answer is incomplete even after exit
zero. Confirm the process stopped before changing source or starting another job.
Recheck the source and plan digest before relying on the review.
