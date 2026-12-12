---
name: principle-sequence-verifiable-units
description: Order multi-step work into small units that each end in a verifiable state. Use for implementation slices, migrations, repeated edits or planning a sequence of changes.
disable-model-invocation: true
---

# Sequence work into verifiable units

Start from a known state, make one coherent change, and check the result before
moving to the next unit. Run the relevant check even when a tool performs the edits.
Do not advance past a failure by leaving its consequences to an unspecified later step.

Order the work so the evidence is understandable: capture the baseline before the
change and remove superseded code as its replacement becomes usable. Keep each commit understandable and verifiable with its stated prerequisites.
