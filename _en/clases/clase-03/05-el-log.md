---
title: "5. The log"
parent: "Lecture 3 — Replication and sharding"
nav_order: 5
traducido_de: 0e7ae44
---

# 5. The log
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## The log as a fundamental abstraction

This is exactly where an important abstraction shows up, the one introduced by an article in the reading list. It's not a paper but an article, optional reading, but illuminating and very well written, because it introduces the fundamental relationship we're looking for: the log. And the log matters for a direct reason: if we find a way to define a log of operations, we've solved the problem we set out.

A log is a structure—concrete or purely conceptual—that contains operations. The word is heavily loaded, so let's be clear about what we're not talking about: it's not the log a program writes to a text file for debugging. This one is much more like a database's log, and that's going to be the first concrete example.

All the operations the clients send get added to this log, and they're always added at the end: it's usually an append-only structure. There's practically never a way to insert in the middle, because that breaks its guarantees. And by adding at the end, the log is defining the order of what it contains.

That's why the log, as an abstraction, relates two elements: it's not simply operations, nor is it just data, but the operations *and* an order. And that order is also total: there are no partial hierarchies; instead we know for certain that this operation happened before that other one, and that holds for every pair of operations. In some cases it gets relaxed a bit, but for now that doesn't matter.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/el-log.svg' | relative_url }}" alt="The log as a row of cells growing to the right">
  <figcaption>
    <span class="figura-label">Figure</span>
    the log: a row of operations with a total order, which can only be added to at the end (append-only)
    <span class="figura-ref">whiteboard p. 4 / notes p. 3</span>
  </figcaption>
</figure>

What this solves for us is the order in which the updates happened. And if we manage to build a log, we've solved replication: we apply it to the replicated state machine and that's enough.

What we're doing is distilling the essential problem of replication, and so far we've arrived at this: if we get—maybe not physically, but at least conceptually—a log of operations, it's practically solved. It's still abstract, so a couple of examples are worth it.

## A database's log

It shows up, to begin with, in the database. Let's take a relational database: there we have a log in a non-distributed version, but very similar in essence to what we're going to end up seeing.

Suppose we're talking about Postgres. It has many internal structures, but two are the main ones. The first are the pages, where the tables themselves are stored: all the rows end up in pages, and those pages are usually organized in some structure like a B-tree. The ones that are leaves are usually connected to each other, so what ends up forming is a B+ tree.

This should feel familiar, because in the Databases course we saw that indexes were trees. And not only indexes: tables are also implemented with B+ trees. There are other ways, but B+ trees predominate because of those linked leaves: they let you walk an entire range in one go, without climbing back up the tree at every jump.

Besides the pages there was another structure, a very important one: the one that took care of transactions, those all-or-nothing operations. It allowed, on the one hand, a transaction that didn't finish to be rolled back, and on the other, the state to be restored if the database was interrupted halfway. That structure was the log.

A database's log has several names, and they change over time. The modern version is write-ahead log, WAL. Before, in the days of Oracle, it was also called the redo log, a name that's hardly used anymore.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/wal-de-postgres.svg' | relative_url }}" alt="The inside of Postgres: the pages and the WAL">
  <figcaption>
    <span class="figura-label">Figure</span>
    the Postgres WAL: on top the pages, a B+ tree, and below the WAL with an entire transaction, from begin to commit; each entry stores the initial and the final state of the page it modifies
    <span class="figura-ref">whiteboard p. 4 / notes p. 3</span>
  </figcaption>
</figure>

The WAL mechanism was the following. All the operations get recorded there, and you also have to record when a transaction begins, a transaction being an operation that makes many changes at once: the beginning is marked, then come operation, operation, operation, and at the end the commit.

Its great usefulness was this: when the database was interrupted and was left halfway—when the commit didn't get written—on starting up again there was a process that, before accepting requests, checked which transactions had begun and which hadn't finished.

And each log entry also contained the initial state and the final state it meant to leave in the corresponding page. If it had to roll back, it read the log backwards and assigned the initial state to all the pages, and it's as if the transaction had never run. The same happens with an explicit rollback.

This log isn't distributed: it's one physical machine that's all together there, with the pages and the log inside it. But it's a paradigmatic example of what a log is used for in practice, and it's worth remembering, because when we get to Amazon Aurora we're going to see that it does very interesting things with it.

## The log in Raft, and versioning

The second example is Raft, where you end up getting very familiar with a log. We don't know it yet, but its essence can be previewed: it's basically a consensus algorithm, but it also solves replication, and the applications that use it have two clearly distinct layers.

On top is our application—let's call it app—which probably has a storage, and that storage is what we want to replicate. Below is the Raft layer, which contains a log very similar to the database's: it has no transactions, but the operations get stored there.

All of that together makes up one physical machine. Next to it there's another one, with another instance of our application and its storage, and another instance of Raft. They're usually not different processes: they're usually part of the same process.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/raft-y-su-log.svg' | relative_url }}" alt="Two machines with the application on top and the Raft layer below">
  <figcaption>
    <span class="figura-label">Figure</span>
    Raft underneath the application: two machines, each with the app and its storage on top and Raft with its log below; the client writes to the app (1), Raft appends the operation to the log (2), replicates it on the other machine (3) and each app applies it (4)
    <span class="figura-ref">whiteboard p. 5 / notes p. 3</span>
  </figcaption>
</figure>

And what we're going to see, in great detail, is the following: when a client writes to our application, Raft appends the operation to the log, synchronizes it with the other nodes and then notifies the application so it updates. So Raft solves the matter of replicating a log, and we're going to see that it's not simple: the algorithm is complex in order to tolerate failures and be able to replicate those entries. But it's going to make the entry end up appearing on the other machine, and when it has appeared on enough of them it's handed to the application, which applies it.

Raft is generally a library someone has already implemented—in the assignment we're going to implement it ourselves—and the application is usually a database or any other program. But here we have a log that's physically materialized: in the paper, and maybe as an exercise, we're going to see different logs on different machines that got out of sync and how you go about bringing them up to date.

Let's not forget what that log exists for: it's what implements the replicated state machine, the essence of the replication we're using here.

That log has another interesting property, too, and it shows up whether it's physically materialized, as in Raft, or we have it in the abstract. The operations are going to have a position in the log, and let's call that position a timestamp. It's not necessarily the one from the real clock: it could be synthetic, for example the order in the log, 0, 1, 2, 3.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/log-como-versionado.svg' | relative_url }}" alt="The numbered log and three replicas at different positions">
  <figcaption>
    <span class="figura-label">Figure</span>
    the log as versioning: each replica is at a position in the log, R₁ at 3, R₂ at 10 and R₃ at 11, and that position is its version
    <span class="figura-ref">whiteboard p. 5 / notes p. 3</span>
  </figcaption>
</figure>

That gives us a consequence several systems take advantage of. We already said the machine is deterministic and that starting from the same point the final state is known; so, to identify what state a replica is in, it's enough to give it the same ID the log has. If it applied up to three and is missing four and five, we can say it's in state three.

What is it good for? For knowing whether the machine we're talking to is further behind or further ahead. The log, in the abstract, turns into a kind of versioning for each replica: if one is in state 11 and the other in 10, we know the second one is further behind and will eventually get to 11.

It's a property that's going to show up in some cases. All these techniques always show up, but implicitly in the papers: you have to use your imagination to identify them. Versioning in particular shows up a lot: data and nodes usually have versions in one way or another, and when we use a log the version is implicit.

---
