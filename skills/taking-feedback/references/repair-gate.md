# Revision-bound repair gate

## Choose evidence that fits the claim

For a substantive repair, use `triage.py init` on the whole review and check the
extracted findings by hand.
If there are no IDs, write the blocks yourself. Use one class for examples of the
same underlying problem. A class describes the rule, not a single example.

- **Behavior** (default): a supported result or side effect is wrong. Keep the
  failing baseline, then check both the repair and what must still work. Confirm
  the intended assertion fails when you deliberately break the corrected behavior.
- **Structural**: the result is right but callers have to coordinate work that
  belongs together. Show who made the decision before and after, including callers
  that no longer need to make it. Run the relevant behavior checks.
- **Maintenance**: show the concrete cost and how you removed it. For repeated test
  setup, compare the scenarios and assertions, not just the number of tests.

Separate any behavior change into its own finding. For mechanical cleanup alone,
record the comparison and checks in the existing work notes. No mutation or hunk
audit is required. Don't claim a full
repair review or require one solely for cleanup. For substantive changes, including
structural redesign, use the complete procedure below. A mixed report can contain
all three kinds. Keep completed records when moving to a new revision.

## Tools and requirements

The four existing entry points and Markdown formats remain available. Continue
running their checks; the gate adds evidence requirements rather than replacing
class history, hunk audit, mutation checks or final tests. Audit now includes
new/deleted/non-text files, and search checks reject unreadable hit output.
The bundled `scripts/process_runner.py` is required by both command runners;
copy/install the complete skill, not selected entry-point scripts.
Do not call the old gate alone a completed repair gate. New final gates also require
`--decision /absolute/path/to/choice-before.json` and the same artifact descriptor in
`review.decision`. Follow [the decision guide](decision.md) before production edits.
Old receipts remain historical evidence; do not invent a pre-edit record for them.

Python 3.9+, Git and a POSIX process environment (Linux/macOS) are required.
Class searches need their selected `rg`, `grep` or `git grep` executable.
The tests also use `rg`, `grep` and `ps`. Run from the repository root. Respect the
repository's build wrappers and CPU/memory limits inside every command.
Do not run this against source another test process is validating.

## Required working files and commands

Use new round filenames; `triage.py init` overwrites its output, so never point it
at an earlier record. Here `S` is the absolute skill directory and `W` is an ignored
evidence directory or one outside the repository. Run from the repository root.

```sh
python3 "$S/scripts/triage.py" init REVIEW.md --out "$W/TRIAGE-rN.md" --round rN
python3 "$S/scripts/classes.py" sites "$W/CLASSES.md"
python3 "$S/scripts/classes.py" check "$W/CLASSES.md"
python3 "$S/scripts/triage.py" check "$W/TRIAGE-rN.md" --classes "$W/CLASSES.md"
python3 "$S/scripts/audit.py" init FULL_REVIEWED_BASE_SHA --out "$W/AUDIT-rN.md"
python3 "$S/scripts/audit.py" check "$W/AUDIT-rN.md"
python3 "$S/scripts/mutate.py" "$W/mutations.json" --log "$W/mutations.jsonl" --timeout 300
```

Check the generated triage IDs against the whole review. Its header has `round: rN`
and one `tests: actual agreed suite command` line per suite. Each finding uses
`## B1: title`, followed by `- field: answer` lines:

- Every finding needs `verdict`, `rule` and `class`. For `kind: behavior` (also
  the default in older records), include `user sees` and `reproduced`.
- For `kind: structural` or `kind: maintenance`, replace the runtime fields with
  `impact` and `source` (defining links). For `REAL` add `fix` and `verification`
  describing the comparison and executed check. Keep the class history below.
- Verdicts are `REAL`, `NOT-A-BUG`, `NOT-REPRODUCED`, `WONT-FIX`, or `DUPLICATE`.
- Use `REAL` for a confirmed problem this change must fix. Use `WONT-FIX` for a
  true but unrelated issue and explain why it falls outside the request.
- A non-REAL verdict also needs `reason`; do not turn uncertainty into a rejection.
- A REAL behavioral verdict also needs `reachable`, `today`, `fix`, `test`, and `mutation` IDs.
  For genuinely unavailable execution, use
  `test: none (glue|comment|build|platform): concrete manual check` instead; the
  strict manifest below additionally requires owner acceptance and review.
