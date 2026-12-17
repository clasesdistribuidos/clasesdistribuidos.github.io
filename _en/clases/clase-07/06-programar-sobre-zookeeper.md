---
title: "6. Programming on top of ZooKeeper"
parent: "Lecture 7 — Linearizability and ZooKeeper"
nav_order: 6
traducido_de: 9ee61c5
---

# 6. Programming on top of ZooKeeper
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Configuration service: the `ready` node

The first example in the ZooKeeper paper, and also the first one in the MIT lecture, is a configuration service. We're going to present it somewhat differently from the way they do, because that way it's easier to understand where the problem comes from.

The situation, a hypothetical one, is the following. There's a machine that acts as leader, but not in the sense in which we'd been using the word: it's not the leader of a Raft cluster, but a machine that maintains the system's configuration and stores it in ZooKeeper so that everyone can access it.

To store it, it performs a series of writes: `A` with the value `V1`, then `B` with the value `V2`, and let's suppose that at some point there was a change, so it writes `A` again, this time with `V3`.

What we want to solve is how to do a transactional read: we should be able to read `A = V3` together with `B = V2`, because this, strictly speaking, is a transaction. And the problem is that ZooKeeper doesn't offer transactions: each write is individual and they can't be grouped. This kind of grouping is also called mini-transactions, but the name isn't what matters.

With two clients you can already see what can go wrong. Client one acts as leader and writes the configuration; client two wants to read it. If it does a `read` of `A` and then one of `B`, two things can happen, depending on where the log it reads from is: since it reads from a follower and not from the place where the write happened, it can get stale information. It can perfectly well happen that it sees `A = V1` and `B = V2` and takes that to be the configuration. And that's different from what the writer recorded.

To understand why, we have to draw the ZXID of each write, the index within the log. Let's suppose `A = V1` landed at position 100, `B = V2` at 101 and `A = V3` at 102. The follower client two is reading from is at 101, somewhat behind, so when it reads `A` it sees the value in effect at 101: `V1`, because the `V3` is at 102 and that entry hasn't reached it. And `B` is `V2`, which has also been in effect since 101. Client two reads `A = V1` and `B = V2` and takes that to be the configuration. That's wrong: it's half the old configuration and half the new one.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/servicio-de-configuracion-sin-ready.svg' | relative_url }}" alt="Writer and reader of the configuration, without the ready node">
  <figcaption>
    <span class="figura-label">Figure</span>
    the configuration without ready: the reader reads from a follower that's stuck at 101 and gets A from 100 and B from 101, half old configuration and half new
    <span class="figura-ref">notes p. 6, fig. 1</span>
  </figcaption>
</figure>

What we have to do is read when client one has finished updating everything. And the mechanism they explain is an auxiliary node, `/ready`. The writer, after finishing the three writes, does a `create` of that node, which in principle holds no information: it's simply a synchronization node. And that operation ends up at position 103.

On the reader's side, before reading you have to call `exists`. If the node doesn't exist yet, `exists` doesn't block: it returns `false`. But you don't need a loop that keeps querying it either, because you can ask it for a watch—the primitive that shows up in the next subsection—and the notification tells you when the node appears. It's eventually going to appear, because the writer created it. The paper rests the whole example on that, and adds an argument: notifications are ordered with respect to reads, so a client that is watching the node receives the notification event before it can read the new state. That's why the watch is enough to avoid reading a partially updated configuration.

And when `exists` returns `true` we have a guarantee we didn't have before: we're reading from a place whose ZXID is at least 103. So when we ask that same place for the two reads, we're going to get the latest value of `A`, which is `V3`, and that of `B`, which is `V2`.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/servicio-de-configuracion.svg' | relative_url }}" alt="Writer and reader of the configuration, with the ready node">
  <figcaption>
    <span class="figura-label">Figure</span>
    the configuration with ready: the reader calls exists with a watch, which returns false; when the writer creates /ready at 103 the notification arrives, and only then does it read A and B, both from 103
    <span class="figura-ref">notes p. 6, fig. 1</span>
  </figcaption>
</figure>

What you have to notice is that this node works as a mechanism for synchronizing the logs. The client, when it calls `exists` and waits, isn't going to use the contents of `/ready` at all; it has no interest in the node itself. What it gets by waiting for it is to synchronize the follower's log with what it needs.

Put more precisely: here the configuration is written only once in the system, and we want to read at least from the point where everything has already been written. If we know by definition that `ready` is created when the writer has finished with the whole configuration, we have to start reading at least from there. Waiting for the watch notification, which arrives only once the writer has created the node, makes the ZXID we read from at least 103. It can be higher, but that doesn't matter.

