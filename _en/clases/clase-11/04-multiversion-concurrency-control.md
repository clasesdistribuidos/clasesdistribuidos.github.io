---
title: "4. Multiversion concurrency control"
parent: "Lecture 11 — Spanner"
nav_order: 4
traducido_de: cf4fa9e
---

# 4. Multiversion concurrency control
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Timestamp ordering and MVCC

To see how they pulled it off, it's worth starting with a review of a technique we already know: timestamp ordering, the one DynamoDB used. This is, basically, the interesting part of the paper.

Let's picture the table. It has keys, values, and also, in each row, the time: the moment that value was written. We have key x, with value V<sub>x</sub>, written at 10; and key y, with value V<sub>y</sub>′, written at 12. Before that, at 9, y was V<sub>y</sub>, but the table keeps only the last value: when V<sub>y</sub>′ arrived, V<sub>y</sub> disappeared.

A read comes in: a read-only transaction *at* 13. We're going to use that notation with the *at* from here on, and it indicates the timestamp of the read. That's what's characteristic of timestamp ordering: when we send a read, we put its timestamp on it.

The mechanism is to read what we want—a read of x, then a read of y—and, in each case, check whether those values are in the past relative to the read's timestamp. We read at 13, and the writes happened at 10 and 12, so everything's fine: the read of x gives V<sub>x</sub> and the one of y, V<sub>y</sub>′.

The problem, in timestamp ordering, showed up when the read fell in the middle. Let's take a read-only *at* 11, between the two writes. We read x: 10 is in the past, so it gives us V<sub>x</sub>. But then we read y, and that value is in the future: we can't read it. And it isn't just that read that fails: the whole transaction fails. It has to be aborted and retried further in the future, maybe already at timestamp 18, because time keeps moving forward, and there it can be read correctly.

A natural question: how does the retry know which timestamp to ask for? There's no mystery: the client sends the new transaction with the current timestamp, and that's why the retry happens at 18, because its clock keeps running. The only way not to make it is for those same values to be written constantly, always getting in the middle; but eventually we'll be far enough in the future for those writes to be old.

And a second question slips in, one that sounds suspicious at first: doesn't reading things earlier than your own timestamp cause problems? No, none; that's precisely the goal. What we can't do is read things in the future.

Why couldn't the second value be read? Because of the comparison of the numbers, and the arithmetic deserves to be written down, because it's the whole rule. In the first case, 10 is less than 13, and 12 is less than 13, and that's why it worked. In the second, 10 is less than 11, but 12 isn't less than 11, and that's where the problem comes from.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/timestamp-ordering.svg' | relative_url }}" alt="Writes of x and y on a timestamp line and two read-only reads, at 13 and at 11">
  <figcaption>
    <span class="figura-label">Figure</span>
    timestamp ordering: each key keeps only its last value, and a read can only read what lies to its left on the timestamp line; the read at 13 reads everything, and the one at 11 finds y in the future, fails entirely and is retried at 18
    <span class="figura-ref">notes p. 3 / whiteboard p. 4</span>
  </figcaption>
</figure>

In that case we move the problem over to the client: we force it to retry. But the client can be spared the problem, and that's where multiversion concurrency control, MVCC, comes in.

The key idea is this. Before, we had key, value and timestamp. Now we're going to put the key *and* the timestamp together, as the index, and the value apart. And there we're going to keep all the versions—not necessarily all of them, but let's imagine for now that we do.

Let's take the same example as before: x, at time 10, with V<sub>x</sub>, and y, at 12, with V<sub>y</sub>′. But now the value y had at 9, V<sub>y</sub>, doesn't disappear: we keep it too. Multiversion, precisely, because we keep several versions of the row.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/tabla-del-mvcc.svg' | relative_url }}" alt="MVCC table indexed by key and timestamp, with two versions of y">
  <figcaption>
    <span class="figura-label">Figure</span>
    the MVCC table: the key and the timestamp together form the index, so y can have two versions, the one from 9 and the one from 12
    <span class="figura-ref">notes p. 4 / whiteboard p. 4</span>
  </figcaption>
</figure>

A read-only comes in at time 11, which reads x and reads y. The interesting one is y, because we have two versions: one is in the future relative to the read's timestamp, and the other in the past. The one we want to read is the one in the past.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/lectura-en-el-mvcc.svg' | relative_url }}" alt="Read at 11 over the versions of x and y on a timestamp line">
  <figcaption>
    <span class="figura-label">Figure</span>
    with MVCC the read at 11 no longer fails: on each key it takes the last version before its timestamp—V<sub>x</sub> and V<sub>y</sub>—and ignores V<sub>y</sub>′, which is in the future
    <span class="figura-ref">added to the notes; not on the whiteboard</span>
  </figcaption>
</figure>

That's the whole difference: instead of aborting the transaction and retrying, as we did before, we'll always be able to read. If we keep the versions from the past, we can always travel back and find the snapshot we want. If one write happened at 10 and the other at 9, a snapshot at 11 reads those two values, and that's how it works.

And what matters is what didn't happen: at no point did we have to take any lock. We go, look for the right version and read it. This method doesn't use locks, and it's an easy idea to understand, especially compared with the locking machinery on the other side.

