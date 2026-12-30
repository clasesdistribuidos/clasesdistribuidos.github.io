---
title: "2. Sharding"
parent: "Lecture 3 — Replication and sharding"
nav_order: 2
traducido_de: 10b4ea9
---

# 2. Sharding

Sharding is similar to partitioning a computation into many parts, but with one decisive difference: here what gets split isn't a computation but a dataset. Let's picture it as a big column, an abstract dataset: an enormous amount of data and nothing else. It can be a ZIP containing the whole web or any other set: sharding doesn't care what the data is made of, it cares that there's a lot of it. Perhaps the easiest thing to imagine is a gigantic table with a billion records, where every user interaction generates an event. It's worth doing the math, because it's what forces everything else: if each event takes up a kilobyte, a billion events are a terabyte, and we're already arguing about whether that fits on one machine's disk. And a key detail: that's a *logical* table, not one that's physically on any particular machine.

That's concretely what sharding is. That table gets partitioned somehow into fragments, and each fragment ends up on an independent machine. And that gives us horizontal scaling directly: when the system grows, we add more machines and spread the data among them.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/dataset-shardeado.svg' | relative_url }}" alt="A dataset split in three, with one machine down">
  <figcaption>
    <span class="figura-label">Figure</span>
    sharding: the dataset, a logical table, split into three fragments, each on its own machine; when one goes down only its fragment is lost, a partial failure
    <span class="figura-ref">notes p. 1 / whiteboard p. 2</span>
  </figcaption>
</figure>

The shape should feel intuitive to us. If someone told us the database doesn't fit on the disk and we have to split it, anyone's first intuition would be to take the tables and split them up: if it were relational, send different tables to different places. The other possibility is to split them internally, as in the drawing, based on some key.

As for what exactly it's based on, there's no single answer, and the topic is very broad. Maybe in Concurrent Programming we already came across a consistent hashing scheme. When we look at Dynamo we're going to see that it solves sharding using the keys: it computes a hash of the key and uses that to decide which fragment the data falls into.

But whatever the criterion, there has to be a naming mechanism, and each system solves it differently. What that mechanism does is take each individual data item—or each record, although by saying "record" we're already restricting ourselves to database vocabulary: Google File System doesn't have records, but files split into 64 MB chunks—and map it to its physical location. Without that mapping, partitioning would be useless: we'd have the fragments spread around and no way of knowing which machine to go to for a piece of data.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/mapeo-dato-ubicacion.svg' | relative_url }}" alt="The mapping of a data item to its physical location">
  <figcaption>
    <span class="figura-label">Figure</span>
    the mapping of a data item to its physical location: a table or a function resolves it, and it leads to one of the machines
    <span class="figura-ref">notes p. 1 / whiteboard p. 2</span>
  </figcaption>
</figure>

We can think of that arrow in two ways: as a table or as a function, and those two are enough to cover almost every system we're going to analyze. In consistent hashing the mapping consists of taking the data item, extracting its ID, computing the hash and seeing which fragment of the ring it falls into; nothing is stored there, it's pure computation. But it could just as well be the other: in Google File System there's a whole system that stores, for each file and each 64 MB chunk, which physical machines it's hosted on. There the mapping is a table that someone has to maintain.

Now the question that matters: what do we gain with sharding? Several benefits, and it's worth putting them side by side, because the first is evident and the other two not so much.

The first is scalability, and horizontal scalability in particular. Let's remember it was horizontal *versus* vertical: if the machine running Postgres isn't enough for us, we replace it and copy the database to a bigger one, and that's vertical. Horizontal is adding machines in parallel. It isn't trivial, but if we come up with some way of sharding the data, we've already got it.

That would seem to be the only reason, but there are other benefits. With the system sharded we automatically get a property called partial failures. If an instance fails—the crossed-out machine in the drawing—and the rest of the clients don't need that particular fragment or run joins that cross shards—something that's already complicated here to begin with—those clients don't even notice: they keep using the rest. The ones that do access that fragment are going to notice the problem and, until it's restored, they'll see a drop in availability. But the system is said to be degraded, not completely down.

And there's field experience behind this; it isn't just a theoretical argument. At Amazon there was almost an obligation not to use a single database on a single machine, and not so much because of scalability but because what mattered most was high availability: they didn't want things, when they failed, to fail completely.

We're also going to see that in several of these systems—especially the ones that aren't fully relational—failure recovery is faster and easier to implement: many restore themselves much faster than a machine that goes down and needs a copy brought up. But that comes later.

This property, in any case, promises more than it delivers: partial failures are a byproduct of sharding, not its goal. We already get part of the fault tolerance just by dividing the problem into fragments, but the technique par excellence for fault tolerance is replication.

There's a third benefit left, access parallelism. A system that consumes lots of data from lots of places can access different shards simultaneously, and that gives it more responsiveness: the throughput—the amount of data per second it returns to us—is higher, simply because we parallelize access. Something like this is the strategy MapReduce uses with Google File System, which we're going to see next week.

So sharding isn't just for horizontal scalability, nor just for the partial failures you get as a consequence: it also gives us a performance benefit. And in all these papers we're going to see these three benefits mentioned, in one form or another, every time data gets partitioned.

---