- A recurring REAL class needs `step back`: why the earlier enforcement failed.
  A previously rejected class needs `escalation`: fresh investigation; after two
  rejections, record the question to the owner rather than rejecting it again.

Retain one `CLASSES.md` across rounds. Each `## class-tag` block contains:

```md
- rule: The observable promise this class protects.
- seen: r1 B1, r2 B3
- rejected: r0 B2
- search: `rg -n 'relevant_predicate' src`
- sites:
  - src/example.rs | exact trimmed matching line | fixed
  - src/reader.rs | exact trimmed matching line | ok: why this use remains correct
```

Use actual history, not the example IDs. `sites` appends missing hits as TODOs;
read and annotate them. `check` reruns every search and rejects missing or vanished
sites. Duplicate line text uses a ` [2]` suffix. Use `rg`, `grep`, or `git grep`
without output-suppressing/context flags. Where search cannot express the contract,
hand-list entry points and explain the manual coverage; that checks annotations,
not inventory completeness.

The audit stays rooted at the original reviewed base, even after replanning.
Answer `reads`, `inputs`, and `state` for every generated hunk: which complete
functions/consumers you inspected, what can reach it, and how state remains correct.
After later edits, rerun `init` on the same round file and inspect retained answers;
changed hunks need new answers. No final-gate exclusions are allowed.

`mutations.json` is a list of objects with `id`, `path`, `old`, `new`, and `cmd`
(the actual test command); optional `cwd` defaults to `.`. `old` must occur once.
The runner restores each file and appends results to `mutations.jsonl`. Only a
compiling mutation killed by the intended assertion counts; inspect its output.
These legacy results complement, not replace, the strict receipts below.

Resume the reviewer for a new assessment of the repaired revision. A fresh
assessment means inspecting new evidence, not starting another session.
Triage the repair review in a separate file with the same fields plus header
lines `review: /absolute/report.md` and `reviewed: full-current-HEAD`. Represent
zero findings explicitly with a non-REAL `NONE` block and a reason. Retain the
actual report and trace; do not invent a finding to fill the format.

When the paired design reader covers these obligations, set `review.review_history`
to the absolute history directory. Use the `design_folder`
from `review.py --history … --outcome` and its original `prompt`, `report.json`
and `trace.jsonl` as the three artifacts. This trace records a handoff; keep
the host's original conversation as evidence too. Record `reviewer` from that output
as `review.session`. A retry of naming alone leaves the design report in the
earlier launch. The gate checks the completed full pair and rejects outstanding
essential defects. Keep an independent assessment separate if the pair did
not cover the obligations.

## Capture real command evidence

Here `S` is the absolute skill directory and `W` is an ignored evidence
directory (or one outside the repo). Commands are argument arrays: use
`-- bash -o pipefail -c '...'` only when shell syntax is needed.

```sh
python3 "$S/scripts/repair_gate.py" snapshot --out "$W/final-source.json"
python3 "$S/scripts/repair_gate.py" run --out "$W/before.json" \
  --expect fail --match 'named_test.*assertion failed' --timeout 300 \
  -- python3 repro_test.py
python3 "$S/scripts/repair_gate.py" run --out "$W/clean.json" \
  --match 'named_test.*passed' -- python3 repro_test.py
python3 "$S/scripts/repair_gate.py" mutation --spec "$W/mutation.json" \
  --out "$W/killed.json" --match 'named_test.*assertion failed' \
  -- python3 repro_test.py
python3 "$S/scripts/repair_gate.py" run --out "$W/restored.json" \
  --match 'named_test.*passed' -- python3 repro_test.py
```

Run `before` on the finding's actual pre-fix source plus reproduction tests
**before that repair's implementation edits**. Original findings normally fail
on the original base; a regression introduced by a repair may instead fail on
an intermediate version. Record that per-finding baseline without moving the
original whole-diff/audit base. Preserve its originating review/context and
reproduction-only delta for the reviewer. The script pins identity and
ancestry, not whether those edits really were test-only or the review context
truly matches. Do not change history to manufacture receipts.

The single-mutation specification is:

```json
{"path": "src/example.py", "old": "exact original text", "new": "broken text"}
```

