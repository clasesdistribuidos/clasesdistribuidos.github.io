---
title: "2. Concurrency control and two-phase locking"
parent: "Lecture 10 — Distributed transactions"
nav_order: 2
traducido_de: ea01b7c
---

# 2. Concurrency control and two-phase locking
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Pessimistic and optimistic concurrency control

The concept of serializability is exactly the same for distributed transactions. You'd expect achieving it to be easy too, and it isn't; the topic is more complex than expected. Anyone who has studied the topic will recognize what's coming. The topic is called concurrency control, and there are two big categories: pessimistic—a somewhat curious name—and optimistic.

Pessimistic is historically the older one and the more familiar, because it works with locks. There are several kinds—anyone who saw databases knows read-write locks and read-only locks; we're going to look at the easy version, a write lock for everything. And we're going to look at the fundamental algorithm, two-phase locking. It's not the core of today, but it matters for next lecture: Spanner, Google's database, uses pessimistic locking and does two-phase locking. It's worth writing it down with a warning right next to it: two-phase locking is not two-phase commit. Two-phase commit is the other big topic of the lecture, and the names are similar enough to get confused all the time.

He wasn't the only one who worked on this, but the most relevant was Jim Gray, and the algorithm is from 1976. Gray won the Turing Award—something like the Nobel Prize of computing—in 1998 for his work on databases, and he wrote a book with Andreas Reuter, *Transaction Processing*, somewhat out of date but still the reference on the subject.

{: .nota }
> The canonical paper on two-phase locking is *The Notions of Consistency and Predicate Locks in a Database System*, by K. P. Eswaran, J. N. Gray, R. A. Lorie and I. L. Traiger (CACM 19(11), November 1976): Gray is one of four authors. The book is *Transaction Processing: Concepts and Techniques*, by Jim Gray and Andreas Reuter (Morgan Kaufmann, 1992). The 1998 Turing Award citation reads "for seminal contributions to database and transaction processing research and technical leadership in system implementation."

It also has a tragic story. Gray liked to sail, and on January 28, 2007, he set out alone on his sailboat from San Francisco Bay, bound for the Farallon Islands, to scatter his mother's ashes at sea. He disappeared and was never found. People in the field built systems to analyze satellite images of the sea off the San Francisco coast, with no result, and it wasn't until January 2012, five years later, that he was declared legally dead. He was a figure almost as important as Lamport, but for the database world: the one who contributed the most to the topic of transactions.

## Blocking versus retrying

Let's go back to the two categories. Optimistic locking is, precisely, the one that doesn't use locks, and it's defined above all by that: nobody is left waiting. There's an asymmetry: for pessimistic there aren't many ways—it's two-phase locking and that's it—whereas for optimistic there are a great many. The first to propose it were Kung and Robinson, in 1981; that's the paper for anyone who wants to go deeper.

Pessimistic has two important characteristics. It uses locks, and that implies that clients wait, block, or implement the waiting in some way. If I get the lock—a mutex—I go ahead; if not, I stay blocked waiting for the lock system to answer me. That same thing ends up being used in distributed systems.

Optimistic is the opposite. There are no locks in the traditional sense. It's called optimistic because it assumes there won't be conflicts, that it'll be able to carry out the transaction. The check is done before the write, in a broad sense—not necessarily before the commit, because in two-phase commit that check falls in another phase—but before the data is persisted you have to check that no other transaction has interfered. If the check comes out OK, it continues. If not, abort and retry. The system shifts the responsibility to the client: it doesn't accept its transaction, it returns an error, and retrying is up to the client.

The main thing is that here there's no waiting, and another consequence follows from that: there's no deadlock. Deadlocks are covered in operating systems and in Concurrent Programming, so we know what they're about: if nobody waits for anybody, nobody can be left blocked waiting. It's a big implementation advantage, though not for the client, who now has to do the retries.

## Phases of two-phase locking and where the locks live

Two-phase locking has, logically, two phases: the expanding or *growing* one and the contracting or *shrinking* one—the translation isn't entirely standard, so it's best to stick with the English names.

The algorithm is simple. Before accessing a data item, to read it or write it, you have to get the lock. There are variants: you can get it the first time you're going to read or write the value, or, if you can prescan everything you're going to need, request them all together at the start. That doesn't change the algorithm. The important thing is something else: once you release one, you can no longer request any new lock. The first one released puts you into the release phase, and from then on you can't request another.

There are several versions of exactly when to do this. In all the examples we're going to use one that has two names: rigorous two-phase locking, or *strong strict two-phase locking*. The sequence is begin of the transaction, growing, commit or abort, and only then shrinking.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/fases-del-2pl-riguroso.svg' | relative_url }}" alt="The phases of rigorous 2PL">
  <figcaption>
    <span class="figura-label">Figure</span>
    rigorous 2PL over time: the number of locks held goes up during the growing phase, stays flat until the commit or the abort, and only afterward are they released
    <span class="figura-ref">notes p. 3 / whiteboard p. 4</span>
  </figcaption>
</figure>

That's what defines this variant and what guarantees strict serializability: always releasing the locks after the commits. If they're released before the commit, someone can read values too early. It's been mathematically proven that this guarantees serializability. And it's worth being precise about Gray's contribution, because inventing the algorithm isn't much of a mystery: we first request all the locks and then release them all together. The contribution is having proven that this guarantees the serializability we defined. In the paper they build a precedence graph, show that it has no cycles, and that guarantees serializable executions.

Getting the locks this way can obviously produce deadlocks: if two transactions request crossed locks, everything blocks. The ways to break them are also covered in Concurrent Programming, and surely they were explained better there, with the consequences of each variant and what happens if you release before the commits. We're not going to go deeper because it's beyond the topic of the lecture.

Two questions relevant to our topic remain. The first is that the algorithm is exactly the same in a distributed system: the locks are requested first and released after the commits. The second, interesting when the distributed system isn't a database, is where those locks are stored.

There are many ways, but typically—above all in two-phase locking, where many locks have to be requested—they're stored in the same database that holds the data. Let's go back to the example from the beginning. One system had a seats table, with the 2B we requested. Another, the tickets one, has a tickets table, with some arbitrary ID, 233. The lock is usually stored spread out: the seats table has the seats' locks, generally in the same table, or at least conceptually. There's going to be an object that represents the lock and that typically records who locked it: for example, host 1. On the tickets side the same thing happens. The granularity is per record: you don't lock the whole table but the row. In precise terms: the lock lives on the server that holds the data.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/donde-viven-los-locks.svg' | relative_url }}" alt="Two participants, each with its own lock table">
  <figcaption>
    <span class="figura-label">Figure</span>
    where the locks live: each participant keeps its own, per record; seats has 2B taken and tickets has 233, both by host 1, and the rest of the rows are still free
    <span class="figura-ref">notes p. 3 / whiteboard p. 4</span>
  </figcaption>
</figure>

Sometimes it's implemented by hand and sometimes the system has it more hidden away, but it's a fairly common way of spreading out the locks. It's rarer to see a centralized system for this; the common thing is for each data node or storage node to keep its own locks. The formal name for each one is participant: participant one, participant two. And in a distributed system, just as in an ordinary database, that guarantees serializability. Spanner, which isn't today's system, is going to use exactly that.

---
