# How we build software

## Start with the person using it

Find out what someone needs to do and what gets in their way. Use the product
when you can. For a library or service, make the call a client would make and
check what the interface promises. A test, a proposal or a review can help you
understand that promise. None of them gets to invent one.

## Make the system more capable without making it proportionally more complicated

Find the closest problem the system already solves. Sometimes the rule is the
same and only the circumstances have changed. Give genuinely new responsibilities
a clear owner. Think about the next engineer to change the rule: how many places
will they have to edit, and which one could they easily miss?

## Invest in the decisions other code depends on

Suppose several callers need to know whether an operation succeeded. A single
operation that reports failure lets each caller respond. If it only logs the
error, each caller has to guess. Getting that contract right matters more than
polishing the callers one at a time.

As the engineer responsible for the system, know which guarantees you need,
where they stop and why you accepted those limits. An agent can help you compare
designs. It can't decide what your product should value.

## Keep designing as you build

A proposal gives you a starting point and helps you catch expensive mistakes
early. Building it will reveal things you couldn't know when you wrote it.
Change the design when the evidence warrants it. Keep the original proposal so
another engineer can see what you learned and why you changed course.

The second design should benefit from everything you learned building the first,
without inheriting any obligation to preserve it. Go back to the original system.
What would still be missing if you threw out your entire implementation? Keep
the discoveries, working examples and tests that describe what users need.

Try the result while it's still cheap to change. If every correction makes the
next one harder, step back. Knowing what you know now, would you still build
it this way? Sometimes the most useful thing to keep from the first attempt
is what it taught you.

## Know when the work is finished

A change is ready when it solves the user's problem, preserves the behavior others
rely on and leaves the affected code easy to understand and change. Fix design
problems you introduced, even when the tests pass. Leave unrelated improvements
for another day. You don't need a reviewer to run out of ideas to be finished.
