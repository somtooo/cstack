# Initial scaffold: historical notes

This describes the initial import, not the current workflow. See the [current skill map](../README.md) and [design decisions](lessons-and-skill-responsibilities.md).

The owner authorized a new c-stack source collection with one feature-delivery
playbook and the relevant current skill packages. The initial entry and planner
are newly written; existing implementation, feedback, review, verification and
PR-support packages are retained rather than reimplemented.

The feature playbook explains the sequence from planning through handover. It calls
iterative implementation for a named horizontal slice, without restarting planning
or buying a whole-feature review each time. The implementation skill can also be
used directly for a whole feature.

Planning now produces an architectural proposal, not an implementation checklist.
It uses the imported investigation, design and writing skills as needed. Fourteen
P-Stack skills and principles were copied locally, with selected adaptations for
Cstack; source hashes and the retained MIT license are recorded in
[import origins](skill-origins.json). Planning and review share the existing design
criteria in one reference file. No new global installation or automatic review
policy was introduced.

Desktop verification has one bundled harness: hyprland-app-test, optional and
limited to its supported Hyprland host. The redundant Zed-specific copy was removed
at the owner's direction; its original outside Cstack was not touched. Planning
selects browser, API, command/PTY, public-library or desktop checks by the actual
feature surface. The collection is not limited to desktop application development.

This is a scaffold to review and refine, not a claim that its new routing/planning
behavior has been evaluated on a real feature. Existing tool regression tests and
packaging checks are useful but cannot establish agent judgment or adherence.

The bundled plan gate now prefers the adjacent feedback package before falling
back to an installed global checker. Its existing CLI test was strengthened to
exercise the real command with an unconfigured home directory: it failed before
the resolution fix and passed afterward. Explicit checker overrides still work.
This is a packaging dependency repair, not a claimed application bug reproduction.

Initial validation passed: nine scaffold-checker tests, 50 feedback-tool tests and 20
plan-gate tests, plus package/route/link checks. This did not launch any imported
UI harness, install browser tooling or spend model credits for a Cstack evaluation.

After the planning rewrite, package and link checks passed for all 22 skills,
including links through supporting skills and references. All 13 scaffold tests
and 35 design-review checker tests passed. The imported source hashes and retained
license match the pinned P-Stack checkout. These checks do not establish how well
an agent will plan a real feature with the new instructions.

No new global installation, application change, Cstack commit, PR publication,
mandatory delegation policy or model subscription was introduced. The separately
authorized Focus Mode commit and Neon annotated-diff job are independent of this
source collection. Their artifacts stay outside this folder.
