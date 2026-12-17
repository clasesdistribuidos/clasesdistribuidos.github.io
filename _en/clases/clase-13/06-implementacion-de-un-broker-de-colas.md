---
title: "6. Implementing a queue broker"
parent: "Lecture 13 — Messaging systems"
nav_order: 6
traducido_de: 9ee61c5
---

# 6. Implementing a queue broker
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


We still have the pending exercise, now from the other end: how to implement a producer-consumer broker, of the same family as the one we've been using. We're going to do it incrementally, starting from the most rudimentary version and adding the properties it lacks one at a time.

The methodological caveat weighs even more here. There's no public documentation of SQS's internals: no paper, no specification. What follows is a plausible design, consistent with what AWS documents about its behavior, and not a description of the real system. That doesn't make it any less valuable: if we stayed with the API and the use cases, the lecture would boil down to a promotion of Amazon's products. And what's remarkable is that to see how they could be implemented we don't need any new technique, only the ones we've learned in the course.

## Option 1: a database as a queue

The first option is the non-distributed one, and it's literally what its name says: a broker that serves the RPCs of producers and consumers, and behind it any database at all. We're going to use Postgres, the most common one.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/broker-sobre-postgres.svg' | relative_url }}" alt="A stateless broker on top of Postgres">
  <figcaption>
    <span class="figura-label">Figure</span>
    option 1, the non-distributed version: producers and consumers talk to a stateless broker, which is replaced if it dies, and all the state lives in a Postgres, which is the weak point
    <span class="figura-ref">notes p. 6 / whiteboard p. 12</span>
  </figcaption>
</figure>

There's no mystery to the drawing; what's interesting is the question behind it: how do you implement the visibility timeout with Postgres? It mattered for two reasons: so that several consumers don't process the same message, and so that the message is restored on its own when the timeout expires. Knowing SQL is enough to follow the reasoning.

The table is the bare minimum imaginable: an ID, the message and a column with the visibility timeout. Three columns.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/tabla-de-la-cola.svg' | relative_url }}" alt="The queue table before and after a receive">
  <figcaption>
    <span class="figura-label">Figure</span>
    the queue as a table, before and after a receive at 10:00:00: it takes m₁, the first visible one, and moves its visibility timeout one minute ahead; m₂ was already taken and m₃ is still visible
    <span class="figura-ref">whiteboard p. 14</span>
  </figcaption>
</figure>

And the two operations.

```sql
-- send: enqueues a message, visible from the start
INSERT INTO queue (message, visibility_timeout)
     VALUES ($1, now());

-- receive: takes a visible message and hides it for 60 seconds
UPDATE queue
   SET visibility_timeout = now() + interval '60 seconds'
 WHERE id = (SELECT id FROM queue
              WHERE visibility_timeout < now()
              ORDER BY id
                FOR UPDATE SKIP LOCKED
              LIMIT 1)
RETURNING id, message;
```

{: .fs-2 .text-grey-dk-000 }
Queue as a table: enqueuing is an `INSERT`, and receiving is an `UPDATE` that takes a visible message and hides it for 60 seconds.

The `send` is trivial: an `INSERT`, a new row, with the message, an ID that's probably auto-incremented—it doesn't matter how it's generated—and the visibility timeout set to `now()`. That's the first piece of the mechanism: a timeout set to the present means that any consumer that comes along afterward will find it already in the past, and so will be able to read it.

The `receive` is the interesting one, and it has a somewhat unusual shape: an `UPDATE` that does a `SELECT` at the same time. The key is in the `WHERE` of the inner select, a single condition: the rows whose visibility timeout has already expired. If the timeout is in the past, the message is visible; that's the whole definition, and that's why the `send` initialized it to `now()`.

The rest is secondary, although every piece is there for a reason. The `FOR UPDATE SKIP LOCKED` locks the row for concurrency: if two consumers arrive together, the second one skips ahead to the next row instead of taking the same message. The `LIMIT 1`, because we want a single value. And ordering by ID makes delivery FIFO; implemented this way, it's going to be exactly FIFO, a guarantee these systems generally don't give.

