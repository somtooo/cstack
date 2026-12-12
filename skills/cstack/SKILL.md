---
name: cstack
description: Take a feature brief or an existing plan through planning, implementation, review and PR preparation. Use for cstack, c-stack, or an end-to-end feature delivery request.
disable-model-invocation: true
---

# Cstack

Cstack helps turn a feature description into a well-designed change that is ready
for a pull request. Follow the [feature-delivery playbook](playbooks/feature-delivery.md)
for the steps, and read the linked skills as you need them.

If the user only wants a plan, stop at the plan. Otherwise, continue until the
agreed feature is ready for a pull request. Commit verified slices locally by
default. Push or open PRs only when authorized. Respect the user's limits on
other agents, models and review costs.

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
