# Can the reviewer challenge its own decisions?

Starting point: `26c2849`. Four rounds maximum, one local commit per round. No installation, publishing or Endo edits. Keep the two independent readers, same-session rechecks, evidence and spending limits. Review source, not runtime. The reviewer identifies costs and asks questions; the author chooses a solution and verifies behavior.

## Protocol fixed before round 1

Use the existing frozen Focus Mode (`da82b47` to `ed0d859`) and session-move (`7b7e951` to `dddb04d`) patches and unchanged briefs. Compare Neon High and Opus High in fresh sessions. Run the changed design role only, using full-range prompts. The test harness replays the launcher's prompts, template and checker; it cannot certify a full pair. Only same-session follow-ups scripted by the skill count. No later solutions, other findings, targeted hints or grading material go to reviewers. Retain failures and distinguish private notes from public findings. Don't count formatting repairs as first-try passes. These are familiar cases, not a held-out estimate of general quality.

Count a hit only when the author can identify the actual maintenance burden, not just a location. Check these separately:

- Focus Mode: calling a decision versus reconstructing it; distributed preference restoration; redundant sizing path and extra render; excluded movement changes; conditional rather than inevitable upgrade risk.
- Session moves: independent group-membership decisions; distinguish a new persistent UI choice from the need to reflect the server's change. Check behavioral claims against reachable actions. A defensible trade-off isn't a bug.
- Both: no recommendations, invented requirements or unsupported definite claims. Check the sources, including what each reviewer dismissed. Record invalid outputs, service failures and duration. Do not reward volume.

Stop early only for a usable, independently checked workflow with both models surfacing the central ownership costs, preserved scope and no major false claims. Otherwise document remaining misses by round four. Don't add benchmark-specific rules or force objections. See local `validation/` for the raw artifacts; they are not part of the installation.

## Round 1 — challenge a completed verdict

Removed the per-function questionnaire. Kept full coverage and grouped comparisons. The design reader now revisits the draft in the same session before reporting. A pair reserves up to four calls, with no change to the four-round cap. The launcher tests cover failed rechecks, swapped sessions and unpublished drafts.

Neon (Focus 774 + 125 seconds, moves 1,114 seconds) caught the sizing override, excluded movement and distributed resize guards. It did not clearly isolate the partial decision, dismissed restoration on timing grounds and overstated migration failure. It caught group matching and the new persistent group. Its multi-root and focus claims are not runtime-verified. The second turn made little difference to public findings. Neither Opus trial delivered a review: its shell blocked a draft write on Focus, and the provider stopped the moves run. No credit for either. The harness initially crossed filesystems: the unchanged Neon draft resumed in its original checkout with adjacent evidence; the moves clones were relocated before model launch.

An independent audit found that the reviewer can drop draft issues without recording why, and coverage alone cannot establish caller investigation. A complete draft also invites defending an early judgment. Next: separate collecting source evidence from deciding what deserves a finding. Tests: 25 review, 28 implementation, 22 layout and 56 feedback passed.

## Round 2 — separate source evidence from judgment (unscored)

The reviewer now records the facts first, without issuing findings. It groups tests with the relevant behavior and cites a representative caller for each responsibility or explains why none exists. The second turn evaluates each recorded obligation, including those the reviewer ultimately accepts. Judgments still belong to the reviewer; checking source locations cannot establish that the analysis is correct.

Both Neon trials stopped for insufficient credits. Both Opus trials hit the account rate limit; only the session-move survey reached the second turn. No completed assessments. The independent auditor flagged several obligations being merged into a single verdict, base and candidate versions of one line counting as caller evidence, and missing instructions for rechecks. After the interrupted runs we added one-to-one continuity checks, a separate caller citation and explicit repair instructions. Tests: 27 review, 28 implementation, 22 layout and 56 feedback passed. No live evidence yet that the updated skill improves judgments. Two rounds remain; test this version before choosing another change.

### Round 2 retry on `e56d68b`

The auditor rechecked all three repairs and found no material issue. An interrupted setup made no scored calls. Four fresh runs in `trials-2b` produced two valid reports. No manual repairs counted.

