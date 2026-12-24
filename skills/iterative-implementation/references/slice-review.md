# Keep a review conversation going

Only the lead spends reviews. Confirm permission, the selected reader CLI,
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
python3 scripts/check_implementation_plan.py review /evidence/plan.json --root /source --slice A --brief /evidence/brief.md --reader opus --reason 'Check the whole feature' --final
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
[the pinned parsers](../../design-review/inventory.py). Select the authorized
`--reader` on the first launch: `opus` (Claude Opus 5.6 Medium), `astra`
(GPT-6.3 Astra Medium) or `neon` (Neon High). No automatic fallback.
Retries and rechecks inherit that choice. Each role has a stable working directory.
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

First reread the original user request preserved in the launch. Compare it
with both reports. Which request or existing guarantee would be lost? What
did a previous review establish that must hold on other paths? A question
can introduce an expensive assumption. Ask what happens without that work.
If a cosmetic rename alone would cost a round, consider leaving it alone.

For every completed pair with `essential` or `decision` findings, start a
discussion before changing the code, even if the first discussion was in
an earlier round. Keep the same design reader. A reviewer proposing `edge`
means you still judge the trade-off and disclose any accepted limitation.
Reopen discussion on a clean reviewed checkout if an experiment or partial
implementation undermines agreement. Preserve partial work separately.

Check the [reconsideration rules](implementation-record.md) after the pair.
For an identical open objection, retain its comparison. If the design is still
unsettled, continue the conversation without duplicating the ledger entry.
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
python3 review.py --history /evidence/reviews --discuss /evidence/proposal-v2.md
```

The [reviewer](../../design-review/references/discussion.md) checks your argument
against the same commit. Talk directly to each other. Answer the point the
reviewer made, explain where you disagree and show what you learned. You can
ask a follow-up in a short file while investigating. When the design changes,
send the complete revised plan with the same command. Preserve each version.

Use a single refined plan per revision. A complete proposal includes these
lines with real content and accounts for every open design ID. Keep any
additional stable decision headings the implementation ledger needs.

```md
# V2
Action: change
Request: exact excerpt from the original request
Decision: D1 … what each side established, ownership, callers and order
Alternatives: what would break without the work and what each option costs
Verification: expected behavior on success, interruption and the unaffected path
Limitations: deliberately omitted cases, impact, likelihood and cost, or none
```

`change` is the default. It requires a fresh review of changed code before
delivery. Use `Action: retain` only if both sides agree this revision needs
no edits. Outstanding essential findings still block delivery. Each section
may span multiple lines. Send ordinary questions without a `# V2` heading.

When the reviewer asks for an experiment (`blocked` with `needs`), agree on
the discriminating outcome before running it. The author runs the smallest
check in a disposable copy, preserves any patch and log, and attaches
`--experiment /evidence/result.json` to the next `--discuss`. Give the full
reviewed `head` SHA and strings `prediction`, `command`, `observed`, `limits`
describing the test, control, results and uncertainties. Keep credentials out.
The launcher preserves the report; it cannot establish that a test ran.

Settle consequential choices before coding. For `open`, keep working through
the objection. For `agreed`, check that you both mean the same complete proposal
and accept its trade-offs. If you disagree, say why and continue. For `blocked`,
identify what would settle it. Investigate missing evidence; if only a test can
answer it, agree on a small experiment and its success criteria. Bring genuine
product decisions or irreconcilable trade-offs to the user. If authorization
runs out, report the unresolved decision. Never infer agreement from silence.

After `agreed`, if you agree too, explicitly sign the exact same file on the
clean reviewed head. A new discussion supersedes that approval. Use this
same proposal for all matching architecture decisions in `replan`.

```sh
python3 review.py --history /evidence/reviews --approve /evidence/proposal-v2.md
```

There is no exchange limit. The history retains `discussion-NNNN/answer.json`,
then sibling folders ending in `-2`, `-3` and so on. Retry interrupted exchanges
on the unchanged checkout. Return to discussion in any later round that exposes
a consequential new choice. Record the agreed plan and why it works in the
fresh proposal for `replan` when required. Discussion never closes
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
requires `--root`, `--history`, `--base`, `--request`, `--brief`, `--reason`
and the initial `--reader`. Supply the original shareable user wording in
`--request`; use the brief for scope and dated approved clarifications. Keep
the request unchanged. This cannot resume a plan-bound history or certify delivery.
At delivery run `python3 review.py --history /evidence/reviews --outcome`.
Read the remaining IDs and tell the user which limitations were deliberately
accepted, when they matter, their effect and why further work wasn't justified.
Check `prior_limitations` against the delivered code. Drop superseded cases,
and distinguish a proposed deferral from a limitation you actually accepted.
Never present unverified risks as observed failures or unresolved work as done.