What's missing is the part that does the real work: before returning the message we move its visibility timeout sixty seconds ahead, and during that minute no other `receive` is going to match that row. If the consumer finishes and deletes the message, the row disappears. If it dies halfway, the sixty seconds go by, the timeout is back in the past and the row reappears. With that we have a queue with a visibility timeout implemented in two SQL statements, using a table as a queue.

The problems are just as obvious: it's not scalable and it's not fault tolerant. The second one deserves some precision, because the weak point isn't where you'd expect it. The broker is stateless—everything it knows is in the database—so if it fails another one is started. The problem is the database: if that Postgres dies, all the messages are gone. We're going to have to replicate that.

All this seems like a very ill-advised idea, and yet it isn't. It's a little-known technique, but implementing the queue as a table inside the database itself has a concrete advantage, and to see it we have to go back to the problem we left open.

In the transcoding pipeline, the frontend had to store the video in S3 and enqueue the request in SQS, two systems that share nothing. That's a kind of distributed transaction: both things have to happen or neither. The general form of the problem comes up all the time: a frontend that stores something in a database and also sends a `schedule job` through a queue. We need atomicity because whoever consumes the job is going to fetch metadata from the database: if we schedule the job and don't manage to store it because the database went down or the network broke, the worker doesn't find the metadata and fails. Or worse, the job arrives before the database has been updated.

The trick, which is used far more than its looks would suggest, is not to use a separate queue but to implement it as just another table in the same database. If what we want is a transaction, Postgres gives us transactions: writing to the queue and to a business table becomes a single conventional transaction, with no coordination between systems.

The worker changes little: instead of doing a `receive` against a queue service, it queries the table every so often—exactly the `receive` we wrote in SQL—and takes the job. And since that table was written transactionally together with the metadata, if it gets the job it's also going to get the metadata. It's atomic, without building anything.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/flujo-cola-como-tabla.svg' | relative_url }}" alt="Without the pattern and with the queue as a table">
  <figcaption>
    <span class="figura-label">Figure</span>
    the queue-as-a-table pattern: without it, the frontend writes to the database and to SQS separately, and a failure leaves everything half done; with it, the metadata and the job go to the database in a single transaction, and a worker passes them on to SQS afterward
    <span class="figura-ref">whiteboard p. 14</span>
  </figcaption>
</figure>

Put that way it looks like bad practice—using a relational database as a broker has every appearance of a bad decision—and yet the pattern is far more widespread than you'd think. Anyone who has worked with queues has probably come across it or implemented it more than once. It's so practical that it would deserve an in-depth exercise all to itself.

It even has its own literature. A book came out recently devoted to solving with Postgres the things you'd install a separate system for, with a whole chapter on Postgres as a message queue. It's well worth reading. It brings up something worth knowing: the pattern can be implemented by hand, as we just did, but there are also Postgres extensions that already come with it solved. With them you get exactly what we were after: implementing a distributed transaction while sidestepping doing a distributed transaction.

{: .nota }
> The book is Denis Magda, *Just Use Postgres! All the database you need*, Manning Publications, November 2025. The chapter is number 11, "Postgres as a message queue," and it's in the final part of the book—part 3, "Extensions and the broader ecosystem"—though it's not the last one. It covers when and why it makes sense to use Postgres as a queue, how to implement a queue of your own with the engine's native capabilities, how to notify subscribers with `LISTEN`/`NOTIFY` instead of polling, and the use of the pgmq extension as a ready-made solution, which is what the "plugins" mentioned in the lecture correspond to.

And the pieces combine. If we wanted to write to SQS anyway—because the consumer fleet already exists—the worker that consumes from the table can act as an intermediary: it takes the job and only then sends it to SQS, where the fleet is waiting. What would have been writing to the database and to SQS directly, with the risk that one write failed and everything was left half done, is solved with the table in the middle: the fragile step happens after the transaction has already closed.

Praise given, the fundamental objection: the course is called Distributed Systems, and a non-distributed Postgres fails and doesn't scale. Let's see how to improve the design.

## Option 2: random sharding

Option two tackles scalability. Instead of one broker with one database, three broker-plus-database pairs, each with its own storage, and the frontend sends the message to one or the other. It's just sharding.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/sharding-aleatorio.svg' | relative_url }}" alt="Send, receive and delete with random shards">
  <figcaption>
    <span class="figura-label">Figure</span>
    option 2, random sharding, in its three operations: send goes to a random shard; so does receive, and it comes back empty if it lands on another shard or returns m₁ with a handle; delete uses the handle to go to the right shard
    <span class="figura-ref">notes p. 6 / whiteboard p. 15</span>
  </figcaption>
