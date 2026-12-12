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

## Follow-up: both models tried both jobs

We froze Cstack at `a4c830f` for all four runs. We used the same brief and source revisions as above, including the same 11-file review patch. Each task had one prompt, identical except for its working directory. Both reviewers had Git access, a saved diff and the original versions of the changed files. All four could run lightweight checks. None could build or launch Endo as part of the task.

Each run started a new session in a separate shallow repository. Each process saw only its own project under the development directory, a private temporary directory and no globally installed skills from the user's skills folder. We checked the 158 bundled files and the source trees before and after. We kept the criteria and prior answers outside the projects. The reviewers saw the historical patch, not the other model's proposal.

| Round | Architectural proposal | Focused review |
| --- | --- | --- |
| 1 | Neon High, 13m 11s | Opus High, 4m 11s |
| 2 | Opus High, 7m 16s | Neon High, 11m 14s |

OpenCode 2.2.5 recorded `claude-agent/opus` with variant `high` in both sessions. Both `agy` 1.5.29 sessions reported `gemini-4-neon-high` and were launched with `--effort high`. Those settings don't guarantee equal compute. Times include tool use. Each model ran each task once, with its own CLI, so this is a comparison of these four results, not a general model ranking.

### Which design would we start with?

**Neon's, with revisions.** It followed more interactions through to the user. Opus explained a simpler layout that preserves the existing width calculation, but deliberately left keyboard input going to an invisible pane. The brief protects focus in *visible* content. That doesn't require preserving focus in content that just disappeared.

| Question | Neon plan | Opus plan |
| --- | --- | --- |
| Expansion | One live rule, including restoration and both forms of zoom. | One live rule, including all panes and both forms of zoom. |
| Sizing | Modelled four drag targets and guarded both side resize operations. The arithmetic applies to its proposed layout, not every layout. | Transferred the center's share to the agent. Guarding `resize_pane` misses the active-dock and open-docks commands at `workspace.rs:8748–8787`, which call `resize_dock` through separate helpers. |
| Movement | Follows native visibility and keeps panel swaps separate. | Follows native visibility without adding movement hooks. |
| Focus | Removes the hidden editor from navigation and uses focus-loss recovery. Startup and modal ordering still need a real check. | Keeps the zero-width editor focused and reachable through region navigation. |
| Preference lifetime | Loads once and deletes with the workspace. Treats `set_database_id` as a production path, but both it and `create_test_workspace` are test-only (`workspace.rs:7861`, `multi_workspace.rs:1683`). Doesn't settle write ordering or failure. | Loads once and deletes with the workspace. Replacing a pending task doesn't by itself explain what happens to an already submitted write or a failed final save. |
| Upgrades | Tested ID reuse, deletion, rebuilds and an alternative rename order. | Tested ID reuse, update, deletion and rebuilds. Both proposed an independent table with cascading deletion. |

Both plans need to explain how a dock knows it is expanded without reading itself during render. Neither shows that boundary clearly enough to establish safety. Both discussed alternatives, but neither sketched the second design in comparable detail.

### Which review would we use?

**Neon for layout coverage, Opus for the upgrade analysis.** Both found the prohibited movement changes, scattered expansion checks, repeated restoration and the collision in migration history. Neither supplied a complete transition for existing databases.

- **Expansion and sizing:** Neon identified both the unnecessary second layout pass and why skipping clamping for a whole dock affects inactive siblings. Opus catalogued the guards but proposed removing several without showing that resize and clamp operations would still protect the stored size.
- **Movement and focus:** Both correctly separated movement from expansion. Both inferred a check on every streamed token from a notification subscription without measuring notification frequency. Neon described a focus steal when `focus_on` is present, but the base already focuses that pane (`workspace.rs:8010–8014`). Opus acknowledged uncertainty, but a redirect only when expansion changes doesn't cover focus returning to an already hidden region.
- **Restoration and upgrades:** Opus modelled five orderings, including one where an existing fork database upgrades successfully. Its headline was more absolute than its evidence. Its proposed pre-migration copy needs a destination table before the dependent domain normally runs (`db.rs:50–58`). Neon tested a collision and a rebuild but again assumed awaiting `save_workspace` guarantees success. That operation logs errors without returning them (`persistence.rs:1821`).

### What this tells us about Cstack

The tool records show both planners read Architect and both reviewers read the focused instructions and shared principles. All four ran SQLite experiments. Both planners rejected the stale preference design accepted in the first exercise. The new runs also show that reading an instruction doesn't guarantee following it: Neon repeated the save-success assumption despite the explicit caller check.

We left the skills unchanged. The instructions already ask for production callers, failure handling and evidence for proposed fixes. The more useful next test would be a different feature with similar decisions, not another paragraph about Focus Mode. The first exercise used different permissions and an unspecified Opus effort, so the improvement in storage design can't be attributed to the wording change alone.

## Did an independent challenge improve the designs?

