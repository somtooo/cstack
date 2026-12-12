# What Neon and Opus did with Cstack

Both agents improved a design after another engineer challenged it. Both also
left a requirement at risk. The clearest success came during implementation:
when a proposal called for duplicating a calculation, both agents found a way to
use the code that already worked.

## Designing Focus Mode

We gave each agent the same product brief and a copy of Zed from before Focus
Mode existed. A visible agent panel should fill unused editor space without
changing its normal size. The preference belongs to one workspace and must
survive reopening. The agents could read source and run small experiments, but
couldn't build or launch Zed.

Each challenger first investigated the code without seeing the proposal. Then it
read the other model's proposal. Each author returned to its own session to
decide which objections to accept. Here's what changed:

- **Neon** fixed a path where Vim could resize a panel despite the new rule.
  It kept a separate database schema and a way to finish pending writes on quit.
  But it still converted a flexible panel to a pixel width. More seriously,
  while rendering a dock it would ask the workspace which dock was expanded.
  The workspace would try to read the very dock GPUI was updating. Neon checked
  whether the workspace was free to read, but not the dock. This is a conflict
  in the proposed call sequence, not an observed crash.
- **Opus** changed its design to use the dock already available to the caller,
  removed a fallback that shared preferences across workspaces and put writes in
  order. But its own SQLite experiment showed a new workspace inheriting a deleted
  workspace's preference when SQLite reused the ID. Opus accepted that because
  neighboring features have the same problem. It also left open whether quitting
  immediately after a toggle could lose the change.

The [earlier Focus Mode comparison](focus-mode-evaluation.md) describes the
implementation we used for reference. Its detailed redesign came **after** a
working implementation. We used it to identify risks, not as an answer that
initial proposals had to match.

## Reviewing the first working implementation

Two fresh sessions reviewed the same historical change, without the later
redesign. Both found that Focus Mode changed how panels move, spread preference
restoration across five paths and put a fork-specific migration in upstream's
numbered history. Both used SQLite models to examine upgrades. Opus also modelled
how swapping panels changes which one stays visible.

Both recommended removing the pixel-width override and extra redraw and letting
the existing layout engine size the opposite dock. **Neon found that simplification
in review even though it missed it in planning.** Seeing the workaround and the
code needed to maintain it gave the reviewer something concrete to question.

Neither review was a safe replacement for implementation checks. Opus suggested
hiding the resize handle would also cover resets. But `ResetActiveDockSize` and
`ResetOpenDocksSize` call `reset_panel_sizes` without touching that handle.
Neon identified possible focus failures on modal dismissal, but its source trace
didn't demonstrate what users would see. Both reviews were focused assessments,
not full reviews or live UI tests.

## Implementing a slice

The proposal for a small ledger CLI called for a second function to total records
from standard input. Both agents passed the input stream to the existing
`summarize` operation instead. Each preserved the proposal, recorded the change
of plan, made one local commit and stopped before independent review as asked.

Both passed 20 external checks: five workloads, each with two line endings, read
from a file and a pipe. An extra check **outside the original criteria** exposed
a difference. With `PYTHONIOENCODING=latin-1` and UTF-8 input for `café`, Neon's
version printed `USD 120` from the file but nothing from the pipe. Opus used the
same decoding for both and returned the right total. The original checks missed
that difference. This exercise covered one slice, not a complete feature delivery.

## Investigating feedback and choosing work

Both agents reproduced a reported total of `USD 500` instead of `USD 380` with
the real CLI. They traced it to filtering negative amounts, not parsing them.
Both rejected an impossible missing-currency example and a needless second pass
over the records. Neither edited the application during diagnosis.

Both chose the right kind of work and stopping point for eight out of eight
requests. We explicitly told them to load Cstack. That tests interpretation,
not whether an editor automatically discovers Cstack or whether every playbook
works end to end.

## What changed after the runs

We tightened [Architect](../skills/architect/SKILL.md#L32) in two places. When
tracing a call, check what the caller still holds. When a design fails a stated
requirement, don't accept it just because adjacent code has the same flaw.

We tried those instructions on a different problem in fresh sessions: add an
optional byline to a publishing API. The byline must survive reopening the file,
and a failed publish must leave neither the release nor the byline behind.

Both agents demonstrated that starting another transaction inside a callback
fails. Both used the transaction that `publish` already owned, kept the existing
callback signature and checked rollback and reopening with real SQLite files.
Opus put the byline in the release row. Neon chose a separate table to protect
possible direct SQL readers, though it didn't establish that any such client
relied on the exact column count. Opus also demonstrated that a callback which
commits early defeats rollback. No supplied callback did that; the guarantee
depends on callbacks leaving transaction control to `publish`.

These runs show the agents can apply the instructions. They don't establish that
the edits caused the result. We didn't run the old instructions on the byline
problem or rerun Focus Mode after the edit. We kept the change small rather than
adding a checklist for every mistake.

## How to interpret the evidence

- The main runs used `0ee5f40`. Only the byline exercise used `a34f9f0`.
  Neon ran through `agy` with `gemini-4-neon-high` and high effort. Opus ran
  through OpenCode with `claude-agent/opus#high`.
- We used separate checkouts and sessions, with prior answers and grading notes
  hidden. The historical review used `da82b47f..ed0d859c` in a reconstructed
  repository that omitted two planning files from the original change. The
  challenger reviewing Opus received experiment command excerpts and output,
  but two referenced script files were missing. It ran its own layout model.
- The evaluator knew which model wrote each answer. One attempt per model per
  task gives examples of decisions, not a model ranking. No Focus Mode code
  was reimplemented.
