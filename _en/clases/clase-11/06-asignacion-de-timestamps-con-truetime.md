---
title: "6. Assigning timestamps with TrueTime"
parent: "Lecture 11 — Spanner"
nav_order: 6
traducido_de: cf4fa9e
---

# 6. Assigning timestamps with TrueTime
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## The timestamp of reads

With TrueTime we reach the question pending since the beginning: how linearizability is achieved. We have the interval and the primitives; what's left is to see how to use them.

Let's start with a hypothetical case with absolute time. It's precisely what we won't be able to do, but it's worth drawing because it's the reference. We have a transaction one, a write, and in the future a transaction two, a read: one writes x = 1, the other reads x.

Where do the timestamps go? The write timestamp goes at the commit of the write, and the read timestamp goes at the start of the read. It's quite logical: the write's timestamp has to be set once everything has been stored, because that's the moment those values were written. On a local computer, with a single source of time, or in an ordinary database, that's how it works.

Let's put numbers on it. The write has timestamp 10, defined at the commit; the read, which happened afterward, has 11. You just ask the local clock, and it works: the read sees the values stored with timestamp 10. The timestamp of the stored version and that of the read line up, and everything's fine.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/caso-con-tiempo-absoluto.svg' | relative_url }}" alt="Write with timestamp 10 and read with timestamp 11, with absolute time">
  <figcaption>
    <span class="figura-label">Figure</span>
    the ideal case, with an exact clock: the write takes its timestamp when it commits, 10, and the read when it starts, 11, so it sees it
    <span class="figura-ref">notes p. 6 / whiteboard p. 7</span>
  </figcaption>
</figure>

The problem is that we can't get those values: we get intervals, and we have to see how an interval maps onto the transaction, which isn't trivial.

Here there's an easy confusion to fall into. TrueTime gives us intervals, but for MVCC we're not going to store intervals: each value is stored with a precise time, a single one, and each read also carries a precise time. Given an interval, we have to choose a particular timestamp based on the earliest and the latest. It's easier to see for a read, so let's start there.

Let's do it the opposite of the natural way: suppose we've already solved the write, that we wrote x at 10, and now we define the read's.

The difference with the hypothetical case is that it doesn't return 11, but the TrueTime interval. On a timeline: the real time is at 11, and what it returned is 9 and 12.

The earliest is guaranteed to be in the past of the real time, and the latest guaranteed to be in the future. In this example the real time is 11, but that 11—what we would have gotten with absolute time—we can't know. We do know the 9 and the 12.

We're not going to pick a random value in the middle: we have to choose the earliest or the latest as the transaction's time.

The easy case is the first. If we chose the earliest, if we said the read happened at 9, the problem is clear. The write is at 10, and even though in real time the read happened afterward, we wouldn't see that write we put before. That value hides transaction one from us, basically because 9 is less than 10. And we want to see that write that happened at 10.

The solution is the one you'd guess following the reasoning: choose the latest, always a value guaranteed to be in the future. With a read timestamp guaranteed to be from the future, we'll be able to see the earlier things.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/lectura-en-el-latest.svg' | relative_url }}" alt="The read takes the latest of its TrueTime interval">
  <figcaption>
    <span class="figura-label">Figure</span>
    with TrueTime the read doesn't get the real 11 but an interval, [9, 12]: with 9 it wouldn't see the write at 10, so it always takes the latest, 12
    <span class="figura-ref">notes p. 6 / whiteboard p. 7</span>
  </figcaption>
</figure>

Paying very close attention, some problems show up—safe time also comes into play, and other complicated things—but for now let's go with the easy case of one write and one read.

The rule ends up like this: for the read we always choose `TT.now().latest`. And for reads that, basically, works.

## The timestamp of writes: start rule and commit wait

For writes the matter is harder, and it's the last topic: how to define the timestamp of the read-write ones.

Let's make the same drawing: T1 writes X and a later T2 reads X. Suppose that at the commit we do what worked for the read: we ask for a TrueTime interval, which gives 9 and 12.

What's the problem? The read did the same: it got 10 and 11, and takes 11. We have the same problem as before, but the other way around: if we choose the latest for the write, which happened earlier, we gave it a time from the future—12—and we hid it. The read can't see it.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/escritura-en-el-latest.svg' | relative_url }}" alt="The write takes the latest, 12, and the read at 11 doesn't see it">
  <figcaption>
    <span class="figura-label">Figure</span>
    if the write also took the latest, it would land at 12, in the future, and the later read, at 11, wouldn't see it
    <span class="figura-ref">notes p. 7 / whiteboard p. 8</span>
  </figcaption>
</figure>

The obvious alternative is the timestamp from the past, 9. It's more subtle, but that can't be done either: giving a timestamp from the past to a write that happens now is risking rewriting the past. As Back to the Future teaches, rewriting the past isn't a good idea, and in Spanner it isn't either.

The easiest case to see is the snapshot read, in which you choose at which timestamp in the past to read. If before the write we do a snapshot read at 10, we don't see that write that hasn't happened yet. Then the write happens, with a timestamp from the past, and if we do a snapshot read at 10 again, it gives us a different value for the same data item. The three moves: we read at 10, we write with a timestamp earlier than 10, and we read at 10 again. That's clearly inconsistent: the same read of the past gave two different values.

Because of that case, and because of some other subtleties, we can't choose values from the past: it's going to have to be a value from the future. That's the easiest case for understanding why it can't be done, but the problem of the latest hiding the write has to be solved anyway.

Google designed two rules that create an artificial delay. There are two, they're in the paper and that's what they're called.

The first is the start rule. It shouldn't be confused with the start of the transaction, something that confuses quite a lot when reading the paper: it's the start of the commit phase. It consists of taking `TT.now().latest` at the moment the commit request reaches the coordinator. That value is the transaction's timestamp.

