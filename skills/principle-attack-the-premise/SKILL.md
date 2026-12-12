---
name: principle-attack-the-premise
description: Challenge an assumption that makes a proposed change seem necessary. Use before choosing between designs that share a premise or trying another fix for a recurring failure.
disable-model-invocation: true
---

# Challenge the premise

Two different solutions can solve the same unnecessary problem. Finish the sentence
“Both approaches assume that …” and check where that assumption came from.
A requirement can settle what should happen. A test, a workaround or a reviewer's
suggestion tells you what someone expected, not whether the product promises it.

If the assumption concerns how the system works, find an observation that would
be different if it were false. Check the real callers or run the smallest experiment
that distinguishes the explanations. If earlier fixes failed, explain what those
failures have in common before trying another.

Keep the user's goal. If the assumption fails, drop the machinery it justified and
reconsider the problem. If the evidence is inconclusive, say what is still unknown
and whether it changes the decision.
