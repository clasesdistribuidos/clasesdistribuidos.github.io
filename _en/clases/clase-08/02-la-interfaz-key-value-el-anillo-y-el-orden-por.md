---
title: "2. Consistent hashing"
parent: "Lecture 8 — Dynamo and logical clocks"
nav_order: 2
traducido_de: ea01b7c
---

# 2. Consistent hashing
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## put, get and per-key partial order

If there's no SQL, the immediate question is what the interface to Dynamo is. In a simplified version—the real one is a bit more complicated—there are two operations: `put(key, value)` and `get(key)`. You write a value under a key, and you read the value of a key. That's all.

From that it follows that Dynamo, and many of these NoSQL databases though not all, have key-value store semantics: hash semantics: a key and a value. There's no more structure than that.

Atomicity is guaranteed at the level of each key-value pair: when the value is written, the system isn't going to write it halfway. The value can be a string of bytes; those bytes are going to be there and be durable, and with that the system does its job. But the guarantee ends right at that boundary. If within a single request—the one the user makes to the web server, for example—you want to do several puts at once, for example modify the cart and the balance at the same time, each of those puts is individual. There's nothing grouping them: some can fail and others not, and it's the programmer's responsibility to retry the ones that failed.

Such limited semantics is what makes distribution easier, and what does the work is that boundary. There are a couple of properties that become much simpler if you get the whole relational model out of your head.

The first advantage is that it's easy to partition, because by the system's definition there's no relationship between keys. Dynamo didn't even have the concept of tables inside: it was a bag of keys. You never have to do joins, you never have to combine what's in one partition with what's in another. And that's where the hard things are: combining data that lives in different partitions is exactly where matters get complicated. With this interface, operations never have to cross shards: there are going to be many shards, each with some keys inside, and there's never going to be a need for an operation that asks another shard for keys to combine them with its own. Each shard becomes a small independent database.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/claves-en-shards.svg' | relative_url }}" alt="Keys spread across three shards">
  <figcaption>
    <span class="figura-label">Figure</span>
    the keys spread across shards: each key lives in a single shard and isn't related to those of the others, so partitioning becomes easy
    <span class="figura-ref">whiteboard p. 2, fig. 1</span>
  </figcaption>
</figure>

None of this is as obvious as it sounds. If we wanted to do a join, then yes, we'd have to take a large number of keys and combine them with another equally large number, and the machines would have to pass information to each other. And that's precisely what's done with MapReduce: the system shifts that problem onto the programmer. Whoever needs that kind of combination can use MapReduce to build it, but the database isn't going to solve it for them. In exchange, partitioning becomes much, much easier.

The other advantage is the one that's going to be the big topic of this lecture. If each key is an entity independent of all the rest, we're no longer so interested in having a total order in the system. Raft is based on there being a log of operations; that log is replicated everywhere, everyone sees the same log and ends up applying the same operations in the same order. But if each key isn't going to be related to others, what matters isn't the total order but the order of each individual key: that it's created before it's modified and before it's deleted, and that those three operations arrive in the same order to everyone. The order with respect to the rest of the operations doesn't matter.

That way the requirement shrinks enormously. Raft maintains a log, which is a total order; this simplifies it to a partial order, the order of the operations on each individual key. And that means there's no need to coordinate as much between the different shards: there's no need to run a Raft among them.

## Consistent hashing and virtual nodes

The mechanism Dynamo uses to spread keys among nodes is consistent hashing, and it's worth treating it as a review: it's usually covered in other courses, in Concurrent Programming for example, and what matters to remember is above all what problem it solves. For that we have to start with standard hashing, the kind that isn't consistent.

Ordinary hashing is exactly what MapReduce's shuffle does. Suppose three nodes, S0, S1 and S2. To decide which one stores a key, you compute an MD5 of the key and take that number modulo N, where N is the number of servers, three in this case. The result—zero, one or two—says which server it goes to. It's simple, fast and spreads things reasonably well. Why turn to something more elaborate?

