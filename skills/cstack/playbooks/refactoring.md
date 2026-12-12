# Refactoring

## Establish what must stay the same

Use [how](../../how/SKILL.md) to follow the affected behavior through real callers.
Record what they rely on before editing. Reuse existing checks or capture a
representative interaction or output you can compare afterward. If you find an
unrelated bug, report it separately rather than quietly changing behavior.

## Decide what would make the code easier to change

Show a real task the current structure makes difficult. What should an engineer
no longer have to remember or edit in several places? [Look for an existing owner](../../principle-reuse-before-you-build/SKILL.md)
before introducing a new one.

Use [design review](../../design-review/SKILL.md) for an independent assessment
when requested. Use [architect](../../architect/SKILL.md) when the replacement
involves a consequential design choice.

## Change the structure and compare

Move one responsibility at a time, including its callers. Remove superseded code
once nothing depends on it. For substantial work, use [iterative implementation](../../iterative-implementation/SKILL.md)
with the behavior to preserve and the proposed changes as its starting plan.

[Repeat the same checks](../../verify-behavior/SKILL.md) against the result.
If you can't show what became simpler, reconsider the change. Commit verified
steps locally and explain what stayed the same and what became easier to change.
