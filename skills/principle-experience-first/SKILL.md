---
name: principle-experience-first
description: Decide whether a feature, exception or test serves a real user need or a contract clients rely on.
disable-model-invocation: true
---

# Start with the person using it

Before adding a rule, ask **what would go wrong if we left it out?** Show how
someone gets there and what they lose. For a library or service, show the public
call and the promise a client could no longer rely on.

A test can construct states the product never creates. Trace the setup back to a
supported action, a public contract or a real production path. If only a fixture
needs the exception, change the fixture, not the product. Don't keep a regression
test for a behavior you just decided not to support.

Rare is not the same as imaginary. A documented guarantee or a credible path to
data loss matters even if you can't reproduce the failure. For maintenance work,
show the real task the code makes harder. Neither requires inventing a user bug.

When the evidence is missing, investigate or name the open question. Don't turn
uncertainty into another branch. Prefer the simplest design that makes the main
interaction work well, including how people recover when it fails.
