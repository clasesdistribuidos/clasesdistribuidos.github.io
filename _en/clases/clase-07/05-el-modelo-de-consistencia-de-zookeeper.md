---
title: "5. ZooKeeper's consistency model"
parent: "Lecture 7 — Linearizability and ZooKeeper"
nav_order: 5
traducido_de: 9ee61c5
---

# 5. ZooKeeper's consistency model
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Consistency guarantees

Giving up linearizability can't mean being left without any restriction at all: there has to be some. ZooKeeper's model is a combination of strong consistency and non-strong consistency, which makes it harder to reason about and to implement, but that's exactly what gives more performance. It's much simpler to know that a system is just eventually consistent—that sometimes we'll read stale data and sometimes we won't, like DynamoDB—and much, much simpler to know that it's linearizable. Here we have to reason more carefully about whether what we build is going to work.

The paper sets out two consistency requirements. The first is linearizable writes, with a clarification worth noting without dwelling on it too much: the linearizability they use isn't exactly Herlihy and Wing's, and that's why they call it *A-linearizability*, asynchronous linearizability. There's just one difference: in the original definition a client can have only one outstanding operation at a time, because it's a thread, and here it's allowed to have several. The same idea as always, with clients allowed to pipeline their writes.

That writes are linearizable means two things. The first, the obvious one, is that all replicas receive them in the same order: they all go through the leader, and since it's the same order for everyone, implicitly we can have distributed state machine replication.

Both terms, this one and the next, have confusing names. "Linearizable write" is hard to conceptualize, because it's hard to appreciate the linearizability of a system if you only write and never read: all the examples we saw were based on writing and reading and judging whether the order made sense.

The second condition they offer is that they allow *optimistic locking*. The intuition behind the name points to the following: don't lock, read a value and, when writing, check that it's still the same. We're going to see it in detail later on, but concretely it's a conditional write: you write something with a condition, and if it holds, it's accepted. That enables a form of locking that's used mainly in DynamoDB when working with transactions; and here too, with those version numbers that showed up in the API.

What matters is that it accepts the write if the value was equal to a given value, and so it's equivalent to a read and a write at the same time. That's why it makes more sense to conceptualize it there, because the order already matters: it's linearizable because it's equivalent to reading and writing contiguously.

Let's move on to the second requirement, simpler and perhaps more interesting: *FIFO client order*, another not very transparent name from the paper. It's worth thinking of it as two properties, stated from the client's perspective. If it isn't clear now, it'll probably become clear when we see the implementation.

They're called *read your writes* and *monotonic reads*. The ZooKeeper paper doesn't mention this, but it's worth knowing that those two terms, and two more, come from an earlier paper, about a database called Bayou: a 1994 paper by Terry and several coauthors.

*Read your writes* states that if we write something and then read, we necessarily have to read what we wrote. Unless another client wrote that same value in the meantime, and in that case we're going to read something different, but with the guarantee that it was written after ours. Put the other way around: if we write `x = 1` and then read, it can never happen that we get an earlier value. In a system that's just eventually consistent that was possible: in fact, the lecture began with that example. ZooKeeper's position is: it isn't linearizable, but it isn't completely without guarantees either. We're always going to be able to read what we wrote.

And here comes the exception, spelled out. If another client somewhere else reads the same value, that one can get the earlier value. That's legal: *read your writes* is defined entirely from the client's perspective, so that other client's read is inconsistent and it's allowed.

The other property, *monotonic reads*, essentially says that you can't read information from the past. Let's imagine that the client that read the earlier value reads again and now does get the new one: that's correct, that's what eventual consistency is for. What this property adds is that if it reads once more, it has to get the new value again, not the earlier one. It can't happen that sometimes it answers with data from the past and sometimes with up-to-date data: if we already read a value, what we read now has to be at least as up to date.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/garantias-de-zookeeper.svg' | relative_url }}" alt="History with read your writes, a non-linearizable read and monotonic reads">
  <figcaption>
    <span class="figura-label">Figure</span>
    ZooKeeper's guarantees in a history: C₁ reads what it wrote (read your writes); C₂ reads Rx0, an old value, which isn't linearizable, but afterward it never goes back (monotonic reads)
    <span class="figura-ref">notes p. 5, fig. 1</span>
  </figcaption>
