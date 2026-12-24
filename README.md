# Cstack

Cstack helps engineers build software iteratively with coding agents. Tell the
agent what you want. It chooses a playbook and reads the skills it needs.

Start with the problem. Understand the system. Spend time on the few decisions
that other code will depend on. Build in small steps and let what you learn
change the design.

## Install

Run this once to use Cstack across projects:

```sh
git clone https://github.com/somtooo/cstack.git ~/.agents/skills/cstack
```

Start a new agent conversation and ask: “Cstack, how does this project start up?”

To update, run `git -C ~/.agents/skills/cstack pull --ff-only`.

## Use it

| Try asking | What you get |
| --- | --- |
| “Cstack, why does this request sometimes run twice?” | [Investigation](skills/cstack/playbooks/investigation.md) — an explanation, without edits |
| “Cstack, fix the duplicate requests.” | [Bug fix](skills/cstack/playbooks/bug-fix.md) — a correction checked against the original failure |
| “Cstack, add offline support. Show me the design first.” | [Feature delivery](skills/cstack/playbooks/feature-delivery.md) — a proposal before implementation |
| “Cstack, simplify retries without changing the API.” | [Refactoring](skills/cstack/playbooks/refactoring.md) — simpler code and evidence that callers get the same results |
| “Cstack, would our reviewer have caught this regression?” | [Evaluation](skills/cstack/playbooks/evaluation.md) — a fresh attempt without the answer, compared with what happened |

Read [how we build software](skills/cstack/philosophy.md) for the thinking behind
the playbooks. The agent commits verified work locally. Publishing and paid reviews need permission.

Before choosing a design, the agent checks [project constraints](skills/principle-project-constraints/SKILL.md)
and compares what two approaches would cost to deliver the same outcomes.

When you authorize a full [design review](skills/design-review/SKILL.md), two
independent sessions work in parallel. One flags confusing names before seeing
the code, then checks whether those names hide a design problem. It verifies
that a name suggesting a simple property really is just a read. The other
reads the change against the brief and compares how callers handle each
responsibility. It records what looks wrong before investigating each concern.
A factual mistake can be withdrawn. A real maintenance cost still reaches the
author, even when the reviewer understands why the code works that way.
Both report concerns without recommending fixes. The author verifies the work.
Every changed revision goes back to the same two readers in parallel. A round
counts only when both finish. Stop after four completed rounds, or sooner if
the user set a lower limit.

When a review challenges the architecture, the author goes back to the original
code with everything learned from building the feature. Before a costly change,
the author takes disputed assumptions back to the same reviewer. For example,
agreeing that two totals must match doesn't mean both screens need to store a
copy. The reviewer can ask the author to test what happens when a price changes.
This conversation needs permission and doesn't count as a review.
The author decides what to keep, change or replace and records why before editing.

The [review launcher](skills/iterative-implementation/references/slice-review.md)
prepares a task for each subagent. Set `--reader` to the authorized model and
effort as your agent host names them. Use the host's subagent tool to start
both readers and resume those same conversations on later turns. The script
checks their work and records the session IDs you supply.
Supply the original request separately from the author brief. Both participants
approve the same revised plan before consequential edits, then review the
changed code. The launcher needs `uv` for the Rust and Python change inventory.
On first use `uv` downloads the pinned Tree-sitter packages. Other languages need
manual inspection.

## Check changes

With Python 3.9+, Git and `uv` (Python 3.10+ for the parser), run:

```sh
python3 -B scripts/check-skills.py
python3 -B -m unittest discover -s tests
python3 -B -m unittest discover -s skills/taking-feedback/tests
python3 -B -m unittest discover -s skills/design-review
python3 -B -m unittest discover -s skills/iterative-implementation/scripts
```

These commands check the files and scripts. See [how Neon and Opus used Cstack](docs/playbook-evaluation.md)
for the decisions they made on real code and the mistakes they missed.

Some skills were adapted from Lauren Tan's P-Stack. See [origins](docs/skill-origins.json)
and the [MIT license](docs/PSTACK-LICENSE).
