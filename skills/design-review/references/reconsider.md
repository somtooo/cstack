# Assess the design — investigate the observations

Keep the first reading intact. For each open D ID reopen the cited code, follow
a real caller and check the strongest evidence against the observation. What
constraint explains the arrangement? What must the caller still remember?
Understanding why someone wrote it this way doesn't remove that burden.

Trace a claimed behavior from a supported action or event producer through its
guards and ordering to an observable result for the same user and state. Check
the base before claiming a regression. If you can't establish a consequence,
leave it out. A maintenance question doesn't need a user bug.

Fill `investigations`, an object keyed by **every** D ID, including prior
closures. Verify each proposed closure against the source, not the author's
assurance. If it stands, give only `sources` and `evidence`. If the problem
remains, reopen that same ID, replace the closure text with the current concern,
restore its links and investigate it as open. This is the only exception to
keeping an earlier observation unchanged. Each value has:

- `sources`: source anchors (`base:` for base-only lines), including the caller or
  counterevidence. Cite both ends of an established behavioral path.
- `evidence`: private explanation of what you traced and what remains uncertain.
- Optionally `detail`: one public line, at most 200 characters. Add a fact only
  if it changes what the author learns. Check it at every site you name. Don't
  restate the question, speculate, recommend a fix or describe alternatives.
- **Only if the premise was factually false**, give `mistake` instead of `detail`:
  an object with `premise` (quote at least 12 characters verbatim from that
  finding's `evidence`) and `contradiction` (the source fact that disproves it).
  Cite the contradiction in `sources`. If the premise is false but there is a
  narrower real concern, record that separately instead of publishing the false
  statement with a correction attached. For example, apparently
  independent decisions actually call the same complete operation. Lack of proof
  of a bug, a precedent, a necessary trade-off or no obvious fix isn't a mistake.

If new concerns surface, append them in the same first-reading format, link them
from `concepts` and `principles`, append any new `maintenance` entries, and
investigate them too. Don't rewrite earlier
observations, map evidence or repeated decisions. Only append new rows or links. Don't build, test, delegate or modify source. Return
only a completion acknowledgment.
