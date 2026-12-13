# Full design review

Use a separate checkout at the candidate commit. Keep the original feature base
across revisions. `<skill>` is the design-review directory. You need source and
history, a shell, a place to write review artifacts and permission to run targeted
checks. If you lack them, report what's blocked. Don't certify a file-only review.
Keep the same reviewer throughout both stages.

## Stage 1: Understand the project at the base

Resolve both full SHAs. Read repository guidance, documentation and build settings.
Use the changed paths to locate affected systems. Trace representative actions in
the **base**, including neighboring components and framework contracts. Don't treat
an isolated example or the proposed change as an established pattern.

Write `project-understanding.md` at the review root with `Status: complete` and
`Source commit: <full-base-SHA>`. Use these headings and cite defining base lines
with relative Markdown links such as `[name](src/file.rs#L10-L14)`:

- `## Project structure`: components, responsibilities and dependency boundaries.
- `## Existing patterns`: operations available to callers, their limits and costs.
- `## Execution and lifecycle`: owners, ordering, persistence, errors and cleanup.
- `## Validation workflow`: supported commands and fixtures.
- `## Constraints and unknowns`: facts, assumptions and limits of the research.

Don't put feature findings in this document. Before Stage 2, run:

```sh
python3 <skill>/check-design-review.py --root <review-root> --commit <candidate> --base <base> --project-only
```

Stop if it fails. Reuse base research on a follow-up only if it still applies.

## Stage 2: Review the implementation

Keep `.design-review/log.md` and `.design-review/design.md` at the review root.
Each needs one `Status: complete` or `Status: blocked` line. Use links relative
to the document with candidate line anchors. Keep prototypes separate from the
submitted code. Never reset user work.

### 1. Trace the change in log.md

- `## Scope`: both revisions, user requirements, exclusions, inferences, plans,
  deviations and any additional questions. Distinguish these from reviewer preferences.
- `## Coverage`: table `Area or requirement | Linked code | Verdict`. Give every
  changed file, requirement, constraint and guard that skips existing behavior its
  own row. Cite the skipped operation's **body**. Check unaffected peers too. Use
  `F1` etc. or `Clean — reason` for every verdict, including the next table.
- `## Concept map`: table `Concept | Sibling fields, operations and callers | Verdict`.
  Inspect the complete owning structure for each rule. Trace creation, all readers,
  writers and derived copies, invalidation, deletion, upgrades and failures. Follow
  shared hooks through every instance they can affect, including startup and recovery.
- `## Name audit`: apply [Name the responsibility](../../principle-name-by-responsibility/SKILL.md).
  Use `Name | Caller expectation | Actual behavior | Difference or cost | Decision`.
  Give each operation its own row. Put only its name or qualified name in the
    first cell. Compare related calls. Include changed types,
  fields, parameters and long-lived locals. Use `No new or modified identifiers.`
  only when true. Try inlining shallow helpers before proposing a new boundary.
- `## Findings`: one `### F1` etc. per independently actionable problem or `No findings.`
  Explain why it belongs, link the cause and show the consequence for a user or
  maintainer. Keep IDs stable on follow-up. Separate a hypothesis from a finding.
- `## Checks`: record actual commands, results and paths to retained tests and output.

### 2. Compare designs in design.md

Set the diff aside. If you had the requirements and the existing system, which
responsibilities would you need? What could you leave alone? Start with deletion
and reuse. Compare your answer with the submitted design, including its tests.

- `## Precedents`: cite existing operations and the limits of their contracts.
- `## Alternatives`: give genuinely competing `###` options for each major structural
  decision, including the candidate where sound. Explain consequences for callers.
  Tag the findings each option addresses. With three or more findings compare at
  least two major findings across options. If no structural change is warranted,
  write `No structural redesign required.` Don't invent alternatives for a typo.
- `## Design`: under `### Clean-slate responsibilities` use the table
  `Responsibility | Owner | Trigger or boundary | Keep, replace or drop and why`.
  Sketch concrete signatures. Trace each affected caller through the return path,
  including held locks, reentrancy, transactions, async completion and shared hooks.
  Check names on the proposed interfaces too.
