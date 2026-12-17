---
title: "6. Ordering the operations"
parent: "Lecture 3 — Replication and sharding"
nav_order: 6
traducido_de: 712e2ce
---

# 6. Ordering the operations
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


So far the problem of replication has been distilled into a single object: if we get a log, that is, a total order of operations that all the replicas agree on, replication is solved, because everything comes down to applying those operations to a deterministic state machine. What we didn't say is *how* you get that log. We're going to look at a couple of concrete ways, getting a bit closer to the implementation.

But first it's worth answering a question left open since the example of the two clients: does the client always talk to the same machine? And do all the clients talk to the same one? It depends a lot on the system. The question matters, because if there are many clients connected, each one sending its own operations, establishing the order gets more complicated.

Raft solves it like this: there's always one machine acting as leader, and writes have to go to the leader. If someone writes to another one, the standard solution is for that machine to know who the leader is and redirect the request to it, which can give the impression that you can write to any of them when in reality you're going through a kind of proxy. In other systems you have to write directly to the leader, and otherwise you get an error back. And that leader isn't necessarily the same one forever.

With reads the matter is usually more flexible: some systems allow non-consistent reads, or reads with eventual consistency, and that lets you read a piece of data that may be stale; others guarantee it's always up to date. What isn't at all obvious is the write: which machine we write to and how that's decided.

## External log

One way to solve it is to hand the problem off to another system. It's not used that much, but it's the easiest to imagine: keep the log outside the system. That "outside" is debatable, but the scheme would be like this: we have several instances of the system and they all consume from that log. Obviously the log isn't floating in the air; there has to be a system that manages it, and one example is Kafka.

And how does Kafka manage to keep it? That's a problem in itself, and later on we're going to read its paper. But if we take it as solved—we install it, configure it and don't concern ourselves with its inner workings—what follows is simple: all the client's writes go to the log and the instances operate by reading from there. They're all identical to each other and they receive the same operations in the same order.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/log-externo-kafka.svg' | relative_url }}" alt="A log managed by Kafka and several replicas consuming from it">
  <figcaption>
    <span class="figura-label">Figure</span>
    an external log: Kafka stores the log of operations, the client writes to it and several identical replicas consume from it, active-active
    <span class="figura-ref">whiteboard p. 6 / notes p. 3</span>
  </figcaption>
</figure>

A natural objection comes up: isn't this a data streaming system, where the ordering comes from which one arrives first? It's true that the order comes from who arrives first, but what matters is that there's a single place that decides. If we leave transactions aside and think about individual operations, the problem we want to solve is defining an order and getting all the replicas to agree on which is the next operation. Seen that way, it doesn't matter in what order they arrive: what matters is that they all see the same order. Kafka solves that for us almost transparently, precisely because it centralizes the decision.

This scheme is usually called active-active, a term that appears in Kreps's article: all identical machines, consuming from a common log that defines the order.

But it's worth saying clearly, because otherwise we're left with the feeling of having gained more than we did: this is the chicken-and-egg problem. We didn't solve it, we handed it off to a black box called Kafka. So it's worth starting to think concretely about how to solve the problem of the log.

## Primary-backup

The second way is the more interesting of the two, and it's worth stopping on it because almost all the systems we're going to see are variations of it. It's called primary-backup.

What it consists of is easy to describe. There's one particular machine, the primary, and many others that are backups of that first one. When someone writes something, they necessarily send it to the primary, and the primary in turn keeps sending the operations to the backups. When someone reads, the read can go to the backups or directly to the primary. The essential thing is that the primary updates its own state and then transmits it to the others.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/primary-backup.svg' | relative_url }}" alt="A primary replicating to three backups">
  <figcaption>
    <span class="figura-label">Figure</span>
    primary-backup: the clients write to the primary, which replicates to the backups B₀, B₁ and B₂, and read from the backups; the two roles are also called primary and replicas, or writer and read replicas
    <span class="figura-ref">whiteboard p. 6 / notes p. 4</span>
  </figcaption>
</figure>

There are other names: sometimes primary and replicas, sometimes writer and read replica. The most generic is primary-backup, precisely because versions of it show up in a great many places. In fact, Raft is at bottom a primary-backup, with one important difference: there the primary isn't fixed; instead, if it fails, another machine becomes primary automatically and everything is restored.

But the most common case is more modest: the usual way to add scalability to a Postgres database is to do exactly this. One instance is defined as the writer, read-write, and the others are left read-only. And what the primary sends them is the WAL: the write-ahead log, besides serving to restore the transactions that failed, is constantly being emitted to the backups, which eventually get up to date.

The essence is in one sentence: the primary determines the order, and in these simple cases it determines it unilaterally. What do we mean by unilaterally? That it doesn't ask the backups whether they're far behind or whether it can send them another write: it keeps accepting everything in the order it arrives and keeps deciding. If it's a Postgres, it implements the usual transaction mechanisms and adds the commits, which are special operations within the WAL.

And that's the key to the mechanism: the primary is a single machine, and for a single machine it's easy to decide which operation goes first. Consensus gets solved because it stops being *distributed*, and without that word it stops being a problem. The primary's moves are three, in this order: it determines the order, applies the operation locally and emits it to the replicas.

The concrete example is very common in databases. The Postgres documentation explains which commands to use to define one machine as the writer and the others as replicas, which have to connect to a replication slot. It's the most basic form of all and, for that very reason, the one that's going to concern us least.

It's a very common scheme in relational databases, and it has a problem: in the typical implementation, unless special checks are made, it has eventual consistency. Unless the primary waits, on every operation, for all the backups to receive it and keeps coordinating the writes, it typically applies locally, carries on with its work and sends it to the replicas, which may be a bit out of date. Whoever reads from the primary has the source of truth; if they query a backup, they may get stale information.

