# Feature delivery

## 1. Choose a starting design

Start with the user's goal, what must keep working and how far they want you to go.
If they supplied an accepted design, check it against the current code and keep it
unchanged. Otherwise use [plan-feature](../../plan-feature/SKILL.md) to develop the
proposal or improve an existing draft.

Stop if the user asked only for a plan. When designing with them, present the
proposal and wait for their review. Once you agree on a starting point, continue with the
implementation they requested. Resolve decisions that block safe progress first.
Use an early slice to test assumptions that only implementation can settle.

## 2. Implement the feature

Use [iterative implementation](../../iterative-implementation/SKILL.md) once for the
requested scope. Give it the original requirements, design, checkout, feature base and limits on work,
reviewers or spending. Pass along the review history if you used a design challenge.
Let implementation improve the design. Verify and commit each slice, resolve
feedback and review the complete change independently. Resume that work if interrupted rather
than resetting its history. A new design can replace the implementation without
starting a new delivery.

## 3. Hand over the change

Explain what changed, why the implementation differs from the proposal, what you
verified and what remains uncertain. Include the base and local commits so the user
can review the whole change. If a required check is blocked, say what would unblock it.

Prepare one PR by default. Use [split-to-prs](../../split-to-prs/SKILL.md) if the
work needs separate PRs. Push or open PRs only when authorized. If the user wants
an annotated walkthrough, use [diff-review-site](../../diff-review-site/SKILL.md)
on the complete range.
