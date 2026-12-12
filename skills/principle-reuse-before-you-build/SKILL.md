---
name: principle-reuse-before-you-build
description: Decide whether a new responsibility needs a new operation or whether the system already solves the problem under different conditions.
disable-model-invocation: true
---

# Reuse before you build

Find the closest problem the system already solves. Follow a real caller through
the implementation. What does the operation need, what does it guarantee and
which assumptions make it work?

**What is actually different?** The rule may be the same even when the caller,
timing or inputs change. Try the existing operation under the new conditions.

If it falls short, identify the precise limitation. Can the component that owns
the rule accommodate the new case without complicating its other callers?

Before implementing the rule separately, explain why the two cases need to evolve
independently. If the rule changed next year, would someone have to remember to
change it twice?

Don't force unrelated behavior into one abstraction just because the code looks
similar. Share a responsibility, not a resemblance.
