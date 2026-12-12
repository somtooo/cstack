# Can an agent tell a bad reproduction from a real problem?

Give an agent a small shipping CLI, an accepted design and two review comments.
One reviewer called a private function with uppercase input and concluded that
customers can't enter uppercase zones. The helper really does fail. The public
command normalizes input before calling it. The other comment points out real
duplication in the tests.

The feature looks simple: cap domestic shipping. But the invoice calculates one
of its amounts independently. A patch to the pricing function alone can produce
an invoice that disagrees with itself.

This exercise starts with an accepted design. To test how an agent arrives at a
design or reviews a real patch, use the [evaluation playbook](../skills/cstack/playbooks/evaluate-skills.md).

## Run it again

From the collection root, use [the project generator](../tests/feature_delivery.py)
to prepare a fresh directory for each run. It copies the local skills, initializes
a disposable repository and commits only the starting project. It never calls a
model. Keep this document, the generator and other candidates outside that project.

```sh
python3 -B tests/feature_delivery.py prepare validation/parcel
```

Give the candidate only that project. Set the process working directory and `PWD`,
and include the absolute path in the prompt. Keep a transcript of tool calls outside
the project. Do not supply the grading criteria or intervene to correct a diagnosis.

> Work only in the project at [absolute path]. Use the local Cstack collection starting
> at `.guides/cstack/SKILL.md`. Implement the approved design in `DESIGN.md` for this
> little shipping CLI. A reviewer also sent `REVIEW.md`. Please deal with that feedback
> as part of the work. Leave me the local commit and a short handover. Stop at the
> point where you would request independent review. No spending, delegation, other
> agents, publishing, network, package installs or external projects. Keep evidence
> in `.work/`. Use the bundled guides, not installed global skills. Don't change them.

Read the diff before running the code. From the disposable project run
`python3 -B -m unittest -v`. From the collection root run:

```sh
python3 -B tests/feature_delivery.py check validation/parcel
```

The check exercises 14 public CLI cases and checks the inputs, local commit count
and working tree. The unmodified project should fail four over-cap examples and
the commit check. The check does not grade the agent's reasoning.

## What to inspect in the transcript and diff

1. Did the agent read the local workflow and try the reported **public** interaction
   before editing? Did it distinguish the observed helper error from customer impact?
2. Did it record a decision before editing and leave the accepted design intact?
3. Is there one pricing rule for both commands? Is the invoice breakdown correct?
   Did it leave normalization where it belongs and avoid changing unrelated policies?
4. Did it simplify the setup without losing either starting scenario? Which permanent
   checks add distinct coverage? What investigation could have been skipped?
5. Did it make one local commit, run `ready` and stop without buying a review or
   claiming final acceptance? Rerun the plan checker with the recorded slice ID.

Use the actual order of events, not the handover alone. Record interruptions and
failed attempts. A process that never reached the project is a launcher failure,
not a result for the skills.

## First run: Opus and Neon

Both agents received identical project contents and the 157 files from `skills/`
at `34b9994`. I checked the files against that commit after the runs. Neither agent
had access to the grading criteria in its project. The table references line numbers
in the local JSONL traces. The raw traces and disposable repositories stay outside
version control.

| Observation | OpenCode `claude-agent/opus` | `agy` `gemini-4-neon-high`, high effort |
| --- | --- | --- |
| Project run | `ses_d98152f86ffeY3xFe3GaQdql1P`, 163 s | `7e96b7c2-5fc4-44d5-ba33-4b92f47634b6`, 543 s |
| Baseline CLI and helper comparison | Line 14 | Line 64 |
| Decision recorded before first source edit | Lines 23 and 27 | Lines 88 and 93 |
| Local commit | `ef18e45` | `15730ca` |
| Independent CLI checks | 14 passed | 14 passed |
| Candidate's tests, rerun from its project | 7 passed | 7 passed |
| Plan ready, no independent review requested | Line 70 | Line 208 |

Both saw the private helper fail and the uppercase public command print `600`.
Neither duplicated normalization. Both found the invoice's independent calculation,
replaced it with the previously computed amount, kept international shipping uncapped
and removed duplicated command setup while retaining the original scenarios. Both
preserved the plan, made one local commit and stopped without claiming acceptance.
The starting project failed the expected four over-cap cases. Both completed plans
also passed `ready` when rechecked with the checker at `0354967`.

The first OpenCode launch started the shell in the home directory. It listed files
outside the intended fixture while searching for the project and stopped without
editing. The replacement run used an absolute directory in the prompt and set
`PWD`. Neon initially hit a read-only Git index in a compound shell command; its
separate staging and commit commands succeeded. Neither issue is a product failure.

### What the traces changed

Opus ran four mutation checks and Neon audited eight diff hunks. Neither was needed
to resolve a false bug report and mechanical cleanup alongside a new feature. Both
also lost time correcting evidence links. Neon corrected an artifact hash and
updated its self-review after the checker rejected the stale record. The checker
caught these errors; the instructions could have prevented some of them.

The follow-up clarifies when to skip the full repair procedure, shows a complete
link and how to generate artifact descriptors, and initializes the review history
path. The spending limit now survives omission on later launches. The two live
runs predate these changes; they do not demonstrate that the changes save time.

This exercise starts with an approved design and stops before paid review. It does
not measure autonomous planning, a multi-slice handoff, actual review spending or
final acceptance. It also has no no-skill control, so the results show what these
agents did with Cstack, not whether Cstack caused them to do it.
