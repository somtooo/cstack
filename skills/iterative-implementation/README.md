# Iterative implementation: bundled design-plan gate

This folder contains the local draft [skill](SKILL.md), its `scripts/plan_gate.py`
checker and `scripts/test_plan_gate.py` regression tests. It is not installed.
Use Python 3.9+, Git and a disposable source worktree. Keep ledgers and receipts
outside tracked source or in a Git-ignored evidence directory; otherwise recording
evidence changes the source fingerprint.

## Start with the user outcome

Before production edits, use `taking-feedback`'s `references/decision.md` and
`scripts/decision.py`. Keep its pre-edit receipt outside source. Add an absolute
`{path, sha256}` descriptor for that receipt as the ledger's top-level `decision`.
The plan CLI checks it before `ready` or `accepted`; it is also bound by the
self-review/review digests. A documented departure and passing tests do not justify
unnecessary work. Read the simpler-option reasoning yourself.

The decision checker is shared, not duplicated inside this skill. The CLI first
uses the adjacent `taking-feedback/scripts/decision.py` package in this collection;
if that package is absent, it falls back to the installed global feedback skill.
Use `--decision-script` for an explicit override. Tests use the adjacent package by
default; `DECISION_SCRIPT` can select a different copy for a staged-skill check.
Historical ledgers remain historical; do not create a retrospective pre-edit
receipt to relabel them current.

## What the gate adds

An implementation slice is not complete just because tests and a reviewer pass. Every agreed design/naming decision must have a recorded disposition, and all decisions assigned to the current or previously completed slices must be closed. A plan can change, but departures need an explanation of the implementation discovery, competing alternative, remaining caller work, maintenance cost, validation and authority to make the decision. A pending decision reopens its owning slice.

Use stable headings such as `### D1. One complete expansion rule` or `## R1. Preserve ordinary sizing`. `init` inventories these headings outside fenced examples, not arbitrary prose. Before initialization, read the whole brief/plan and explicitly give otherwise-unrepresented decisions stable IDs in a separate source catalogue with defining links. Do not edit historical design evidence to make it agree with the implementation. The human coverage pass is indispensable: the script cannot identify decisions never given an ID.

## Commands

Run these commands from this skill folder. Replace the example absolute paths
with actual paths; no shell variables are required.

```sh
python3 scripts/plan_gate.py init --source /evidence/agreed-design.md --out /evidence/ledger-r1.json
python3 scripts/plan_gate.py snapshot --root /source/worktree --out /evidence/source-r1.json
python3 scripts/plan_gate.py check /evidence/ledger-r1.json --root /source/worktree --stage inventory
python3 scripts/plan_gate.py check /evidence/ledger-r1.json --root /source/worktree --stage ready --slice C
python3 scripts/plan_gate.py digest /evidence/ledger-r1.json --candidate
python3 scripts/plan_gate.py digest /evidence/ledger-r1.json
python3 scripts/plan_gate.py check /evidence/ledger-r1.json --root /source/worktree --stage accepted --slice C --receipt /evidence/accepted-r1.json
python3 -B -m unittest discover -s scripts -p 'test_*.py' -v
```

`init` and `snapshot` write once. Preserve old ledgers/receipts; make a new revision when source, requirements or decisions change. Do not refresh hashes merely to silence a stale-evidence failure. Reconcile the actual changes first and renew affected tests/self-review/review.

## Ledger format

`init` creates source descriptors and all inventory rows. Fill each row using these fields:

- `owner_slice`: one real slice identifier; not `unassigned`.
- `status`: `pending`, `implemented`, `revised`, `removed`, or `not-applicable`.
- `summary`: what the actual implementation does, not a repeated aspiration.
- `code` and `evidence`: nonempty lists of Markdown file links. Use defining `#L10`/`#L10-L20` anchors. Links resolve relative to the ledger. Removed code can point to the surviving owning operation and a retained deletion diff. Retain remote material locally; remote URLs are deliberately not certified.
- `departure`: required for `revised`, `removed` or `not-applicable`, with substantive `reason`, `alternatives`, `caller_burden`, `maintenance`, `validation`, and `authority`. Cite the discovery and actual authorization/discretion; never fabricate owner approval.

Completing an agreed deletion is `implemented`; `removed` means retiring a plan obligation and therefore needs a departure explanation.

`declared_slices` is the unique ordered list of real slice IDs. Every owner must be declared. `completed_slices` lists earlier slices whose obligations remain closed. Ready/accepted checks reject a pending row for any of those slices or the selected slice. An explicit future-slice pending row is allowed, but cannot hide a regression caused now. Inventory checks permit unfinished work and are **not** a completion gate. At final delivery add `--final`: it rejects every pending decision, including future-owned rows. Do not infer final closure merely from a slice named `final`.

After an accepted check, retain its write-once `--receipt` output. In the next revision set `previous` to that receipt's descriptor. The first gate run has no completed history and selects the first declared slice. For adopting the workflow mid-project, declare a reconciliation slice first; do not manufacture retrospective accepted receipts. Subsequent checks compare owner assignments, declared slices and completed history with the previous accepted receipt. A changed assignment or reopened slice needs a `replanning` entry keyed by `owner:D1:A->C`, `reopen:A` or `slices`, with substantive `reason` and `validation`. This permits explicit replanning; it does not authorize deferring a regression. These records still need human review. Preserve the prior receipt and ledger; hashes are continuity checks, not host-enforced authority.