The problem came when adding a new server. Suppose S3 appears: that three in the formula now has to be a four. The consequence is that every stored key changes destination, and you have to do the process usually called rehashing: recompute where each one goes and move it. Here's the point intuition overlooks, because you tend to imagine that the new server takes a portion and the others stay put. That's not how it works: they all have to send keys to each other, because the modulus changed for all of them and not just for the ones that end up at the newcomer.

With three servers the cost is tolerable. At Amazon's scale, with thousands, it isn't. Adding just one makes a thousand servers start sending information from one place to another and almost everything stored gets moved: going from a thousand servers to a thousand and one, a key keeps its destination only if its hash gives the same remainder with both moduli, and that happens for roughly one in a thousand. The other 99.9% changes owner.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/rehashing.svg' | relative_url }}" alt="Rehashing when adding a fourth server">
  <figcaption>
    <span class="figura-label">Figure</span>
    rehashing with modulo hashing: when S3 is added, N goes from 3 to 4 and almost every key changes destination, so the three servers that were already there have to send keys to the new one
    <span class="figura-ref">notes p. 2, fig. 1 / whiteboard p. 3, fig. 1</span>
  </figcaption>
</figure>

Consistent hashing is a smarter trick. The typical representation is a ring: a circle that represents all the numbers from zero up to the size of the hash. With MD5 the hash is 128 bits, so at the cut at the top of the circle there's 2^128 − 1 on one side and 0 on the other. Each key's hash ends up falling somewhere on that circumference, and each server is also assigned to a value within the circle, initially random. The central idea is the rule that joins the two things: if the element fell somewhere on the ring, you keep moving forward around the circle until you reach the first server that appears, and that's the one it goes to.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/anillo.svg' | relative_url }}" alt="The consistent hashing ring">
  <figcaption>
    <span class="figura-label">Figure</span>
    the consistent hashing ring: the hash goes from 0 to 2^128−1 around the circle, and a key moves clockwise to the first server, which is the one that stores it
    <span class="figura-ref">notes p. 2, fig. 2 / whiteboard p. 3, fig. 2</span>
  </figcaption>
</figure>

With that rule, adding a node stops being a serious problem. Let's start from three servers on the ring and add a new one anywhere. Before, that whole stretch of the circle went to a single server, the first one moving forward. By putting the new node in the middle, the stretch is split in two: the keys on one side of the stretch go to the new one, and those on the other keep going to the previous one. In practice, only that server has to send part of its keys to the one that appeared before it on the circle. There's rehashing, yes, but one that affects a single server and not all thousand: the keys of one arc are moved, on the order of one in a thousand of the total, instead of the 99.9% from before. That's what consistent hashing is for: being able to add and remove things easily.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/agregar-un-nodo.svg' | relative_url }}" alt="A new node inserted into the ring">
  <figcaption>
    <span class="figura-label">Figure</span>
    adding a node to the ring: S3 splits in two the arc that used to belong to a single server, and only that neighbor passes it the keys of the stretch that's now its own
    <span class="figura-ref">notes p. 3, fig. 1 / whiteboard p. 3, fig. 3</span>
  </figcaption>
</figure>

On top of that base, what the Dynamo paper adds to spread the load better is virtual nodes. Each physical server doesn't appear just once on the circle: it generates many points spread over the ring, and all those points represent it.

There are three effects. The first is that, when adding a new server, there's no longer a single server that has to hand over half of its load: the one coming in also comes in with many points, and the servers adjacent to each of them, which are many and different, can send it the load in parallel. Adding one becomes faster. The second is that the distribution improves: with many points per server, the portions of the ring each one gets average out against each other and the load ends up more uniform, which in other terms means the variance is reduced. The third is that a natural way to account for heterogeneous hardware appears: a bigger server can generate more points and a smaller one fewer, so the load is spread according to each machine's capacity and not in equal parts.