</figure>

What's special about sharding message queues? That it's easy, because order doesn't matter: there's no sequence, there's a big bag of messages. To write, the frontend picks a random shard and stores it there. To read, the same: it picks one at random and takes a message, or queries all three and returns whatever shows up first. Writing and reading at random, the system works, and it's very simple. There's no need to shard by key or by any criterion, precisely because order doesn't matter.

What does become an issue is deletion. Suppose the frontend randomly picked the first shard, found the message and returned it to the consumer. If, when we get the ack, we pick a node at random again, we're going to try to delete the message from a shard where it never was: the operation fails and the message stays alive until its visibility timeout expires.

The trick people who build these systems usually use is for the returned message to include the shard information: the consumer receives the message and also which shard it was on, and when deleting it hands that piece of data back, so the frontend knows which one to go to.

It looks like a dubious contrivance, and in some sense it is: we give the user internal information so they'll give it back to us. It's softened by not sending the shard in the clear but encrypted, so as not to expose the internal structure: an opaque piece of information, unreadable to them, that they return exactly as they received it.

You'd say nobody would design a system like that. But let's go back to the SQS API and to the parameter that didn't seem to have any reason to exist: the `ReceiptHandle`, which `ReceiveMessage` returns and `DeleteMessage` demands back, when the ID and the queue name would seem to be enough. This design gives it a natural explanation. If a random shard is chosen on write, on delete you have to say which shard the message ended up on, and the `ReceiptHandle` could be exactly that: the information of where it is, abstracted and opaque. It's an exchange: the service hands it out, the user returns it, the service decrypts it, knows where to go and deletes the message. AWS doesn't say what it contains. It does say that the handle is associated with the act of receiving and not with the message, and that each receive gives a different one, which is what we'd expect if it identified a specific delivery on a specific server.

This sharding doesn't resemble the kind we've been seeing, and that contrast is the conceptual point. Up to now we studied deterministic sharding: the shard comes from applying a function—typically a hash—to the key, and anyone who has the key can compute where the data item is. Here the shard is chosen at random, so nobody can compute where a message ended up. The difficulty moves elsewhere: distributing is trivial and the hard part is finding afterward what was stored.

That has a consequence visible from the outside. If someone sends a single message and right away does a read that lands on another shard, they find nothing: it's as if they had never sent it. With three shards that's not an edge case but the typical one: the probability of getting it right on the first try is one in three, 33%, so two out of three immediate reads come back empty even though the message is stored and safe. Amazon's answer is the one we already know: eventual consistency. The message may or may not show up on an immediate read, and the documentation says so plainly. Those two thirds of misses also explain the other half of the answer: a simple implementation is for the frontend to do a couple of retries before answering that there are no messages, or to try all the shards, and that way the effect is almost never noticed.

{: .nota }
> At this point the reconstruction has backing in AWS's public documentation, which, without describing the implementation, lets its shape show through. When explaining *short polling*—the default behavior of `ReceiveMessage`—AWS says the query is made against a subset of the servers that store the messages, chosen with a weighted random distribution, and that that's why a call can return zero messages even if the queue isn't empty; with *long polling*, on the other hand, the query goes to all the servers. For the same reason the metric for the number of messages in a queue is called `ApproximateNumberOfMessages`: it's approximate because the data is spread across many machines.

What did we solve with option two? Scalability: if we receive a very high volume of messages, we add brokers with their databases and the system absorbs the extra capacity. What's still unsolved is fault tolerance: if a database dies, all its messages die with it.

## Option 3: sharding with replication

Option three is sharding plus replication. Let's imagine five shards in a row, without the upper part, which doesn't change.

The first thing you think of is Raft, the one from Lectures 5 and 6. It could be done, but it's making life hard for ourselves, because the problem is much simpler: we don't need a replicated log, or total order, or a deterministic state machine, only that a message isn't lost if a machine dies. And that comes cheaper.

