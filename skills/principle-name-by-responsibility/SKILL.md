---
name: principle-name-by-responsibility
description: Choose and review names by reading callers first. Use when designing interfaces or deciding whether confusing names reveal overlapping responsibilities.
disable-model-invocation: true
---

# Name the responsibility

Read a call before its implementation. What will it do, what will it return,
and what will the caller still have to do? Now read the body. If the answers
change, the name or the interface has misled you.

Read related calls together. Could another engineer tell which one to use and
when? If `check_order` and `validate_order` do different jobs, name the difference.
If they enforce the same rule, ask why there are two operations. If callers must
always use both in sequence, see whether one operation can own the sequence.

Use verbs for actions and decisions (`choose_route`), nouns for types and values
(`Route`, `destination`), and predicates for questions (`is_available`). Follow
local conventions for simple accessors. Returning a stored price is different
from choosing which price applies.

Read the caller again after the change. Prefer a precise rename when the work
already belongs together. Don't give a confusing sequence a nicer name and
leave every caller responsible for getting it right.
