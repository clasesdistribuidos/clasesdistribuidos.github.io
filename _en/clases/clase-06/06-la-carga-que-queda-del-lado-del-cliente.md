---
title: "6. Idempotency and client retries"
parent: "Lecture 6 — Raft II"
nav_order: 6
traducido_de: 9ee61c5
---

# 6. Idempotency and client retries

There's one difficulty left that's worth tackling head-on: the comparison that determines who can be leader—the term of the last entry and, if the terms are equal, the length of the log—never checks whether those entries were committed. The case that triggers the objection is D's in the extended example, with its two term-7 entries at the end: if D is elected leader, those two 7s end up committed across the whole cluster without any node having checked anything. It's a good question, and we have to concede that the condition is counterintuitive.

The short answer is that it works because it's proven to work. But for it to stop being jarring we have to change perspective and analyze it from the user's point of view.

Let's go back to D's last two entries. If D wins, that 7 is going to propagate to every node and end up committed. But when the user sent those two entries they were never told the entries were committed: they don't know what happened to them, and precisely because of that both things could have happened. The confirmation message didn't reach us, either because it wasn't committed, or because it was committed and the message got lost in the network.

From the user's point of view the situation is difficult, because they have to adopt some strategy to avoid duplicates. With an operation that got no reply, the best they can do is retry it; but then they have to be operations that don't produce unwanted effects. If it's a bank transaction and the operation consists of crediting money to an account, it isn't as simple as sending it over and over until it gets recorded: no reply can mean that the operations are coming in, or that they came in, the system failed, and when it was restored they all finished being applied at the end.

For these cases we have to create the conditions for *exactly once* semantics, something we had already discussed earlier in the course. The client, when it sends the operation to the application layer, has to attach some idempotency ID to it, so that the application can deduplicate the operations and not apply them several times to the database. And there's the division of responsibilities worth remembering: that's no longer Raft's job but the application's, and removing duplicates is the work of the layer above.

The objection is legitimate, and it's jarring for that very reason: getting no reply, the client doesn't know what happened. Raft is designed this way because it works both ways. And this is going to matter on the client side: implementing a simple retry against a database probably won't work.

From this comes a design criterion of real systems. Dynamo would be one of those cases, and in general many key-value stores have all their operations idempotent, precisely for this reason. That's why they don't usually offer an `increment` operation, which isn't idempotent: if it's applied several times, it increments several times. A `set` operation, on the other hand, is: if `set x = 5` is sent several times, it's applied several times with no consequences. So we have to be careful when designing the application for these scenarios.
