---
title: "1. Distributed transactions and the ACID properties"
parent: "Lecture 10 — Distributed transactions"
nav_order: 1
traducido_de: ea01b7c
---

# 1. Distributed transactions and the ACID properties
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Example: flight booking with two services

Grouping several operations so that they behave as one is far more common than you'd think. It happens even when we're not building a distributed system: people implement distributed transactions implicitly all the time, without realizing it. We already have the intuition—anyone who took the Databases course saw transactions, and we all took Concurrent Programming, so several things are going to sound familiar—of taking a set of operations and treating it as a unit. The goal is the same as with the transactions we always had, with the same properties. What changes is that now the operations happen on different systems, and between today and next lecture we're going to go through different ways of implementing them in that setting.

The example that shows it best is a distributed system that at first glance doesn't look like one. Let's imagine a flight booking system—a ticketing one, to be more precise. There's the user, the frontend they talk to, and behind it a database. To complicate the picture a little, let's suppose that instead of a single database we have two separate systems: one that reserves the seats and another that issues the tickets. In real life each of them in turn has several subsystems talking to each other, but two are enough to see the problem. Let's call them seats and tickets.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/sistema-de-reserva.svg' | relative_url }}" alt="The frontend with its arrows to the seats system and the tickets system">
  <figcaption>
    <span class="figura-label">Figure</span>
    the booking system: the frontend reserves seat 2B in the seats system and issues the ticket in the tickets system, two separate systems
    <span class="figura-ref">notes p. 1 / whiteboard p. 1</span>
  </figcaption>
</figure>

If we write the frontend ourselves, we're typically going to call `reserve` on one side and `emit` on the other: `reserve` for seat 2B, and `emit` with the passenger's details, which will also include the reserved seat. And we're going to do it in order: first one and then the other. If reserving 2B runs into a concurrency problem because someone got there first, everything is canceled and another seat has to be chosen. Only once 2B is reserved is the ticket issued.

This, even if it doesn't look like it, is a transaction. If these were two tables in a relational database, we'd write a `begin`, run the two operations inside it, and someone would already have solved the problem for us. With two microservices—to give it a modern name—nobody solves it, and we have problems. What we just described is the naïve implementation, the obvious one, the one almost everyone writes the first time they build a system of this kind.

A timing diagram separates what can work well from what can go wrong. We have three lifelines: frontend, seats and tickets. The user sends the request to the frontend, the frontend sends `reserve` to seats, seats replies OK, and only with that OK does the frontend send the `emit` to tickets, which also replies OK. That's the happy path. What can go wrong?

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/implementacion-naive.svg' | relative_url }}" alt="Sequence diagram of the naïve implementation with its failure points">
  <figcaption>
    <span class="figura-label">Figure</span>
    the naïve implementation and its three failure points: the frontend dies with the seat already reserved (1), the emit fails (2), or tickets crashes with the emit received and before replying (3)
    <span class="figura-ref">notes p. 1 / whiteboard p. 1</span>
  </figcaption>
</figure>

If the failure happens before the `reserve`, it's not terrible: nothing was persisted anywhere. The first interesting case is a different one. Seats says the seat is available and it gets reserved, the reply goes back to the frontend… and the whole frontend dies. It's not frequent, but it can happen: let's suppose an out of memory because there are a huge number of concurrent requests, with lots of users trying to reserve seats and calling the seats system. That problem is serious, although not catastrophic: it can be detected and someone can manually release those seats. But if it isn't corrected automatically, it's a serious problem: a flight takes off with an empty seat simply because our system is badly designed.

The second failure point is in the `emit`, and there things we already saw in other lectures come back. The request reaches tickets, the ticket is issued, but the reply never reaches us. Since there was no reply, we may decide to roll back the reservation… but the ticket has already been issued. The third failure point is the tickets system itself: if it fails, we don't know whether it managed to save the ticket or not. So we retry, and that opens up another chain of questions.

By now we should be thinking that none of these problems is all that terrible, that we've been coming up with solutions for this kind of situation the whole course. There are two things to say. The first is that yes, with what we already know about distributed systems we could work out solutions; today we're going to study it in an organized way, under the topic of distributed transactions. And this is a transaction precisely because we want both operations to happen or neither: all or nothing.

The second is that this example is perhaps the most relevant of the whole lecture, because it's the mistake that gets made over and over. When two systems have to be called, the usual reaction is to ignore the problem: it's assumed that both are going to work and the failure cases aren't even considered. Sometimes it gets a bit of thought and the exception solution shows up: if the first one works and the second one fails, a `catch` rolls back the first. Let's walk through it. The seat gets reserved, the second call fails and we know for certain that it failed. In the `catch` we call the seats system and tell it `unreserve`—an operation we're inventing on the spot, because it didn't exist until we needed it. The problem is that if the rollback mechanism fails, we're in exactly the same place: all we did was move the point where it breaks. Luckily, how to mitigate this is something a lot of people have already thought about, but in real life we're going to run into it often, even at more abstract levels.

## Writing to the database and notifying through a queue

The other typical situation shows up in systems everywhere: we write to the database and then send a message through a queue to let another system know that we wrote. The variants fail in three ways. If we write to the database but the queue fails, the other system never found out. If we reverse the order, the database can fail: we send a message, someone received it, and nothing is written. And the third variant is worse, because it doesn't require anything to fail: we send the message, the write takes a little while, the receiver goes to the database to fetch what we supposedly wrote, finds nothing, aborts what it was supposed to do, and only afterward do we write. Nobody failed and, even so, the result came out wrong.

