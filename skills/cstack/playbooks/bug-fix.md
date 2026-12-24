# Bug fix

## Establish the failure

Start with the result the product promises. [Try the reported interaction](../../verify-behavior/SKILL.md)
on the unchanged system. If the result differs from the report, compare the starting
conditions before drawing conclusions. A failing fixture alone doesn't establish
that a user can encounter the problem.

## Find the cause

Use [investigation](investigation.md) to distinguish plausible explanations.
Follow the failing action until you can explain why the result differs from the
promise. Keep temporary instrumentation in a disposable copy. If the evidence
doesn't justify a repair, report what would settle the question instead of guessing.

## Correct the rule and check the result

Use [taking feedback](../../taking-feedback/SKILL.md) to decide what needs to change,
starting from the evidence you already collected. Fix the rule wherever it applies,
not just the example that exposed it.

Repeat the original interaction and check the behavior the fix could disturb.
Complete the review appropriate to the repair and commit verified work locally.
For paired review, follow the [discussion and approval procedure](../../iterative-implementation/references/slice-review.md).
Use the actual shareable request as `--request` and preserve scope separately.
At delivery describe deferred edge cases, who could encounter them and why
the added complexity wasn't warranted. Keep unresolved requirements visible.
Explain the cause, the correction and what you observed before and after.
