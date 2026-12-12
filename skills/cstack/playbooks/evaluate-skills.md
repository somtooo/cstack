# Evaluate a skill with a past engineering decision

Pick one question the history can answer. For example, would a reviewer have
noticed that a change could break the next upgrade? Give a fresh agent the patch
as it looked then. Keep the later upgrade failure for grading. You don't need to
build the feature again.

## 1. Choose where to start and stop

Read the supplied thread and match its decisions to source revisions. For a
**design**, start before implementation and ask for a proposal. For a **review**,
stop at the patch before the fixes. For **feedback**, give the agent the original
report and the code it describes. Ask for implementation only if that's what the
user wants to evaluate.

Split the history into two sets:

- **Give the agent** the request, constraints, source and decisions an engineer
  would have had at that point. Include any later clarification you need to make
  the task fair, and say in your report that you supplied it.
- **Keep for grading** the later discussion, rejected approaches, fixes and
  observations that show what worked. A decision someone approved isn't proof
  that it was right. Check it against the requirements and later evidence.

Before launching anyone, write down three to six things you expect to observe.
For the upgrade example, can the reviewer explain which two changes conflict,
show where the program rejects the database and propose a safe alternative?
Accept other sound solutions. Don't grade the agent on facts it couldn't know.

## 2. Give a fresh agent the task

Prepare a disposable project with the chosen version of the skills. Check the
actual files, diff and reachable Git history for missing inputs and leaked answers.
A worktree can still expose later commits. Keep grading notes, private chats,
credentials and real user data out of the agent's reach.

Check that the agent can read the inputs and return its work without waiting for
interactive approval. For example, a reviewer with no shell access can read a
saved patch and return the report in chat.

Write the request as a user would. Say what to deliver and what the agent may run,
without hinting at the expected findings. Save the prompt, revisions and model
settings. Use only authorized tools, models and spending. Don't let the agent
launch more evaluations. If you can't run a fresh session, hand over the prepared
exercise and say it hasn't run.

## 3. Check what happened

Read the result alongside the session's tool calls. Which definitions and callers
did the agent actually inspect? What did it run, and do the results support its
claims? Check the output yourself against the source and the evidence you kept.
If the session record is incomplete, distinguish what you can verify from what
the agent says it did.

Report what the agent found, missed or couldn't establish for each criterion.
Explain whether a miss points to unclear instructions, missing context, a tool
limit or a judgment call. One run alone rarely tells you which. When comparing
skill revisions, keep the task, inputs, model and permissions the same.

End with the smallest change the evidence supports, even if that's no change.
Keep the original result. A revised skill hasn't passed until a fresh agent has
tried it. Rerun only the affected exercise, within the agreed budget.
