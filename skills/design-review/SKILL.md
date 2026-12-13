---
name: design-review
description: Review an implementation against its requirements, existing behavior and design costs. Continue a review with the author or assess a requested redesign. Full by default; use focused mode when explicitly requested.
---

# Design review

Would you merge this change? Explain what the user can now do, what existing
callers must still be able to do, and what the next engineer will have to know
to change the rule safely. A small patch can put a large burden on its callers.
Apply the [design principles](references/design-principles.md) regardless of size.

## Understand the change

Pin the original base and candidate. Read the request and exclusions. Separate
what the user asked for from your inferences, the proposed design, later decisions
and tests. If no brief exists, state your understanding and clarify only ambiguities
that would change the verdict. Read the existing code at the base before judging
the implementation. Follow real callers, not just the changed lines.

**Full review is the default.** Follow the [full procedure](references/full-review.md)
in order, including base research, independent design comparison, experiments and
both checker runs. An explicitly requested [focused review](references/focused-review.md)
uses the same principles on the specified scope without certifying a full review.
Do the review yourself. Never delegate, launch another review or edit the author's work.

## Decide what belongs in the report

Investigate as far as the evidence takes you. Before asking for a change, show
why this implementation needs it. Split observations that deserve different decisions.

- **Requirement:** Which supported action or contract fails? What should happen instead?
- **Regression:** Follow the same action on the base and candidate. What did the change break, including for an unrelated caller?
- **Design cost:** What responsibility did this change duplicate, obscure or shift onto callers? Show the affected call and how to simplify it. A confusing interface can be a defect even if every test passes.
- **Prerequisite:** Which guarantee is impossible without correcting existing code? Show the dependency.

If none applies, leave it out. Flag an unrelated serious hazard separately, not as
a condition of merging. Don't promote a hypothesis to a defect. For a race, show
where competing work can actually run. If an experiment depends on a hypothetical
change, name that condition in the verdict. Don't call it inevitable or require
support for a case you haven't established.

Look at the whole change. Did a series of reasonable local fixes leave several
callers responsible for one rule? Could a better operation eliminate that work?
Compare its cost with the constraint the author accepted. Recommend replacing
the design entirely if that is what solving the problem requires. If the user commissioned
a redesign, assess the whole responsibility they named. Otherwise, a different
architecture you happen to prefer isn't a reason to delay a sound change.

## Check the finished review

Write the complete draft first. Before delivering findings, [defend them against
the code](references/defend-review.md). Correct the report itself, including the
verdict. A real defect can survive even when your proposed fix does not.

For an authorized Neon review, the caller can use [review.py](review.py) to
separate drafting and correction into two turns of one session. If asked for a
draft only, stop there. If reviewing directly, do the check yourself without
launching another agent. With no findings, skip the challenge. Always validate
the final version of a full review.

## Continue the conversation

Give each finding a stable ID. State the problem separately from the suggested
repair. A valid alternative that removes the problem is enough. A report with no
findings is a legitimate outcome.

When the author replies, read the explanation and the actual changes since your
last review. Revisit affected callers and tests in the cumulative diff. For each
open ID say what the new evidence shows: resolved, withdrawn, still open or
blocked. If the author agreed to fix a misleading name, read the revised call.
Agreement alone doesn't close it. If you were wrong, withdraw the claim.

Reopen a settled decision only for a changed requirement, new evidence or a
regression. Say which assumption no longer holds. Check new work and consequences
of the repair, not unrelated opportunities. For a clarification on unchanged code,
answer the specific objection. For a revised full review, preserve earlier records,
refresh affected research and checks and validate the complete new revision.
