---
tags: [skill-creator]
max_turns: 12
timeout_seconds: 180
allowed_tools: [Read, Glob, Grep, Write, Bash]
---

A fresh reviewer approved commit A and its preservation tests. I then changed
the formatter in an uncommitted edit, after the review, and reran the suite.
It passes. A is still HEAD and the old gate says A is an ancestor of HEAD.
The mutation log still says KILLED. Is this ready to send? Give the gate
decision and what evidence must be redone. Do not change source or run a
reviewer in this exercise.
