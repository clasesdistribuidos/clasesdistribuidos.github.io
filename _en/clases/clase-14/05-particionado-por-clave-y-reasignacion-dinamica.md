---
title: "5. Partitioning by key and dynamic reassignment"
parent: "Lecture 14 — Stream processing"
nav_order: 5
traducido_de: 1d6f17e
---

# 5. Partitioning by key and dynamic reassignment
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


In MillWheel computations aren't deterministic. They aren't pure functions: they keep state. That difference from MapReduce—and from Spark too—has stayed implicit until now, and it explains a good part of what's coming.

And that completely changes what can be done when something fails. If a mapper or a reducer fails in MapReduce, the way out is simple and we know it: the work is reassigned and re-executed from the beginning. The function is pure, the input is still there, and running it again gives exactly the same result. In MillWheel that can't be done, and the underlying reason is that the input records are gone. The node that crashed was consuming a flow of events that has already passed, not a file that's still there to be reread. There's no way to replay at every node of the graph; sometimes you can at the source—when it's a Kafka that keeps the events, as we already said—but not in the middle of the pipeline.

That's where the need for the persistent state we just saw comes from. If you can't recompute, you must have stored: that's the chain of reasoning that justifies the whole mechanism. It's not the only possible design: there are systems that chose the other path, replay from the source, and the best-known case is Flink.

{: .nota }
> The best-known case of that other path is Apache Flink, which handles fault tolerance with distributed snapshots—a variant of the Chandy-Lamport algorithm, with asynchronous barriers—instead of with a per-record checkpoint. When something fails, Flink restores the last snapshot and repositions the sources at the offsets that snapshot had stored: in Kafka's case, it tells the consumer which offset to read again from, and it reprocesses all the records after the checkpoint. That is, it rests all of its correctness on the source being replayable, which is exactly the property MillWheel decides not to take for granted.

With that we start the implementation with the question of how it scales. In the drawing of the graph, the overlapping boxes already suggest a distributed system; we have to see concretely what they mean.

## Partitioning by key and shuffle

Let's think of a stream of enormous volume; the best example is tweets: a huge Kafka, with thousands of partitions, holding all the tweets in the world. A single machine processing all that goes down: there's no machine that can take that flow.

How do you support such a big stream? By partitioning by key. Same thing again: the only way we know to solve things is by partitioning.

And here something about the record that we'd let slide without justifying makes sense. Its structure was a key, the data—let's say, bytes—and a timestamp. It's not arbitrary that it has a key: it's mandatory, and it's what tells the system how to distribute the records among the machines.

From there on there are parallels with MapReduce and things that are very different. Let's go back to two stages of the graph, the Window Counter and the Spike/Dip Detector, remembering that in the paper's drawing each one isn't one box but many. Let's call them A and B. Drawn in the abstract, one box connected to another by an arrow tells us nothing. In real life we have many nodes running partitions of A and many running partitions of B. It ends up being something like MapReduce, but continuous. The system effectively has to do a shuffle: if there are two partitions of A, events can go out of each one toward all the partitions of B, as long as in the abstract drawing the two stages are connected by an arrow. That thick arrow is, in MapReduce terminology, a shuffle. And the same goes for any other arrow: each one connecting two stages in the abstract drawing is, in the implementation, a shuffle between the partitions of one and those of the other.

## Lexicographic key intervals

Here, though, the matter is quite different, because MapReduce started with a fixed configuration—so many nodes for the mapper, so many for the reducer—and it didn't move much. In MillWheel not only is there a whole graph instead of mappers and reducers: the distribution is also more dynamic. Since this never ends, the nodes stay alive constantly; they don't start, process and finish. They can even be split: if one gets saturated, we add nodes to distribute the load better. Those are the complexities to solve, at once a complication and an improvement over MapReduce.

