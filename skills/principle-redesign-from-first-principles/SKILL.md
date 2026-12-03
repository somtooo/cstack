---
name: principle-redesign-from-first-principles
description: Reconsider the design from the requirements when adding a feature, rather than preserving the current structure by default.
disable-model-invocation: true
---

# Redesign from first principles

Read the affected code and understand the current design. Then ask: if the new
requirement had existed from the start, what would we build?

Use the answer to reconsider the responsibilities, data and interfaces. Do not
preserve an awkward design just because it already exists. Keep the redesign
within the feature's requirements, including necessary prerequisites; it is not
permission to rewrite unrelated systems.

Think through the complete design, including affected callers and documentation,
then deliver it incrementally.
