# Feature delivery

Turn a feature description or an accepted plan into a complete, reviewable change.
This playbook gives the order of work; the linked skills explain how to do each step.

## 1. Make a plan

Use [plan-feature](../../plan-feature/SKILL.md) to understand the codebase and
requirements, compare designs, and write an architectural proposal. Work with the
user or independently, as requested. If a proposal already exists, check it against
the current code and update it rather than starting over.

The proposal should explain the solution and why it fits, then outline horizontal
slices for implementation and how to check them.

If the user asked only for a plan, stop here. If they already asked you to implement
the feature, continue without asking for the same permission again.

## 2. Implement one part at a time

Use [iterative-implementation](../../iterative-implementation/SKILL.md) for each
part of the plan. Give it the plan, the checkout to edit, the work to complete,
and the existing behavior that must stay unchanged. It should complete that part,
not restart planning or review the whole feature each time.

Keep progress and results in the same plan. Update it when the code reveals that
an earlier decision needs to change. Check that later work has not broken parts
already completed.

## 3. Work through feedback

Use [taking-feedback](../../taking-feedback/SKILL.md) when tests, user reports or
reviews raise a concern. Follow it to decide whether a change is needed, make the
repair, and check both the repair and the behavior it must preserve.

Finish necessary design, test and documentation cleanup as well as bug fixes.
Follow the agreed review policy; do not spend money on extra reviews without
permission.

## 4. Review the whole feature

Once the parts are complete and their checks have run, use
[design-review](../../design-review/SKILL.md) to review the combined change, not
just the last part. Follow the user's choice of reviewer, model and budget. Keep
the review request and report, including which revision and base were reviewed.

Work through its findings using step 3. After making changes, repeat the affected
checks and any review required by the agreed policy. Be clear about later edits
that the earlier review did not cover. If a required review cannot run, report
what is blocked rather than calling the feature ready.

## 5. Prepare the handover

Read the full proposed diff against the requirements and agreed design. Finish
any necessary cleanup, including repeated test setup, names, documentation and
obsolete code. Leave temporary experiments and working notes out of the proposed
PR, but keep useful investigation history separately. Run the final agreed checks
on the code you will hand over.

Prepare one PR by default. If the work needs several, use
[split-to-prs](../../split-to-prs/SKILL.md). Follow the repository's commit and PR
conventions. Only commit, push or open PRs when the user has authorized those actions;
otherwise, leave the work ready for them.

Summarize what changed, why the main design choices were made, which checks ran,
and what remains unverified. If the user requested an explained diff, use
[diff-review-site](../../diff-review-site/SKILL.md).

Do not call the work finished while necessary cleanup remains. If you cannot
continue, explain the blocker or the decision you need from the user.
