# Write the architectural proposal

Write for someone who has not followed the investigation. Use
[technical-writing](../../technical-writing/SKILL.md). Keep the explanation as
short as the design allows, without leaving the reader to reconstruct the reasoning.
The sections below are a starting point, not a form to fill mechanically.

## The problem

Explain what someone needs to do, why the current system is insufficient, and
what the solution must preserve. State important limits on the feature. Link to
the requirements rather than repeating the whole brief.

## How it works today

Introduce the relevant components and explain how they work together. Follow a
representative action or API call through the system. Give the reader enough
context to understand the design choices that follow; do not catalog the repository.

Link code claims to the definitions that establish them, with line anchors. Use
short excerpts when the reader needs to see the code. Name the revision examined
so the links and explanation can be checked later. Distinguish recorded reasons
for an existing design from your own interpretation.

## The proposed design

Walk through how the chosen design will work. Introduce each concept before using
it to explain the next. Show the main types and operations with focused code
sketches. Label proposed code clearly so readers do not mistake it for existing code.
Show which existing operations do the work, where they fall short and what the
proposal replaces. Make clear which parts are product promises and which are
engineering choices that implementation may improve.

Put diagrams beside the explanation they support. Use the actual component names
and label the relationships. A sequence diagram can show an interaction; a component
diagram can show responsibilities and dependencies. Separate current and proposed
behavior. Prefer several readable diagrams over one crowded diagram. For spatial
UI decisions, use an annotated mockup or screenshot when a flowchart cannot show them.

Cover failure and other difficult cases when they affect the design. Explain which
existing behavior stays unchanged and how to check the result. Do not bury an
unresolved architectural decision in a task list.

## Present the design for human review

When planning with a human, use [explain-site](../../explain-site/SKILL.md) to turn
the proposal into a readable review page. Present the proposed design first, with
its code sketches and diagrams beside the explanation. Keep alternatives afterward.
Clearly distinguish current code from proposed interfaces and say which sketches
were actually compiled or exercised. Keep the page consistent with the proposal
as the design changes, and give the user its absolute HTML path.

## Horizontal slices

End with a short implementation outline. Each horizontal slice completes one
narrow responsibility, including its callers and checks. State the result, the
code to change, dependencies, and how to verify both the new behavior and the
existing behavior it could affect. Put a risky integration early enough to change
course. Say what observation would make you reconsider the design. Give each
slice a short identifier and a title that would make sense as a commit. Use stable
headings such as `### D1. Validate an order before submission` for decisions the
implementation must preserve.

Prefer one PR unless the design has parts worth reviewing separately. Leave agent
assignments and execution logs out of the architectural explanation.

## Appendix: alternatives and evidence

After presenting the design and implementation outline, summarize the alternatives
considered and why they were not chosen. Explain the differences that mattered to
the decision. Link supporting research and prototype results rather than pasting
raw output. Keep unresolved decisions that affect the proposed design in the main
explanation, not hidden in this appendix.
