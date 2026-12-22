# Investigate the flagged names

Your first reading is frozen. Don't reassess whether the names are clear. Now
read the brief and the code in `source/`. Investigate every supplied row. For `accessor` only, add `stored_read`:
true for retrieving an existing property or keyed value, including a borrow or
clone. Cite the stored value and call. Set it false for choosing eligibility,
filtering, assembling a result, coordinating work or awaiting completion. Trace
through delegates. If uncertain, keep the objection (`false`). A confirmed read
has `smell: false`. For `stored_read: true`, also include `read_at` (an anchor
inside this function, also in `sources`) and `expression` (the entire source
line containing the read, including any operations on the value). Cite the caller separately
from both the declaration and the read, or explain `no_caller`. Never add `stored_read` to `ambiguity` rows.
Follow each declaration through a production caller. What does that caller still
have to know or do? For test names, read the assertions instead. For a type,
trace creation, replacement and cleanup. For similar operations, compare who
calls them and which decisions the callers have to make. Check the strongest
reason the apparent split might be necessary.

A name can be confusing even when the design is sound. Mark a design smell only
when the code gives you a concrete reason to suspect one. Don't invent a bug.

Complete the supplied private JSON array. For a closure row with a string ID
such as `N1`, keep `id` and `status`. Add `evidence` explaining what verified
the closure. In `sources` use `src/file.rs#L23` for the current code or
`base:src/file.rs#L23` for the original base. Never put a commit hash there.
For a name introduced and removed during the feature, cite the surviving caller
or replacement and explain the deletion in `evidence`. Check the earlier
revision before claiming a declaration disappeared.

For flagged names, keep one row per numeric `id`. Add:

- `sources`: current anchors only, like `src/file.rs#L23` relative to `source/`.
  `base:` anchors are only for string-ID closures. Put comparisons with older
  code in `evidence`. Cite the declaration and a separate caller or assertion. If there is only
  one source line, add `no_caller` explaining why no separate site exists.
- `evidence`: a short account of what you found and why. If there is no caller,
  say so and describe the evidence you used instead.
- `smell`: JSON boolean, true only for a suspected design problem beyond wording.

No recommendations, renames, builds, tests, delegation or edits except this file.
Don't send your analysis to the author. Return only a completion acknowledgment.