A clean/restored receipt uses `--expect pass` (the default). Mutation and
baseline-failure receipts need a nonzero assertion exit and a deliberately
specific output regex. Match the exact intended test and assertion, not just
`FAIL`, `error` or a suite summary. Inspect full `.log` files: regex matching
cannot distinguish a good assertion from a misleadingly similar fixture error.
All receipts have full-output hashes, commands, exits, times and source
fingerprints. They are written once; use new filenames on retries.
Clean, mutated and restored receipts must have identical commands and resolved
working directories. The gate rejects different directories even within the
same repository.

`mutation` always restores the file in a `finally` block, checks source
unchanged and stops/kills its command process group on timeout/interruption.
SIGKILL/power loss is not recoverable. No concurrent writers are safe.
Compile/shell failures, signals, timeouts and missing named output cannot pass.
Both the legacy and strict mutation runners share process-group cleanup, also
on normal command exit. Workers that detach into another session or service
escape that group; require explicit teardown checks for such commands, or
stop blocked. A restored source hash cannot prove detached workers stopped.

The fingerprint covers tracked files and nonignored untracked files, contents,
modes, symlinks and deletions, plus HEAD and repository identity. Ignored
source, submodule content, external generated inputs and changing dependencies
are not silently certified. Make required source visible to the fingerprint
(including force-adding an intentionally ignored source file if appropriate),
record toolchain/dependency limits, or stop blocked. The tool refuses submodules.

## Manifest

Create this file in the evidence directory. Replace every example value;
placeholders and missing fields block the gate. Artifact descriptors are
`{"path": "/absolute/path", "sha256": "<SHA-256 of exact file bytes>"}`.
`snapshot` is the object produced by the `snapshot` subcommand. All current
receipts and review snapshots must equal it, including uncommitted edits.

```json
{
  "version": 1,
  "base": "<full reviewed commit>",
  "snapshot": {"root": "/repo", "head": "<full HEAD>", "tree": "<hash>"},
  "triage": "/evidence/TRIAGE-rN.md",
  "classes": "/evidence/CLASSES.md",
  "audit": "/evidence/AUDIT-rN.md",
  "mutations": "/evidence/mutations.jsonl",
  "prereview": "/evidence/TRIAGE-pre.md",
  "repairs": [{
    "id": "B1",
    "rule": "the externally observable contract",
    "entry": "supported public route and actual execution scope",
    "consumers": "producer, mutable and immutable readers, code links",
    "endings": "cleanup, replacement and invalidation paths, or justified absence",
    "negative": "no-result/failure outcomes, or justified absence",
    "oracle": "expected result independent of the changed implementation",
    "before": "/evidence/before.json",
    "baseline": {
      "snapshot": {"root": "/repo", "head": "<pre-fix HEAD>", "tree": "<pre-fix hash>"},
      "context": {"path": "/evidence/originating-review.txt", "sha256": "<hash>"},
      "delta": {"path": "/evidence/reproduction-only.patch", "sha256": "<hash>"}
    },
    "tests": [{
      "id": "fix",
      "role": "repair",
      "promise": "the reported failure is corrected",
      "contrast": "the risky contrasting setup and asserted preconditions",
      "pass": "/evidence/fix-clean.json",
      "mutation": "/evidence/fix-killed.json",
      "restored": "/evidence/fix-restored.json"
    }, {
      "id": "keep",
      "role": "preserve",
      "promise": "a different existing behavior remains correct",
      "contrast": "the representation/state boundary that could regress",
      "pass": "/evidence/keep-clean.json",
      "mutation": "/evidence/keep-killed.json",
      "restored": "/evidence/keep-restored.json"
    }]
  }],
  "review": {
    "snapshot": {"root": "/repo", "head": "<full HEAD>", "tree": "<hash>"},
    "reviewer": "actual independent reviewer identity/model",
    "session": "actual session/run reference",
    "scope": "repair-and-preservation",
    "decision": {"path": "/evidence/choice-before.json", "sha256": "<actual hash>"},
    "prompt": {"path": "/evidence/prompt.txt", "sha256": "<hash>"},
    "report": {"path": "/evidence/REVIEW-pre.md", "sha256": "<hash>"},
    "trace": {"path": "/evidence/reviewer-trace.txt", "sha256": "<hash>"},
    "covered": ["B1/fix", "B1/keep"],
    "findings": ["NONE"]
  },
  "suites": ["/evidence/full-suite.json"]
}
```

