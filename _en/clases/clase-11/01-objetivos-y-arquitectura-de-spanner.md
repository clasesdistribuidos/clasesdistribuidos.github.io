---
title: "1. Spanner's goals and architecture"
parent: "Lecture 11 — Spanner"
nav_order: 1
traducido_de: cf4fa9e
---

# 1. Spanner's goals and architecture

With Spanner we finish the part on storage systems, and there's no better system to close it with, because it combines practically everything we've been seeing. At Google they built an extraordinarily complicated system: it uses many techniques stacked one on top of another, and all of them have to work out at the same time. It's a distributed database, and what makes it interesting is that it supports transactions almost as if it were ordinary SQL. Anyone who works with Google Cloud probably has it available as a service, so it's not a lab system: you can sign up for it and use it.

The Spanner paper is one of the hardest in the course, and the system probably the most complex one in the course. We're going to look at a summarized version, skipping over several details the paper explains, simply because the system has a bit of everything. Within that everything there are two topics we're particularly interested in, and one of them—multiversion concurrency control—is going to be the most interesting thing today. We get to it in the second half of the lecture.

The goal is a distributed database that supports transactions like the ones we already know. You write a `begin`, a `read X`, a `read Y`, then `X = X + Y`, you `commit` it, and the transaction is confirmed.

```sql
BEGIN
  READ x
  READ y
  x = x + y
COMMIT
```

{: .fs-2 .text-grey-dk-000 }
Read-write transaction: reads x and y and stores the sum in x.

Seen like this it doesn't look like anything extraordinary, because it's what we do every day against any relational database. But even though for us it's a solved problem, internally, in a database like Postgres, achieving it is very complex: someone already solved it, with a huge amount of work. What they did at Google was work very hard to achieve that same thing in a distributed system. It's very ambitious, and that's why the system turns out rather strange.

To appreciate how ambitious it is, it's enough to compare it with what we saw before. The other systems didn't even try, and the question comes up of why nobody else took it on head-on. In the case of DynamoDB, the answer is that it never tried to offer something so generic: it grouped writes and wrote them all together, and with that it solved part of the problem. The possibility of reading, writing, computing with what was read and wrapping it all between a `begin` and a `commit` didn't exist. The first version of Spanner didn't have SQL either; it was added later, and today it's basically a distributed SQL engine, almost completely compatible with the SQL you learn in the databases courses.

{: .nota }
> The original Spanner paper (Corbett et al., OSDI 2012) describes a semi-relational data model with a query language of its own, SQL-like but with extensions. The migration to Google's common SQL dialect is documented in a second paper, "Spanner: Becoming a SQL System" (Bacon et al., SIGMOD 2017).

The storage is the basic part and it's not what interests us most, because by now we've seen it many times. Spanner has tables inside, and they're the ones we already know: SQL tables. There's a little-known detail of the SQL standard, which you only discover when you start using it seriously: it's not mandatory to give tables a primary key. In Spanner it is, and that mandatory primary key is going to be important later on.

What Spanner does with those tables is the same thing we've been seeing throughout the course: shard, take the table and split it into pieces. And it's split by primary key ranges. This isn't the main thing either—we've seen it five times already—but it's worth keeping in mind that it doesn't use hashing, but plain primary key ranges. It's a decision they made, and it's not obvious why.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/tabla-por-rangos-de-pk.svg' | relative_url }}" alt="Table sorted by primary key, split into three ranges, each one to its shard">
  <figcaption>
    <span class="figura-label">Figure</span>
    the table sorted by primary key and split into contiguous ranges, not by hash: each key range goes whole to one shard
    <span class="figura-ref">notes p. 1 / whiteboard p. 1</span>
  </figcaption>
</figure>

What's interesting is what they do with those shards: they replicate them in different data centers. Let's imagine three, DC1, DC2 and DC3, each one with the same shards inside. Any given range of the table then exists three times, once in each data center, and we group those three copies of the same range together: that's a replication group.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/grupo-de-replicacion.svg' | relative_url }}" alt="Three data centers with their hosts and a replication group">
  <figcaption>
    <span class="figura-label">Figure</span>
    a replication group takes one host from each data center, and the three keep a copy of the same range
    <span class="figura-ref">notes p. 1 / whiteboard p. 1</span>
  </figcaption>
</figure>

By now, this should feel very familiar: it's practically the same strategy as DynamoDB. There's one difference: to keep those shards replicated, Spanner doesn't use Raft but Paxos, the other consensus algorithm, the one we didn't see in the course and that DynamoDB also uses. The fine details of that Paxos—actually Multi-Paxos—aren't going to interest us.

We can imagine it's Raft-like and assume so for the rest of the lecture; we'll understand everything that follows just the same.

This whole part is very similar to DynamoDB. What's completely different is the transactions, and that's what interests us: if it weren't for them, the lecture would end here. All the rest is how they solved ACID transactions, which have practically the same properties as in Postgres or MySQL, with the caveat that the write ones may be somewhat slower.

The key idea is that there are two kinds of transactions, and the paper distinguishes them clearly. On one side are the read-write ones, the ones that read and write. They implement them with something we already saw: two-phase commit, the one from last lecture, together with pessimistic locking, which is the same as saying two-phase locking. Neither of the two pieces is new; what's new is what they rest them on: the replication groups we just drew, which in Spanner's vocabulary are the Paxos groups—again, Raft-like.

The most interesting part is how they solved read-only transactions, the ones that only read. Those have several oddities, and today's lecture is about that. They achieve snapshot isolation, which is reading snapshots, as we saw at the end of the DynamoDB lecture, but without logs: they use another technique, MVCC, multiversion concurrency control.

A digression is needed here, because it's a databases topic and not a distributed systems one. Many people aren't told about MVCC when they take databases, and it's not clear that it's taught in every section of the course today, even though MySQL and Postgres use it. It's very important, and it's not unusual to learn it later, already on the job, looking at how the engine works inside. This lecture is also a good excuse to see it.

What MVCC lets us achieve is snapshot isolation. It's worth being precise: snapshot isolation isn't the technique, it's the result. Let's go over the idea: between each read-write transaction, the database goes through different snapshots, and we want to read from a single snapshot, not a mix of two. The read-only transaction is called a transaction precisely because of that: it reads a whole snapshot, all at once.

And there's one more oddity, the most striking one in the system, even though it has hardly been applied anywhere else: Spanner uses TrueTime. It's a Google invention to synchronize using atomic clocks, and the paper became famous precisely because of that. We'll get there. The fundamental thing, however, isn't so much that the clocks are atomic, but the way the system handles time.

One clarification remains, easy to overlook: how do you tell a read-write from a read-only? The user declares it explicitly when starting the transaction. The system doesn't infer it: if we start a read-write and inside we only do reads, it doesn't end up being read-only. They're two different categories, with completely different mechanisms, as we're going to see.

Everything that follows could, deep down, be a databases lecture: they took the common database techniques and applied them in a distributed setting, using two-phase commit.

---