- Under `### Design critique`, attack your proposal as if someone else wrote it.
  Address each label explicitly. **Caller burden:** who must remember an extra step?
  **Dependency direction:** does the owner reach into its consumers? **Module depth:**
  what rules and transitions actually move together? **Lifecycle & invariants:** who
  handles ordering, failure, cleanup and upgrades? **Consistency & scope:** do all
  supported entry points agree without changing unrelated behavior?
  **Eliminated obligations:** what can callers forget? **Surviving obligations:** what remains,
  and why can't you remove it? **Hardest transition:** where might it fail?
  Account for every F ID, even withdrawn ones. For each caller that still has
  to remember a step, show why the owner can't do it instead. Compare the cost
  of each exception with the cleaner alternative. Revise the proposal if it fails.

### 3. Try to disprove the recommendation

Run new targeted counterexamples on real code, schemas or isolated prototypes of
the proposed operation plus directly affected existing tests. Never run a full
suite. Check the actual preconditions, not merely a helper. Try another caller,
a different order of events, suspension and resumption, and unaffected peers where
supported. Challenge inherited guards and the candidate's tests just as critically.
For a shared hook, check which inactive or detached instances can receive it.
If you revise the design, repeat the checks affected by that decision. A test of
an invented policy isn't a requirement. Keep experiments away from live data.

Capture a real targeted run from the clean review checkout with the bundled checker:

```sh
python3 <skill>/check-design-review.py --root <review-root> --commit <candidate> --base <base> --run-check <program> <arguments...>
```

The command runs directly, without a shell. Keep the generated record and cite it
by filename in the log's `## Checks`. At least one successful command must
produce visible output. Use a named test script, not a shell pipeline that masks failures.
Retain earlier attempts. A successful command is not proof of the claim: inspect
what ran. A missing check for a critical assumption blocks full review.

Finish `design.md` with:

- `## Design stress-test`: table `Rule | Main path | Different caller or timing | Result`.
  Cover each central design claim. Keep the responsibilities, critique and stress
  test whenever any finding or redesign exists. Otherwise state why none is needed.
- `## Refutations`: one `### F1` or `### T1` per finding or dismissed risk across
  all artifacts, or `No surviving claims.` Use the four headings below for each.
- `## Remaining checks`: state unresolved questions and limits. Do not postpone
  a requirement-breaking gap in your own recommendation.

For each refutation:

1. `#### Defining evidence`: cite actual definitions, callers, storage and lifecycle contracts.
2. `#### Attempted counterexample`: give the preconditions, test and what would disprove the claim.
3. `#### Observed result`: distinguish `reproduced & fixed` (fails before, passes on prototype),
   `non-regression` (passes without reproducing the failure) and `source-established`
   (a structural property or contract demonstrated by code). Never present an untested
   timing hypothesis as an observed failure. Cite the exact execution for behavior.
4. `#### Verdict`: specify `Decision` (retain, revise, withdraw or blocked) and
   `Preconditions & uncovered cases`. Explain what changed your mind.

### 4. Deliver the review

Use `Status: complete` only after coverage, design critique and claim-specific
checks are complete. Otherwise mark the working records blocked and explain why.
Draft `design-review.md` with exactly these sections, in order. If the caller
requested a separate draft, use their draft path but make links relative to
the final report at the review root.

- `## Findings`: Give each open issue a heading (`### F1`, etc.) in order of
  consequence. If none remain, write only `No findings.` Link each cause and
  explain why it belongs. For structural costs show a real change that forces
  coordinated edits.
- `## Recommended design`: say what to keep, remove or replace. Show callers before
  and after, naming changes, remaining costs and the hardest transition. Use `[F1]`
  and `[T1]` consistently. If sound, recommend keeping the implementation.
- `## Validation`: link evidence and separate what ran from what source establishes
  and what remains untested. On recheck, use bullets for earlier issues now closed
  (`- F1: resolved …`). Don't claim your proposed fix is in the author's code.

Restore only your experimental edits. For a draft in `.design-review/draft.md`,
run the Stage 1 command with `--draft` instead of `--project-only`. Fix errors
before ending the turn, even if the report has no findings. If asked only for
the draft, stop after that check.

Otherwise [challenge the finished draft](defend-review.md), update the working
records to match the corrected report, and run the Stage 1 command **without**
`--project-only` against the pinned range. Resolve errors or report the block.
Return the final review, retaining the research and working records for follow-up.
