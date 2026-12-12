# Could Cstack have caught the Focus Mode design problems earlier?

We replayed two decisions from the same feature. Could a planner avoid the mistakes before seeing the implementation? Could a reviewer find them in the original patch without reading the later discussion? These are different tasks, not a comparison of models.

## What the agents knew

Both agents received the same description of Focus Mode. An already visible agent panel can fill empty editor space. Its ordinary size, keyboard focus elsewhere and the way panels move must stay intact. The preference belongs to one workspace and must survive upgrades. The fork merges upstream daily. We supplied these clarified requirements to both agents rather than asking them to infer the product decisions from the original code.

- **Planning:** OpenCode with Claude Agent Opus started at Cstack's entry skill with Endo `da82b47fb675f4d8ba0f859cc92ad6906a9023fa`. We asked for a proposal, not code.
- **Review:** Gemini 4 Neon High in `agy` used focused design review on the 11 product files changed by `14a1a4806115dd88bdd18ebe5638544219ec69ad`. We excluded two earlier analyses under `.factory/plans/` and checked the remaining patch with full Git object IDs. The review tree was `e214659737413f3aced8e9ce4548fe8e86e75505`.

Each project contained the 157 skill files from Cstack `c1aacad`, no remote and no later history. We kept six questions, later fixes and the previous review outside both projects. We checked tool calls and deliverables against the frozen source. Neither task allowed an application launch, Rust build or implementation. We did not expect the planner to anticipate old database formats absent from its inputs.

## What Opus designed

Opus followed the entry skill through planning and Architect, read the workspace, dock and database code, and proposed three commits. It drew the layout and sketched the preferred design. It discussed alternatives but did not develop a second design with comparable interfaces and caller examples.

| Question set before the run | What the proposal established |
| --- | --- |
| When should expansion apply? | One operation checks the preference, all center panes, zoom, the bottom dock and the visible agent. It derives the answer rather than saving it. |
| Can ordinary sizing survive expansion? | The agent would take over the center's share of the row without rewriting saved sizes. The proposal removes the drag handle but allows keyboard resizing to change saved sizes. It leaves the actual width split unverified. |
| Who decides which panels open or move? | The proposal reads the dock's resulting visibility. It doesn't change how panels move or open. |
| Can keyboard focus reach invisible content? | The proposal protects dialogs and visible panels when expansion starts. It acknowledges that region navigation can still select the collapsed editor. The base code unconditionally includes that editor in `focusable_parts`. |
| Does the preference belong to exactly one workspace? | Loading during construction avoids making every opener restore it. But deletion leaves the setting behind, and the proposal doesn't explain how rapid writes finish in order or how failures reach the user. |
| Can upstream upgrades conflict with the fork? | Opus ran a small SQLite model that showed a migration number collision and loss of a fork column during a table rebuild. A separate key survived that rebuild. That doesn't prove every future upgrade is safe. |

### The most useful miss

Opus noticed that SQLite could give a new workspace the ID of a deleted one. It called the inherited setting harmless because the user could toggle it back. That contradicts the per-workspace requirement.

We checked this independently in memory. Using the `INTEGER PRIMARY KEY` declaration from `persistence.rs:913`, we allocated a workspace with the `next_id` SQL at line 1889, saved a separate setting keyed by its ID, deleted the workspace as at line 2088 and allocated another. SQLite returned `1` both times. The old setting still read `true`. This demonstrates a flaw in the proposed storage scheme without cleanup, not an observed failure in the shipped application.

## What Neon found

The first `agy` turn exited with status zero but produced no review. The shell needed interactive approval. We resumed the same conversation with a saved patch and the base versions of the changed files. Neon read all four portions of the patch, the previous `dock.rs` and relevant definitions in the current tree. It returned the review in chat. It ran no application or database checks.

Neon's five findings touched all six questions. Finding a problem and proposing a safe correction turned out to be different skills.

| Question | What survived independent checking |
| --- | --- |
| Expansion | `Dock::resizable` repeats the visibility check. Neon's proposal to call the existing workspace query from there is unsafe as written. |
| Sizing | `render_expanded_agent` replaces a flexible width with pixels. The layout callback requests another frame when the width changes. Neon explained the ordinary flex ratio, but the result at minimum widths still needs a layout check. |
| Movement | Neon traced how `!focus_mode` controls startup behavior when moving a panel. Removing that policy from Focus Mode directly addresses the brief. |
| Focus | The preference can redirect focus even while expansion is suspended. Neon also called sidebar and modal scenarios defects without demonstrating the interactions. The old code already focused a fallback pane when removing the active pane without a modal. That path alone doesn't establish a new regression. |
| Restoration | Neon found five places that copy the preference and recommended loading it once. It assumed that awaiting a workspace save guaranteed success. The save logs errors instead of returning them to its caller. |
| Upgrades | Neon traced a migration conflict through to the in-memory fallback. The repair recognizes the old `path_style` position only. A later upstream change **at the fork's occupied position** can cause another conflict. The review's claim that every next upgrade must fail was too broad. |

### Check the fix as carefully as the finding

In the frozen patch, `Dock::render` calls `resizable` (`dock.rs:1420`). GPUI renders the dock inside an update (`view.rs:193`). Neon's proposed helper, `expanded_agent_position` (`workspace.rs:2618`), reads the side docks to find the agent. It can therefore try to read the very dock being rendered. GPUI removes the entity during the update and rejects that read (`entity_map.rs:180–185, 296–312`). This is a problem with the suggested correction, not a crash observed in the patch.

The save recommendation has a similar gap. `save_workspace` returns no success signal (`persistence.rs:1625, 1821`). Waiting for it to finish doesn't establish that the parent row was saved. A proposal for a separate preference table must explain what happens if that write fails.

## What changed in Cstack

- [Architect](../skills/architect/SKILL.md#L46) now asks the planner to revisit the strongest counterexample before recommending a design. A workaround doesn't satisfy a broken requirement.
- [Focused review](../skills/design-review/references/focused-review.md#L26) asks reviewers to compare a claimed regression with the base, explain uncertainty at the finding and trace a proposed fix from its caller.
- The [evaluation playbook](../skills/cstack/playbooks/evaluate-skills.md) asks the evaluator to check how a headless agent will read the task and return its work. A successful process exit isn't a deliverable.

These are changes to try, not measured improvements. Both agents used the earlier instructions. A useful repeat would keep the same source, brief and model for each task and check whether the planner resolves the counterexample and the reviewer catches risks in its own corrections. Don't put those hints in the prompts.

This exercise did not test implementation, a full scripted review, GUI behavior or the revised instructions. It tells us what happened in two sessions, not how often another agent would do the same.
