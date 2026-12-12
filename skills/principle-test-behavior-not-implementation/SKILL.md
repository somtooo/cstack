---
name: principle-test-behavior-not-implementation
description: Test a feature through the interface its users rely on, exercising the code that must work together. Keep focused unit tests for distinct behavior or diagnosis, not every internal step.
disable-model-invocation: true
---

# Test behavior, not implementation

A feature can be broken even when each module's unit tests pass. Those tests may
check the modules separately without checking whether they work together.

[Check that someone can reach the setup](../principle-experience-first/SKILL.md)
or that the public contract promises the result. Then start the feature test where
someone uses it. For a UI feature, perform the user's
action through the UI and check the result. For a service or library, use its public
API. The test should exercise the code that must work together to produce that result.
If a test starts deep inside one module, consider moving it up to the interface
that brings those parts together.

This does not make every integration test better than every unit test. A focused
unit test can isolate a cause or cover a case that is difficult to reach from above.
Keep it when it adds that value. Do not automatically test every internal step as
well as the complete interaction.

Assert the outcome required by the feature, rather than which private helpers ran.
A test should catch a wrong result and keep passing when the implementation changes
without changing that result. Take the expected result from the requirement, not
from the code under test.

An experiment can settle a question without becoming a permanent test. Keep it
only if a future regression would break a meaningful promise. Strengthen useful
existing tests before adding more. Keep cases with meaningfully
different starting conditions when consolidating them, so reducing duplication
does not remove coverage that matters.
