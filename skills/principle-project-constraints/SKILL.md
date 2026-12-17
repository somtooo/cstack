---
name: principle-project-constraints
description: Identify the project constraints that change an engineering decision and weigh the cost of meeting them.
disable-model-invocation: true
---

# Know what limits the design

Start with what the user needs. Read the applicable AGENTS.md files, relevant
README sections and the contracts, production callers or deployment settings
that govern this work. Check what applies at this revision. A preference isn't
a guarantee, and an unverified assumption isn't a constraint.

For example, a device might ship with two cores even though the development
machine has sixteen. Which tasks compete for those two cores? Who waits if this
operation runs in parallel? Find out before treating parallelism as a benefit.

For each consequential constraint, cite the source, say where it applies and
which choice it changes. Separate the required outcome from the mechanism.
What does the extra work buy, who pays for it, and what evidence would make
the cost unnecessary? Look for a narrower way to meet the same obligations.
Don't invent constraints or assume another project's trade-offs apply here.