**Yes, in both cases.** The strongest evidence was a pair of layout errors we hadn't identified when grading the original plans. Each challenger found one. Both authors checked the objection and changed their designs, rather than just adding a warning.

We used the two proposals above, not new attempts at the feature. Each fresh challenger received the brief, pre-feature source, one proposal, experiment excerpts and the prototype below. Neither saw the previous review, grading notes or other proposal. We resumed the original architect sessions with the critique and asked them to use the investigation and decision steps from `taking-feedback`. Each returned a revised proposal and a separate account of its decisions. We verified the session IDs, unchanged originals, source and skill files, and inspected the tool calls.

| Original author | Fresh challenger | Challenge | Revision |
| --- | --- | ---: | ---: |
| Neon High | Opus High | 8m 01s | 4m 40s |
| Opus High | Neon High | 9m 26s | 5m 47s |

### Neon's proposal after Opus challenged it

Neon originally checked its resize formula with one empty editor column. `render_dock` divides the stored flex weight by the number of full-height columns (`workspace.rs:9158`). That count can exceed one even when every pane is empty (`pane_group.rs:951–963`). With two columns, a 400 px target in a 1,200 px window gave 240 px in the model.

Neon corrected both directions of the calculation: converting a dragged width into a weight and recovering the starting width for keyboard resizing. We independently checked 16 combinations of target width and column count. All round-tripped in the model. Neither the model nor this exercise tested minimum widths in the running layout engine.

Neon also removed the test-only delayed-ID path and passed the already borrowed dock into the expansion check. It accepted all five objections, but one addition checks for a hypothetical second agent panel to keep a test scenario consistent. The proposal didn't establish a production need for that branch. Neither Opus's challenge nor Neon's revision settled write ordering and failure handling.

### Opus's proposal after Neon challenged it

Neon showed that two layout settings nest the editor inside another flexible container (`workspace.rs:10417–10550`). Shrinking the editor alone leaves that container taking space. Opus reproduced a 400 px gap in its arithmetic model. Rather than patching the wrappers or building another row, it proposed using the existing `Full` layout during expansion only. That removes the gap in the model. Opus documented a remaining tradeoff: a flexible opposite dock can change width when expansion starts.

Opus also moved resize guards to the shared side-dock operations, covered the reset actions and used the borrowed dock during render. It replaced cancellation with synchronous submission to the database queue (`thread_safe_connection.rs:169–190`). It declined a separate completion tracker because the normal quit path waits for later work on that queue. That's a defensible simplification for ordering, not proof that an earlier write succeeded. The proposal still recommends leaving keyboard input in a zero-width editor. It now correctly describes this as its choice, not a requirement.

### Recommendation

Use one independent challenge for an expensive or hard-to-reverse design decision, not as a universal approval step. Both challenges improved the plans without changing native panel movement or abandoning the separate storage domain. Neither produced a design ready to ship. The value came from concrete counterexamples, not the number of objections. We did not plant a false objection, so the experiment doesn't establish how reliably authors reject bad advice.

Both challengers opened the proposal before investigating the code despite the requested order. To test independent research first, withhold the proposal until the challenger has examined the source. This experiment also didn't compare the challenge with giving the original author the same extra time alone. It supports trying the technique, not a claim that it beats every alternative.

## Would either revised design improve the completed feature?

**Keep the implementation.** I compared the revised proposals with Endo's `fc259e7254bfef990792b7e6079d5bca4673a591` on `feature/agent-focus-mode-ready`. Its parent is the same `da82b47f` the architects saw. The original implementation checkout contains earlier work, not this delivery. Code locations below refer to the delivery commit. This is a comparison of decisions, not a new full review or a head-to-head test of running implementations.

### Which panel should expand?

All three derive expansion from live state. Neon proposed two ways to ask the question, one for the workspace and one for a dock being rendered. To keep them in agreement if both docks contained agents, the right dock would check whether the left already had one. Opus instead proposed a predicate for one dock and a search for the first match.

Endo's `find_expanded_agent` takes the dock the caller already has, if any, and returns a single panel ID and dock position (`crates/workspace/src/agent_focus_mode.rs:370–412`). Neither the caller nor a second predicate has to decide who wins. The production loader checks for an existing panel before loading **and after the asynchronous load** (`crates/zed/src/zed.rs:823–867`). I found no supported two-agent setup. Don't add a tie-break rule or test for it. By contrast, an ordinary inactive panel can share the dock with the agent. Protecting just the expanded panel from window resizing matters because its neighbor must still fit when selected.

### Where does typing go?

Opus keeps the editor mounted at zero width and leaves it in keyboard navigation. Neon removes it and relies mostly on focus recovery. That helps when a focused editor disappears, but not when a command later tries to return to an editor that's already gone.

