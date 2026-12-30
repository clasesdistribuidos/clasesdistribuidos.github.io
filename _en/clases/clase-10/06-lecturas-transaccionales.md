---
title: "6. Transactional reads"
parent: "Lecture 10 — Distributed transactions"
nav_order: 6
traducido_de: ea01b7c
---

# 6. Transactional reads
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Snapshot read

Everything so far was for writes. For transactional reads there are also things to do, and we'll finish there. A transactional read is the snapshot read problem, a topic we're going to see a lot more of in Spanner.

Let's take the thread of all the transactions: one, two, and so on. Between one transaction and the next there's a dividing line drawn, and those lines are what's interesting. It's like a state machine—not even a distributed one—in which the database goes from one snapshot to another according to the transactions that arrive. And since the transactions are serializable, that is, as if they had happened one after the other, conceptually you can identify those in-between places and read the state of the system exactly there. That's a snapshot read: reading all the values as they were at that point.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/snapshot-entre-transacciones.svg' | relative_url }}" alt="The snapshot read between two transactions">
  <figcaption>
    <span class="figura-label">Figure</span>
    the snapshot read: it falls on the line between two transactions, not inside one, and reads the state TS₁ left before TS₂
    <span class="figura-ref">notes p. 8 / whiteboard p. 9</span>
  </figcaption>
</figure>

What a snapshot read is **not** is easier to think about, and it looks like the first example of the lecture. Two transactions, the first with timestamp TS₁ and the second with TS₂. The first one leaves `x = 1` and `y = 1`; the second, `x = 2` and `y = 2`. We send a `get x` and a `get y`. If it isn't sent as a snapshot read or a transactional read—which amount to the same thing—we can get one read from each side: the `get x` before the second transaction and the `get y` after. The first gives 1 and the second gives 2.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/lectura-que-no-es-snapshot.svg' | relative_url }}" alt="Two reads that fall in different transactions">
  <figcaption>
    <span class="figura-label">Figure</span>
    the read that isn't a snapshot: the get of x falls before TS₂ and the one of y after, so it reads x = 1 and y = 2, a state that never existed
    <span class="figura-ref">notes p. 8 / whiteboard p. 9</span>
  </figcaption>
</figure>

And that snapshot never existed. The state with x and y at 1 existed, and the state with x and y at 2, but the one we put together with those two reads never existed. With loose reads, then, it doesn't work. We want transactions for reads too, precisely to avoid this.

## Timestamp ordering for reads

Bernstein's timestamp ordering keeps working the same way. Let's go back to the table: key, value and timestamp. We have `x` with value 2 and its timestamp.

The key is that the read transaction also has to be given a timestamp. In principle we're not going to store it anywhere, but the transaction has to have it. We send a `get x` with timestamp 9, for example, the one the transaction coordinator assigned us; since it's a read, that value is sent to the table.

The system infers that this 9 is older than the item's write timestamp. If we executed the read we wouldn't read the value from that moment but a newer one, so it rejects it. The client has to send it again, hoping that all the values are older than its timestamp.

More formally: the read's timestamp has to be greater than the item's timestamp. There's the question of whether it could be equal, and what the paper says would have to be checked; but if that condition holds the mechanism works. That guarantees that, if everyone says yes, we read the up-to-date value from all the participants.

## The item's read timestamp

There's a subtler case: what happens if a value is read and then an older write transaction arrives. It's somewhat harder to understand than the previous one, but not that much.

We have `x` with value 2 and timestamp 10. A read came: a `get` of `x` with timestamp 12. There's no conflict: we replied OK. Then a write arrives, a `put` of `x` with any value, but with an older timestamp: 11.

This is the fine part. If we already answered a read with timestamp 12 transactionally, and a write older than that read comes along, the write should be rejected: we have to reject writes that, if everything had been serialized, would break the order. It makes sense: if we draw the transactions in order, we had a read at one point, and a transaction arrives that modifies the value read and that sits before our read, there's an inconsistency with the rule we imposed on ourselves: the timestamp defines the order in which the transactions theoretically executed.