For a `REAL` structural or maintenance finding in a substantive review, use this
record instead of a behavioral entry in `repairs`. Match `kind` to triage, include
`S1/comparison` in `review.covered`, and point `check` to a passing `run` receipt
on the current source. A relevant suite receipt can serve both purposes. With no
behavioral findings, provide an empty mutations log rather than inventing a mutation.

```json
{
  "id": "S1", "kind": "structural",
  "rule": "One operation validates the order before submission.",
  "change": "Callers now submit the order without repeating validation.",
  "preserve": "Invalid orders still fail before payment.",
  "comparison": {"path": "/evidence/ownership.md", "sha256": "<hash>"},
  "check": "/evidence/orders.json"
}
```

Every `REAL` finding in either triage file must have a repair record. Additional
records for proactively repaired code are allowed and need the same evidence.
Use unique obligation IDs. The reviewer must actually address `covered`
in its report; the script checks the declared list, not its semantic truth.
`findings` must equal the pre-review triage IDs. For zero findings, use an
explicit non-REAL `NONE` triage block with the original required fields,
explaining that it represents no findings. Do not count it as a problem.
The pre-review `reviewed:` header must contain exact current HEAD and
`review:` must point to the recorded report. The review snapshot additionally
binds the uncommitted source; an ancestor review no longer suffices.

For a genuinely untestable whole repair, keep its six contract fields and
replace `before` / `tests` with:

```json
"exception": {
  "category": "platform",
  "reason": "specific unavailable route and what was checked instead",
  "evidence": {"path": "/evidence/manual-check.txt", "sha256": "<hash>"},
  "owner_acceptance": {"path": "/evidence/owner-acceptance.txt", "sha256": "<hash>"}
}
```

Allowed categories remain `glue`, `comment`, `build`, `platform`. Include
`B1/exception` in review coverage. Do not apply a whole-repair exception when
the actual changed rule is testable at a lower layer. Owner acceptance must be
real, not written as though the agent can grant it. The script can only check
the artifact exists and matches. Such a pass explicitly reports limitations;
it is not proof of execution on the unavailable platform.

## Run the final gate

The hunk audit must cover every changed path, including untracked files,
deletions, binaries, empty files and mode/symlink changes. The standalone
`audit.py --exclude` interface remains available for partial inspection, but
any nonempty exclusion list blocks the final repair gate. Include generated
and test-only changes and explain them instead of excluding them.

Class search commands are normalized to include filename and line information,
with NUL-separated filenames so single files, spaces and colons are safe.
Successful commands with suppressed/unreadable hits are rejected, not recorded
as empty searches. Avoid quiet/count/filename-only/context-output options.

```sh
python3 "$S/scripts/repair_gate.py" check "$W/REPAIR-rN.json"
python3 "$S/scripts/repair_gate.py" gate "$W/REPAIR-rN.json" \
  --decision "$W/choice-before.json"
python3 -B -m unittest discover -s "$S/tests" -v
```

`check` validates evidence only. When `review.decision` is present, it checks that
receipt too; historical manifests without it remain inspectable, not current final
gate passes. `gate` requires the bound decision and actual edits since it was recorded,
and rejects deferred decisions. A zero-edit reconciliation may use `reuse` in the
plan workflow, but it cannot stand in for a substantive repair. Neither check proves
pre-edit chronology against fabricated records.

`gate` additionally invokes the original
triage/class/audit/mutation/full-suite gate, then rechecks source and evidence.
The original gate's full-suite commands still execute; this deliberate
compatibility check can repeat suite work already recorded in receipts.
Keep it within the agreed resource budget. Never replace suite commands with
`true` or claim a test summary proves unnamed tests were collected.

Any edits invalidate the review and current receipts. If the reviewer
finds a new defect and repairs are authorized, redo the affected evidence and
obtain review of the exact final repair; otherwise stop blocked. Do not
silently label old evidence current or launch additional unauthorized reviews.

## Enforcement limits

The scripts execute commands and check artifact/source identities. They are
not a host-enforced permission system and cannot stop an agent that skips them,
forges JSON, chooses `true` as a test, fakes a reviewer transcript or supplies
a circular oracle. Do not claim they prove actual independence, complete
coverage, correctness or honest execution under an adversarial agent.
The required independent review inspects those semantic claims. A missing
review blocks normal submission; it is not excused by a full passing suite.