And if it's 103, all the later reads are going to operate on a version of ZooKeeper that already works for us, because each operation with a ZXID establishes a notion of version: each snapshot of the database is associated with one of those ZXIDs. From 103 onward all the information we need is already available, which means we can read `A` and `B`, or `B` and `A`, in whatever order we like.

Maybe it's clearer if you consider what it would be like without that `ready`. Without it, you can read a version of the log as if it ended there: read from a follower that's up to date to those first two positions, keep `A = V1` and `B = V2`, and never find out that the writer later recorded `A = V3`. With the `ready` you know you're at least at the end of what the other one wrote.

The name can be misleading: you might think `ready` is a record that's written to say that the previous values can be read. That's not it. Let's imagine a file system where a file is created: if whoever reads sees that file, they know that everything the other one did before must also be there. It's a common practice in a conventional file system: a system writes many things and at the end creates a sentinel that says the process has finished, and another one checks that it exists and deduces that all the rest does too.

It's best to think of it as an EOF that says the writer is done, and that the other one has to read to know that everything before it is already available. If you think of that kind of structure, the analogy works well, and then you can go over the paper with that idea in mind: ZooKeeper is quite direct in that respect.

---

## Watches

The `ready` mechanism is enough for the case we just laid out, but that case is a special one. If it were a single configuration written only once, the matter would end there. The problem shows up when it has to be updated many times.

A sequence like the following may then have happened. The first thing, if there was an earlier `create`, is a `delete` of the `ready`: to start modifying the configuration you have to remove that mark. Then the writes of `A` and of `B`, and at the end the `create` of the `ready`. Now let's imagine the leader started writing another configuration: it deletes it again to say it's not ready, writes `A` again, `B` again, and does another `create` of the `ready`.

And we have a client that runs `exists`, then reads `A` and then `B`, exactly as before. This is the point where everything can go wrong: when it calls `exists`, depending on where it's reading, it may have seen the node in two different places, the `ready` of the first round or that of the second.

The problematic case is the first. If the `exists` was satisfied by the `ready` of the first round, when it reads `A` it can get `A1`, the value of the first configuration, because the `A2` was written later. And here's where the problem lies: if that follower kept moving forward, the guarantee is that what we read isn't going to be more out of date, but it can perfectly well be more up to date. So in the read of `B` we can get either of the two values, `B1` or `B2`.

And the result is inconsistent, because we read half of one configuration and half of the other. It's the worst possible case, and you can see it by contrasting it with the other two: in the unfavorable case we read `A1` and `B1`, an out-of-date but coherent configuration; in the best one, `A2` and `B2`, the most up-to-date.

This is where watches come in. You pass `watch = true`, and that means that when the state of what we're watching changes—in this case the `ready` node—ZooKeeper, or more precisely the follower we're connected to, is going to notify us. If we created a `ready`, we read it and eventually it was modified, this operation is going to send us a notify in the meantime.

How we handle that notice depends on what we're trying to do. But in this example, when the `ready` is modified—if it existed and was modified, that means someone deleted it—you have to go back to the beginning: a `goto start`, which put that way isn't very elegant, but it's exactly that. We get ready to wait again for the node to exist, and only that way are we going to reach its existence in the second round, and there we read it again. That's what watches are for: finding out when something was modified, so we can update ourselves.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/uso-de-watches.svg' | relative_url }}" alt="Trace of two rounds of writes with a watch on the ready node">
  <figcaption>
    <span class="figura-label">Figure</span>
    watches over two rounds: the reader sees /ready at 100 and reads A from 98; the delete of the second round sends it the notify before it reads B, which would already come from 103, so it aborts and starts over
    <span class="figura-ref">notes p. 6, fig. 2</span>
  </figcaption>
</figure>

---

## Optimistic locking and version checking

Before the last example it's worth coming back to *optimistic locking*, which we announced earlier as a conditional write and put off until we had the pieces we needed. It's simple, and the problem it solves has already come up in other contexts: concurrency, operating systems, practically everywhere. We're going to build a counter, with two machines that want to update it.

The starting question is how you build a counter if you don't have a primitive for it. ZooKeeper doesn't offer one, and that's why the example is useful. Without an atomic increment you have to do a `read` of the counter—let's suppose it returns one—and then a `write` of `C + 1`, abusing the notation a little. The counter ends up at two. That's client one.