- Focus Neon (848s): movement and sizing found. Accepted both the repeated predicate and five assignments. Overstated migration certainty.
- Focus Opus (509s): rejected for a `base:` prefix in `before`. The raw text caught movement but conflated resize guards and the predicate, missed sizing and migration and accepted the five assignments.
- Moves Opus (475s): both core issues found. Moves Neon (989s): both in raw text, rejected because “Move freshness is split” tripped the imperative filter. Both assumed a collaboration user sees the affected group; neither established that. Other lifecycle claims remain unproven.

We interviewed the original sessions after scoring. Round 1 Neon and round 2 Opus each linked two different decisions to the same short observation. The saved reports confirm that only the guards came through clearly. Both Focus reviewers read restoration paths but defended early initialization, not the need for every caller to implement it. The code shows the same constructor before all five assignments. Both moves reviewers acknowledged the missing user path. Interview admissions aren't scored discoveries. The raw prompts, tool logs and interviews remain local.

## Round 3 — compare ownership costs, separate observations

Reviewers privately compared a shared owner against the cost of repeated decisions. Distinct disputed splits now need separate findings. The checker accepts `base:` in `before`; the guide asks for operation-led observations rather than relaxing the imperative filter. This avoids some ambiguous phrases, not all false positives.

All four reports validated on first submission (`trials-3b`). Interviews followed scoring in all four original sessions.

- Focus Neon (885s): caught expansion separately from resize guards, sizing and movement. It incorrectly said the expansion helper crossed a crate boundary (the callers are in workspace), overstated migration certainty and accepted restoration. It compared async delay, signature churn and extra I/O against the five writes.
- Focus Opus (579s): caught movement, not the repeated predicate, sizing or restoration; overstated migration. It accepted the current equivalence of three checks, and assumed a first-frame layout change without verifying timing. Both models read the relevant code; neither explained why a common operation at the same point with the same data was impractical.
- Moves Neon (935s): caught membership duplication, accepted automatic persistence. Overlap and indicator failure paths were not established. Moves Opus (568s): caught both, but admitted it hadn't confirmed event ordering, project-group cleanup or collaboration sidebar eligibility.

The independent auditor found the checker could accept a bare cross-reference as justification. No such bare answer appeared. Two Opus explanations referred to another finding after giving independent evidence; rejecting all references would lose useful context. Keep the distinction between a script checking structure and a reviewer defending a decision. Tests: 27 design and 28 implementation passed; packaging and whitespace checks passed.

## Round 4 — compare what callers must know

In post-score follow-ups on round 3, Neon reversed its restoration verdict after considering only the affected callers at the same point in time. Opus still saw little gain because each caller would still make a call. The final revision asks reviewers to count decisions rather than calls, compare two actual callers, and privately try the narrowest shared operation without changing unrelated interfaces. The survey records common inputs instead of presupposing the correct owner. Behavioral claims need the origin and the observable effect.

- Focus Neon (832s, valid): found the duplicated predicate, sizing and extra render, and excluded movement. Still accepted five assignments on signature and timing grounds. The migration report identified the index but still treated a future merge as sufficient for failure without establishing the affected recorded step and ordering. In the interview it considered other storage choices, not during scoring.
- Focus Opus (307s, invalid survey): no verdict. The tool log confirms a global text replacement intended for guard anchors changed inventory entries 68 and 69. The reviewer confirmed it in the original session. The checker correctly stopped the review.
- Moves Opus (424s, valid): identified membership duplication and the persistent group decision, but again assumed a collaboration guest could see the affected group. The reviewer admitted it had not established that condition.
- Moves Neon (674s): the survey passed, then HTTP 429 stopped assessment. No verdict or interview. No recommendations in either published report.

After scoring, we clarified how to edit anchors without changing the inventory. An independent audit showed the first cross-reference check was easy to evade. The final check requires at least one sentence that stands apart from finding IDs; it cannot determine whether the reason is sound. All six validated round 3 and 4 reports replayed unchanged. The auditor rechecked the fix. All 133 tests and packaging passed. These last clarifications were not tested in a fresh model run.

**Stop at four rounds.** Neon identified the separate expansion decision twice in succession. Neither model independently challenged the five assignments in a valid Focus report. The moves reviewers repeatedly inferred behavior without establishing the user path. The workflow improved some specific observations but did not meet the reliability goal. No claim of generalization or release readiness.
