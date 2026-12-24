---
name: verify-behavior
description: Explore an existing workflow or establish what happens through a real application, command or public API. Use to verify a feature, reproduce a report before editing, or investigate conflicting test and user observations.
disable-model-invocation: true
---

# Verify behavior

When exploring, follow a typical user or client through the existing workflow.
Vary one condition at a time to learn what affects the result. Describe what
happens without assuming every detail is intentional. An experiment can answer
a question without becoming a permanent test.

When verifying a claim, start with the action, the conditions and the result a
person should observe. Explain why that result is expected. A comparison with an
earlier version can reveal a change; the requirements tell you whether it is wrong.

## Try it where it happens

On the same source snapshot, package, features and environment, batch compatible
test filters. Check each expected name, outcome and failure message; account for
skips and cached results. Keep distinct pre-fix, mutation, restoration and
final reviewed snapshots separate. Preserve required UI and unaffected controls.
When linking dominates, settle related questions in a small isolated experiment
before paying for another implementation. Never sacrifice behavioral evidence.

For a bug report, try the reported steps on the unchanged version first. Use a
browser for web interactions, the actual command or terminal for CLI tools, and
the public API for a service or library. For supported desktop apps on Hyprland,
use [a private display](../hyprland-app-test/SKILL.md). Isolate data, profiles and
external services separately. Never experiment on the user's live data.

Check that you reached the starting state and that the action actually ran. Observe
what happens next, including any delay that matters to the user. A successful key
press in a tool doesn't tell you where the text went. An integration test is enough
if it exercises the same interaction and the parts that determine its result.

## Explain the result

If a test and the real interaction disagree, keep both results. Compare their
setup, dispatch, timing and cleanup. Change one relevant condition at a time until
you can explain the difference or identify the missing evidence. A different failure
is a separate finding, not confirmation of the original report.

After a repair, repeat the same steps and check the nearby behavior at risk. Record
the version, steps, expected and observed results, and any limits. Distinguish what
you observed from what the source proves and what you only suspect. If the relevant
interface is unavailable, say so. An intermittent failure may still have convincing
trace or source evidence; don't call it reproduced or ruled out without that evidence.
