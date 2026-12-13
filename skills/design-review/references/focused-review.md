# Focused design review

Review the explicitly requested scope using the inputs and
[design principles](design-principles.md) in the skill. This mode omits the full
review's prescribed working artifacts and checker, not the investigation needed
to support its conclusions. Do not certify a full review with a focused report.

## Understand the existing code first

Read the supplied requirements, original plans, current decisions and deviations.
Then read repository guidance and the relevant existing architecture at the base
revision. Follow representative behavior through the defining code and callers.
Reuse earlier research only after checking that it still describes the source.
Do not infer behavior from a function name or treat the changed code as an
established project pattern.

## Review the change in context

Inspect the scoped diff and its interactions with the cumulative feature. Check
whether earlier behavior and requirements still hold. Read the complete changed
operations, relevant callers and any work that a new condition skips. Apply the
design principles to the implementation, tests and proposed alternatives. Review
[related names at their call sites](../../principle-name-by-responsibility/SKILL.md)
before reading the bodies. Compare the caller's expectations with the actual work.
Check deviations against the original requirements rather than accepting them
because the implementation plan recorded them.

Run targeted checks for disputed behavior in isolation. Keep the commands, output
and revision. If a necessary check is unavailable, report that limit rather than
presenting a guess as a failure. Before calling something a regression, follow the
same action in the base version.
For user-facing claims, [verify the behavior](../../verify-behavior/SKILL.md).
For each finding, say what you observed, what the source proves and what
remains uncertain. A structural problem doesn't need a runtime failure.

For each proposed replacement, show one real call before and after. Trace the
new call into its dependencies and back through failure. Can it access what it
needs while the caller holds those resources? How would the caller know it
succeeded? If you can't show that the replacement works, report the problem
without prescribing that fix.

## Report

Label the report `Review mode: focused` and identify the exact base, candidate and
scope. Present findings in order of importance, with defining code links, the
specific requirement, regression, design cost or prerequisite, and a concrete
description of what needs to change. Under `## Findings`, give each open issue a
heading (`### F1`, `### F2`, …) or write only `No findings.` Keep IDs across
replies. Put closed issues in `## Prior findings` as bullets (`- F1: resolved …`)
and answer disagreements with evidence.
Include the checks actually run and material uncertainties.

Keep supporting output with the report. Do not edit product source, delegate,
run full test suites or broaden the task. The full-review checker is not run in
this mode, and the report must not claim that it passed.
