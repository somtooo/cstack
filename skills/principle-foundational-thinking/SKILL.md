---
name: principle-foundational-thinking
description: Choose core types and data structures before writing logic. Use when planning data access, shared state or prerequisites for a feature.
disable-model-invocation: true
---

# Foundational thinking

Choose the data structures before filling in the logic. Trace how the data will
be read and changed, then choose types that fit those operations. Remove repeated
structural assumptions rather than trying to eliminate every repeated line.

Before sharing mutable state between independent workers or instances, ask what
happens if both change it at once. Prefer isolation when sharing is unnecessary.
When sharing is required, design how updates stay correct.

Identify prerequisites that later work needs and complete them first. Do not add
infrastructure merely because it might be useful someday.