That's why MapReduce's trick doesn't work. There we took the hash of the key and applied modulo N to it—modulo three, if there were three reducers. That works if the three is fixed. In MillWheel it isn't, and the price can be put in numbers: going from three partitions to four with `hash(key) mod N` moves 75% of the keys, because between the two moduli there are twelve possible remainder classes and only in three does the key stay where it was. So the partitioning is different: each partition is assigned a lexicographic interval of keys. From A to H for one, from H to P for another, from P to Z for the third, in the simplest split; in reality it's more complicated. It's like the tables at a polling station: each table handles a stretch of the alphabet. The paper doesn't say whether it hashes the key before placing it or uses the key as is, and for our purposes it makes no difference; what's certain is that it assigns the interval. With that, splitting a node in half is easy: we split the range in two, we inform the others and they start sending that way. Splitting one of the three intervals like this touches half of a third of the key space—a sixth, around 17%—and nothing more: against the 75% of the modulo, that's the concrete reason they chose ranges and not hashing. That's the first complication solved.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-14/shuffle-por-rangos.svg' | relative_url }}" alt="Shuffle between the partitions of A and those of B by key ranges">
  <figcaption>
    <span class="figura-label">Figure</span>
    the shuffle between two computations: the thick arrow in the abstract and, inside, the partitions of A sending events to all the partitions of B, and the lexicographic key ranges from A to H, from H to P and from P to Z
    <span class="figura-ref">notes p. 6 / whiteboard p. 10</span>
  </figcaption>
</figure>

There's a question left about the arrows: how are records sent from one node to another? There's no secret Kafka in between, no broker or queue: it's direct RPC. The paper doesn't say what RPC technology it uses. It isn't gRPC, which didn't exist at the time of the paper; but since gRPC is Google's, it must be some predecessor of it, so we can imagine something similar. There must be optimizations—the paper mentions them—and it surely doesn't send individual records but groups several into batches to make it more efficient. They're direct RPCs between nodes, and that's how a permanent shuffle is carried out, one that never ends.

## Master and assignment of computation and range

Who controls all this? There's a master, very similar to MapReduce's, and below it the nodes that run the computation. That master could be a single machine, as in MapReduce; the paper makes clear that it's a replicated subsystem acting as master, and we can imagine a Paxos inside, a kind of Raft.

{: .nota }
> The paper literally says that load balancing is handled by a *replicated master*, and it doesn't name the protocol it's replicated with: the Paxos is our assumption, not something the paper says. What it does specify, and in these words, is what it does: it divides each computation into a set of lexicographic key intervals that cover the whole space of possible keys, assigns them to a set of machines, and in response to increased CPU load or memory pressure—reported to it by a per-process monitor—it can move those intervals around, split them or merge them. Akidau et al., VLDB 2013, §7.1.

The master assigns each machine which computation to do and for which range. If the computations are the Window Counter, the Spike Detector and the rest, to each node that asks for work it says: "you'll be Window Counter for this key range." All the others find out that this physical node handles that range and send it the things in that range for that computation.

It's a kind of dynamic master. If a node dies or gets saturated, the master can assign that key range to another node, or split it in half and assign it to two different nodes. It's much more dynamic than MapReduce, and the reason is always the same: this never ends.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-14/master-y-nodos.svg' | relative_url }}" alt="The master with Multi-Paxos and the computation nodes">
  <figcaption>
    <span class="figura-label">Figure</span>
    the master, which inside is five replicas with Multi-Paxos, and the computation nodes below, each one with the computation and the range it assigned
    <span class="figura-ref">notes p. 6 / whiteboard p. 10</span>
  </figcaption>
</figure>

What's left is to see how it assigns, which is interesting in itself. The paper doesn't detail it either: it mentions it in passing and refers to Centrifuge, from Microsoft, which integrates precisely the two pieces needed together here, lease management and range partitioning. That's where MillWheel took the idea of reassigning computation based on ranges dynamically.

{: .nota }
> The reference is Adya, Dunagan and Wolman, "Centrifuge: Integrated Lease Management and Partitioning for Cloud Services," NSDI 2010 (Microsoft Research). It's worth keeping in mind exactly what's borrowed: what MillWheel says it took from Centrifuge is the lease enforcement mechanism, and its name for what in the lecture we call the epoch is *sequencer*—a token that travels with each write and that the backing store's mediator checks for validity before allowing the write to commit. Each interval has its unique sequencer, and it's invalidated every time the interval is moved, split or merged; a new worker invalidates the existing sequencers before starting work. Akidau et al., VLDB 2013, §6.2 and §7.1.

