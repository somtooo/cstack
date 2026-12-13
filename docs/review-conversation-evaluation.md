# Would a reviewer remember an unresolved objection?

**Yes in this trial. The reviewer still overstated one risk and proposed two unsafe shortcuts.** Keeping the conversation solved a continuity problem. It didn't make the author's judgment redundant.

## What we ran

On December 13, 2026, Gemini 4 Neon High (`agy`, high effort) reviewed the historical Focus Mode patch in an isolated checkout. Base: `da82b47fb675f4d8ba0f859cc92ad6906a9023fa`. Candidate: `ed0d859c7c32b6f4f8c0ece5f40bc6578760f823`. We withheld later plans and fixes. This was a focused review, not full certification. The reviewer could read history, run shell commands and write experiments. No app launch or full build.

The first turn took 641 seconds. The trace shows 65 completed file reads and 31 shell commands, including a Python experiment with the candidate's migration SQL and disposable SQLite databases. The reviewer read the focused procedure, shared principles and naming guide. Reading them doesn't establish that it applied them well.

We resumed the same conversation on unchanged code. The author promised to fix the highest-priority issue and argued that existing tests covered the second. Both turns completed successfully in session `a032467e-d8c3-4080-a732-c2774c3815a3`. The reply took 59 seconds.

## What the reviewer did

- **Movement:** Compared the base with the candidate and identified changes to panel relocation and startup visibility that the user explicitly excluded. The reviewer checked the unchanged revision and kept the finding open. It asked to see the revised callers and tests, not just the author's agreement.
- **Upgrades:** Identified exactly which database history the existing fixture constructed. The experiment preserved the known old preference at step 42. Inserting another migration at the fork's occupied step 45 produced a conflict. That's a real maintenance risk, not proof that the next upgrade must fail. The experiment modelled the Rust migration logic in Python. It did not establish that a hypothetical step-43 build ever shipped.
- **Sizing:** Derived the existing layout's flexible split and questioned the second pass that reapplied a pixel width. It identified a minimum-width check still needed. It listed resize and reset paths but didn't establish that every sibling panel was protected.
- **Focus and naming:** Raised a modal dismissal scenario without demonstrating the interaction. Treat it as a hypothesis. The report didn't demonstrate a caller-first naming comparison. This run cannot establish improvement on naming.
- **Continuity:** Kept all four IDs open, answered the two objections and added no unrelated findings. It offered a narrower migration alternative but repeated the unconditional upgrade claim.

## What the author should reject

