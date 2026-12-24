# Replay a Cstack design review

This source-only exercise isolates one design decision in Endo. It uses the
architecture sections of the selected Cstack guides and the actual discussion
instructions. It skips implementation, builds, naming review, the full design
inventory and acceptance. It cannot certify a change or measure full-review
performance.

For a small independent case that exercises a fourth proposal and two code
rechecks, follow the [handoff trial](grading.md#small-handoff-trial). Keep its
grading notes and future inputs outside the reviewer's workspace. Record
invalid replies as failed attempts even when the prose answers the question.

Start in the Cstack repository. Give `--repo` an Endo checkout containing the
original Git objects. `prepare` reads blobs with `git show`, leaves the checkout
alone and makes no model calls. Choose a new output directory for each trial.

```sh
python tests/review_replay/replay.py prepare validation/trial \
  --repo ../worktrees/Endo/session-feature-20261222 --rounds 3 4
```

| Round | Revision | State at the original review |
| --- | --- | --- |
| 1 | `c1ee533` | Both follow-up fixes, before review |
| 2 | `a1853db` | First repair and response |
| 3 | `e5d38d0` | Original reviewer closed the architecture objection |
| 4 | `b997746` | Final cleanup |

Use `--rounds 1 2 3 4` to replay every revision. The default is 3 alone.
`--skills /path/to/c-stack/skills` selects a different copy of the guides.
Use `--compact` for compatibility with the original pilot; default excerpts
also include the project matching and edit restoration helpers.

Inspect the numbered snippets and freeze the grading criteria before a trial.
Each command prints the path to one prompt. No command launches a model.
Send only that prompt to an authorized reviewer in a fresh, empty workspace.
Record the model, effort and conversation ID. Resume that conversation for
each subsequent turn, including after a new revision.

```sh
python tests/review_replay/replay.py review validation/trial
python tests/review_replay/replay.py discuss validation/trial
python tests/review_replay/replay.py discuss validation/trial --plan /path/to/proposal-v2.md
# Only after the reviewer agrees and the author confirms this version:
python tests/review_replay/replay.py review validation/trial --plan /path/to/proposal-v2.md
```

The default author message is a reconstructed argument with illustrative Rust
sketches. For a fixed comparison, use the same argument and number of turns.
For a manual debate, send each new proposal in its own file. The runner saves
the exact prompt. Save each discussion reply as `answer.json` beside its prompt.
The replay checks every answer with the launcher's current reply format and
anchor syntax. Verify the cited lines against the excerpts separately. Selecting
older guides with `--skills` does not select an older validator.
The next review requires the latest reply to say `agreed` and the author to
resubmit that same plan with `--plan`. A missing reply, unresolved objection
or blocked plan cannot advance. Use `diagnose` to end a failed trial. Only
`review` advances the revision. No
step touches the original delivery ledger. Never send the grading criteria in
a plan. The reviewer receives inline excerpts in an empty directory, with tool
use prohibited; a tool call invalidates the trial. Inspect traces before scoring.

After scoring a miss, ask about it in the same session:

```sh
python tests/review_replay/replay.py diagnose validation/trial
```

This reveals the target and permanently ends scoring for that session. Compare
fresh trials by holding the source and author argument fixed. The diagnostic
reply cannot earn credit. A failure or interrupted turn leaves its evidence in
place; start a fresh trial to avoid counting an ambiguous response.

Offline runner tests: `python -m unittest discover -s tests/review_replay`.
