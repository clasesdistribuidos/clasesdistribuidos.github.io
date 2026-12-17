---
title: "1. Reads from followers"
parent: "Lecture 7 — Linearizability and ZooKeeper"
nav_order: 1
traducido_de: 9ee61c5
---

# 1. Reads from followers

Today we're going to talk about consistency and, in particular, about the well-known eventual consistency, a term that spread with the arrival of NoSQL databases. The reason for bringing it up now is that it isn't a topic separate from what we've been seeing: it shows up very concretely if you read in a certain way from a Raft cluster, and also in ZooKeeper, the main topic of this lecture.

The starting point is already settled: after some three hours devoted to the importance of always writing to the leader, we know that a write makes no sense on a node that isn't the leader. What we didn't discuss as much, although the paper mentions it, is what happens if we send a write request to a follower anyway. The paper is precise: the node rejects it and returns to the client the information about the most recent leader it has heard of, and the client retries against that one. It doesn't forward the request; it says whom it should have gone to. That explains why asking any follower is a good way to find out who the leader is: the leader's address travels in every `AppendEntries`. And if there's a partition and we're on the minority side, the operation isn't going to work: the writer always has to reach the leader, so we'll get an error and try again when the network is restored.

With reads the situation is different. Or, more precisely: in principle it wasn't different, because they should also go through the leader, but there's the temptation to read from the followers. Why? Because there are several systems—and ZooKeeper is one of them—where reads and writes aren't balanced: there are almost always many more reads. And if we have a cluster of five machines, or seven, it would be nice to take advantage of the capacity of all of them; not only to get more availability, but more read throughput. With all the traffic going through the leader we gain nothing by adding machines, because the same bottleneck is always there. But we could read from the followers: let's see what would happen.

Let's draw some diagrams. Suppose a client, a leader and two followers, the three servers starting with `x = 0`. The client sends a write, which necessarily reaches the leader: we write it down as always, `Wx1`. The leader does—and this is a good review—an `AppendEntries` with that command to one follower and also to the other. Suppose the first one has already responded, and that the leader then sends the other `AppendEntries` to the second, which eventually also responds.

Several things happen there. As soon as one follower responds, the leader can already respond to the client, because with that it has a majority: it committed it locally. That `x = 1` is committed and visible on the leader, and not yet on the two followers. That's the important thing in the diagram, and it's easy to miss: the commits on the followers didn't happen.

If the client now did a read directed at the leader, it would get the correct information, `x = 1`: there's nothing anomalous, because we asked the leader.

Let's extend the diagram, making it clear that we're delaying the commits on purpose. The problem happens when the client reads by going directly to a follower: it sends it an `Rx` and the follower responds with the previous value, `x = 0`, because it never saw the earlier write. It didn't see it because the commit notice arrives late: only when the leader, in a later operation, sends it a new write, does it take advantage of that `AppendEntries` to inform it of the commit of the previous one. From that moment on each follower sees the write it was missing. That's the risk of reading from the nodes that aren't leaders: we can see stale information because the commits arrived late.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/leer-de-un-follower.svg' | relative_url }}" alt="Sequence diagram between the client, the leader and two followers">
  <figcaption>
    <span class="figura-label">Figure</span>
    reading from a follower: the client writes x = 1 to the leader, which commits it when the first follower responds; a read to the leader returns x = 1, but one to the second follower, which the commit hasn't reached yet, returns x = 0
    <span class="figura-ref">notes p. 1, fig. 1</span>
  </figcaption>
</figure>

There's another kind of diagram that we're going to use throughout the lecture: the one that shows what the client observes, and it's called an execution history. Client one's history starts with that write, and the segment that represents it means something precise: the left end is the moment it sent the request and the right end the one at which it received the response. It's equivalent to looking at the previous diagram horizontally. Following the same timeline, next came the read directed at the leader, which turned out correct: `Rx1`. And then the third operation, where things get complicated: another read, which got `Rx0`. It didn't just write a value and end up getting the previous one: first it got the correct one and then the incorrect one.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/una-historia-de-ejecucion.svg' | relative_url }}" alt="An execution history of one client">
  <figcaption>
    <span class="figura-label">Figure</span>
    an execution history: each operation of C₁ is a segment that goes from the request to the response; first Wx1, then Rx1 and then Rx0, a read that returns an old value
    <span class="figura-ref">notes p. 1, fig. 2</span>
  </figcaption>
</figure>

That happens, as we know from how Raft works, because there are multiple replicas: if two reads gave different results, it's because we went to different machines. And if the system keeps working correctly, the situation eventually sorts itself out: if we read later on, we'd always get the right value, and from there on it stabilizes.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/consistencia-eventual.svg' | relative_url }}" alt="The same history, followed by two reads that return the correct value">
  <figcaption>
    <span class="figura-label">Figure</span>
    eventual consistency: after the same history, the reads end up returning the correct value, Rx1, and from there on they stabilize
    <span class="figura-ref">notes p. 1, fig. 3</span>
  </figcaption>
</figure>

That's what's called, informally, eventual consistency. And if we reason about it now that we know Raft, it becomes clear that it isn't a feature or something you choose: it's a consequence of replication and of wanting to relax access to get more performance. The client goes to a follower because we want to take advantage of their being less loaded: we do load balancing and we read different values.

Some systems can tolerate that and others can't. That's why it spread so much: they're resilient systems, which work well and don't go down, and in which we can accept it. The typical example is an Instagram post: at most you expect that, when you refresh, your own shows up; the rest of the users don't know at what moment it was published, and it's enough for it to show up eventually.

And how long is "eventual"? There's no formal limit either, but implicitly it should be a matter of seconds; an eventual consistency of a day is useless. That of Raft, DynamoDB, Cassandra and similar systems is, in the worst case, a matter of seconds. It can lag when the network is misbehaving or there were partitions, but in normal operation it takes an instant and the value shows up.

It's going to affect us mainly because we're going to run into these inconsistent histories: we write, we immediately read one value and then another, and we get different results. When an algorithm does all that at the speed of a computer, it can end up incorrect, because it read values in a different order. In general eventuality isn't a problem because it takes a long time, but because the order in which things happen is unpredictable.

Eventual consistency means, then, that eventually the system responds with the right value. But more interesting than defining that is defining the opposite precisely.

---
