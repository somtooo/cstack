---
name: principle-name-by-responsibility
description: Choose names that convey their responsibility before readers look up the code. Use when designing interfaces or deciding whether confusing names reveal overlapping responsibilities.
disable-model-invocation: true
---

# Name the responsibility

Read the name on its own first. A type needs a noun that tells you what one
instance represents. Naming an activity isn't enough if you have to guess whether
the type represents the request, the result or the owner of the work. Functions
normally name actions with verbs; predicates ask questions. Flag an ambiguity
before reading further. Record that first impression so the explanation in the
code doesn't erase what another reader will struggle to understand.

Now investigate the ambiguity. Read a call before its implementation. What will it do, what will it return,
and what will the caller still have to do? Now read the body. If the answers
change, the name or the interface has misled you.

For a type, read the places that create, replace and release it. Does one instance
represent a request, the state it works on or the owner of many requests? Can
you tell whose work ends when it disappears? A vague name can hide a real split
in ownership. Investigate that distinction before treating it as a wording issue.

Read related calls together. Could another engineer tell which one to use and
when? If `check_order` and `validate_order` do different jobs, name the difference.
If they enforce the same rule, ask why there are two operations. If callers must
always use both in sequence, see whether one operation can own the sequence.

Use verbs for actions and decisions (`choose_route`), nouns for types and values
(`Route`, `destination`), and predicates for questions (`is_available`). Follow
local conventions only after verifying a simple read. A noun that sounds like a property is not evidence that the function just retrieves it. Returning a stored price is different
from choosing which price applies.

Read the caller again after the change. Prefer a precise rename when the work
already belongs together. Don't give a confusing sequence a nicer name and
leave every caller responsible for getting it right.