And at the same time the other client does exactly the same thing: it reads the same value, does a `write` of `C + 1`, and ZooKeeper accepts it. Two clients incremented it: it should have ended up at three, and it ended up at two.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/contador-sin-version.svg' | relative_url }}" alt="The distributed counter without optimistic locking">
  <figcaption>
    <span class="figura-label">Figure</span>
    the counter without optimistic locking: both clients read 1 and write 2, and an increment is lost
    <span class="figura-ref">notes p. 6, fig. 3</span>
  </figcaption>
</figure>

One way of solving it was the operating system's mutexes: you put in a mutex, that becomes a critical section, and the problem is solved. But none of that exists in a distributed system, and distributed locks are overkill for this case.

What ZooKeeper uses is optimistic locking. The `read` of `C` returns the value and also the version, which is simpler than the name suggests: a number that changes every time a `write` is executed on the data item, so the next one to read it is going to get a different version. Normally it's incremented, but for this example that doesn't even matter.

With that, the write changes: client one sends `C + 1` and also, as a third parameter, the version the `read` gave it. The result is the expected one: the counter ends up at two and the version moves on to the next one. It's the piece that makes everything else work.

What matters is what happens with the other client. In its read it got the value one and the version one, and it's going to do its `write` with that same version. Let's suppose the first one got there earlier. ZooKeeper compares the version the writer expects against the one it actually has—internally it's already the next one—and if they don't match, it returns an error.

That's solved the way it always is in optimistic locking: by retrying. When it reads it again it's going to get the value two and the version two, and at that point it is going to work. Which means all of this should be inside a loop, iterating until it eventually succeeds.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/contador-distribuido.svg' | relative_url }}" alt="The distributed counter with optimistic locking">
  <figcaption>
    <span class="figura-label">Figure</span>
    the counter with optimistic locking: the read also returns the version and the write sends it; C₂'s write arrives with the old version and gets an error, and when it retries with the new one the counter ends up at 3
    <span class="figura-ref">notes p. 6, fig. 3</span>
  </figcaption>
</figure>

That's where the name comes from: it's called optimistic locking because you use it when you expect the operation to go through, when there aren't many concurrent operations and you don't need a pessimistic lock, which would be the mutex kind.

But the simplest way to think about it is the one we already anticipated: this is a conditional write, and it's there in the API we went through. The operations that modify an existing node include the version value: `delete` includes it, and so does `setData`. On the other hand `exists` and the operation that gets the data are reads and don't include it. That version is what lets us implement optimistic locking.

And it's consistent with the condition we laid out at the beginning, that of linearizable writes. There we do a read and a write right away: we read the version and write depending on whether it's correct or not. Since writes are strongly consistent, optimistic locking works.

There's one implementation detail left: when the version is checked. Let's suppose we want to write `x = 1` with version `V1`. That request reaches a machine that has the node tree at the top—and the version lives there—and the log at the bottom.

What's the order: is the version checked first and, if it's correct, only then do we send it to the log and replicate it, or the other way around? Here you have to be careful, because it can happen that what's in the tree isn't up to date with respect to the log. Let's suppose that before us an `x = 2` arrived that incremented the version to two. We check against the tree, see that the version is one, conclude that everything is fine—because that `x = 2` hasn't been applied yet—and allow the write. Which is exactly what we wanted to avoid.

You have to do it the other way around: first append to the log what we want to write, that `x = 1` with its version, send it to all the replicas, and only when it comes back check the version, because in that case we do respect the order of the log. That's where the linearizability of writes shows. The check has to go at the end because at that moment we have the guarantee that the version already includes all the earlier changes: if we're the ones applying it, we know that what came before has already been applied. If we check as soon as the request arrives, we don't have that guarantee.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/cuando-se-chequea-la-version.svg' | relative_url }}" alt="The path of a conditional write through the leader">
  <figcaption>
    <span class="figura-label">Figure</span>
    when the version is checked: the conditional write reaches the leader, goes to the log, is replicated and committed, and only when it's applied to the tree is the version compared; the answer can be ok or error
    <span class="figura-ref">notes p. 7, fig. 1</span>
  </figcaption>
</figure>

---

## Distributed locks and leader election

We have the last example left, the most interesting one in the paper: how locks are implemented. There are two kinds and we're going to look at only one, because the other is hard to cover completely and one is enough to understand how a distributed lock is built.

To get there we have to come back to a question that was left pending when we went through the API. We pointed out that node creation was passed the path, the data and some interesting flags. There are two that are exactly the ones we need: ephemeral and sequential.