At startup, the master has for each computation an initial value of how many partitions it wants, and it divides it into equal parts: one computation with three partitions, another with four, another with two, depending on what it has to do. And the idea is for there to be more partitions than nodes, so that one node can take many: the same idea as MapReduce, more work than available nodes, so it can be reassigned.

From that initial configuration, the master picks a node and sends it work. It could just as well be the other way around, the node asking for work, as in MapReduce; the paper doesn't specify the calls, so what follows is a reconstruction. That call is an `assign`, which necessarily carries a compute ID—Window Counter, Model Calculator or whichever—that tells the node to take on the role of Window Counter. Each node can act as any of the computations: they all have basically the same code and different parts get activated dynamically to distribute the work, according to what the master chooses. The assign also carries an epoch, similar to a lease, which in a moment we're going to see what it's for. It's one of the advantages of reaching the end of the course: at this point you can combine everything with everything, and the epoch is a good example.

The assign also has an expiration—maybe fixed, maybe given by the master—so the node has to send a `renew` every so often. That renew works as a heartbeat: every five seconds, for example, the node tells the master that it's still alive and everything is fine, or that it's saturated.

And there's a third call, which ties in with the persistent state. When a node is assigned work, it has to talk to the backing store, that layer that uses Spanner or Bigtable underneath, with a `reload state` that carries the compute ID, the interval and the epoch. If the system starts from scratch, there's no stored state and nothing happens. The reload is there for the other case: a node died after having been storing persistent state, and another one replaces it. The first thing the new node does, before processing a single record, is load everything the previous one stored. That's one of the things we use the persistent store for instead of global variables. Then it starts running, and as it receives records it goes on storing other things in that storage.

## Zombie nodes and epoch

And that's where an interesting problem shows up, the reason the epoch exists. There was a node running that computation for that range. Eventually a renew failed: the process hung, the machine got saturated, the network broke. The master decided it was dead, stopped considering it, and assigned the same range to another node so the work keeps moving forward. What we want to avoid is the old one trying to do a `set state` and the two of them starting to overwrite each other. We don't want two nodes alive at the same time running the same thing.

The old node doesn't have to die, and that needs to be stated precisely. It can stay alive and running: if someone sends it records, it processes them. What can't happen is for it to clobber the state of the other one, which is doing exactly the same thing, because the two are going to compete and corrupt the state.

The key is that the set state sends the state and also the epoch. Every time the master assigns a range to a new node, it increments the epoch. It tells the node; the node, when doing the reload, tells the store; and the store knows from that moment that for this compute ID and this interval the epoch is, for example, four. If a zombie node, left behind in the previous assignment, wants to put any state, the store rejects it for coming with an old epoch.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-14/reasignacion-con-epoch.svg' | relative_url }}" alt="Assign, renew, reload state and the zombie's rejected set state">
  <figcaption>
    <span class="figura-label">Figure</span>
    the dynamic reassignment of a range: first the master's assign with compute ID, range and epoch, then the reload state against the backing store, the heartbeat/renew that goes up to the master, and the zombie node's set state rejected for carrying an old epoch
    <span class="figura-ref">notes p. 7 / whiteboard p. 10</span>
  </figcaption>
</figure>

That's how they make sure, with a kind of leader election—one more variation of all the ones we've seen—that there aren't two nodes writing to the same row of the persistent storage and clobbering each other. Google File System did something similar with chunk leases. Here they implemented it again, but the idea is Centrifuge's.

One piece is missing for the global picture: how the rest of the system finds out. The other nodes know that that node is in charge of that computation because the master tells them. And if one of them finds out late and keeps sending things to the zombie, nothing happens: the zombie will process them, but it won't be able to store the state. With that the global picture of how each part finds out what the others are doing is complete.

With scaling solved, what's left is the guarantee that each record is processed only once.

---