</figure>

And there's something easy to overlook: that value may not be the most up to date in the system. It can happen that in the meantime someone wrote `x = 2` and that we keep reading `x = 1`, and that's perfectly legal. What matters is that it isn't zero, because that's the other condition. And that's all: in the history we drew there's nothing illegal.

---

## The client's zxid

How all this is achieved is easier to understand from the implementation, and it's enough to draw just one of the machines. In the upper part it has its tree of nodes—what's on top isn't relevant for now—and underneath, the log of operations. Off to the side, a client, which is going to send us a `Wx1`. Let's mark that operation with a colored box in the log, to keep it in mind later.

The write arrives, gets passed down to the lower layer, is appended to the log, and from there it's sent to the followers just as before. The followers respond, the confirmation goes up to the upper layer, and the machine answers the client. But it answers with something important, and it's worth highlighting because it's the center of everything that follows: a confirmation that the operation was carried out—its form doesn't matter—and, above all, a **zxid**.

That zxid is the position in the log at which that operation got committed. Nothing more than that.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/escritura-y-su-zxid.svg' | relative_url }}" alt="A write reaching ZooKeeper and the zxid it returns">
  <figcaption>
    <span class="figura-label">Figure</span>
    the write and its zxid: Wx1 goes into the log at position 100, and that position comes back in the response as the zxid
    <span class="figura-ref">notes p. 5, fig. 2</span>
  </figcaption>
</figure>

That number, in the Raft we've been implementing, was completely internal: the log index, which was exchanged between nodes to sync up and restore state, and nobody saw it from outside. Here, on the other hand, it becomes visible to clients. And the client is going to hold on to it: it keeps it in memory, recording `zxid = 100`, for example.

The mechanism is in what follows. Let's draw a second log next to the first one, a follower's. The first one necessarily had to be the leader's, because that's the only place writes happen. The follower's is out of date: it's missing the entry that was just written.

And what the client wants now is to read what it just wrote. By the previous guarantee, we have to get up-to-date information, and this follower isn't up to date. So, when it sends it the read, it's not going to send just "I want to read `x`," but that plus the last zxid it saw. Put another way: I want to read from someone who has at least up to that position.

The follower doesn't have that zxid. The paper doesn't specify what to do, but let's suppose it blocks until it's caught up. Eventually the leader is going to send it that information, the follower is going to append it to its log, commit it, apply it to the upper layer, and only then is it going to answer `Rx1`.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/lectura-con-zxid.svg' | relative_url }}" alt="A read with a zxid against a lagging follower">
  <figcaption>
    <span class="figura-label">Figure</span>
    the read with a zxid: C₁ sends the zxid of its last write; the follower is missing entry 100, so it waits for the leader to send it, and only then answers
    <span class="figura-ref">notes p. 5, fig. 3</span>
  </figcaption>
</figure>

Generalizing: there's a waiting mechanism, or a synchronization mechanism, inside the followers, and it relies on what the client sends them. The follower has to be at least as up to date as that. It can be more so, naturally: the client may have kept an old zxid.

It isn't clear either—the paper doesn't specify it—what gets sent back. Probably, if the follower ended up more up to date, it also sends it the new zxid, although that isn't so necessary because nothing was written in a read: maybe just so the client is as up to date as possible.

And if the client has to switch followers, the situation repeats itself. Clients usually stay attached to one, for another reason we'll see later on. But if it has to read from another one and that one is out of date, the paper (§4.4) says what happens: on connecting, the new server compares the client's last zxid against its own, and if the client has a more recent view, it doesn't reestablish the session until it has caught up. The follower waits, then, and the client with it. The check happens when the session with a server is established, not on every read. And the client can also disconnect and try a different one, with the guarantee of finding one that's up to date enough: a client only gets to see changes that have already been replicated on a majority, so some machine in that majority has them.

But what matters is this: all the conditions—mainly the one about FIFO client order—are met simply by making the log index not an obscure piece of data, internal to the algorithm, but something visible to the client from outside. It's a clever solution, and it's an important variation on what we've been seeing in Raft.

---
