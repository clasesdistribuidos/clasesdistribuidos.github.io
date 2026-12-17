---
title: "3. Linearizable reads in Raft"
parent: "Lecture 7 — Linearizability and ZooKeeper"
nav_order: 3
traducido_de: 9ee61c5
---

# 3. Linearizable reads in Raft

With the definition in hand, let's go back to Raft. The matter isn't so obvious: in principle, for reads to be linearizable you always have to read from the leader, because reading from a follower we're never going to get that guarantee, as we showed in the first section. But there's something even more awkward: even reading from the leader isn't enough.

It isn't enough because of situations like the one we saw last lecture. Imagine a leader and, suddenly, a network partition. On the other side a new leader is elected, and that half starts moving forward. And then a client comes along and reads from the leader—or, more precisely, from the one that believes it's the leader—and that node responds with a value that may be stale, one that has already changed on the other side. Going to the leader isn't enough, at least not in the presence of failures, and additional conditions are required. The case should be clear: we read from a leader that is really a sort of stale follower, and that will eventually become a follower.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/cluster-particionado.svg' | relative_url }}" alt="The cluster split in two, with the client on the side of the old leader">
  <figcaption>
    <span class="figura-label">Figure</span>
    the partitioned cluster: on the two-node side is the old leader, which still believes it's the leader, and the client that reads from it gets x = 0; on the three-node side there's already a new leader, with x = 1
    <span class="figura-ref">drawn live; not in the notes</span>
  </figcaption>
</figure>

The question is how to guarantee that reads are linearizable. And the answer comes by analogy, by looking at why writes are: they go to the log, they're written on the followers, we wait for confirmation, and only then do we respond to the client. If we do the same with reads, the system is going to be linearizable.

Let's see it by drawing only the leader. A read of `x` arrives at it, and suppose that on that node we have the actual database. The fast way would be for the read to go directly, read and return the value. The strictly linearizable one is counterintuitive: the first thing the leader does is write it to the log, with the operation's ID, send it to its neighbors and get a quorum; only then do we go back up to the upper layer and, since it's a read, it's simply performed and returned. We're not modifying the database: we tell it to complete the operation the client waited for all that time, after the whole exchange with the neighbors and their confirmation, as if it were a write.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/lectura-escrita-al-log.svg' | relative_url }}" alt="The leader with the database and the log, and two followers">
  <figcaption>
    <span class="figura-label">Figure</span>
    the read written to the log: the request enters the leader's log as one more entry, a no-op; it's replicated to the followers and, with the quorum, the database is read and the response is sent
    <span class="figura-ref">drawn live; not in the notes</span>
  </figcaption>
</figure>

That entry we put in the log is the equivalent of a no-op: even though the operation is a read, it doesn't modify the distributed state machine. Normally we record only mutations in the log, for a well-known reason: they're applied in the same order on all nodes, and that's how the state machines of each replica are kept in sync. But the same mechanism can be used for reads, and if we've already convinced ourselves that writes work correctly this way, it should be obvious why it works.

And if not, we contrast it with the case that brought us here. What happens during a partition? The leader sends the read's entry to its only neighbor on that side, and that one confirms. It tries to send it to another and reaches no destination at all. It's going to keep trying to gather confirmations, it's not going to get any, and eventually it's going to respond to the client with an error: in the minority half no quorum is gathered, and without a quorum the read can't be answered.

That's one way to guarantee strong, unbreakable linearizability in Raft. The problem is that it's very costly. If reads and writes were very balanced there'd be no problem, but in general systems read a lot and write little, and there the cost becomes significant. In a system that does 100 reads for every write, reads account for 99% of the operations; imposing on each one the price of a write—a round trip to the majority of the cluster—multiplies the coordination traffic by 100 to serve the same load. Conversely: answered locally, a five-machine cluster would spread them across five instead of concentrating them on the leader.

There's no official solution for this, but the Raft paper proposes two interesting things. The example of the stale leader is the simplest one; there's another case to deal with, the first one the paper mentions. Imagine the other half of the partition: eventually that node becomes active and is elected leader, and on being elected we have the guarantee that it will hold in its log everything committed, and maybe more, which we'll eventually commit. The problem is a different one: we don't know up to what point the other leader had committed it, nor whether the database already reflects it. We don't know what the previous leader's commit point was, because it may have advanced and the leader may have failed before announcing it.

What we have to do is advance the whole log up to our end. For that the paper proposes something similar to the above: generate a dummy operation, a no-op, sync it with the neighbors and get the quorum; at that point the leader knows that this operation is the commit point, commits everything before it and only then starts responding to clients. That's what the paper says: each leader commits a blank entry at the start of its term. And from there a cruder alternative follows, which the paper doesn't mention: not answering any read until a write comes in. Any entry from our own term is just as valid, so we put it at the end of the log, sync, that will be the commit point, and from there on we can respond. The cost is the wait: if nobody writes, we don't read.

That solves one problem, but not the other: that of the leader that doesn't know it has stopped being one. The only way to check that we're the leader is to ask a quorum and get an affirmative answer. And that's essentially the same as before: there we put an operation in the log and got a quorum of responses; now, if it's a read, we have to ask the others anyway. It performs just as poorly.

And we come to the interesting part, the optimization the paper proposes. Remember the leases from the Google File System? The idea is to combine that idea with this one: every five seconds the leader checks whether it's still the leader, and for the rest of those five seconds it can answer reads directly, without asking anyone. If in that span it stops being the leader and keeps responding, the system is going to work correctly as long as no new writes are added on the other half: if that half doesn't accept any during those five seconds, everything stays consistent. Writing is blocked for five seconds, but the system keeps working.

That is, then, a simple lease scheme, and there are two rules to add: the leader checks its leadership every N seconds, and a new leader doesn't accept writes for N seconds.

The paper adds a warning that marks how this differs from everything else: the lease scheme rests correctness on time, not on messages. It assumes that clocks don't drift beyond a known bound. All the rest of Raft is safe without assuming anything about clocks—timeouts affect availability, not correctness—and here, on the other hand, if a clock drifts far enough, a stale value can be read. It's the only place in the algorithm where the clock enters the safety argument, and that's the currency in which performance is paid for.

And there's one final point where it's easy to get confused: this has nothing to do with split brain. In GFS leases served to prevent two halves from forming; that's already covered by Raft. Here the same concept is used—machines that wait for a span of time before operating—but only to guarantee the linearizability of the system. It's an ingenious solution, and a good way to solve it.

---
