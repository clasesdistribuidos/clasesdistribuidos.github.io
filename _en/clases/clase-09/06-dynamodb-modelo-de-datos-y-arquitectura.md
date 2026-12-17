---
title: "6. DynamoDB: data model and architecture"
parent: "Lecture 9 — Dynamo II and DynamoDB"
nav_order: 6
traducido_de: ea01b7c
---

# 6. DynamoDB: data model and architecture
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## The relationship between Dynamo and DynamoDB

The history explains a good part of what follows. Non-relational databases had become fashionable, and Amazon wanted to build one in the cloud. It wasn't the first: DynamoDB comes out of SimpleDB, a system that no longer exists. And that's the important point, before any other: DynamoDB does not descend from Dynamo.

So why is it called that? Marketing. The Dynamo paper had an enormous impact in 2007: people discussed it on blogs and on Twitter, along with the MapReduce and Google File System papers; they were the three fashionable papers. Cashing in on that publicity, they called the next version of SimpleDB DynamoDB, to sell more. That's all there is behind the name.

When we look at the architecture we'll see that it has practically nothing to do with the one we studied. It keeps the general idea of Dynamo, and nothing more; it's best not to confuse them.

The first difference is in the abstraction it offers. Dynamo had no tables: it was simply a key-value store. DynamoDB adds the table, the one everybody knows, with its columns. What matters is that it has a key, and that key determines how everything gets sharded.

Figure 1 of the paper shows how the service evolved: it starts from the Dynamo paper, several years later DynamoDB comes out, and over time new features get added to it. Of all of them we're going to study one in particular: transactions. First we'll see how DynamoDB implements them, and then, in the last lecture on distributed databases, how Spanner implements them. They're two completely different approaches.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/dynamodb-linea-de-tiempo.svg' | relative_url }}" alt="DynamoDB timeline, from 2007 to 2021">
  <figcaption>
    <span class="figura-label">Figure</span>
    the DynamoDB timeline, figure 1 of the paper: from the Dynamo paper in 2007 to the launch of DynamoDB in 2012, and the features that were added to it afterward; in green, transactions, which we're going to study
    <span class="figura-ref">from the paper, referenced in notes p. 6</span>
  </figcaption>
</figure>

On to the data model. Tables have items, which would be the rows, although since they can have JSON inside, the idea of a row isn't entirely a good one. Each item has attributes, which would be the columns and are what interests us least, and a primary key. The paper describes two variants: a partition key alone, or a partition key with a sort key. We won't look at the second one in detail because it goes beyond the scope of the lecture; reading the paper makes it easy to understand. The interesting one is the first.

The partition key matters because it's the one used for sharding, territory we already know all too well: the partition key goes through a hash function, and out of that comes a hash.

And here's where the difference that matters shows up: there's no ring. There's a hash address space of 2¹²⁸ positions, from 0 up to the last value. That's some 3.4 × 10³⁸ addresses, many more than the keys any table is ever going to have, and that disproportion lets the system split the space wherever it wants and with whatever granularity it wants: there are always free addresses on both sides of any cut. The hash of a key lands somewhere in that space. Where each partition starts and ends is arbitrary: it isn't random, but rather chosen by the system based on several considerations. It would tend to be uniform, although not necessarily: a heavily accessed region can be subdivided again. That way the space ends up split into partitions one, two, three, four and five.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/hash-de-la-partition-key.svg' | relative_url }}" alt="The hash of the partition key on the space from 0 to 2^128 − 1">
  <figcaption>
    <span class="figura-label">Figure</span>
    the hash of the partition key: it lands on a point of the space that goes from 0 to 2¹²⁸ − 1, split into five partitions of different sizes; it's a segment and not a ring, so there's no consistent hashing
    <span class="figura-ref">notes p. 6 / whiteboard p. 6</span>
  </figcaption>
</figure>

Nothing strange so far. But the important thing is that it doesn't use consistent hashing, which was the fundamental piece of the other paper. They didn't even do it. And that leaves an open question: if nobody can compute, with a function everybody knows, where each partition landed, who knows where each one is?

---

## Request router and partition metadata system

The architecture of DynamoDB, in figure 4 of the paper, answers that question. It has quite a few more components than Dynamo, but for what interests us it boils down to two pieces. On one side are the user and the network that connects them, which don't matter much. The first thing the request finds when it arrives is the **request router**.

The request router is, basically, the web server through which all requests come in and which then sends them to one of the storage nodes. It also has two tasks of its own, which aren't what interests us most. One is authenticating the request: checking that nobody is trying to access somebody else's database. The other is counting how many requests per second are made, which is exactly what gets sent to the metering we described earlier.

