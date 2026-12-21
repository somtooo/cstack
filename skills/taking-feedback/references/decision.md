# Choose the work before editing

Use one record for a coherent slice or repair. Keep it short: clear sentences,
exact files and useful contrasts. This is not a requirement to invent alternatives
for every spelling correction. Mechanical work can share the slice's decision
when it stays within the recorded `allowed_paths`.

Run from the repository root, or pass `--root /absolute/repository-root`.
Create the evidence parent directory first. Replace example paths with real paths. Keep the evidence directory ignored or outside that repository.

```sh
python3 /path/to/taking-feedback/scripts/decision.py init --requirements /evidence/brief.md --out /evidence/choice.json
# Fill choice.json, inspect the real callers, then set status to ready.
python3 /path/to/taking-feedback/scripts/decision.py record /evidence/choice.json --out /evidence/choice-before.json
# Make the chosen edits and run their tests.
python3 /path/to/taking-feedback/scripts/decision.py check /evidence/choice-before.json --delivery
```

`init` and `record` never overwrite files. The receipt embeds the answered decision,
requirements/evidence hashes and pre-edit source contents. It is separate from test
receipts. New receipts use version 3. Versions 1 and 2 still verify under their
original rules. The source fingerprint scheme is `decision-v1`. Do not compare its hashes with
other tools' opaque source hashes.

## Compare designs before choosing

For a design decision, save one comparison outside the checkout. Reuse it across
slices while the evidence holds. Run from the taking-feedback skill:

```sh
python3 scripts/decision.py compare /evidence/options.json --requirements /evidence/brief.md --evidence /evidence/project.md
```

The JSON record contains:

- `project_search`: what you checked in the applicable guidance, contracts and
  production paths. `constraints`: one object per consequential limit with
  `kind` (`required`, `preference` or `assumption`), `source` (`brief` or an
  absolute retained evidence path), exact `quote` and `effect` on this choice.
  Use `[]` if none. Repeat `--evidence` for additional sources.
- `outcomes`: an object mapping short IDs to quotes from the original requirements.
  Include every outcome affected by the choice, not just the easiest one.
- `narrower` and `alternative`: each an object with `design`, `benefit`, `cost`
  (including who pays) and `coverage`, an object mapping **every** outcome ID to
  how it works. For a gap, explain the smallest addition and its cost or why
  it cannot work. Compare that strengthened option, not the incomplete one.
- `chosen`: `narrower` or `alternative`. `reason`: what tips the balance and
  what evidence would reverse it. The checker validates coverage, not truth.

Put the printed descriptor in the slice decision's `comparison`. Include the
same retained project sources in `problem.evidence`. A requested `local-change`
or `rewrite` needs this record or a `mechanical` explanation of why there is
no design choice. Don't fabricate alternatives for mechanical edits.

Whenever `complexity.added` is nonempty, include a comparison regardless of cause,
choice or `mechanical`. For each addition, copy the full quote from the relevant
`outcomes` entry into `requirement`, not its ID or a fragment. Quote enough to say
what the user can rely on. The checker matches the text; you must check its meaning.
Adding a test alone doesn't trigger this rule.

For a repair, ask what created the need for the extra machinery. Could changing
or removing that earlier decision solve the problem instead? Trace both designs
through the original task and the failure. Include what each caller must now do.
Reuse an earlier comparison only if it already covers this decision.

## Check what justifies an addition

Keep the original request and applicable public guarantees in the requirements
file. Preserve their wording and provenance. Don't use the proposal, a reviewer's
suggestion or your own test as the brief.

For a proposed exception, save a JSON list of cases outside the source tree.
For example, suppose the brief says “Keep exports readable by existing clients.”
The client contract explains why one particular format matters:

```json
[{
  "scenario": "A client reads the first row as column names.",
  "requirement": "Keep exports readable by existing clients.",
  "basis": "contract",
  "source": "/evidence/export-api.md",
  "support": "The first row contains the column names.",
  "reason": "Without the header, clients treat the first record as column names and lose it."
}]
```

Use `brief` only for an explicit case: quote `scenario` from the brief too. Otherwise
use `contract`, `production`, `safety` or `maintenance`. Give the absolute path of
the retained document or trace in `source` and quote the relevant passage in
`support`. For `brief` omit those two fields. Say what the proposed change or test
protects in `reason`.

During design, check the list without creating a repair record. Repeat `--evidence`
for additional files. Run from the skill folder:

```sh
python3 scripts/decision.py scope --requirements /evidence/brief.md --cases /evidence/cases.json --evidence /evidence/export-api.md
```

