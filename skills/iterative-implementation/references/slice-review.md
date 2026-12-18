# Keep a review conversation going

Only the lead spends reviews. Confirm permission, `agy --help`, `agy models`,
the user's limits and room for the final pair. Use one history directory outside
the source tree from planning through delivery. Never reset it to get another turn.

## Choose the scope

A costly decision that affects later work may deserve a focused checkpoint.
Request `--role naming` or `--role design` if only one perspective matters.
Don't buy a review per commit. A single-slice feature normally goes straight to
`--final`: a fresh pair reads the whole change in parallel. A single role is never
full acceptance. Resume each conversation for corrections within its phase.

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
Pass `--design-reply FILE` to the software design reader only. Naming rechecks
receive the revised inventory, never a defense of the implementation. To retry one failed reader or pursue a
question on the **same** final revision, use `--final --role design` or `--final --role naming`.
This costs another round. A partial reply alone cannot pass:
the other reader must already have completed the identical range, brief and plan.
If any of those change, request both roles again. Reviews predating the whole-design check still count against the budget but cannot certify the new format or supply its sibling. Finish an
in-progress review with its original version or, within budget, request a new pair.

For a standalone assessment without an implementation plan use
[review.py](../../design-review/review.py) with `--root`, `--history`, `--base`,
`--brief` and `--reason`. It defaults to full unless you specify one role. Use `--mode full --role design`
for a single final design follow-up.
For standalone review include the user requirements in the brief. Standalone reviews have no author ledger: they cannot certify a plan or resume its history. Both routes use the same budget and report checks.

## Count rounds and calls separately

One coordinated assessment counts as one round. Reserve two calls per reader
(four for a pair). Only attempted calls count afterward. If no
names are flagged, the launcher skips the second naming call. Set
`--limit` for total assessments and `--call-limit` for total authorized calls.
Both limits persist. Reserve a planning challenge once, before implementation,
with `python3 scripts/check_implementation_plan.py reserve --mode challenge --history /evidence/reviews --reason 'Check a costly assumption'`.
It counts against the user's limits but not the four implementation rounds.

After two rounds, [rethink the disputed design](../../architect/SKILL.md) from the
requirements. Record `--reassessment` for round three. Stop if the same problems
persist. A fourth needs `--progress` and `--preservation`: what improved and how
you know earlier fixes held. Never launch a fifth. Give the user the outstanding
decision and evidence instead.

## Resolve the objections

Use each role's `concerns.md` from the reply. The launcher formats the location,
observation and either a neutral design question or an optional naming smell flag. Don't forward CLI summaries, private audits or
suggested fixes. Use the launch history for verdicts. The private report preserves the original
observations, including mistakes; its `investigations` hold the counterevidence. Keep prompts, traces, replies and partial reports. An interrupted
attempt still counts. If the launcher itself died before writing a reply,
confirm both processes have stopped, then run `python3 ../design-review/review.py --recover /evidence/reviews`
to retain completed turns and mark the rest interrupted. Never retry silently or accept a partial pair.
[Investigate the claims](../../taking-feedback/SKILL.md) and verify changes yourself.
Respond by ID with evidence, including disagreements. Keep the architecture
comparisons in the plan, not just in a reply to the reviewer. Use the
[implementation record](implementation-record.md) to account for all IDs. Don't
buy another round just to acknowledge a mechanical correction.
