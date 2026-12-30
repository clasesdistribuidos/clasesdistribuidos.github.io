---
title: "3. Read-only transactions and external consistency"
parent: "Lecture 11 — Spanner"
nav_order: 3
traducido_de: cf4fa9e
---

# 3. Read-only transactions and external consistency

Two-phase commit taking between 10 and 100 milliseconds would be bad news if all transactions were like that. The good thing is that they aren't: the read-only ones are almost all of the system's transactions, on the order of 99.7%.

If we optimize the read-only ones and leave the write ones where they are, with their slow commit, we optimize most of the system. This system is used mainly for reading, and that's why all the effort and all the strangeness is in how they implemented the read-only ones.

How do they get that low latency? First, they read from the local replica. That's the first point they solve, and it's important: you don't have to coordinate with everybody to read; the idea is to read everything from the local versions sitting right next to you. Second, they don't take locks. The read locks and write locks we just went through are only for the write ones. There's no two-phase locking, and the way it's solved is completely different.

What's achieved is snapshot isolation. Let's recall that writes guarantee serializability: even though the transactions don't really happen one after another, conceptually it's as if they did. We can picture an imaginary log of transactions, a row of cells: a read, another read, a write, another read, and so on. Between each one a consistent snapshot takes shape.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/cinta-del-log.svg' | relative_url }}" alt="Tape of the transaction log with a read that mixes two transactions">
  <figcaption>
    <span class="figura-label">Figure</span>
    the transaction log as a tape: if the read of x falls before TX5 and the read of y after it, the read mixes two different states of the database
    <span class="figura-ref">notes p. 2 / whiteboard p. 2</span>
  </figcaption>
</figure>

If we do a `begin`, a `read` of X, a `read` of Y and an `end`, what we can't do is read X from one place in the log and Y from another. We have to read both from the same snapshot. It can be this one, the one next to it or any other, but not a mix. That's snapshot isolation, and that is, basically, a read-only transaction.

```sql
BEGIN
  READ x
  READ y
END
```

{: .fs-2 .text-grey-dk-000 }
Read-only transaction: reads x and y from the same snapshot.

Now, what does Spanner consider correct, beyond that? They imposed on themselves something they call external consistency, which in colloquial terms is: if transaction T1 commits before T2, then T2 sees T1.

The key is that "before": it's before in physical time. There's no causality or anything like it. If we send a transaction T1 that writes X, and physically later we send T2 that reads X, that read has to see the write, simply because it happened before.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/external-consistency.svg' | relative_url }}" alt="T1 writes X and T2, which starts later, reads X">
  <figcaption>
    <span class="figura-label">Figure</span>
    external consistency: T1 commits before T2 starts, in physical time, so T2's read has to see T1's write
    <span class="figura-ref">notes p. 3 / whiteboard p. 3</span>
  </figcaption>
</figure>

This should ring a bell: it's practically the definition of linearizability. Transactions have to respect physical time. And that's a serious problem.

External consistency is the combination of two things: serializability—reading snapshots—plus the physical-time requirement, which is linearizability. They're two different requirements, because serializability has no real-time component at all: what it cares about is that reads are consistent.

Let's see it with an example. Transaction one sets x = 1, y = 2, and transaction two does x = 3, y = 4. At some moment after both we do a read of x and y. One of the possible results is x = 1, y = 2.

It should strike us as strange that this is acceptable. But it doesn't violate serializability: it's as if that read had fallen in the past. We're reading a snapshot, and therefore it's a serializable read.

What we're going to say is that yes, it's serializable, but we're reading something from the past and we wouldn't want to read that. It's exactly what the engineers who used the system must have said: I don't want reads from the past; if I sent x = 3, y = 4, and then I read, I want to see x = 3, y = 4. That second requirement, the temporal one, is linearizability. The case drawn is serializable and not linearizable, because it read something from the past.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/serializable-no-linealizable.svg' | relative_url }}" alt="Read that returns T1's snapshot: serializable but not linearizable">
  <figcaption>
    <span class="figura-label">Figure</span>
    a read after T1 and T2 has two possible results: reading T1's values is serializable but not linearizable, because it reads the past; reading T2's is both
    <span class="figura-ref">notes p. 3 / whiteboard p. 3</span>
  </figcaption>
</figure>

One more thing about linearizability. Although the exercises in that lecture were always overlapping things where you had to find the linearization point, its fundamental property is the most intuitive one: if I send a request, get the confirmation, and then read what I wrote, I have to see it. Linearizability is another way of saying strong consistency.

We want, then, for this to be serializable and strongly consistent, and both things without using locks. Because if we used pessimistic locking both would be achieved automatically—it's not immediate to explain, but thinking it through carefully you can see it. The problem is that pessimistic locks, precisely, block, and we want high concurrency. That's what we want to achieve: those two things, without using locks.

---