This is probably the first instance of eventual consistency we see, and a more academic name goes with it: it's a **non-linearizable** system. When we see ZooKeeper we're going to define precisely what being linearizable means, but for now the characterization is enough. A linearizable system—or one with strong consistency—guarantees that if we send a write to the system, seen as an abstract whole, and then read, we're not going to read an old version. And it's usually a global property: whenever any node wrote something and another one reads it, it reads the up-to-date data. Achieving that is much more costly. Here, on the other hand, you get it automatically if all the reads go to the primary.

As for fault tolerance, the scheme covers one half of the problem well and the other half badly. If a backup fails it's not serious: we'd have to have another system monitoring everything, so that it brings up a new backup and brings it up to date. And that's where the snapshot comes back: you take a recent image of what the primary has, preload it into the new backup, and then that backup consumes the WAL until it's up to date. It's a slow, costly and not entirely automatic process, but in principle the scheme is fault tolerant.

The hard case is the other one. If the primary fails in a basic system like this one, and not like Raft, things get complicated, especially if it's eventually consistent: it can happen that an operation is applied on the primary and the primary fails before emitting it to the backups. Typically, to avoid that, there's some level of coordination: you write to the primary, send to the backups and don't respond to the client until some of them have it. But that can also be more problematic.

In some systems more importance is given, and in others less, to the primary failing and data possibly being lost. That's why it's worth talking about *potential* loss: it's not always guaranteed that we'll lose data, because there are ways for the primary to coordinate a bit with the backups. In Raft, which isn't such a rigid primary-backup but which at a certain point works like one, with a leader and followers, if the current leader fails there's no way to lose data. That's why we're going to spend two lectures understanding that matter.

A natural question comes up: if we update a piece of data and right after want to read it, how does the system know it has to read it from the primary? It doesn't know, and it doesn't necessarily do it: it depends on how the client was written. In these relational databases, the libraries that get built into the web server are usually sophisticated and let you give them the address of the primary and that of the replicas, so that when programming you can indicate that a read needs to be consistent—and that forces it to go to the primary—or that it can read from any available place, which are the reads that scale best. It's the programmer's decision, not the system's.

In the other systems, where the primary-backup is more hidden, it depends a lot on each case. In Raft reads require special attention: if we want a consistent read it's not enough to read it from any node and hope that it is.

## Change Data Capture

The external log and primary-backup aren't two options you have to choose between: the combination of both is the interesting part, and it's the one you find implemented in practice. With all the data engineering that exists today, this kind of architecture shows up everywhere.

Many companies have a relational database, which may be Postgres. That database emits its WAL, but here it's not emitted directly to a replica: it's emitted to a node whose only job is to read it and keep sending it to a log. And that log can be Kafka.

That intermediate node isn't a theoretical construction. There are many products that do exactly this, and there's an open source project worth keeping in mind by name: it connects to the database pretending to be a replica, reads the WAL and sends it to Kafka. It's called **Debezium**.

And on the other side of the log we have something similar to the first example: many nodes consuming from the log. The difference is that here each one does something different, and that's where the real usefulness lies: the consumers don't have to be other Postgres databases; they can be completely different systems.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/change-data-capture.svg' | relative_url }}" alt="Postgres, Debezium, Kafka and three different consumers">
  <figcaption>
    <span class="figura-label">Figure</span>
    change data capture: Debezium reads the Postgres WAL and publishes it to Kafka, from where it's consumed by a data warehouse, a text search engine and a microservice; up to Kafka it's primary-backup, and from there on, active-active
    <span class="figura-ref">whiteboard p. 7 / notes p. 4</span>
  </figcaption>
</figure>

The first consumer can be a data warehouse: an ambitious name for a database that in general isn't relational and that's more specialized in analytical queries than transactional ones. It serves to generate reports more efficiently and to get real-time data, charts and dashboards, which against an ordinary relational database overload it. They usually support large amounts of not-so-normalized data and use columnar storage.

What matters for us is something else: it isn't a relational database and yet, by receiving the operations in the same order, it can materialize an equivalent database. Not the same one: an equivalent one. Like a replica of the first, but in another technology.

The second consumer can be a text search engine, of the kind we already know: Elasticsearch, OpenSearch. It keeps consuming the same operations from the database that acts as the source of truth, and when we want to search for a text we search for it there; then, if needed, we get the rest from the main database.

The third can be any microservice, and this case is very frequent in real work. The same problem always comes up: there's the database that holds the users and there are the microservices that use them. Normally the ID is enough for them, but eventually you have to detect that a user was deleted and remove them from the microservice. That's usually complex to coordinate, and this architecture solves it: you take the Postgres, emit the WAL and the microservices keep consuming it; most of the operations are ignored, but when one that deletes a user shows up, the microservice updates its internal database.

Now, if we look at the complete drawing, the reading that's the point of this subsection appears. The stretch on the left looks like a primary-backup, where the backup ends up being Debezium combined with Kafka: there's one machine that decides and something that follows it. And the one on the right looks like an active-active, with the log in the middle and a set of consumers connected to it. It's worth taking those names flexibly: what matters is the structure, how information flows from one place to another, and that the ones consuming on the right have no relation in data structure to the ones at the beginning.

All the nodes in the drawing are different kinds of replicated state machine, all receiving the operations in the same order. The Postgres unilaterally defines that order, but they all end up having the same information: a different view of the same thing.

And with this you can understand a statement in Kreps's article that otherwise seems strange: that the log is the dual of the database. He says it in the sense that with the log we can rebuild the database. Although "dual" isn't entirely correct, because in the reverse direction it doesn't work: from the database we can't get the log, since it doesn't contain all the operations.

---
