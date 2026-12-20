# Record the first reading

Fill the JSON template. Keep `role`, `base`, `head` and the entire `coverage`
inventory unchanged. Edit individual fields, not the raw text of the whole file.
Use single-line repository anchors like `src/store.rs#L23`. In `path` describe
the caller path and any limits. Put an anchor from the base in `before` and
one from the candidate in `after`.

In `context`, state the controlling user outcome or constraint in `brief`.
Cite project guidance or contracts in `sources` (anchors, `base:` for prior
code). If none applies, give `sources: []` and explain the search in `search`.
In `gap`, say what the baseline couldn't do. In `tradeoff`, assess the entire
change against the project's constraints, including ongoing maintenance. Link
any objection to the need for this design in `principles.architecture` with an
open D ID and concrete sites in `findings`. Do this even when you understand the
motivation. Use `[]` if the cost fits. Local defects alone don't belong there.
Keep this record unchanged during investigation.

On recheck, compare the current design with the feature base, not just the
previous attempt. Keep the same ID for a surviving objection. Close an obsolete
one; give a distinct new design cost its own ID under `principles.architecture`.
Save the assessment of what disappeared and what remains for investigation.

## Account for the work

Group all numeric coverage IDs by responsibility in `concepts`. Include tests
with their behavior. Use a sentence (at least 12 characters) for each explanatory
field, including when a file introduces no obligation. Explain why rather than
writing “none”. Each object has:

- `responsibility`, `units` (IDs), `sources` (definition anchors) and `caller`
  (a distinct production call anchor). For base-only references prefix `base:`.
  Where there is no caller omit `caller` and write `"no_caller": "…"` explaining where you looked.
- `precedent`: the closest base operation and its limits. Cite it in `sources`
  or explain the search if none exists.
- `loss`: which required outcome or contract would be lost without this
  responsibility, or why none would be lost. `overhead`: what additional work
  follows from this implementation choice, or why the work is unavoidable.
- `obligations`: who reads, writes, copies or independently derives each fact.
- `maintenance`: as you trace the callers, record every step or decision that
  multiple sites implement independently. Each entry is an object with `decision`
  (what they must each remember), `sites` (two or more distinct candidate anchors)
  and `finding` (its own D ID, also in this concept's `concerns`). Write that
  observation immediately, citing those sites. An established convention is
  still work the next caller must remember. Don't leave it in `obligations` alone.
  Use `[]` for independent work or calls to a complete operation.
- `guards`: for every guard bypassing work give an object with `guard` (candidate
  anchor), `skipped` (anchor in the skipped operation) and `effect`. Otherwise `[]`.
- `check`: what another path or ordering established, including uncertainties.
- `concerns`: array of related open D IDs, or `[]`. Link an architecture
  objection to every responsibility it challenges. Keep independently
  reversible decisions distinct so one justification doesn't settle them all.

## Save each smell before explaining it

As soon as you see a smell, add it to `findings`. Record the smallest fact
that prompted the question. Would that fact still be true if the code worked
perfectly for every user? Save theories about what might break for investigation.
An observed conflict with the brief is itself a reason to ask.

Think of the conversation with the author. If one answer would settle several
examples of the same concern, cite them together. If the author could address
one decision and leave another intact, give each its own ID. Don't file the
same concern again under another principle. Precedent and a likely explanation
don't erase a cost.

- `id`: D1, D2, … Keep every prior ID. Don't reuse closed IDs for new concerns.
- `status`: `problem` for an established cost or broken promise, `risk` for an
  fragile assumption, `ambiguity` for an unsettled product decision. Only
  prior IDs can be `resolved` or `withdrawn`; explain what changed or was false.
- `sources`: only candidate `path#L23` anchors, including for closures. Cite
  the surviving code, not a commit hash or a `base:` line. Cite separate sites
  for repeated work.
- `evidence`: one line, up to 300 characters. Start with the operation or type.
  State the observed burden or assumption, not an unverified behavior. No prescriptions,
  alternatives, questions or proposed names. Describe existing behavior in the
  indicative. Avoid “should” even when quoting a rule, and imperative verbs after
  a colon. Save your question and response for the investigation turn.

Record each repeated decision once, in the concept that owns it. Link the
same ID from related concepts without copying the entry. Compare deciding a
rule with acting on its result. Don't bundle those costs together.

Read through the design principles once more. Replace each `null` in `principles`
with the open D IDs it exposed, or `[]` if none. One concern can appear under
several principles. `amplification` lists exactly the IDs in all `maintenance` arrays.
Before saving, compare the set of open IDs with the union of all `concerns`
arrays and again with the union of all principle lists. All three must match.
Don't manufacture findings. Leave `investigations` empty.
Stop after saving. The next turn investigates the concerns in this conversation.
