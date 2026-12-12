---
name: cstack
description: Use when the user asks for Cstack or C-stack. Choose a playbook to investigate a question, fix a bug, deliver a feature, refactor code or evaluate agents.
---

# Cstack

Start with [how we build software](philosophy.md). Understand what the user needs
and what the system already provides. Let the evidence change your design.

## What does the user want to leave with?

Read the matching playbook and follow its linked skills as you need them.
Choose by the requested outcome, not by words like “bug” or “design”.

- [Investigation](playbooks/investigation.md): an answer, diagnosis or recommendation.
  “Is this a bug?” asks for evidence, not edits.
- [Bug fix](playbooks/bug-fix.md): a correction to behavior people already rely on.
- [Feature delivery](playbooks/feature-delivery.md): a new capability. Stop after
  planning if the user only asked for a proposal.
- [Refactoring](playbooks/refactoring.md): simpler code with the same behavior.
- [Evaluation](playbooks/evaluation.md): evidence about a skill, workflow or model.

Respect limits on changes, agents and spending. Push or open PRs only when asked.

## When one skill is enough

Use [design review](../design-review/SKILL.md) for an architectural assessment,
[planning](../plan-feature/SKILL.md) for a proposal, or [iterative implementation](../iterative-implementation/SKILL.md)
to continue an existing plan. Use [taking feedback](../taking-feedback/SKILL.md)
for review findings. You can also [test a desktop app on Hyprland](../hyprland-app-test/SKILL.md),
[split work into PRs](../split-to-prs/SKILL.md) or [explain a diff](../diff-review-site/SKILL.md).
