# c-stack

A small collection of skills for turning a feature description into a
well-designed, tested change that is ready for a pull request. It has
**one playbook: feature delivery**. It does not automatically start other agents,
publish changes or install skills globally.

## Start here

Read **[the cstack entry skill](skills/cstack/SKILL.md)**, then its
**[feature-delivery playbook](skills/cstack/playbooks/feature-delivery.md)**.
The entry introduces the skills. The playbook explains when to use them, from
planning through handover. Each supporting skill explains how to do its part.

The skills live under `skills/` and are not installed globally. To use one, load it
with your agent's skill tool or read its linked `SKILL.md`. There is no extra command
or service to install. These local drafts can be finalized before deciding how to
install them.

## Skill map

| Skill | Role |
| --- | --- |
| [cstack](skills/cstack/SKILL.md) | Start here for the feature-delivery playbook and skill list |
| [plan-feature](skills/plan-feature/SKILL.md) | Make a plan with the user or propose one yourself |
| [iterative-implementation](skills/iterative-implementation/SKILL.md) | Implement and check one part of the plan at a time |
| [taking-feedback](skills/taking-feedback/SKILL.md) | Investigate feedback and finish the necessary fixes |
| [design-review](skills/design-review/SKILL.md) | Review how the completed feature fits into the codebase |
| [hyprland-app-test](skills/hyprland-app-test/SKILL.md) | Test desktop apps on Hyprland |
| [split-to-prs](skills/split-to-prs/SKILL.md) | Split a change into smaller pull requests |
| [diff-review-site](skills/diff-review-site/SKILL.md) | Create an explained diff website when requested |

### Skills used during planning

[plan-feature](skills/plan-feature/SKILL.md) uses these supporting skills as needed:

| Skill | Role |
| --- | --- |
| [how](skills/how/SKILL.md) | Understand and explain the relevant codebase |
| [why](skills/why/SKILL.md) | Find the recorded reasons behind an existing design |
| [architect](skills/architect/SKILL.md) | Compare two designs and recommend one |
| [teach](skills/teach/SKILL.md) | Explain the code and design choices when working with the user |
| [blast-radius](skills/blast-radius/SKILL.md) | Investigate effects beyond the immediate change |
| [technical-writing](skills/technical-writing/SKILL.md) | Write a proposal the user can understand |
| [unslop](skills/unslop/SKILL.md) | Remove filler and stock AI phrasing |

The architect skill links to seven short design principles. Planning and review
use the same [design criteria](skills/design-review/references/design-principles.md),
but planning does not run the review procedure. See the
[proposal guide](skills/plan-feature/references/planning.md) for how to present the design.

Choose tests that suit the software: browser checks for web UI, API checks for
services, command-line checks for CLI tools, and public-interface tests for
libraries. The Hyprland skill is only for desktop apps on Hyprland; it is not a
required step for every feature.

## What is here

```text
skills/
  cstack/                    # Entry plus the only top-level playbook
  plan-feature/              # Architectural planning plus a proposal-writing guide
  how/                       # Codebase investigation
  why/                       # Historical design rationale
  architect/                 # Two designs and a recommendation
  teach/                     # Explanation for the user
  blast-radius/              # Consequences beyond the immediate change
  technical-writing/
  unslop/
  principle-*/               # Seven short design principles
  iterative-implementation/  # Implementation, plan-gate guide and scripts
  taking-feedback/           # Feedback, evidence protocols and tests
  design-review/
  hyprland-app-test/
  split-to-prs/
  diff-review-site/
scripts/                     # Scaffold checks, not an agent runtime
tests/                       # Checks for the scaffold validator
```

The local `iterative-implementation` and `taking-feedback` packages were moved
here. Their old locations link here so earlier records still work. The other skills
were copied from existing installations, which remain unchanged. Edit the copies
here. See [import origins](docs/skill-origins.json) for their source locations.
Old reviews, snapshots and application feature code are not part of this collection.

Fourteen supporting skills and principles were copied from P-Stack, with selected
skills adapted for Cstack. Its mandatory delegation, model defaults, automatic
publishing and runtime-only review filter were not adopted. The imported material
is covered by [P-Stack's MIT license](docs/PSTACK-LICENSE), copyright Lauren Tan.
The source revision, original hashes and adaptations are recorded in
[import origins](docs/skill-origins.json).

## Check the scaffold

```sh
python3 -B scripts/check-skills.py
python3 -B -m unittest discover -s tests -v
python3 -B -m unittest discover -s skills/taking-feedback/tests -v
python3 -B -m unittest discover -s skills/iterative-implementation/scripts -p 'test_*.py' -v
```

These checks validate the package layout, links between skills and existing
workflow tools. They also check that supporting skills can be reached through links
from the entry skill. They do not prove that an agent follows the instructions or produces
a good design. The complete workflow still needs to be tried on a real feature.

The imported UI/site tools have their own documented dependencies. Scaffold checks
do not launch apps, download browsers, drive the desktop, install plugins or use
model credits.
