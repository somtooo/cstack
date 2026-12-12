# What Cstack should learn from Focus Mode

These notes are for maintainers, not another file an agent must read to deliver a
feature. The historical links refer to the adjacent Endo implementation checkout;
the examples stand on their own.

> Can a competent engineer read the skill once, understand how to approach the
> work, and know when they have finished?

A shorter skill is an improvement only if it still leads the engineer to make the
right decision. When removing an instruction, identify who now teaches that decision
and how we would notice if an agent stopped making it.

## The example tells us where to look. What rule did the code break?

An editor command had to dismiss an existing zoom. A user could open a zoomed
panel and immediately maximize the editor. The command checked a cached value
before it had caught up with the panel, so it skipped the dismissal.

[The first repair](../../Endo-focus-mode-implementation/.agents/implementation/slice-c-evidence/SELF-REVIEW-c-latest.md#L7)
removed the condition. The sequence worked. But now an ordinary maximize command
also ran cleanup and scheduled a save when nothing was zoomed, even with the feature
off. [The later decision](../../Endo-focus-mode-implementation/.agents/implementation/final-native-evidence/DECISIONS-after-final-review.md#L126)
asked the question the command actually had to answer: is anything zoomed **now**?

That question explains both when to act and when to leave things alone. It also
points to the right source of information. Neither a special case for rapid commands
nor unconditional cleanup expresses the rule.

Before choosing a repair, explain the rule without repeating the example's inputs.
Follow the operation far enough to see who can enforce it. Try to find another
supported case that would bypass the proposed fix, then a neighboring case the fix
would change by mistake. Use those contrasts to choose the design **before** spending
another review. They are questions to investigate, not a quota of new tests.

Sometimes one condition is all that needs changing. Sometimes the condition belongs
elsewhere. In a [second case](../../Endo-focus-mode-implementation/.agents/implementation/final-repair/NATIVE-TOGGLE-DECISION.md#L6),
a caller could close a panel *after* the patched helper returned. Adding the same
patch to every caller would have spread the mistake. Restoring the helper's original
behavior removed the need for the patch. Prefer the simplest design that enforces
the rule, not the smallest diff or the most ambitious rewrite.

## Lessons the rewrite must preserve

Each row names the decision we want an agent to make. The skill in bold owns that
decision. Other skills can ask it for the result without repeating its instructions.

### Before choosing a design

- **How:** Start where the person starts. Following the conversation loader missed
  the sidebar's earlier choice of workspace. [Reusing an open workspace and reopening
  a saved one](../../Endo-focus-mode-implementation/.agents/implementation/final-repair/TEST-ACCOUNTING.md#L66)
  had different consequences. Read the actual callers before making claims about either.
- **Challenge the premise**: A test demanded that a new workspace see
  an uncommitted write. [Blocking the UI and caching pending writes](../../Endo-focus-mode-implementation/.agents/implementation/final-native-evidence/DECISIONS-after-final-review.md#L78)
  both addressed that stronger guarantee. First establish whether the product needs
  it. Rejecting the guarantee doesn't excuse losing a saved preference.
- **Architect:** Compare designs by what callers no longer have to remember. A
  [shared migration operation](../../Endo-focus-mode-implementation/.agents/implementation/slice-b-evidence/SELF-REVIEW-b-repair.md#L14)
  removed the need to change every executable. The same investigation considered
  failed writes, recovery, deletion and rollback. A module that handles only success
  leaves its callers responsible for the rest.
- **Architect:** Let evidence change the design. A [prototype cache](../../Endo-focus-mode-implementation/.agents/implementation/design-consolidation-evidence/DESIGN-r3-current.md#L37)
  turned out to be unnecessary once the agent checked which views were actually
  cached. Discard the mechanism when its justification disappears. Keep the evidence.

### When somebody says the feature is broken

- **Verify behavior**: Try the reported interaction on the unchanged
  candidate, with isolated data. Confirm the action ran and observe its result.
  [The composer shortcut worked; returning from the project panel failed](../../Endo-focus-mode-implementation/.agents/implementation/focus-r1-followup/GUI-VALIDATION.md#L3).
  Keep both observations. Repeat the failing interaction after the repair. A private
  display alone doesn't isolate a profile, database or service.
- **Verify behavior:** Check what a failure actually proves. [A direct helper call](../../Endo-focus-mode-implementation/.agents/implementation/focus-r1-followup/full-review-triage/INVESTIGATION.md#L9)
  skipped real action dispatch and rendering. A failed setup proves even less. If
  observations disagree, investigate the difference. A source-proven contract
  violation can still matter when a local run cannot reproduce it, especially if
  data is at risk. Say which conclusion came from which evidence.
- **Taking feedback:** Decide separately whether the observation is correct, whether
  it violates a requirement and whether the suggested fix follows. [An explicit reset](../../Endo-focus-mode-implementation/.agents/implementation/focus-r1-followup/full-review-triage/INVESTIGATION.md#L35)
  really did replace saved sizes. That was the approved behavior. Conversely, a
  pre-existing defect still needs fixing if the feature depends on the broken promise.
- **Taking feedback:** Use the rule and contrasts above on the first repair. If the
  failure recurs, identify what the earlier fixes assumed and test that assumption.
  Revisit the design when the wrong component owns the decision. Don't wait for
  another reviewer to find the next example.
- **Test behavior, not implementation:** Keep permanent tests for distinct promises.
  One faithful interaction can replace several checks of internal steps. Preserve
  genuinely different starting states, independent [historical fixtures](../../Endo-focus-mode-implementation/.agents/implementation/final-repair/TEST-ACCOUNTING.md#L70)
  and focused tests that catch something the interaction cannot. Check that the
  intended assertion actually ran and would reject the wrong result.

### Before handing over the feature

- **Iterative implementation:** Review the cumulative change against the accepted
  design, including names, removals and earlier slices. [A missed observer](../../Endo-focus-mode-implementation/.agents/implementation/final-repair/LESSONS.md#L19)
  kept applying a policy after another function stopped doing so. Completing the
  reported edit did not complete the design decision.
- **Design review:** Report the scope actually examined. [An empty response with a
  successful exit](../../Endo-focus-mode-implementation/.agents/implementation/slice-a-evidence/STATUS.md#L38)
  was not a review. A focused review is not a full one. A completed full review
  can still recommend a fix that is wrong.
- **Iterative implementation:** Finish justified maintenance before delivery. The
  [cleanup](../../Endo-focus-mode-implementation/.agents/implementation/focus-r1-followup/maintenance-cleanup/FINAL-HANDOFF.md#L5)
  removed 111 lines of repeated setup without dropping any of the 40 feature tests.
  The earlier review still covered the earlier source, not these later edits.
  Preserve useful history outside the PR and disclose what was only self-reviewed.

## Who does what?

Borrow [P-Stack's composition pattern](https://github.com/cursor/plugins/blob/398a4386fc824cb5e5aa538b156fccc93c73857a/pstack/skills/teach/SKILL.md):
`teach` uses `how` and `why` to explain a system. Neither investigator needs to know
who asked. Apply the same rule to delivery. Each skill must also work on its own.

| Skill | Decision it owns | When its job is done |
| --- | --- | --- |
| [Feature delivery](../skills/cstack/playbooks/feature-delivery.md) | What did the user ask us to deliver? | It has arranged planning if needed, called implementation once for the requested scope and handed over the requested result. It doesn't launch a second final review. |
| [Plan feature](../skills/plan-feature/SKILL.md) | What design are we proposing, and how can we build it in horizontal slices? | The proposal explains the system, design, tradeoffs, slices and checks. A human planning with us can review sketches and diagrams before work starts. An accepted plan is an input, not a draft to overwrite. |
| [Architect](../skills/architect/SKILL.md) | Which design best satisfies the requirements? | Two different designs have been challenged against real code. The recommendation explains the decisive evidence or identifies what still prevents a choice. |
| [Challenge the premise](../skills/principle-attack-the-premise/SKILL.md) | Does the solution depend on something we have merely assumed? | The consequential assumption is supported, contradicted or explicitly unresolved. No need to reopen a settled product choice. |
| [Iterative implementation](../skills/iterative-implementation/SKILL.md) | What work remains before this scope is ready? | The agent has implemented, committed and verified the work, resolved findings, completed the required reviews and checked the final diff. Otherwise it identifies the blocker. |
| [Verify behavior](../skills/verify-behavior/SKILL.md) | What can we establish through the relevant interface? | It reports the expected and observed outcomes, comparisons and limits. It does not decide product policy or prescribe permanent tests. |
| [Taking feedback](../skills/taking-feedback/SKILL.md) | What, if anything, needs correcting? | Each claim has a reasoned answer. Required repairs address the underlying rule and preserve neighboring behavior. Investigation-only requests stop at the diagnosis. |
| [Design review](../skills/design-review/SKILL.md) | Does the change meet the requirements and fit the system? | It returns independent findings and evidence for the requested scope. It neither authorizes retries nor declares the implementation finished. |

## Decisions the agent can make on its own

Use judgment rather than asking the user to approve every departure from a plan.
If the requirements and evidence point to a good answer, take it. Record meaningful
departures and why in the separate implementation plan. Ask when the user's answer
would materially affect the outcome and proceeding on an assumption would be costly
or unsafe. Give a recommendation and the consequence of choosing differently.
Respect explicit review stops, spending limits and restrictions on external actions.

For example, if the proposed cache proves unnecessary, remove it and record why.
If two plausible interpretations of a reset command would preserve or discard
someone's saved work, look for an existing decision first. Ask only if the evidence
cannot settle that choice. In Focus Mode the decision already existed.

## Make one local commit per verified horizontal slice

Record the feature base before starting. Once a slice passes its checks, commit it
locally before requesting review. Include the implementation, its callers, tests
and any documentation needed to understand the change. Leave unrelated work out.

Three slices normally mean three commits. If two planned slices only work together,
combine them. If one slice contains two changes that can each be understood and
verified on their own, split it. Record the revised boundaries in the implementation
plan. Don't make separate commits just because the work spans several files.

If review exposes a problem, commit the verified repair separately so the reviewer
can see what changed. Don't rewrite reviewed history without permission. Compare
the final commit with the original feature base so the full review covers every slice.
Keep a record of the exact revision each check ran on.

Follow the repository's commit conventions and any explicit user instructions.
Local commits don't authorize pushing or opening a PR.

## Where enforcement belongs

- **Review spending:** The agent running implementation tracks launches for the same
  unresolved work across slices and repairs. Reconsider the design before a third
  round. Stop after three without meaningful progress. Allow a fourth only with
  evidence of progress and earlier fixes holding. Never launch a fifth. A repair
  review can cover a slice if asked to do both, not the final whole-feature review.
- **Evidence:** [Final acceptance](../skills/iterative-implementation/scripts/check_implementation_plan.py#L209)
  reruns the bundled full review checker for the original base and committed
  candidate. A focused report alone cannot satisfy it.
- **Feedback:** [Match proof to the claim](../skills/taking-feedback/references/repair-gate.md#L3).
  Keep repair and preservation checks for behavioral changes. Show changed
  responsibilities and affected behavior for a redesign. For mechanical cleanup,
  show equivalence and relevant checks. Don't invent a failure to fill a field or
  relabel a behavioral change as cleanup to skip verification.
- **Judgment:** Scripts can check source identity and missing records. They can't
  decide whether a guarantee is necessary or a repair handles the whole rule.
  Following [P-Stack's evaluation approach](https://github.com/cursor/plugins/blob/398a4386fc824cb5e5aa538b156fccc93c73857a/pstack/skills/poteto-mode/playbooks/eval.md),
  give an agent a realistic report without revealing the expected lesson. Inspect
  the actions it took and the resulting diff, not its claim to have followed a skill.