Transactions are in this lecture because the problem is much more common than you'd think. You don't have to be an engineer at Amazon or Google to run into it, and solving it properly is much harder than you'd imagine. We're bound to run into it, even if we never build a distributed system in our lives. It pays to be the engineer on the team who asks what happens if the message queue fails, even though bringing up that edge case isn't always welcome.

You don't always need a hugely complicated transaction system to solve those mini transactions of writing to a database and sending through a queue without losing anything; in the lecture on message queues and message oriented middleware we're going to rethink it with other tools. But if we want to solve it formally, as distributed transactions, we first need an introduction to the topic, and then we can look at how DynamoDB solved it. In DynamoDB you write individual items—they don't even call them rows—and nothing more. The request to write many items at once had been there forever, and eventually they implemented it; we're going to study that too. But let's first go for the most abstract part, transactions in general, which for anyone who saw databases is going to be almost the same.

{: .nota }
> This problem already came up in [Practical 1]({{ '/practica-01/08-dual-writes-y-contextos-de-ejecucion-durables/' | relative_url }}) under its best-known name, *dual writes*: an execution context with no durable state that writes to two systems that don't share a transaction. There it was solved without distributed transactions, with a variant of the *outbox pattern*: a consumer that reads the changes from the database's WAL. Martin Kleppmann and Chris Riccomini treat it under that same name in *Designing Data-Intensive Applications* (2nd ed., O'Reilly, 2026), ch. 12, "Keeping Systems in Sync," where they point out that getting the two writes to happen or fail together is a case of the atomic commit problem, the one two-phase commit solves.

## The ACID properties

What do we want to achieve with a transaction? The properties are the usual four, ACID, and of those we're mainly interested in two.

The first is atomicity: all or nothing. The transaction runs completely or nothing runs at all. I send a message through the queue and I write to the database: both things or neither. And—this is the important part—also when there are failures. We already partly saw this idea under the name atomic write: that the write looks like a single operation even though it involves several, which is exactly the case here. One difference, because they're easy to confuse: this is not replication. We're not running the same operation on several replicas, but different operations on different systems, and that's why Raft is of no use to us.

The second is consistency, and we're not going to pay much attention to it. A question from the beginning of the lecture touches exactly on this point: linearizability is about consistency, and so are eventual and weak consistency. However, that consistency is not this one. This is the database people's meaning, and it refers to the invariants that have to hold inside the database: for example, if a field is a unique key, a transaction can't create a duplicate. It's not the consistency we'd been talking about, nor the one in the CAP theorem. We set it aside, unrelated to what came before.

The third is isolation, and this one is the other important one. We're going to talk about it the whole lecture, and in practice it's studied under the name of concurrency control: locks and related mechanisms.

The fourth is durability, which we're not going to talk much about either, because we've been talking about durability since the beginning of time. In a database it's guaranteed by writing to disk; in a distributed system, to many disks. That's where replication comes from. It brings nothing new with transactions.

The ones that do bring something new are atomicity and isolation. Above all atomicity, because to achieve it we're going to see the great algorithm of all this—which we've already seen a little of: two-phase commit. Today's lecture is, to a large extent, about two-phase commit. But first we start with concurrency control.

## Serializability

There's a word that looks like linearizability but is different, more from the database people: serializability. It's the property we care about so that operations are isolated from each other. It's worth writing down the whole definition: an execution of transactions is serializable if there exists a serial order—one transaction at a time—that gives the same result. That last part is the key.

Let's see it with an example, which is a review of databases. The database starts with `x = 10` and `y = 10`. The first transaction, Tx1, does two additions: `ADD(x, 1)` and `ADD(y, −1)`. The second, Tx2, reads: `V1 = GET(x)`, `V2 = GET(y)` and `PRINT(V1, V2)`; the print is only there to show the result.

What matters is that each transaction runs all together, even though in the database the operations will most likely be interleaved. The net result has to be as if one had run first and then the other; hence the name. The two possible orders, if they're serializable, are Tx1 and then Tx2, or Tx2 and then Tx1.

If we run Tx1 first we get 11 and 9: first it was modified and then it was printed. The other way around, first we print and then we modify, and we get 10 and 10. These two, and only these two, are the possible results if the database guarantees us serializability.

What would a non-serializable execution be? One where the operations are interleaved in odd ways. Let's suppose `ADD(x, 1)` runs, then `V1 = GET(x)`, then `V2 = GET(y)` and finally `ADD(y, −1)`. We got x after adding to it, 11, and y before subtracting from it, 10. That result, 11 and 10, isn't among the two we had. It's not legal, precisely because the operations got mixed: that execution is not serializable.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/ordenes-seriales.svg' | relative_url }}" alt="Tx1 and Tx2, the two serial orders and the interleaved execution">
  <figcaption>
    <span class="figura-label">Figure</span>
    the serial orders of Tx1 and Tx2: run serially they print (11, 9) or (10, 10), the two legal results; interleaved they print (11, 10), which doesn't come from any serial order
    <span class="figura-ref">notes p. 2 / whiteboard p. 2</span>
  </figcaption>
</figure>

Why does the concept exist? Something similar happens as with linearizability: an easy concept whose definition is hard, and which, properly thought through, turns out to be obvious. Serializability is obvious because it describes how we'd like things to be in our heads. When we write a block of code that runs several operations together against a database, we imagine that while that's running no other operation is going to interfere by modifying the data. We're thinking, without saying it, of a serial order.

Then, real databases have weaker isolation levels. They may allow, for example, reading a value from a transaction that later aborts, among other anomalies we're not going to get into. The one we gave is the strictest definition of isolation: that it's as if the transactions came one at a time, even though the database optimizes and reorders them internally. There's parallelism, and yet the result has to be that of an execution without it.

---
