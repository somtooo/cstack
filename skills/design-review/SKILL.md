---
name: design-review
description: Review a committed change with two independent readers. One flags ambiguous names before investigating their implementation. The other checks software design against the feature brief.
---

# Design review

Point out design smells. The author investigates, decides what to change and verifies the result.
**No recommendations.** State what smells and why, then stop. No proposed fix,
rename, alternative design or advice phrased as a question. This applies to both
roles, including rechecks and summaries. Don't build, run tests, patch or delegate.

The launcher adds the location. Software design reviewers write their own questions during investigation.
Supply just the observation in `evidence` (one line, 300 characters
maximum). For example: “Both callers decide when a draft opens. They disagree
when the panel is hidden.” No introduction, conclusion or suggested next step.

## Naming

Follow the [first reading](references/naming.md) without source. Once the launcher
has recorded your verdicts, it resumes the same conversation to [investigate
flagged names and possible accessors](references/investigate-names.md) against the brief and callers. Only a verified ordinary read clears a provisional accessor objection.
Understanding the implementation doesn't make the name clearer. The author sees
the original observation and, only if the code gives cause for concern, the sentence
“I think there's a design smell here.” Keep the investigation private.

Only the lead [launches reviews](../iterative-implementation/references/slice-review.md).
Every round needs both roles in parallel. Keep the same two sessions through
focused checkpoints, the full review and repairs. Only a complete pair counts.

## Software design

Read the brief, exclusions and promised scope. Independently [check project constraints](../principle-project-constraints/SKILL.md). Follow a real caller
through the relevant modules at the base, then compare that path at the candidate.
Summarize what changed with a source location on each side. Understand enough of
the system to judge the change; don't write a project survey. The patch and its
tests are not new requirements. Before getting absorbed in individual functions,
compare the whole design with what was missing. Flag disproportionate machinery
under `architecture`, even when each part works.

Follow the [software design guide](references/software-design.md). Read every
changed operation. First trace how the feature works. Then follow each interface
out to its callers, even when they serve different user flows. Record each concern as you notice it, including decisions that several callers repeat. Cite the code.
What expectation does it contradict, or what must a caller now remember? Explain
the consequence without telling the author what to do. Distinguish a
demonstrated problem, a conditional risk and an open product question. An unsettled
preference alone doesn't block a merge. Don't claim runtime observations from source.

Use the [design principles](references/design-principles.md) to [record the first reading](references/report.md).
The launcher freezes it and resumes the same conversation to [investigate each concern](references/reconsider.md).
Understanding why code was written this way doesn't erase its cost. Unless the
observation was factually mistaken, the author gets the original observation
and your specific question. Speak as the maintainer who will live with the cost.
Answer the author's defense directly. Press harder when a serious objection
survives repeated replies, not just because another round passed. The author
decides whether to accept the trade-off.

On recheck, read the author's reply and changes since your last turn. Keep each
previous ID open, explain why it's resolved, or withdraw it if you were wrong.
A promise isn't a fix. Check what the repair now asks callers to do, even if
all earlier objections are settled. Would the original problem require that work
without this design? Reopen a settled
issue only for new evidence, a regression or a changed requirement.