{: .nota }
> The paper adds one more condition on that timestamp, in its section 4.2.1: it also has to be greater than any that leader has assigned to earlier transactions, to preserve the monotonicity that makes safe time work.

The second part is the delay, which is called commit wait: waiting until the chosen timestamp is `after now`. Said like that it's confusing, so it has to be drawn.

We have what would have been the ordinary transaction. The commit request reaches the coordinator, and there we apply the start rule: we get the current TrueTime. Let's say the real time is 10 and TrueTime gives us 9 and 12. Then the prepare runs, and at some point everyone confirms it. Normally that's where we'd do the commit everywhere.

But first we have to wait: that's the commit wait. It consists of asking for the current time over and over until it returns, for example, 13 and 18. The 18 doesn't matter to us at all. Let's imagine that in real time that happened at 15; remember that real times aren't accessible.

When that happens, we have the guarantee we were looking for. The transaction's value is 12: the write stays *at* 12, the same 12 we took with the start rule. Waiting—asking for `now` several times until the new interval starts ahead of 12—guarantees that 12 is already in the past.

And what do we do once we have that guarantee, that the transaction's timestamp is in the past? Two things at the same time. On one hand we send the commit to all the participants, so they make the value visible. On the other, something we'd been putting off: the reply to the client, whom we had never replied to. Officially the commit happened only at that point: the client saw it at that moment and not before.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/two-phase-commit-con-commit-wait.svg' | relative_url }}" alt="Two-phase commit with the start rule and the commit wait at the coordinator">
  <figcaption>
    <span class="figura-label">Figure</span>
    the two rules inside two-phase commit: when the commit arrives, the start rule sets that s be at least 12; with everyone prepared, the coordinator picks s = 12 and waits, while it logs the commit in Paxos, until 12 is in the past; only then does it notify everyone and reply to the client
    <span class="figura-ref">added to the notes; not on the whiteboard</span>
  </figcaption>
</figure>

If the client sent a read before that, anything can happen: it may or may not see it, because the intervals overlap.

The interesting one is the later read. Suppose the client sends the read after receiving the reply. It gets a somewhat smaller interval—we do it this way on purpose, to emphasize that the 18 from before was of no use at all—of 14 and 17.

The rule for reads was the easy one: take the latest. The read happens at 17, which is greater than 12, so it sees the write. And nothing ended up out of order: the commit was acknowledged when 12 was already in the past for everyone, and the read came afterward.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/commit-wait.svg' | relative_url }}" alt="Commit wait: the write waits until its timestamp is in the past">
  <figcaption>
    <span class="figura-label">Figure</span>
    the commit wait in real time: at 10 the start rule sets that the timestamp be at least 12; with all OK, 12 is picked and it waits until 15, when TrueTime gives [13, 18] and 12 has already passed; only then is the commit done and the reply sent, and a later read, at 17, sees the write
    <span class="figura-ref">notes p. 7 / whiteboard p. 8</span>
  </figcaption>
</figure>

This whole part is confusing, because neither the real time nor the times the system keeps generating are known; but by studying the two rules, start rule and commit wait, you understand how it works. It's the hard part of the lecture.

## Guarantees and costs

What did we achieve? Very fast reads, because they have no locks. And strongly consistent: snapshot isolation and linearizable. Far more of a guarantee than DynamoDB's.

There are things in the paper we didn't see that put numbers on this. Table three compares the speed of writes with that of reads. The read-only transaction and the snapshot read are on the order of 1 millisecond, against 14 for the write. And throughput is much higher, in a way that says something about the design: adding replicas pushes the two figures in opposite directions. With one replica the system does about 4,100 writes per second and 13,500 reads (snapshot reads); with five, 2,800 writes and 50,000 reads. The replicas that cost the write throughput multiply the read's by almost four, because a read is resolved against any of them and a write has to go through all of them. Table six says the same thing: very fast for reads, and pretty good but slow for writes.

This comes with two costs, and both are waits: sometimes you have to wait for safe time, on the read-only side, and sometimes for the commit wait, on the write side. It's the cost of using clocks to synchronize: those waits can't be avoided, but TrueTime minimizes them.

{: .nota }
> The paper lets us put a number on this cost. The expected commit wait is at least twice the interval's average uncertainty, which in production is around 4 milliseconds—the paper points out that it almost always overlaps with the Paxos communication, so a good part of it is paid anyway. In the paper's measurements, commit wait comes out at about 5 milliseconds. Table three shows it in a single line: with one replica and commit wait disabled, a write takes 9.4 milliseconds; with commit wait on, 14.4. The 5 milliseconds of difference are exactly what the rule costs.

Only now can the argument about atomic clocks be closed, because only now can you see why they were needed. Using ordinary wall clocks you could achieve the same thing. You'd have to use intervals, yes, but larger ones, with a larger uncertainty, and that would delay the wait a lot more. The larger the interval—in the commit wait drawing you can see it very well—the more you have to wait, and the more latency the whole write has. That's why they used clocks with very small variance that are also updated every 30 seconds.

To conclude, it's a very unusual example of distributed transactions, and something that wasn't explained in the first drawing is that they're globally distributed. DynamoDB now has global tables, but all its Paxos was between data centers in the same region. In Spanner the data centers are all over the world, very far from each other. And that doesn't affect the read, the common case, which is resolved in the local data center without coordinating with another. Writes do take time, because they're distributed all over the world.

Having achieved transactions with two-phase commit that work well, more or less fast, in a globally distributed system, is an accomplishment. That's why whoever reads the paper is going to find it complicated: achieving all this isn't easy.
