# Design principles

Start with what the product promises. A design can meet every requirement and
still make the next change unnecessarily difficult. Look for these signs in
real callers. Use the questions below to investigate the design. Report a sign
only if it exposes a consequential choice, a credible threat to a requirement
or an actual failure. A design can pass with every principle checked and no
findings. Leave local polish to the author.

## architecture — Does the whole solution earn its cost?

Set aside the proposal. Compare what the system lacked with the state, coordination
and shared code the change adds. Look for work needed only to support another new
mechanism. When that burden seems disproportionate or cuts against a project
constraint, raise the decision itself, not just its local symptoms. A feature can
stay entirely in scope and still cost too much to maintain.

What would still trouble you if the author fixed every local defect? For
example, replacing a cache can end stale reads but leave every writer in
charge of coordinating updates. The stale read and the cost of coordination
are separate questions. Look across callers again after the redesign. A real
need for coordination doesn't establish that these callers must own it.

## scope — Who asked for this behavior?

[Start with the person using it](../../principle-experience-first/SKILL.md).
Compare each visible effect with the brief and [project constraints](../../principle-project-constraints/SKILL.md). A need to change a shared operation does not justify every change to its callers. Flag extra product decisions, even
helpful ones. A test or workaround doesn't establish a requirement. A prerequisite
for correctness, safety or a promised contract isn't scope creep.

## amplification — Where must one change be made several times?

Look for callers independently repeating an assignment, calculation, guard or
sequence. Which rule would someone need to change in several places? Flag that
responsibility when missing a site has a meaningful consequence. Several
calls to one complete operation aren't several implementations of its rule.

## knowledge — What does the caller have to learn elsewhere?

Read the interface, then its callers. Flag prerequisites, ordering, internal
representations or cleanup that callers must learn by reading the implementation.
Check that names, signatures and documentation describe the actual contract.

## surprises — How would someone know to look over there?

Follow a change across files and callbacks. Flag a distant dependency that a
maintainer could easily overlook. Show how a change here affects behavior there.

## depth — What work does this interface save?

Compare what callers supply with what the operation decides. Flag a layer that
passes work along while leaving callers to assemble the result. A small operation
can still hide a difficult decision.

## ownership — Who is responsible for the whole operation?

Read what callers do just before and after the call. Flag work left for callers
to finish, rules reconstructed from another module's internals or a lower layer
that has to know which concrete consumer to update.

## lifecycle — Who keeps this state valid?

Trace creation, changes, invalidation, failure, cleanup and upgrades. Flag facts
with competing writers, stale copies, missing transitions or hooks that affect
the wrong instance. Look for types that admit contradictory states.

## ordering — What happens between starting and finishing?

Trace submission, suspension, completion and shutdown. Flag operations that
rely on an unwritten ordering guarantee. Don't claim an overlap without checking
that the producer, guards and scheduling allow it.

## consistency — Do equivalent paths honor the same promise?

Compare sibling entry points, including recovery and inactive instances. Flag
different answers to the same question. Similar code serving different contracts
isn't evidence of inconsistency.

## reuse — What did the system already know how to do?

[Follow the closest existing operation](../../principle-reuse-before-you-build/SKILL.md).
Flag a second mechanism for the same job. Check whether the rule changed or
only its inputs, timing or caller. Resemblance alone doesn't establish duplication.

## cost — What work grows with use?

Trace repeated computation, allocation, copying, I/O and tasks. Identify what
triggers the work and how often. Separate costs visible in source from measured
performance. Don't turn a possible cost into a claim of observed slowness.