What does interest us is the other piece, the **partition metadata system**: an additional database where it's recorded how the partitions are distributed over the hash space and which node each one is on. It isn't a minor auxiliary table, but a database in its own right, with one big table inside. The paper mentions a curious detail: the first version stored that table in DynamoDB, an awkward circularity—the system that says where everything is, stored inside the system you want to query. Later they moved it to a separate system, MemDS, a distributed in-memory datastore: the request routers query MemDS both when their local cache misses and when it hits, so that the load on the metadata service is constant and a cold cache doesn't trigger an avalanche. And inside each MemDS node lives a structure called *Perkle*, a hybrid between a Patricia trie and a Merkle tree: the same hash trees from section 3, reappearing for another task, that of searching by prefix and by range over the sorted keys.

{: .nota }
> MemDS and the Perkle don't have a paper of their own; they're described in the DynamoDB paper—Elhemali et al., "Amazon DynamoDB: A Scalable, Predictably Performant, and Fully Managed NoSQL Database Service", USENIX ATC 2022—the same one the lecture uses as its source. What that paper actually doesn't detail is where the metadata is ultimately stored.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/arquitectura-de-dynamodb.svg' | relative_url }}" alt="Request router, storage nodes and partition metadata">
  <figcaption>
    <span class="figura-label">Figure</span>
    the architecture of DynamoDB, figure 4 of the paper: the request router asks the partition metadata system where the key lives and sends the request to the replication group of three storage nodes that stores it; there's no ring at all
    <span class="figura-ref">notes p. 7</span>
  </figcaption>
</figure>

That big table has two columns: the hash range and the storage nodes that correspond to it. For example: the range from 0 to 1000—of the hash, not of the key—is on S1, S2 and S3; the one from 1001 to 5000, on S4, S8 and S10; and so on up to the last value of the space, that FF in hexadecimal notation. The table has to cover the whole range: no portion of the hash space can be left without someone to serve it.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/partition-metadata.svg' | relative_url }}" alt="The table of hash ranges and storage nodes">
  <figcaption>
    <span class="figura-label">Figure</span>
    the table of the partition metadata system: each hash range with the three storage nodes that store it, from 0 up to FF…F
    <span class="figura-ref">whiteboard p. 7 / notes p. 7</span>
  </figcaption>
</figure>

This is the first fundamental difference with Dynamo. Where each thing goes isn't inferred from a ring, nor do the nodes themselves know it: there's a separate database with the ranges, and each range says which group of storage nodes it belongs to. Nor is there a preference list built by walking around a ring: the range is connected directly to its three storage nodes, and that's how you know where each partition lives.

## Replication groups of three nodes

That each range has three storage nodes is no coincidence. They form a replication group that, according to the paper, uses Multi-Paxos. Since we didn't see Multi-Paxos, we can assume they run Raft: for what matters to us it's pretty much equivalent, and everything we know about Raft applies just the same.

## The flow of a get and of a put

With the two pieces introduced, let's look at the path of a complete request. The client sends it and it reaches the request router. The router, which on its own doesn't know where each key lives, sends the partition metadata system the hashed key—with MD5, for example—and the latter replies with the three storage nodes it's on.

If it's a get, the router sends it to any one of those three, which replies, by default, with what it has. The consequence is big: by default the read isn't linearizable, it isn't strongly consistent. Nobody looked for the leader or put together a read quorum; one replica was asked and it returned what it had.

If it's a put, everything is the same until the router sends it to a storage node. There we have two familiar cases. If it reaches the leader, the leader sends it to the other two, they reply, the quorum is formed and it answers. If it reaches one that isn't the leader, that one forwards the put to the leader, which does the usual. It's the same strategy as Raft, and that's the elegant part.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/recorrido-de-un-put.svg' | relative_url }}" alt="The client's put to the leader storage node">
  <figcaption>
    <span class="figura-label">Figure</span>
    the path of a put: the request router sends the partition metadata the MD5 of the key, the latter replies with the storage nodes it's on, and the router sends the put to the leader, which replicates it on the other two
    <span class="figura-ref">whiteboard p. 7</span>
  </figcaption>
</figure>

## The structure of a storage node

Inside, a storage node has two pieces we already know from Raft.

One is a **write-ahead log**, which is exactly what gets replicated with the other peers in the group. The other is a **B-tree**, where the data ends up stored, because it's easy to access and resolves gets and puts quickly. It isn't essential that it be a B-tree—it could be a giant hash, or any structure that resolves access by key in a handful of disk hops—but the whole is the same as in Raft: one half is the replicated log and the other is the application with its data, both inside the same machine. We used to draw it upside down; in the paper it appears horizontally.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/dynamodb-storage-node.svg' | relative_url }}" alt="The storage node: B-tree, write-ahead log, SSD and S3">
  <figcaption>
    <span class="figura-label">Figure</span>
    the storage node, figure 2 of the paper: its storage replica, with the B-tree where the data lives and the write-ahead log that gets replicated, stored on the SSD; the log, in addition, is archived to S3
    <span class="figura-ref">from the paper, referenced in notes p. 7</span>
  </figcaption>
</figure>

To recap the differences with Dynamo: there are no vector clocks, there's no sloppy quorum, there's none of that. DynamoDB is basically a set of replication groups, each one replicated with a Raft-like algorithm, which together with the request router and the partition metadata system behaves as one big unit.

---