That write has to be rejected, but with the data we have we can't: the row's 10 is smaller than the 11 they send us, so the check we had would accept it.

How is it solved? The item is given two timestamps, a write one and a read one, which is unusual. Every time the value is read the read timestamp is updated, so that if a write arrives that would have modified it earlier, we compare against both. If the incoming timestamp is later than both, it's accepted; if either one is newer, it's rejected. And then it works, because 11 is smaller than 12.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/dos-timestamps-del-item.svg' | relative_url }}" alt="An item with a write timestamp and a read timestamp">
  <figcaption>
    <span class="figura-label">Figure</span>
    the item's two timestamps: the get with 12 is accepted and raises the read timestamp to 12; afterward, the put with 11 is rejected because 11 is less than 12
    <span class="figura-ref">notes p. 8 / whiteboard p. 9</span>
  </figcaption>
</figure>

This is perhaps the least intuitive part of the algorithm. Why? Because a read produces a write in the database. The `get`, even though it reads, has to access in write mode to update the read timestamp. And if there are caches or other intermediate layers, this complicates the design quite a bit: it's a read that isn't a read, a covert write.

## Two-phase read

The Amazon engineers point out that they didn't want that. They didn't want all reads to turn into writes, which are generally much more expensive, just because transactions were added. What they did is ingenious, although it can also give false positives: a two-phase read, which is basically reading the same values twice.

Same transactions as before: `x = 1` and `y = 1` on one side and `x = 2` and `y = 2` on the other. In the first phase the client reads everything normally, so it can read one from each side: `get x = 1` and `get y = 2`. That's the case to reject, because it read half of one state and half of the other. How do they detect it? That was phase one; now it reads everything again, `get x` and `get y` once more, and gets 2 and 2. It compares both reads, they came out different, so it failed: it wasn't a snapshot read, a transaction got interleaved, the operation fails and the client retries.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/two-phase-read.svg' | relative_url }}" alt="The two phases of the two-phase read">
  <figcaption>
    <span class="figura-label">Figure</span>
    the two-phase read: the commit of TS₂ falls in the middle of phase 1, which reads x = 1 before and y = 2 after; phase 2 reads 2 and 2, the reads don't match and the client retries
    <span class="figura-ref">notes p. 9 / whiteboard p. 10</span>
  </figcaption>
</figure>

An implementation detail: according to the paper, it doesn't compare the values directly but each item's position in the log, its *log sequence number* (LSN). DynamoDB's replication groups have an internal log, like Raft's, although what they run is multi-Paxos. Each value written is associated with a position in the log; if the positions are equal, the item didn't change; if they're different, it changed. It also checks that no item has a prepared transaction on it. It doesn't compare the item directly because, if it's large, that would be a costly comparison and a waste, although that doesn't matter that much.

This can give false positives; exactly what that case is remains an open question, we don't have it written down. But that's how they solved it. It's called two-phase read, and what it does is simple: read everything twice and, if it matches, take it as good, as if it had been read transactionally. The price is exactly double the reads, and they chose that over turning every read in the system into a write.

With that we reach the end of the first half of distributed transactions. The paper gives this topic very little attention: it's the read transactional protocol, and it's two paragraphs. The official one, the one that's really correct, would be to use the additional write to guarantee that case.

All of this was also an excuse to present timestamp ordering, which contradicts everything about Lamport clocks: it's another case where real physical time is used for concurrency control. And where was the optimistic part? In the crosses. Each red cross instead of a green check mark meant that whoever does the operation fails and has to retry. Nobody is left waiting, and the system doesn't retry automatically for us. That's where the optimism is: assuming things were going to work, finding out at the end that it failed, and trying again. It's a bet, and like every bet it's paid for when it goes wrong—with a retry on the client side—in exchange for not making anyone wait while it goes well. In Spanner the bet is going to be the opposite.