Before editing, reuse these objects in `complexity.added` and `tests.add` as
applicable. Include their sources in `problem.evidence`. Both `record` and `check`
validate them. The checker finds quotations, not their meaning. Compare the actual
diff with the record and challenge missing cases or irrelevant citations.

## Answer the generated fields

- **goal:** The user-visible outcome, not the mechanism you want to build.
- **leave_alone:** Existing behavior and excluded areas this change must not own.
- **problem:** The real user action, promised result, observed result and exact
  requirement. Quote `requirement` verbatim from the requirements file for any
  non-deferred choice. For a new feature, describe the current missing capability. For structural or
  maintenance work, use `user_action` for the affected caller or maintenance task,
  `expected` for the rule, and `observed` for the source evidence. Use `user-request`
  for requested cleanup. Never invent an application failure.
- **cause:** `user-request`, `feature-regression`, `required-prerequisite`,
  `unrelated` or `unverified`. The last two permit only `defer`, not source edits.
- **evidence:** Absolute `{path, sha256}` descriptors for retained source-trace or
  reproduction notes. Say which claims are source-established versus executed.
  Do not point at a live source file that the planned repair will change; retain
  a trace with the defining revision and links instead.
- **choice:** `remove`, `reuse`, `local-change`, `rewrite` or `defer`.
- **simpler_option:** What deleting unnecessary behavior or using existing code
  would achieve. Do not dismiss it with “not robust enough.”
- **reason / why_simpler_is_insufficient:** Why the chosen operation meets the goal.
  A local change or rewrite must explain the concrete gap in the simpler option.
- **owner / trigger:** Who completes the operation and what reliably invokes it.
- **allowed_paths:** Exact repository-relative source/test files, without globs.
  Existing unrelated WIP is allowed to remain unchanged, not to be absorbed.
  `reuse` may have no edits and an empty list; `defer` must have no edits and cannot
  authorize a delivery gate.
- **preserve:** Observable behavior at risk from this repair. Tests themselves
  are not promises; say what users need them to establish. Include a supported case that could bypass
  the proposed repair in `validation` and a neighboring case in `preserve`.
- **complexity:** New and removed state, hooks, guards, interface changes and
  caller obligations. Use a case object per addition and strings for removals.
  Use empty lists when nothing changed.
- **tests:** Existing named tests to reuse; additions and removals each name their
  scenario and reason. A new test needs a distinct contract or different setup.
  A removal explains why its useful behavior remains covered or is not required.
  `reuse` is a list of strings. Use case objects for `add`. Each `remove` entry is:
  `{"scenario": "named setup", "reason": "why it is needed or can be removed"}`.
- **validation:** The specific repair and preservation checks to run, including
  actual application execution when internal tests cannot establish the claim.

The check rejects unanswered fields, unsupported cause/choice combinations,
changed requirements or evidence, a different source root/history and changed
files outside the planned boundary. It covers tracked and nonignored new files,
deletions, symlinks and modes; ignored/generated/external source and concurrent
writers are not certified. Identify those inputs or stop with a coverage limit.

It cannot prove that a claimed user route exists, that a simpler option was fairly
considered, that the receipt really preceded all earlier work, or that the chosen
repair is good. Inspect those claims yourself. Answer reviewer questions with the relevant evidence. A well-filled record is not permission to violate the requirements.

Older records with paraphrased requirements or string additions remain historical.
Do not rewrite them to pass the new checks. Start a fresh decision before new work.

## When the decision changes

Stop before making the newly discovered production change. Retain the old receipt
and create a new decision with the discovery and new boundary. Do not broaden the
old record after the fact. Before replanning, retain the old scope check on the
then-current source. The final full-diff audit stays rooted at the original reviewed
base; the latest decision check does not certify earlier edits. Keep earlier decisions for the author's audit, not the initial design brief. Reuse unchanged evidence instead of rerunning tests merely
to renew a date. Requirements changing needs a new decision.

## Using the existing gates

This decision check complements the existing evidence and design-plan gates. Keep
its receipt and output with the slice or repair. Link them in the self-review and
final report. The repair gate requires `--decision` and its exact descriptor in
`review.decision`; the plan CLI requires a `decision` descriptor in the ledger. Both checks are required: file scope is not behavioral verification,
and behavioral verification does not justify unnecessary scope.

If there was no recorded pre-edit decision for older work, say so. Do not manufacture
one retrospectively. Use the new process before the next change; historical reviews
and receipts retain their original meaning.
