---
title: "1. Motivation for consensus algorithms"
parent: "Lecture 5 — Raft I"
nav_order: 1
traducido_de: 9ee61c5
---

# 1. Motivation for consensus algorithms
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


What comes next continues the line of the previous lectures: storage systems, databases, distributed file systems. Raft is a consensus algorithm and we're going to devote two lectures to it; there were several, but this is the one we're going to study in detail.

The name is a bit misleading. Beyond several machines agreeing on a value, what we want to solve is the problem of the distributed state machine, or state machine replication: that several machines receive the operations in the same order and that the state ends up consistent on all of them. Real systems sometimes implemented Raft directly and sometimes variations: ZooKeeper uses its own, earlier protocol that solves the same problem in a very similar way; DynamoDB internally also uses an algorithm from this family.

## Partial writes in Google File System

The starting point is a question left pending from last lecture, with the Google File System. Google's idea was very good—it helped them make the company big—but the system had serious consistency problems, and it's those problems that justify today's lecture.

A chunk lives replicated on three chunkservers. The client sends a record to the system; that record is written first on the primary, and the primary then tries to write it on the two peers that hold the other copies. It sends it to one and it arrives. When it tries to send it to the other, the connection may fail, the response may never arrive, it can retry as much as it wants and the response still doesn't arrive. What does the Google File System do? It informs the client that the operation failed and delegates the recovery to it.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-05/gfs-append-sin-atomicidad.svg' | relative_url }}" alt="Three replicas of a chunk with an append that fails on one and is retried">
  <figcaption>
    <span class="figura-label">Figure</span>
    the GFS append without atomicity: the first attempt reaches two of the three replicas and leaves a gap in the third; the retry reaches all three, and on the first two the record ends up duplicated
    <span class="figura-ref">notes p. 1 / whiteboard p. 1</span>
  </figcaption>
</figure>

What the client is supposed to do is a retry. And here the first subtlety appears: the retry doesn't do any magic to remove the duplicates. The Google File System doesn't compare the incoming record against the ones it already has written, nor does it keep a memory of which requests it handled before: it applies the operation again, and if the second server responds now, the write completes. That leaves us with two problems.

The first is that we're left with three replicas that aren't really replicas. On one of the machines there's a zone of the chunk where there's no record: it may be empty, it may contain leftover data, but it differs from the others. With that the ideal guarantee goes away, the one of reading anywhere and getting the same information: if things fail, the three chunks can end up inconsistent permanently.

The word worth underlining is permanently. It isn't eventual consistency or any of those modern notions: it's inconsistency, plain and simple. That portion left with the padding keeps a gap permanently. And detecting that it's a gap and not real information falls on the clients that consume the file: they used checksums, or they noticed it when they couldn't read the record in the right format. Once again, the system shifts the responsibility onto the client.

The second problem is what happened on the other two replicas: since it retried, the record ended up written twice. And the solution is also the client's problem, which has to have some mechanism of unique IDs so that whoever consumes the file doesn't count it twice, but instead recognizes that it already saw it.

The natural reaction is to ask whether nobody developed something so this doesn't happen again. And indeed: there are more modern ways of solving it, and the tolerance for this kind of problem is much lower today. Whoever signs up for DynamoDB doesn't get a warning from Amazon that the system is sometimes inconsistent. DynamoDB guarantees that this doesn't happen.

{: .nota }
> The guarantee is that no replicas are left permanently inconsistent. DynamoDB serves eventually consistent reads by default; strong consistency on reads is requested explicitly with `ConsistentRead`.

The name we had given this problem was atomic write, atomic in the distributed sense: the write happens on all the machines or on none. What we want to avoid is it being written on one and not on the other, and things moving forward despite that. The Google File System is a system without atomic write; with Raft that problem doesn't occur, and we're going to see that solving it is extremely laborious. Concretely, Raft is going to give us atomic writes at the level of each individual operation.

A couple of lectures further on another technique is going to appear, for when we want to modify several records at once as if it were a database transaction. There we'll be in the territory of the distributed transaction, with two-phase commit and another set of complications. For now the brick with which we're going to build everything else is this one: atomicity of one operation at a time.

There's a second property that the Google File System doesn't provide either: strong consistency. There, depending on where we read, we may see a write and we may not. The ideal would be that if we send it an operation and it responds affirmatively, the next operation—ours or that of any other client—sees what we wrote. Raft has strong consistency.

"Strong consistency" is a somewhat ambiguous name. The more academic one, the one we're going to use, is linearizability: we write something, the system responds, and when we read we get the same thing we wrote. Its precise definition is the topic of next lecture.

There's a relaxed version that Raft doesn't provide initially, weak or eventual consistency: we write, the system responds that it's fine, we read again and it returns a stale value, even if it eventually gets updated. Raft can be modified for that, but the paper aims at the strong version, the one that guarantees that if it gave us OK, afterwards it's going to respond with what it should.

## Single point of failure and split brain

There's a second problem these algorithms come to solve, and it was present in the two previous examples alike: the famous single point of failure. The MapReduce and Google File System papers call that node the master; coordinator is the name the MIT labs gave it, and that's why the two terms are used interchangeably. They name the same thing. The structure was the same in both systems: a privileged node and many subordinate nodes—chunkservers in one, workers in the other—that turned to it to query the state of the system.

