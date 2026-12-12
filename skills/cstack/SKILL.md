---
name: cstack
description: Deliver a feature from a brief or plan, or evaluate coding skills using a past engineering task. Use for cstack or c-stack.
disable-model-invocation: true
---

# Cstack

Choose the playbook that matches the request:

- [Deliver a feature](playbooks/feature-delivery.md). Stop at the plan if that's
  all the user wants. Otherwise, commit verified slices locally and prepare the
  change for review. Push or open PRs only when authorized.
- [Evaluate a skill](playbooks/evaluate-skills.md). Give a fresh agent a task
  from an earlier thread and compare its work with what you learned later.

Respect the user's limits on other agents, models and review costs.

## Skills

- [plan-feature](../plan-feature/SKILL.md): Make a plan with the user or work out
  a proposed plan yourself.
- [iterative-implementation](../iterative-implementation/SKILL.md): Take the plan through local commits,
  verification, feedback and final review.
- [taking-feedback](../taking-feedback/SKILL.md): Investigate feedback, decide
  what needs changing, and finish the fixes.
- [design-review](../design-review/SKILL.md): Review how the completed feature fits
  into the codebase.
- [hyprland-app-test](../hyprland-app-test/SKILL.md): Test desktop apps on Hyprland.
  This is not a testing tool for web apps, services or libraries.
- [split-to-prs](../split-to-prs/SKILL.md): Split a change into smaller pull requests
  when needed.
- [diff-review-site](../diff-review-site/SKILL.md): Create an explained, side-by-side
  diff website when the user asks for one.