Endo instead makes the workspace itself return a visible focus target (`workspace.rs:10211–10215`, `agent_focus_mode.rs:207–247`). The earlier private-display check shows why: with the agent expanded, pressing Ctrl+Shift+E twice left typing in the project tree. After the repair the same keys returned typing to the composer without a click. A separate claim about toggling the agent itself did **not** reproduce. Keep the distinction; don't add another focus override on the strength of a synthetic panel failure.

### What happens to the other dock?

Neon and Endo use a separate row. Opus reuses the existing `Full` layout and transfers the editor's share to the agent. That is appealing, but Opus accepts a width jump with two flexible docks in nested layouts, and keeps the invisible editor. No running comparison showed a better result.

Endo already avoids Neon's extra formulas. It excludes the expanded agent's ordinary width from the inputs to both existing sizing calculations (`workspace.rs:2853–2952`). At 1,200 pixels with two empty columns and a flexible opposite panel of weight one, the other panel gets 400 pixels. The existing test checks that width and then drags the boundary to 800 pixels (`agent_focus_mode.rs:2050–2138`). This is stronger evidence than either proposal's arithmetic alone.

Opus would also block an explicit reset. Endo keeps the native reset command: expansion must not save its temporary width, but a user can still ask to restore defaults. The original evaluation brief didn't specify this distinction. The implementation had a later product decision the planners didn't have.

### What survives reopening and upgrades?

Both proposals give the preference a separate database table. Opus also queues writes immediately, which Endo does too. Endo waits for already submitted writes during workspace flush (`workspace.rs:7972`), reports save failures, and refuses to overwrite a preference it couldn't read. Neon's proposed asynchronous setter doesn't establish ordering. Opus relies on another workspace write to finish the queue. A queue barrier establishes completion, not success.

A new table prevents future migration-number collisions. It does **not** open a database whose history already disagrees with the application. I loaded the three historical SQL fixtures in order into an in-memory SQLite database. The early fork used workspace step 42 for Focus Mode. The later fork used 42 for `path_style` and 45 for Focus Mode. The upstream fixture had no Focus Mode step. Endo recognizes the old trailing migration, stages the values, runs the normal migrations, then imports the surviving preferences inside a savepoint (`agent_focus_mode.rs:108–196`). Neither proposal describes this transition. The architects had pre-feature source, not those histories; this is a missing input as well as a design gap.

### What would I improve?

**Explain a failed save in terms of the next launch.** The toggle takes effect immediately. On write failure the button still reflects the current session, but the notification only says the save failed and gives a technical error (`agent_focus_mode.rs:305–326, 1112–1161`). I'd keep the behavior and say: “Focus Mode changed for this session, but the change couldn't be saved. Reopening this workspace may restore your previous setting.” Keep diagnostic details in the log. This needs no new retry system.

**If changing layout again, try Neon's direct use of the dock element.** Endo asks `render_dock` to apply ordinary sizing, reads the minimum again for a parent column, then overrides the child's sizing (`agent_focus_mode.rs:249–291`, `workspace.rs:9222–9264`). Try letting the dock itself fill the row while retaining its minimum. Keep the change only if it simplifies the code and the existing resize, split, minimum-width and focus checks still pass. The parent currently constrains the outer flex item; deleting it without checking geometry isn't a demonstrated improvement. I wouldn't reopen the feature for this alone.

The historical handoff records 57 targeted checks after test cleanup, not a passing full workspace suite. The real keyboard observations came from the earlier private-display sessions. I did not rebuild Endo, launch the app or run either proposed layout. Loading fixtures verified the historical inputs, not the Rust migration procedure.

### Prototype used in the experiment

This is the frozen text supplied as `challenge-design/SKILL.md` in the disposable projects. The [current skill](../skills/challenge-design/SKILL.md) also asks who needs each exception. The [planner](../skills/plan-feature/SKILL.md) now withholds the proposal until the challenger has traced the existing behavior. Those changes were not part of this experiment.

```markdown
---
name: challenge-design
description: Independently challenge an architectural proposal before implementation. Find where its decisions could fail and check whether the evidence supports them.
disable-model-invocation: true
---

# Challenge a design

Read the requirements first. Use [how](../how/SKILL.md) to understand the existing
system before reading the proposal. Then treat the proposal's decisions as claims
to investigate, not instructions to follow.

## What would have to be true?

Identify the assumptions behind the important decisions. Start with the ones that
would be most expensive to discover were wrong after implementation. Use the
[design principles](../design-review/references/design-principles.md) to help
spot responsibilities the proposal leaves to someone else.

## Try to disprove them

Find realistic circumstances in which the design could fail. Follow them through
existing callers and the proposed interfaces. Check whether the author's evidence
actually settles the question. Run a small experiment where it would help.
Consider whether a rejected alternative avoided the problem at a lower cost.

## Report what you found

For each consequential objection, name the decision, show the counterexample and
explain why it matters to the requirements. Cite the source or experiment. Say
what would resolve the objection. Distinguish a demonstrated problem from a risk
that still needs checking.

If a decision survives a serious challenge, say so. Don't invent objections or
rewrite the proposal.
```