The problem is straightforward: that node was one machine, and if it died, the whole system died. How do you avoid it? By having several instead of one. It's solved with replication.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-05/spf-y-split-brain.svg' | relative_url }}" alt="A privileged node as a single point of failure, and the replication that leads to split brain">
  <figcaption>
    <span class="figura-label">Figure</span>
    the single point of failure: a privileged node, the MapReduce coordinator or the GFS master, on which all the others depend; replicating it so it stops being one opens the door to split brain
    <span class="figura-ref">notes p. 1 / whiteboard p. 1</span>
  </figcaption>
</figure>

Except that here we have a chicken-and-egg problem. That node was single precisely to simplify the problem, to have a place where the state was only one and there was no need to agree with anyone. If we replicate it carelessly, the other situation we had to avoid shows up: split brain.

Split brain is what happens when, in a distributed system with replication, the nodes lose coordination and the system starts behaving as if it were two systems. The state moves forward on both sides and diverges, and afterwards there's no automatic way to unify it—and maybe no reasonable way either. Let's think of a financial system where someone's account has one value in one place and a different one in another. There's no longer any technical way to determine which is the correct balance. That's far more undesirable than losing availability, and that's why the goal of everything that follows is to avoid it at all costs: it's an irreconcilable situation.

The example deserves another look, now on a timing diagram, the drawing convention we already used in the first lecture: time runs from top to bottom, each participant is a vertical line, its lifeline, and each message is an arrow from one line to another; a message that doesn't arrive ends in a cross. A client sends a request to write the value 15. The notation—the same as MIT's—is `Wx15`: a write of the value 15 to the variable x. Then that client tries to write the same thing to the other replica. There are two replicas, S1 and S2, and let's suppose that with them we're trying to naively solve the problem of the central node: implementing a replicated state machine, but by hand.

We write the 15 to one and also to the other. If the other responds affirmatively, the operation completes. The problem is when it doesn't respond. And as we saw in the first lecture, the happy case—ironically—is that that server has died: the disk burned out, the rack lost power. There at most we lost high availability: we keep operating with one server.

But a non-response can be something else: that the network got partitioned. It wasn't the server that failed, but a router, a switch, any network component in between. What does that imply? That maybe we were left with some clients on one side of the network and others on the other—let's think of two data centers. On the other side was client two, who wants to write a different value, say 20, and who is also trying to send its write to the other server, and it fails for that client too.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-05/particion-o-caida.svg' | relative_url }}" alt="Timing diagram of two clients writing on the two sides of a partition">
  <figcaption>
    <span class="figura-label">Figure</span>
    partition or crash: C₁ writes x = 15 to S₁ and C₂ writes x = 20 to S₂, and each one's attempt toward the other server is lost in the partition; the client can't tell whether that server crashed or was left on the other side, and each side ends up with a different value of x
    <span class="figura-ref">notes p. 1 / whiteboard p. 1</span>
  </figcaption>
</figure>

If server two accepts that write, that's where they diverged: that's where split brain happened. The left half thinks x is 15 and the right half thinks it's 20. And we have no way to resolve it: who's right, C1 or C2?

This is exactly where the famous CAP theorem fits in, which at bottom is simple. Once the network is partitioned you have to choose one of the two halves, and the one we didn't choose has two possible fates: either it returns stale information, which is being inconsistent, or it simply stops responding, which is not being available. And there's something the discarded half isn't going to be able to do in any case: accept writes. That impossibility isn't imposed by the theorem: it comes from having chosen to preserve consistency, which is the branch Raft is going to take. A system that favored availability could let both halves keep accepting writes and reconcile them later—and that's precisely the divergence we want to avoid.

There are several ways of avoiding split brain, and all of them first stumble on an additional problem: S2 can't communicate with S1 to ask whether it's alive, for exactly the same reason the client couldn't write to it. At most it realizes that S1 isn't available, and S1 sees exactly the same about S2: a symmetric blindness. So the problem we're going to solve today, the one called leader election, is this: how those two halves decide, each one unilaterally and without being able to talk to the other, which one is going to keep receiving the writes and which one is going to stop responding or respond with old information.

## Failure model

These algorithms don't tolerate just any failure. The ones we care about are the two indistinguishable situations we just looked at: the machine that died and the network that got cut. They're called fail-stop failures. We don't know which one occurred—we have no way of knowing—but we know the node stopped responding, and that's what we have to work with. The question, then, is how to tolerate fail-stop failures. It's a subtlety, and it's of the utmost importance.

The other failures that can exist are Byzantine failures, a sophisticated name for something concrete: a machine compromised by an attacker, which responds with arbitrary values; although in the common case it's a machine we ourselves implemented badly, with a bug that makes it respond incorrectly.

Raft assumes that whoever programs it programs it well, that the machine responds with what it has to respond. If a machine doesn't follow the protocol correctly, everything breaks.

For that very reason this doesn't work for distributed consensus systems where the parties don't trust each other. The example is Bitcoin, which we're going to see later on: there Raft is no use. If we don't have control of the machines, we can't implement this.

---
