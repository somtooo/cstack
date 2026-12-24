---
name: design-review
description: Review a committed change with two independent readers. One flags ambiguous names before investigating their implementation. The other checks software design against the feature brief.
---

# Design review

For a paired review, the lead [hands each task to a subagent](../iterative-implementation/references/slice-review.md#hand-off-each-pending-task)
using the authorized model. Resume the same two children throughout. A reader
receiving a task completes only its own prompt.

Decide whether the structure fits the job. The author investigates, decides what to change and verifies the result.
**No recommendations.** State what smells and why, then stop. No proposed fix,
rename, alternative design or advice phrased as a question. This applies to both
roles in formal reviews, rechecks and summaries. During a separate
[plan discussion](references/discussion.md), the design reader can explore
alternatives with the author. Don't build, run tests, patch or delegate.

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

Start from the actual requested outcome. When a reviewer's question produces
new responsibilities, check whether the user or the existing system required
them. Separate essential failures, decisions worth discussing and limited
edge cases whose cost outweighs the benefit. Put the consequence and evidence
before the priority label. Avoid an inventory of improvements. Explain what
would make you change your mind.

Read the brief, exclusions and promised scope. Independently [check project constraints](../principle-project-constraints/SKILL.md). Follow a real caller
through the relevant modules at the base, then compare that path at the candidate.
Summarize what changed with a source location on each side. Understand enough of
the system to judge the change; don't write a project survey. The patch and its
tests are not new requirements. Before getting absorbed in individual functions,
compare the whole design with what was missing. Flag disproportionate machinery
under `architecture`, even when each part works.

Follow the [software design guide](references/software-design.md). Read every
changed operation. First trace how the feature works. Then follow each interface
out to its callers, even when they serve different user flows. Use those details
to judge ownership, contracts, and whether the system needs the work at all.
If the structure is sound and the remaining work is local polish, finish with
no design findings. Cite the code.
What expectation does it contradict, or what must a caller now remember? Explain
the consequence without telling the author what to do. Distinguish a
demonstrated problem, a conditional risk and an open product question. An unsettled
preference alone doesn't block a merge. Don't claim runtime observations from source.

Use the [design principles](references/design-principles.md) to [record the first reading](references/report.md).
The launcher freezes it and resumes the same conversation to [investigate each concern](references/reconsider.md).
Understanding why code was written this way doesn't erase its cost. Give the
author the decisions worth revisiting and explain their consequences. Speak as
the maintainer who will live with the cost.
Answer the author's defense directly. Press harder when a serious objection
survives repeated replies, not just because another round passed. The author
decides whether to accept the trade-off.

On recheck, read the author's reply and changes since your last turn. Keep each
previous ID open, explain why it's resolved, or withdraw it if you were wrong.
A promise isn't a fix. Check what the repair now asks callers to do, even if
all earlier objections are settled. Would the original problem require that work
without this design? Reopen a settled
issue only for new evidence, a regression or a changed requirement.