An ephemeral node isn't tied to ZAB either, or to the way operations are synchronized: the application layer above implements it. When a client connects and creates a node, ZooKeeper is going to keep it for as long as the client keeps the connection open. There's a whole matter involving heartbeats, but the idea is that the client has to send them to the server it connected to, and if they stop arriving, it's considered to have failed and the node is removed. It's a node bound to the client's connection: that's the first piece.

The other is sequential nodes. Incidentally, here you really could have used the flag to implement the counter from a moment ago. When you say the node is sequential, what you pass it isn't the name but a prefix: when the `create` runs, ZooKeeper creates `lock-1`, and if another machine wants to create a node with the same prefix in the same place, it's going to call it `lock-2`. ZooKeeper sets that number, and it can set it because, being a distributed system, it knows how to increment an atomic counter.

So how do we implement a distributed lock? What they propose is the following. There's a directory where anyone who wants to get the lock has to write a file with the same prefix; abbreviating it as `L`, what builds up is `L1`, `L2`, `L3`, `L4`. Let's put ourselves in the position of someone who wants to get the lock, because once we have it we can do whatever we need knowing we're operating exclusively, and then we release it.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/cola-de-locks.svg' | relative_url }}" alt="The nodes lock-1 to lock-4 in a queue, each with a watch on the previous one">
  <figcaption>
    <span class="figura-label">Figure</span>
    the lock queue: the children of /lock, ephemeral and sequential; lock-1 holds the lock, and each of the others puts a watch on the previous one
    <span class="figura-ref">notes p. 7, fig. 2</span>
  </figcaption>
</figure>

The first thing is to go into that directory and create a file with that name, marked as sequential, and ZooKeeper is going to assign us the four in the example. Because what builds up admits a very concrete reading: three also wanted to get the lock, so did two, and one also wanted it and probably got it. A queue of waiting clients builds up. And when we created the file, the operation returned the assigned name, which we're going to need later.

The second step is to list all the participants, to determine who is waiting. For now we have two cases. The favorable one: the directory was empty, we ran the `create`, ZooKeeper assigned us one, we list and ours is the lowest-numbered one. Conceptually we have the lock and can do whatever we need.

The more frequent case is the other one: there are several waiting, and we have to wait for the one immediately before us to change. We're going to put a watch on it, and what we care about is that node being deleted.

And when it disappears it can be for two reasons, which are the heart of the mechanism. One is the favorable case: whoever had it got the lock and released it, and to release it it simply deletes the node. The clients went getting it and releasing it in order, and when the one right in front of us is released the `wait for watch event` returns true. We go back to step two, list the children, check that ours is now the lowest-numbered one—there may be others behind, waiting, but none in front—and with that we've got the lock and we exit.

Less favorable cases can come up: for example, that the machine that had `lock-3` failed, that it suddenly disconnected. And this is where the other flag becomes relevant: since the node is ephemeral, if that machine disconnects the node disappears, and that also triggers the notification. We go back to step two, list, and find that there are still two before us, so we stay waiting again: now we put a watch on `lock-2`. Eventually that one may fail too and the same thing happens, or they may be released in order, and then we do get the lock.

```
Lock
1  n = create(l + "/lock-", EPHEMERAL|SEQUENTIAL)
2  C = getChildren(l, false)
3  if n is lowest znode in C, exit
4  p = znode in C ordered just before n
5  if exists(p, true) wait for watch event
6  goto 2

Unlock
1  delete(n)
```

{: .fs-2 .text-grey-dk-000 }
Lock on top of ZooKeeper, as in the paper: each client creates a sequential znode and waits for the one right before it.

What's worth keeping is that: a waiting queue builds up to get the lock. The concrete code is in the paper, and it's worth reading it with this idea in mind.

Another of the promised questions is still pending, distributed leader election using ZooKeeper. And if we look at it, what we just built is also a leader election: we shouldn't call it a lock, we should call it *leader election*. Whoever gets the lock is conceptually the leader and can carry out the leader's functions. With a single example we solve both problems.

ZooKeeper is also used to store the configuration of other systems, such as the membership of a key-value store: if the membership changes—a node that joins, one that fails—ephemeral nodes and this kind of mechanism come into play there. But you don't have to implement it: you use the version that's already built.

And the comparison is what sums it all up. How was leader election implemented in Raft? In a complicated way, and we know it because we saw it in detail. How do we implement it here? With a few file system primitives, calling them in order: that's all that's left in sight of the three weeks of consensus running underneath.