Copy the source snapshot object to top-level `snapshot`. It contains the absolute source `root`, full `head` and content/mode digest `tree`. The digest includes tracked and nonignored untracked files, deletions, symlinks and modes; submodules are rejected. Ignored source, external/generated inputs and concurrent writers are not covered. Identify those inputs and make source visible to fingerprinting or report a blocker.

Add `naming_audit` rows for every surviving feature-owned name raised by the design and every new/changed identifier with a durable responsibility. Each row contains `name`, an honest `description`, `decision` (rename/remove/retain and why), and an `evidence` Markdown link. Do not rename unrelated upstream symbols just to follow a historical suggestion. The script checks populated rows, not whether the audit is semantically complete.

`evidence_runs` contains shared execution records: each has an `artifact` descriptor and the exact source `snapshot` of that run. Reuse an existing receipt across obligations rather than adding duplicate tests. For an older snapshot record a substantive `reuse_reason` explaining the unchanged contract/source or narrower claim; do not pretend old results exercised changed code. Substantial repairs still use taking-feedback's actual run/mutation receipts. The gate checks recorded provenance and reuse explanation, not whether the declared snapshot is truthful or the tests adequate.

`self_review` contains `artifact: {path, sha256}`, `snapshot`, the exact source self-reviewed, and `candidate_digest` from `digest --candidate`. Compute this after decisions, naming evidence and run records are settled; it excludes self/reviewer receipt fields to avoid circular hashing. The file must record the complete owning operations/callers inspected, the most credible bug/regression attacks, design obligations actually eliminated, surviving costs, naming decisions and executed checks/limits. A stale artifact or source blocks readiness.

## Review receipt

Before launching a reviewer, run `ready` and retain its output. Give the reviewer the current requirements, inventory and recorded departures as **claims to challenge**, not prior verdicts or approval. Freeze source, the ledger and all linked code/evidence files, including external workflow documents. Use `digest` to bind them. Retain `linked_files(manifest, ledger.parent)` and the plan digest before launching the reviewer, then recompute them after completion in the runner. Require both to match before recording complete plan execution. Comparing source and ledger bytes alone is insufficient. If linked evidence changes, retain the report and mark plan acceptance stale; a valid exact-source code review is not automatically a valid plan receipt. After reviewing and independently triaging the report, add only the `review` object:

```json
{
  "slice": "C",
  "snapshot": {"root": "/source/worktree", "head": "full SHA", "tree": "content digest"},
  "plan_digest": "digest printed before review",
  "reviewer": "actual model and effort",
  "session": "actual execution/session reference",
  "disposition": "no-blocking-findings",
  "prompt": {"path": "/evidence/prompt.txt", "sha256": "actual hash"},
  "report": {"path": "/evidence/report.md", "sha256": "actual hash"},
  "trace": {"path": "/evidence/trace.jsonl", "sha256": "actual hash"},
  "triage": {"path": "/evidence/triage.md", "sha256": "actual hash"},
    "execution": {"path": "/evidence/review-status.json", "sha256": "actual hash"}
}
```

The execution JSON must contain `status: complete`, `exit_code: 0`, the same `session`, and identical `before`/`after` source snapshots matching the candidate. Retain real runner output; never fill this as a prediction. Artifact files must be nonempty, but nonempty text alone still cannot establish a substantive report.

For substantive feedback within a slice, update the ledger before the fresh
repair-and-preservation review. Set top-level `decision` to the latest receipt and
supply earlier decisions separately. Run `ready` and save `digest`; include that
ledger and its departures in the repair-review prompt. Capture the runner's actual
execution JSON with matching before/after plan snapshots. The same fresh review
can then support both `repair_gate.py gate` and slice `accepted`. Keep their separate
snapshot formats intact; do not invent a second review or backfill its scope.

Do not insert that receipt before a substantive review actually ran. `accepted` checks identity, populated coverage and unchanged files; it cannot parse a report to establish zero blockers, verify independent judgment or prove tests ran. Read and triage the actual report. The taking-feedback scripts remain the execution/repair evidence gate for substantial feedback; this script does not replace them. Under the owner's small-feedback policy, record acceptance at the reviewed revision, then mark subsequent cleanup as validated but awaiting cumulative review rather than reusing a stale receipt.

## Tests and enforcement limits

Regression tests exercise revision continuity and explicit replanning, final pending work, removed-decision justifications, fenced examples, empty artifacts, null self-review, self-review decision/evidence freshness, older-run reuse, and missing/duplicate inventory, changed source documents, incomplete old slices, unrecorded departures, unassigned owners, stale tracked/untracked/deleted/mode/symlink source, missing naming/self-review/review artifacts, changed post-review decisions/evidence and write-once outputs. These are workflow checks, not a proof that code is correct, a design is deep, evidence is independent, or an agent told the truth. Deliberately bypassing the tool or filling it with plausible nonsense remains possible. Independent review must attack that semantic gap.