On write, the frontend picks a random shard—say, the middle one—and sends it the message. That shard writes it locally and picks two shards at random for the replicas. In the drawing it picks its neighbors, but it could be any two: what matters is that the message ends up copied in two more places.

There's a detail in what it stores, which is what allows deleting it later: each replica stores the message and the list of hosts where it ended up, one, two and three. For that, the node that received the write first picks all the recipients and only then sends them the message with the list included. That way all three know where the other copies are.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/sharding-con-replicacion.svg' | relative_url }}" alt="A message replicated on three of five shards">
  <figcaption>
    <span class="figura-label">Figure</span>
    option 3, sharding with replication: the send lands on shard 3, which copies m₁ to 2 and 4, and each copy stores the message and the list of where all three are
    <span class="figura-ref">notes p. 6 / whiteboard p. 15</span>
  </figcaption>
</figure>

To read, the simplest thing: you pick any shard, read its messages, process them and return them.

And there, if we're not careful, a problem shows up with the visibility timeout and duplicates. If one consumer reads from the middle shard and another one reads from a replica at the same time, each one reads its own version of the same message and both process it in parallel. We could have the first one that reads tell the replicas that the message should stop being visible; it would work, no doubt. But it would considerably complicate a design that, as it stands, is the simplest replication design in the whole course: pick two nodes at random and copy the message to them, with no leaders, no terms, no voting and no quorums.

And it's a very good system. To increase its capacity, you add shards; to increase its replication, you configure each node to copy to three instead of two. The price is duplicates, which are going to show up as many times as there are replicas.

## Option 3.1: replication with a primary

What follows isn't a definitive solution but one possible way to fix that. Let's now take six nodes, so as not to give the impression that the number is always three.

The frontend writes by picking a node at random, as before. But instead of two symmetric replicas we introduce a hierarchy: the node that receives the write is the primary, and it picks two in order, a secondary and a tertiary, and writes the message to them. And we add the rule that solves the duplicates: only the primary responds with messages.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/solo-el-primary-responde.svg' | relative_url }}" alt="Only the primary responds, before and after it fails">
  <figcaption>
    <span class="figura-label">Figure</span>
    option 3.1, only the primary responds: while it's available, it delivers m₁ and records the timeout only in its own copy; when it fails, the secondary finds out through gossip and, since its copy has no timeout, delivers m₁ again
    <span class="figura-ref">notes p. 6 / whiteboard p. 15</span>
  </figcaption>
</figure>

Let's follow a complete read. A `receive` arrives and the frontend picks a node at random; it doesn't have the message, it returns nothing. It picks another one; this one has it, but it's the secondary, which isn't authorized to respond. It picks a third one, which has it and is the primary: that one returns it. How many attempts the frontend makes is its own policy: just one and return empty, three, four, or all of them, keeping the first one that responds. The rule, the only thing to retain from the design, is always the same: only the primary returns the message.

So what are the secondary and the tertiary for, if they never return messages? Because in some cases they are going to return them. The nodes communicate through gossip, the mechanism we saw in Lecture 9 with Dynamo: they keep telling each other who's alive and who isn't, with no central coordinator. You could also use an external failure detection service, a ZooKeeper like the one in Lecture 7. With either of the two, when the primary dies and the secondary finds out, it becomes enabled to respond.

The visibility timeout is still missing, and that's where the design shows its cost. The timeout is stored locally and not replicated: when a node delivers a message, it records in its own copy that it stays invisible for sixty seconds, and that record doesn't travel to the replicas. If the primary delivers the message, sets its timeout and dies, the next `receive` reaches the secondary, which can now respond and has the message without any invisibility mark: it delivers it again. The message shows up duplicated, not by mistake but by design.

That closes the awkward case we had anticipated: an internal failure of the service can deliver the same message to another consumer a few seconds later, with both processing it in parallel, despite the timeout. It's accounted for, and it's consistent with the only thing these systems promise: at-least-once. The message arrives at least once, and the consumer has to be idempotent.

With this the system is built. We don't know if SQS works this way: there's no public documentation of its implementation. But the design is consistent with what AWS does document: that it stores copies of each message on several servers, that a receive by default queries only some of them, and that that's why it can come back empty or deliver duplicates. A system at that scale would also have many groups like this one, with another layer on top that distributes the traffic among them.

---
