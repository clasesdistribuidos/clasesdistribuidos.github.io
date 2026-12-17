---
title: "1. Dynamo's goals and techniques"
parent: "Lecture 9 — Dynamo II and DynamoDB"
nav_order: 1
traducido_de: 9fc3b23
---

# 1. Dynamo's goals and techniques

In the Dynamo paper there's a table, table one, that sums up all the distributed systems techniques the system uses. It looks a lot like our own syllabus: they're almost the same techniques we care about, some much more than others.

| Problem | Technique | Advantage |
|:--|:--|:--|
| partitioning | consistent hashing | incremental scalability |
| high availability for writes | vector clocks with reconciliation during reads | version size is decoupled from update rates |
| handling temporary failures | sloppy quorum and hinted handoff | provides high availability and durability guarantee when some of the replicas are not available |
| recovering from permanent failures | anti-entropy using Merkle trees | synchronizes divergent replicas in the background |
| membership and failure detection | gossip-based membership protocol and failure detection | preserves symmetry and avoids having a centralized registry for storing membership and node liveness information |

Part of that table is already covered. We spent almost all of last lecture on high availability based on vector clocks, and we saw some consistent hashing, although that was already known from before and we didn't go very deep. The others remain, and we're going to go over them more lightly: they're not as fundamental, but they're needed for the paper to be complete.

Dynamo's goal was an SLA of 99.9% with a latency under 300 milliseconds. SLA stands for Service Level Agreement, and it names what you're trying to get out of the system; in this case, in terms of latency. 99.9% of the requests have to be resolved in under 300 milliseconds. That's not to be taken lightly: it's not an average, it's practically all of the requests. Out of every thousand, only one is allowed to go over. The Dynamo people cared about the tail of the distribution: that all the requests got resolved quickly and only that small percentage failed. That's why it's so distributed, and that's why the ring with replication and sharding. And all of that with constant failures: in a system with thousands of nodes, there are always components failing at random.

The other goal was to be *always writable*, at the expense of consistency. Reading inconsistent data was accepted—not linearizable, not strongly consistent—and that was fine. What mattered was that the write ended up durable and persisted on several replicas.

It achieved that mainly with three ideas, of which we're going to recall two. The first is eventual consistency. Dynamo was the first system to make it fashionable for a database to have eventual consistency; before that, a database had to offer the usual strong guarantees—linearizability, serializability—and always return the last version written. The second is replication with a sloppy quorum: a lazy quorum, or rather a disorderly one, which is probably the most accurate rendering of the word. What exactly it means is what we're going to see now.

{: .nota }
> The term "eventual consistency" predates Dynamo: Doug Terry coined it in the paper on the Bayou system, in 1995. What Dynamo made fashionable was bringing the idea to a production database.

---