This very thing is used in relational databases, in Postgres or MySQL. Those databases don't keep all the versions from the past: they can have many transactions at once, and while these modify rows, they keep the old versions around. When a transaction finishes, an old value that won't be used anymore can be freed. It's used a great deal in real life.

It doesn't solve everything, mind you: writes still need locks. But for the read-only ones it works.

And here is where Spanner is different. Postgres keeps the minimum number of versions needed, because otherwise a huge number would pile up; Spanner keeps them much longer, quite far back in time. That lets it offer, besides the consistent snapshot, something the paper calls snapshot read: you tell it directly the timestamp at which you want to read. You can rewind time: instead of the current timestamp you give it yesterday's, and you see the state of the database yesterday, which is pretty powerful. With enough disks to keep the versions, it just works.

## Stale replicas and safe time

The problem with all this is going to be the clocks, but first there's an issue that maybe someone has already thought of, because what's hard about this system is that it combines many pieces with each other.

All these versions work on top of Paxos—or Raft, if it helps to think of it that way. And if we always read the local copy, without going to the leader, that copy may be out of date.

Let's go down to the level of the replicas. We have the group's three replicas, one of them is the leader. Let's imagine they have x at 10 and also a version of x at a later timestamp. The first value is on all of them, because it's up to date. The other one is missing from one of them, because it hasn't finished propagating yet: as soon as a quorum has replied, the system already considers the write confirmed.

Let's do the example with a read-only at timestamp 12. If we read from the lagging replica, we're going to read the old value when we should read the other one, simply because Paxos hasn't sent it yet. We're going to do, without meaning to, a read of the past, violating linearizability in a system in which we were after the strongest consistency possible.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/replica-desactualizada.svg' | relative_url }}" alt="Three replicas with the latest timestamp that reached them and a read at 12 that goes to the lagging one">
  <figcaption>
    <span class="figura-label">Figure</span>
    a lagging replica: (x, 11) hasn't reached it yet through Paxos, so a read at 12 that goes to that replica reads the old value, (x, 10), even with MVCC
    <span class="figura-ref">notes p. 4 / whiteboard p. 4</span>
  </figcaption>
</figure>

That has to be solved, because we ourselves said it can't happen.

For that Google added a concept called safe time, a mechanism quite similar to how deletes were done in DynamoDB.

It starts from the observation that timestamps are always ascending. Each replica can keep the most recent value of what has reached it: 11 one, 11 another, 10 the third. And safe time consists of waiting: if we want to read at 12, we wait until something larger than 12 arrives, because that guarantees no information from the past is going to reach us.

In the concrete case, the replica has safe time 10: it has everything up to date up to 10. The transaction waits until something greater than 12 arrives. Eventually other writes happen and, for example, a 13 arrives, because another key was updated: (y, 13). The replica now has everything up to 13, and we can read, because by the time that arrived (x, 11) must have arrived too.

Put all together, the mechanism adds a wait until the replica is updated. If a transaction with a timestamp greater than 12 has reached us, we have the guarantee of having everything before 12.

It's worth repeating from another angle, because it may not be clear on a first reading. First: Paxos guarantees that the timestamps things are stored with are always ascending. A (y, 9) can't show up on a replica that already stored 10 and 11, and not because Paxos rejects it on arrival: that write isn't even proposed. The timestamps of the writes are assigned by the group's leader, and it always assigns them increasing, even when leadership passes from one replica to another. The timestamps of what gets written always have to be a monotonically increasing function.

Second, the consequence. If on this replica the largest timestamp is 10, it's probably out of date and missing things. But if I find any other key with timestamp 20, for example, it means Paxos has already sent the log that contains the 20 and, with it, everything before. It's a guarantee Paxos gives at the replication level.

{: .nota }
> The paper defines safe time in its section 4.1.3 as the minimum of two components. The one explained here is the Paxos one, which is the timestamp of the highest-applied write; the other one belongs to the transaction manager and has to do with transactions that have already gone through the prepare and haven't committed yet, because a transaction in that state keeps safe time from advancing. The condition for serving a read is that its timestamp be less than or equal to the safe time.

The read waits, then, for anything with a number greater than the one we want to read to arrive, because that guarantees everything in between is already there, including the most up-to-date value. It means introducing an additional wait: if what we want to read doesn't have a value larger than that timestamp yet, we wait for one to arrive, and that guarantees the replica is up to date. It takes some careful thought, but said in the most direct way: the read isn't resolved until something greater than 12 comes in, from any key, and at that moment it works.

Normally there's no need to wait long, because writes arrive constantly and the replicas update quickly. In the typical case the wait is short.

But there's a detail that leads us to the next topic. If a machine generates the timestamp wrong and instead of 12 puts, say, 400, that transaction waits a very long time until the log advances: it has a clock in the future, while everyone knows we're around 10, 11 or 12. (The small numbers are for illustration; real timestamps have a great many digits.) In theory the read is left hanging until the data arrives.

That's why a great effort goes into keeping the clocks of all the machines as synchronized as possible, and it's one of Google's innovations. If there are differences, they're in milliseconds. That makes safe time—waiting for some transaction with a timestamp greater than the read's—cheap: you wait a few milliseconds, not a minute, which would point to badly unsynchronized clocks.

---
