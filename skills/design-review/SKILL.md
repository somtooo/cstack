---
name: design-review
description: Review a change for design quality and correctness using its requirements, original plans and recorded deviations. Full mode requires project research, artifacts and checker validation. Explicit focused mode reviews a scoped change with the same principles and relevant checks.
---

# Design Review

Review the feature using the principles in John Ousterhout’s
[*A Philosophy of Software Design*](https://web.stanford.edu/~ouster/cgi-bin/book.php), guided by the intent and context established in the conversation.
**Design quality and simplification are the primary goal, backed by executed tests.** A good design satisfies every stated requirement safely, gives each responsibility one clear owner and trigger, removes work from callers, and states any remaining cost honestly. Passing tests is not enough if callers still coordinate rules, knowledge leaks across boundaries, or a shallow wrapper hides unresolved complexity; equally, an untested recommendation is incomplete.
In either mode, use this same agent throughout and do not delegate review steps.
Understand the existing code before judging the change. Inspect the supplied scope,
related state and names, challenge your own conclusions, and test critical behavioral
claims against real code. Working code gets the same scrutiny as broken code.

`<skill>` means the folder containing this file. Use its bundled checker.

## Inputs and default review criteria

- **Required source and scope:** full mode needs a feature commit resolved to a full SHA and a pinned base. Use an explicitly supplied feature base, or the first parent by default. Focused mode can instead use a frozen checkout identified by its full HEAD, patch and new-file fingerprint. State which change is under review and inspect the cumulative feature diff, not only the latest fix. Clarify an ambiguous boundary before reviewing.
- **Plans and decisions:** when supplied, read the original design plan, initial implementation plan, current implementation plan, and recorded deviations. Keep the originals distinct from later decisions. Include earlier review findings and their dispositions when they explain the current change. Treat proposed mechanisms, deviations and claimed fixes as things to check against the requirements, not as approval.
- **Optional product brief:** what users should get, when it should happen, acceptance criteria, and exclusions. Read it as product intent, not a prescribed engineering solution. Decide ownership and implementation boundaries from that intent and the project research. If no brief is supplied, derive a provisional product description from the conversation and commit, label inferred requirements, and ask only about material ambiguities.
- **Optional additional prompts:** priorities, constraints, questions, and requested tradeoffs. Record which came from the user rather than silently adding them to the default criteria.


Design quality carries more weight than localized implementation defects: prioritize ownership, module depth, eliminated coordination, and long-term clarity. Correctness and tests still constrain whether a recommendation can work; neither test counts nor a smaller diff substitute for a better design. Do not invent a numerical score unless requested.

## Choose the review mode

**Full is the default.** Follow the remaining workflow below, including project
research, required artifacts, executed checks and the bundled checker.

Use **focused** mode only when explicitly requested. Follow
[the focused-review procedure](references/focused-review.md), using the same inputs
and design principles, then stop. Label the report as focused. It does not satisfy a
full-review requirement and is not an escape when a required full review is blocked.
Optional prompts can ask for extra bug-finding attention within either mode.

## Full review: two stages, in order

Use this same agent throughout; do not delegate to subagents. Complete the project research and write its artifact before analyzing the feature implementation or proposing a redesign. The research is a prerequisite, not an appendix written after the review.

### Stage 1: Understand the project

1. Resolve the feature commit and base without changing user files. Read repository guidance, project documentation, build configuration, and module boundaries. Use the changed-file list only to locate relevant subsystems; do not treat the candidate implementation as an established project pattern. For those subsystems, research the base code first.
2. Trace representative existing flows through their real owners and framework contracts. Learn how the project handles state, dependency direction, notifications, asynchronous submission and completion, persistence, errors, cleanup, and tests. Research relevant neighboring components, not just the changed files. Distinguish established patterns from isolated examples and patterns that themselves carry a design cost.
3. Write **`project-understanding.md`** at the review root, grounded in defining file/line links. Include exactly one `Status: complete` or `Status: blocked` line and one `Source commit: <full-base-SHA>` line, followed by these populated sections:
   - `## Project structure`: relevant components, their responsibilities, and dependency boundaries.
   - `## Existing patterns`: representative examples, defining contracts, and what those contracts mean for implementation choices.
   - `## Execution and lifecycle`: the important flows, state owners, ordering, failure handling, and cleanup.
   - `## Validation workflow`: actual supported build/test commands and the relevant fixtures or test infrastructure.
   - `## Constraints and unknowns`: repository rules, limits of the research, and unresolved questions. Separate facts from inference.
   Cite the base revision in this file; the checker validates these citations against the pinned base, not against potentially shifted candidate line numbers. Keep the research proportionate to the feature area; this is not a catalog of the whole repository. Do not insert feature findings or a preferred redesign into this artifact.
4. Run the bundled checker before Stage 2: `python3 <skill>/check-design-review.py --root <review-root> --commit <feature-SHA> --project-only` (add `--base <base-SHA>` when not using the first parent). It must exit 0. The checker rejects a missing, blocked, empty, or structurally incomplete research file; it cannot prove that you actually understood the project.

### Stage 2: Review the feature

Now combine the project understanding with the product brief, feature commit, and optional user prompts. Record explicit requirements separately from inferred ones, then follow the review principles and process below. Use project patterns as evidence, not as an excuse to preserve bad boundaries.

## Design principles

Read and apply the [design principles](references/design-principles.md).

## Artifacts and format

| Artifact | Path | Purpose |
| --- | --- | --- |
| Project understanding | `project-understanding.md` | Required Stage 1 research into the existing project, its patterns, contracts, and validation workflow |
| Working log | `.design-review/log.md` | Scope, diff and guard coverage, concept map, name audit, provisional findings, commands, and test output |
| Working design | `.design-review/design.md` | Precedents, rejected alternatives, clean-slate responsibilities, full design with adversarial critique, design stress-test, refutations, and remaining checks |
| Final review | `design-review.md` | Standalone delivery recommendation (present only this file to the user) |

- **Status line:** `.design-review/log.md` and `.design-review/design.md` each contain one plain `Status: complete` or `Status: blocked` line (`blocked` means required coverage, concept mapping, design critique, defining evidence, or executable checks could not complete—report the blocker and stop). Retain `.design-review/` on disk for audit.
- **Required sections:**
  - `.design-review/log.md`: `## Scope`, `## Coverage`, `## Concept map`, `## Name audit`, `## Findings` (`### F1`-style headings, or `No findings.`), `## Checks`.
  - `.design-review/design.md`: `## Precedents`, `## Alternatives` (genuinely competing `###` options covering every major structural decision—at least two populated options, and when three or more findings exist, competing options weighing at least two distinct `F#` findings—or `No structural redesign required.`), `## Design` (including `### Clean-slate responsibilities` and `### Design critique` whenever any finding or redesign exists), `## Design stress-test` (populated table whenever any finding or redesign exists, or `No structural redesign required.`), `## Refutations` (`### F1`/`### T1` records, or `No surviving claims.`), `## Remaining checks`.
  - `design-review.md`: `## Findings`, `## Recommended design`, `## Validation`, in that exact order.
- **IDs, refutations, and citations:** tag findings/recommendations `[F1]`, `[F2]`, … and dismissed risks `[T1]`, `[T2]`, … consistently across all three files. Every logged or tagged ID must have a matching refutation record with these exact four subheadings: `#### Defining evidence`, `#### Attempted counterexample`, `#### Observed result`, `#### Verdict`. Use Markdown file links with `#L<start>` or `#L<start>-L<end>`.
- **Automated gate (hard rule):** run the bundled checker, `python3 <skill>/check-design-review.py --root <review-root> --commit <reviewed-commit>` (add `--base <base-SHA>` for a non-default base), and obtain exit code `0` before delivery. This includes the required project-understanding artifact. Never make the gate conditional on a checker file being present in the target project, and never bypass or weaken it.

## Stage 2 process: one thorough pass

After the Stage 1 research gate passes, run steps 1–4 once in order. If a later step disproves an earlier conclusion, revise that conclusion in place and update its refutation rather than redoing unrelated work.

### 1. Inspect, map coverage and concepts, audit names, and log problems
1. **Hard rule — complete coverage accounting:** identify the exact base and candidate, read every changed file (including tests, configuration, persistence, and docs) plus affected callers, sibling entry points, and framework contracts. Record a `## Coverage` table in `.design-review/log.md` with **one explicit row for every changed file, every stated requirement or constraint, and every guard or exception in the diff that skips or disables existing behavior**:
   `| Changed area or requirement | Linked code | Verdict (F# or Clean — proof) |`
   Do not stop after finding the first few major issues. No item may be omitted, lumped into "misc", or marked `Clean` without proof. **For every guard or exception row, read and cite the body of the skipped operation itself (not just the guard at the call site)** to check whether skipping at a broad level accidentally affects sibling items that should keep the existing behavior.
2. **Hard rule — record the full concept map (`## Concept map`):** do not rely on memory. For every condition, constraint, mode, or user concept in the requirements, inspect the **entire owning data structure and related components** and record a `## Concept map` table in `.design-review/log.md`:
   `| Feature concept / condition | All sibling fields, mechanisms, & entry points in codebase | Consistent? (F# or Clean — proof) |`
   Also trace each key fact's owner, **full lifecycle** (creation, mutation, invalidation, deletion/cleanup, upgrade), all writers and readers, every site that re-derives it, and **every pre-existing wider-scope hook, listener, or recovery path** (process, session, shared connection, global bus, startup runner) the feature interacts with.
3. **Audit the names while mapping:** for every type, field, function, parameter, and long-lived local added or modified, read its body, write one honest sentence saying what it **contains** or **does**, compare it to the name, and record it in `.design-review/log.md` under `## Name audit`:
   `| Name | Honest description | Gap | What the gap reveals | Fix |`
   Watch for: sentences needing "and"/"if"/"unless"/"except" (mixed responsibilities); vague verbs (`handle`, `process`, `manage`, `update`, `reconcile`, `refresh`, `sync`, `prepare`, `apply`, `ensure`); promises broader or narrower than the body; wrong grammar or boolean parameters; inconsistent vocabulary; and shallow functions that add nothing if inlined.
4. Group naming gaps pointing to the same missing concept with structural problems into provisional `### F1`-style findings in `.design-review/log.md`, each with linked code, a realistic requirement change showing coordinated edits, inherent constraints, and required lifecycle, concurrency, or compatibility invariants.

### 2. Design from scratch, then attack your own draft
#### 2A. Skeptical clean-slate design
Be skeptical of the candidate's design—assume it is shaped wrong until proven otherwise. Once you understand the stated requirements and the existing codebase, mentally set the candidate's diff aside and design from scratch: *if you were building this feature yourself from the requirements alone, what distinct responsibilities would exist, who would own each one, what would trigger it, and what parts of the codebase would you leave untouched?* Never inherit a structure, hook placement, or scope expansion just because the candidate wrote it; every piece of the candidate's design must earn its place from first principles. A good replacement satisfies every stated requirement safely, gives each responsibility one deep owner across its full lifecycle, keeps dependencies pointing from consumers toward owners, makes invalid states impossible by construction, owns async ordering and completion in one place, and applies one consistent policy across every entry point in `## Concept map`:
1. **Map responsibilities from scratch (`### Clean-slate responsibilities`):** Before writing interfaces or carrying over any candidate hooks, record a table at the top of `## Design` in `.design-review/design.md`:
   `| Responsibility (from stated requirements) | Owner | Trigger / boundary | Candidate structure: keep, replace, or drop? |`
   Separate distinct responsibilities cleanly so every row has an unmistakable owner and trigger, and treat dropping unneeded candidate changes as a first-class option.
2. **Survey precedents and weigh real alternatives:** Read the contracts and limits of what the codebase already provides before building parallel machinery. Compare genuinely different ownership, boundary, and scope choices for every major structural decision—not just the single biggest finding—tagging which `F#` findings each option weighs. Keep shared code untouched when a higher-level design satisfies every requirement safely, but never accept a requirement or data-safety hole just to avoid a small shared-code change. Record precedents and rejected alternatives in `.design-review/design.md`.
3. **Make boundaries concrete and trace real callers:** Write concrete interfaces and signatures covering all sibling mechanisms, async completion barriers, and pre-existing wider-scope hooks, then trace every real caller and shared hook in its actual execution context (sync vs. async, reentrancy, active locks/callbacks/transactions, concurrency, multi-instance ownership, caller-held constraints) to confirm every call is legal and complete.

#### 2B. Hard rule — Adversarial Design Critique (same agent, mandatory gate before Step 3)
Before prototyping or testing, switch hats and **critique your own draft design as an untrusted submission** against every principle in the [shared design principles](references/design-principles.md), recording the critique under `### Design critique` in `.design-review/design.md`:
- **Push deeper and question inherited structure (principle-violation penalty):** Never assume your first clean design is the deepest one, and check honestly whether you truly designed from scratch or quietly inherited the candidate's structure, responsibility split, or scope. Treat every surviving complexity symptom or principle violation in your own draft as a defect to eliminate, not a footnote. Moving scattered hooks, guards, or call sites behind one helper only relocates coordination, and rejecting one extreme alternative never excuses leaving scattered obligations or blurry triggers behind. If a responsibility's owner or trigger is still unclear—or you are changing shared code only because the candidate touched it—rethink it cleanly. Keep a violation only if you sketch the cleaner alternative, show why its concrete cost outweighs the penalty, and justify each surviving exception on its own.
- **Be honest—no hand-waving and no parking real flaws:** Never dismiss a failure mode with an unverified guess (such as *"in practice X never happens"*); every claim about codebase history or runtime behavior requires code you actually read. If you spot a real data-loss, ordering, or requirement hole in your own design, fix the design—never hide it as a caveat or punt it to a "separate follow-up proposal."
- **Check all five design axes, account honestly for obligations, and revise in place until each passes:**
  - **Caller burden:** count every surviving call site that must still remember to trigger a sync/recovery step or guard a mutation. Ask whether a deeper owner (the mutated object itself or one shared choke point) can enforce the rule so callers cannot forget; justify each surviving site individually.
  - **Dependency direction:** trace every cross-module dependency and update path. Confirm lower layers and state owners do not depend on, inspect, or directly update concrete higher-level consumers—dependencies should point from consumers toward the owner.
  - **Module depth:** list what moves into any proposed module versus what stays in the host. Confirm the module pulls real state, rules, and transitions into a deep boundary rather than wrapping data or collecting the same branches behind one helper.
  - **Lifecycle & invariants:** trace creation, mutation, invalidation, deletion/cleanup, async submission/completion, failure/rollback, and upgrades for every owned fact and new mechanism you introduced. Confirm invalid states are defined out of existence and no hidden ordering assumption, unverified excuse, or cleanup gap survives.
  - **Consistency & scope:** verify one consistent policy across all sibling fields, peers, and entry points in `## Concept map`. Include every prerequisite in a shared path your design depends on (never defer a requirement-breaking gap), and put unrelated shared-code rewrites that the stated requirements do not demand in a separate follow-up proposal.
  - **Eliminated obligations:** list where each responsibility now lives (and what reliably triggers it) and which caller obligations genuinely disappear.
  - **Surviving obligations:** list every obligation, branch, or heavyweight path that still remains (or only moved behind a helper) and why each survives—checking first whether you can remove it, and stating any retained cost plainly instead of claiming the burden disappeared.
  - **Hardest transition:** name the hardest transition or edge case that challenged your ownership choice and explain how the design holds up under it.
- **Finding closure:** account for every logged `F#` (including any later withdrawn in Step 3). **Never mark a finding closed while its defining ownership, trigger, or lifecycle uncertainty remains open**—either finish the design decision or state the unresolved tradeoff plainly.
- **Audit every new name:** run every new or renamed identifier through Step 1's naming audit and inline shallow-function test.

### 3. Verify, challenge, and refute

**Hard rule — execute targeted tests; do not rely on reasoning alone.** Source reading, builds, or existing tests alone do not satisfy this step. Without executed checks for critical behavioral assumptions, mark `.design-review/log.md` and `.design-review/design.md` `Status: blocked` and stop.

**Execution rules:**
- **Targeted real-code tests only:** write new counterexamples that try to break the **replacement** and run them alongside directly affected existing tests against real code, schemas, and prototypes—never run full package or repository suites.
- **Clean workspace & matched claims:** keep the reviewed commit and base fixed, protect live data, distinguish prototype edits from the original diff, and restore tracked files before delivery so `#L` citations match the reviewed commit. Exercise the proposed mechanism itself (not just a helper), and update tests or narrow claims whenever a revision changes the mechanism.
- **Strict claim-to-precondition match:** never claim a behavior or edge case is tested unless a test sets up that exact precondition. Never write blanket claims like "all claims were tested." Any claimed edge case without a precondition-matched test must either get one or be listed explicitly under **Preconditions & uncovered cases**.
- **Candidate tests are under review, not ground truth:** stay skeptical of candidate-added tests just as you are of candidate code. When a candidate test fails against your clean-slate design, investigate it rather than weakening checks—but do not treat the failure as a flaw in your design by default. First verify whether it is reachable in production and tests a **stated requirement** rather than an out-of-scope behavior or workaround the candidate invented; if the latter, surface the conflict explicitly instead of bending your clean-slate design to make it pass.
- **Audit trail:** record test paths, exact commands, exit codes, output, and revisions in `.design-review/log.md`, retain test code/output, and link them from refutations.

**Hostile self-challenge** (test **both** your own new design and what you kept unchanged against our philosophy—correctness and data safety first, full lifecycle ownership, async ordering and completion, consistent sibling policy, clean boundaries, and honest tradeoffs):
1. **Try to break your own design, not just test the happy path (`## Design stress-test`):** Testing the one code path you changed only proves that path works—not that your rule always holds. For each rule your design claims to enforce, pick the **1–2 riskiest ways to break it** from the callers and state you already mapped in Step 1—another caller or writer that changes the same state (can it skip or bypass your check?), immediate or back-to-back ordering (what if code reads or writes before an async or deferred step runs?), or failure, cleanup, and old state (does it roll back cleanly or leave stale state behind?). Record each check in `.design-review/design.md` under `## Design stress-test`:
   `| Rule claimed | Main code path | Riskiest other caller / timing tried | Result |`
   Check honestly whether you removed caller work or just moved it to different callers. If an attack breaks your rule, change the design rather than rationalizing it.
2. **Check supported combinations:** Trace each sibling branch in the concept map. Exercise both orders of a transition when both can happen, including suspension and resumption. Check interacting changes together. Apply [experience first](../principle-experience-first/SKILL.md) to your own tests too: show the action or contract behind the setup before treating a failure as a reason to change production code.
3. **Boundaries, peers, and pre-existing wider-scope hooks:** whenever a rule skips or alters an invariant, test both the intended target and unaffected peers sharing the same scope. For each shared hook, listener or recovery path, check which instances can actually receive it. Test inactive, background or detached instances when they can be affected. Verify any runtime mode toggle whose failure can be silent.
4. **Inherited candidate structure:** re-audit every hook, branch, guard, or shared-code edit carried over from the candidate diff—verify each one genuinely follows from first principles and the stated requirements rather than surviving by inertia, skipping an invariant too broadly, or leaving sibling entry points inconsistent.

**Refutation records** (repeat `hypothesis → check → observed result → revision` for every `F*` and `T*` ID in `.design-review/design.md`):
- `#### Defining evidence` — exact `#L` links to definitions actually read (schemas, signatures, visibility/build conditions, all write/delete paths, all sibling state fields, and framework or pre-existing hook code). Unread defining evidence disqualifies a factual claim—including any claim used to dismiss a failure mode.
- `#### Attempted counterexample` — concrete attack scenarios executed from the self-challenge above, stating the exact preconditions set up. Cite executed tests for behavioral claims; source traces support structural claims only.
- `#### Observed result` — what the check actually showed, classified explicitly as **reproduced & fixed** (failed on broken case, passed on fix), **non-regression** (passed on replacement without reproducing a failure; show rejection of a deliberately broken case where applicable), or **source-established** (proven by defining code or contract when tests did not trigger the path or race). Never upgrade a non-regression or source-established check into a reproduced failure.
- `#### Verdict` — always include **Decision** (`retain`, `revise`, `withdraw`, or `blocked`) and **Preconditions & uncovered cases** (genuine external requirements and untested edge cases—never a dumping ground for a fixable data-loss, ordering, or requirement hole in your own proposal—or `None` only if failure is structurally impossible).

### 4. Deliver
1. **Hard 3-way completion gate:** mark `.design-review/log.md` and `.design-review/design.md` `Status: complete` **only** when all three hold:
   - every changed file, requirement, guard (with the skipped operation's body read), and concept is accounted for in `## Coverage` and `## Concept map`;
   - `### Clean-slate responsibilities`, Step 2B's `### Design critique`, and Step 3's `## Design stress-test` are complete, with every `F#` honestly closed and zero unverified dismissals or punted requirement holes; and
   - every `F#` and `T#` has complete defining evidence and precondition-matched executed checks (or explicitly narrowed claims).
   Otherwise fix the gap or stop with `Status: blocked`. Record external decisions, deferred follow-up proposals, and extra validation in `## Remaining checks` without claiming they passed.
2. Write `design-review.md` in clear, connected English (saying who does what, why it matters, and explaining unfamiliar terms on first use) with these exact three top-level sections:
   - **`## Findings`** — ordered by importance, grouped by root cause. Explain how responsibilities or rules are spread, what callers must know, a concrete future change that amplifies edits, and why the design cost matters **even when all behavioral tests pass**, backed by linked code and short snippets.
   - **`## Recommended design`** — one coherent design covering: before/after caller snippets and a diagram if it clarifies ownership; a rename table for reviewed and new names; where each responsibility now lives (and what triggers it), which caller obligations disappear, which few remain (or merely moved) and why, and the hardest transition that challenged the choice. State any retained costs honestly, list unrelated shared-code refactorings separated into follow-up proposals, and justify any shared-layer change against the strongest higher-level alternative. Keep raw alternatives and investigation logs in `.design-review/`.
   - **`## Validation`** — brief, strictly scoped summary of executed checks and material untested cases linking retained evidence in `.design-review/`, explicitly keeping **reproduced & fixed**, **non-regression**, and **source-established** claims separated without blanket coverage claims.
3. Before finishing, remove or restore only your own experimental tracked edits and run `python3 <skill>/check-design-review.py --root <review-root> --commit <reviewed-commit>` (add `--base <base-SHA>` for a non-default base). The review root must have a clean tracked tree at the reviewed commit. Never reset or overwrite user work to satisfy this condition: use an isolated checkout/worktree when the original tree is dirty or at a different commit. Keep full source exports and build outputs out of the user worktree; retain only the required review artifacts, small test/prototype patches, and logs there. Preserve pre-existing artifacts rather than overwriting another review. Resolve every reported error before delivering.

The checker and its regression tests are bundled beside this skill. To validate changes to the checker itself, run `python3 <skill>/test_check_design_review.py`.