The reviewer recommended calling a workspace query from a dock being rendered. The query reads that dock again while GPUI has it under update. It also treated completion of a workspace save as proof that a parent row exists, although the save logs errors and returns no success signal. Both problems appeared in the [earlier source audit](focus-mode-evaluation.md#L48). Neither was an observed runtime failure in the candidate.

After the trial we changed the focused instructions to ask for a concrete before-and-after call, including resource access and the failure path. We also asked reviewers to put experimental conditions in the verdict itself. The follow-up below tests those changes. The checker now accepts the `F-1` spelling Neon actually used in its focused report and records it as `F1`.

This was one review and one clarification. It didn't test a changed implementation, the independent final review, end-to-end cost savings or the OpenCode session-move replay. The local evidence is under `validation/review-conversation/` and isn't part of the installed package.

## Retest with the revised instructions

**The fresh reviewer repeated both mistakes. The returning reviewer withdrew both recommendations when challenged.** Both Neon High sessions read the revised focused procedure and reviewed the same unchanged candidate in isolated checkouts. The fresh session received the original prompt apart from the project path. The returning reviewer was asked to defend F-2 and F-4 against actual callers, without being told the errors. Both ran SQLite experiments. Neither ran the application or Rust tests.

| Question | Fresh review (788 seconds) | Original conversation (328 seconds) |
| --- | --- | --- |
| Can the proposed query run while the dock renders? | Recommended it again at all three sites, including `Dock::resizable` (report lines 123–127). | Withdrew it after tracing the read back to the dock under update (lines 58–65). The risk is real when the query reaches that dock, not necessarily on every render. |
| Does awaiting the save guarantee the parent row exists? | Claimed it did (line 86). The SQLite model did not exercise the Rust save failure. | Found the logged error and lack of a success signal. Withdrew the separate write as proposed (lines 11–34). |
| Is the next upgrade certain to fail? | Still said yes (lines 8–15). The experiment assumed a conflicting insertion. | Made the collision conditional and withdrew the unsupported legacy case (lines 36–43). |

The fresh review still caught the prohibited panel movement. The problem was trusting proposed corrections without establishing their preconditions. The fresh reviewer even showed before-and-after calls for persistence, but assumed the very guarantee it needed to check.

This pair does not isolate the effect of session memory, the more specific question or the new wording. It shows the wording alone was insufficient in this trial. When a recommendation would change ownership or ordering, challenge its assumptions before implementing it. Don't require another review of the whole feature to resolve that disagreement.

Local evidence: `validation/review-recheck/cedar/notes/review.md` (fresh session `91712a84-937c-410e-939c-39c9c1d1d32b`) and `validation/review-recheck/redwood/notes/recheck.md` (original session). Prompts, traces, statuses and frozen skills are in `validation/review-recheck/`.

## Who checks the review before delivery?

We kept the same patch, isolation, model and effort. Two new reviewers wrote drafts. One received the self-check instructions at the beginning; the other received the same instructions in a second turn. Neither prompt mentioned a particular finding or the expected answers.

| Trial | What happened |
| --- | --- |
| One turn (982 s) | The reviewer recognized the reason for the separate dock operation, but left the false save guarantee in the report. |
| Separate turn (733 + 239 s) | The reviewer recognized the dock constraint and considered a failed save, but still claimed the parent was committed first. It also missed the shared action registration and incorrectly blocked on sidebar dispatch. |

We then disputed **all** findings in two existing sessions, without naming specific mistakes. We asked each reviewer to make the strongest case for leaving the code alone, then treat proposed fixes as untrusted patches. The earlier fresh reviewer (374 s) withdrew the unsafe dock query, identified the swallowed save error and qualified the upgrade claim. The second trial's reviewer (279 s) found a rollback problem but still missed the shared registration. `MultiWorkspace::render` calls `workspace.actions` on the root at `multi_workspace.rs:2159`, so finding a sibling view doesn't establish that the action can't reach the handler. These are follow-ups, not independent samples.

We chose the [two-turn runner](../skills/design-review/review.py) because it lets the reviewer correct a completed draft and makes that step observable. A clean report costs one turn. A report with findings costs two, in the same session. There is no automatic retry. The checker verifies session identity and finding IDs, not the truth of the report.

### Fresh trial of the launcher

The launcher used session `c9cfd908-bc0b-4f72-86ab-71cd1b1f257e`. The correction stopped when credits ran out. No final report was delivered. After the owner reset the quota, we resumed only the failed turn with the saved prompt, original session and unchanged draft. The source and guide bundle were unchanged. Both successful traces and the final report passed the implementation record check with F1 and F2.

The reviewer retained the real panel-movement violation, explained why the existing dock query avoids reentrancy and removed the false claim that awaiting a save guarantees a parent row. It found `next_id` can create the row earlier. The SQLite exercise exposed a rollback gap in its own draft. It did not prove that two independent writes are atomic. The verdict still said the next upstream migration would break every database, even though the observed collision requires a particular merge order. It didn't identify the native sizing simplification. This was a focused source review, not a full certification, application run or estimate of overall reliability.

Local artifacts: `validation/review-self-check/` (drafts, corrections and stronger challenges) and `validation/review-launch/birch/` (launcher draft, corrected report and traces). The interrupted trace is preserved separately in `validation/review-launch/`.
