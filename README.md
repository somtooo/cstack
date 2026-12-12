# Cstack

Cstack is a collection of engineering playbooks for coding agents. Tell the agent
what you want. It chooses a playbook and reads the skills it needs for that job.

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


Cstack [starts with the user’s goal](skills/cstack/philosophy.md). The agent looks
for code it can reuse and revises the design as it learns. It commits verified
work locally. Publishing and paid reviews need permission. Implementation reviews
use Neon High through `agy`.

## Check changes

With Python 3.9+ and Git, run:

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
