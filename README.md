# c-stack

A small collection of skills for turning a feature description into a
well-designed, tested change that is ready for a pull request. The agent commits verified slices locally and
requests independent reviews within the agreed budget. It does not push, open PRs
or install skills globally by default.

Start with [what people need to do](skills/principle-experience-first/SKILL.md).
For every exception, ask what a user or client would lose without it. The
[scope check](skills/taking-feedback/references/decision.md#check-what-justifies-an-addition)
checks citations. The engineer still has to show why they apply.

## Start here

Start with [Cstack](skills/cstack/SKILL.md) and choose a playbook:

- [Deliver a feature](skills/cstack/playbooks/feature-delivery.md) takes a brief or an existing plan through implementation, verification and review.
- [Evaluate a skill](skills/cstack/playbooks/evaluate-skills.md) uses a past engineering decision to see how an agent handles the same problem without seeing the answer.

The skills live under `skills/`. Read the linked `SKILL.md` and its relevant
references. Use the scripts
in that same package. Python 3.9+ and Git support the core checks. Independent
implementation reviews require `agy` and access to Gemini 4 Neon High. See each
skill for platform and tool requirements.

## Skill map

| Skill | Role |
| --- | --- |
| [cstack](skills/cstack/SKILL.md) | Choose a playbook or find an individual skill |
| [plan-feature](skills/plan-feature/SKILL.md) | Make a plan with the user or propose one yourself |
| [iterative-implementation](skills/iterative-implementation/SKILL.md) | Implement, commit and review slices, then verify the complete change |
| [taking-feedback](skills/taking-feedback/SKILL.md) | Investigate feedback and finish the necessary fixes |
| [design-review](skills/design-review/SKILL.md) | Review a change with explicit focused mode or the default full procedure |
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
| [challenge-design](skills/challenge-design/SKILL.md) | Try to disprove costly assumptions before implementation |
| [teach](skills/teach/SKILL.md) | Explain the code and design choices when working with the user |
| [explain-site](skills/explain-site/SKILL.md) | Present the proposed design as an HTML page for human review |
| [blast-radius](skills/blast-radius/SKILL.md) | Investigate effects beyond the immediate change |
| [technical-writing](skills/technical-writing/SKILL.md) | Write a proposal the user can understand |
| [unslop](skills/unslop/SKILL.md) | Remove filler and stock AI phrasing |

Use [Challenge the premise](skills/principle-attack-the-premise/SKILL.md) to check
what the proposed solutions take for granted. Planning and review
use the same [design criteria](skills/design-review/references/design-principles.md),
but planning does not run the review procedure. See the
[proposal guide](skills/plan-feature/references/planning.md) for how to present the design.

### Skills used during implementation

The implementation skill composes
[Sequence work into verifiable units](skills/principle-sequence-verifiable-units/SKILL.md),
[Test behavior, not implementation](skills/principle-test-behavior-not-implementation/SKILL.md),
and [Separate before serializing shared state](skills/principle-separate-before-serializing-shared-state/SKILL.md).
Its [implementation-record guide](skills/iterative-implementation/references/implementation-record.md)
explains `check_implementation_plan.py` and its evidence format. Model and CLI
settings are in the skill itself. The original architectural plan stays unchanged.

Use [Verify behavior](skills/verify-behavior/SKILL.md) to check what people actually
experience: browser checks for web UI, API checks for
services, command-line checks for CLI tools, and public-interface tests for
libraries. The Hyprland skill is only for desktop apps on Hyprland; it is not a
required step for every feature.

## What is here

```text
skills/
  cstack/                    # Entry and playbooks
  plan-feature/              # Architectural planning plus a proposal-writing guide
  how/                       # Codebase investigation
  why/                       # Historical design rationale
  architect/                 # Two designs and a recommendation
  challenge-design/          # Independent check of a proposal
  teach/                     # Explanation for the user
  explain-site/              # Self-contained HTML explanations and design proposals
  blast-radius/              # Consequences beyond the immediate change
  technical-writing/
  unslop/
  verify-behavior/           # Check an interaction and explain the result
  principle-*/               # Short design and implementation principles
  iterative-implementation/  # Slice workflow, implementation-record reference and checker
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

Eighteen supporting skills and principles were copied from P-Stack, with selected
skills adapted for Cstack. Its mandatory delegation, model defaults, automatic
publishing and runtime-only review filter were not adopted. The imported material
is covered by [P-Stack's MIT license](docs/PSTACK-LICENSE), copyright Lauren Tan.
The source revision, original hashes and adaptations are recorded in
[import origins](docs/skill-origins.json).

## Writing a skill

Can a competent engineer read it once, understand how to approach the work and
know when they have finished? Give each decision one home. Link to a skill that
already teaches it rather than repeating its instructions. Keep each skill useful
on its own. Put command details and file formats in its references.

## Check the collection

```sh
python3 -B scripts/check-skills.py
python3 -B -m unittest discover -s tests -v
python3 -B -m unittest discover -s skills/taking-feedback/tests -v
python3 -B -m unittest discover -s skills/design-review -v
python3 -B -m unittest discover -s skills/iterative-implementation/scripts -p 'test_*.py' -v
```

These checks validate the package layout, links between skills and existing
workflow tools. They also check that supporting skills can be reached through links
from the entry skill. They do not prove that an agent follows the instructions or produces
a good design. See how agents handled a [small CLI change](docs/feature-delivery-evaluation.md)
or [planned and reviewed Focus Mode](docs/focus-mode-evaluation.md). For the
reasoning behind the skills, see [lessons from Focus Mode](docs/lessons-and-skill-responsibilities.md).

The imported UI/site tools have their own documented dependencies. Scaffold checks
do not launch apps, download browsers, drive the desktop, install plugins or use
model credits.