How many points per server? The paper doesn't fix that number: it leaves it as a configuration parameter. The order of magnitude is hundreds—Cassandra, which inherits this design, started with two hundred fifty-six per node—and it seems excessive until you do the math on the address space. The 128 bits of MD5 give 3.4 × 10³⁸ distinct positions on the ring. A thousand servers with two hundred points each put two hundred thousand marks in there, and between two consecutive marks there are, on average, on the order of 10³³ free positions. Two hundred points occupy a tiny fraction of the ring: they're barely enough to keep the arcs from being too uneven.

None of this is very deep: it's an implementation detail. But it's the part that solves partitioning, sharding.

## Leaderless replication: preference list and per-key order

Consistent hashing solves partitioning: given a key, we now know which node takes care of it. What's missing is how replication is added to it. Let's take the ring with quite a few nodes and a key that falls at some arbitrary point: with what we've seen so far that key would go to the node that follows it, and that would be the end of the story, one node and one copy.

The way to replicate consists of changing that last part by definition. The replication group isn't going to be a single node, but typically three, or an N configurable by whoever uses the system. If N is 3, you take that node that followed the key and the two that follow it on the ring. The key ends up stored on all three, and that set is called the preference list.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/preference-list.svg' | relative_url }}" alt="The preference list on the ring">
  <figcaption>
    <span class="figura-label">Figure</span>
    the preference list: the key is stored on the first server that appears moving forward around the ring and on the next two, numbered in order
    <span class="figura-ref">notes p. 3, fig. 2 / whiteboard p. 3, fig. 4</span>
  </figcaption>
</figure>

There's a detail that breaks with the intuition of everything before: **none of those three is a fixed primary**. Any of them can handle the write, and the one that handles it is what the paper calls the coordinator. The first in the list does have a default precedence: it's the one that normally coordinates, and if the request lands on a node of the ring that isn't among the three, that node forwards it to the first. But that precedence is a routing convention, not a role: the group is defined by taking the first and counting two more forward, and the key ends up stored on all three.

And that convention gets loosened, which is where the scheme parts ways with everything before. Serializing all writes on the first node ended up unbalancing the load—traffic isn't spread evenly among keys—so any of the three was allowed to coordinate. The chosen one isn't picked at random either: it's the node that responded fastest to the immediately preceding read, a piece of information that travels in the request. It also has an additional advantage, which is that that node is precisely the one that already had the value that was read, so the probability that you read your own writes goes up. The coordinator keeps changing from write to write, and the one that receives a write forwards it to its two neighbors in the preference list.

There's something we're not going to talk about, and it's worth pointing it out so it isn't mistaken for an omission: how each node gets to know the ring's configuration. How many nodes there are, how many virtual nodes each one generates and how that state is maintained across the whole system. It's a real problem, with its own solution, but it's a separate topic. For now we assume that each node knows the configuration and, therefore, knows who its neighbors are: if a key reaches it, from the key it can deduce on which other two nodes it has to write it.

The list of what this scheme doesn't do is surprising. Dynamo doesn't use Raft, or Paxos, or any consensus system from that family. It doesn't use a log. It doesn't have a fixed primary: any of the three can coordinate, and the one that coordinates changes from one write to the next. And it supports split brain: if there's a partition, you can keep writing on both sides and the system, surprisingly, keeps working.

How is that achieved? It's the big topic of the rest of the lecture, and the one-line answer is: by controlling the order in which things are written. If we have some way to define in what order the writes happened, they can be reconciled later. The idea is worth writing down as is: control the order of the writes to the keys.

Put like that it doesn't say anything yet, because what's missing is precisely the machinery that lets us define that order without a common clock. We're going to get there gradually.

What matters for preserving consistency can be seen with a minimal example: an add of a key, then an update of that same key and then a delete. What matters is that there's a precedence among those three operations and that we can reconstruct it. Because when we talk about order, that's exactly what we're talking about: what thing happens before another thing.

---
