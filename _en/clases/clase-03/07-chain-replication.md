---
title: "7. Chain replication"
parent: "Lecture 3 — Replication and sharding"
nav_order: 7
traducido_de: 10b4ea9
---

# 7. Chain replication
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


There's another form of replication that comes from modifying primary-backup until we get something different. It's called **chain replication**, and it isn't that common: people don't talk about it much and there aren't many projects that use it. But the idea is elegant.

## Structure of the chain

Let's think of it with three replicated nodes connected one behind the other, forming a line. We'll call the first one the **head** and the last one the **tail**, and the data is replicated along that line, link by link. It looks like a linked list, with the difference that the links aren't memory cells but machines.

There's a way of thinking about it that connects it with what came before: the head together with the middle node is a primary-backup in miniature, and the middle one together with the tail, another one chained behind it. Although maybe it's simpler to think of it as what its name says: a chain.

The important peculiarity is how writes and reads happen. To write, the client always sends the write to the head. The head replicates it to the middle one, and the middle one to the next. There can be more intermediate nodes; that doesn't change the scheme. And the one that finally replies to the client isn't the head: it's the tail.

There's something striking here: the request is sent to one node and the response comes back from another. That's an unusual situation in distributed systems: if we wanted to implement this with RPCs, in the sense in which we've been using them in the assignment, an ordinary remote procedure call isn't going to work.

How is it solved? We'll leave the fine details out of scope, because each implementation will decide how to do it. But typically the client keeps two connections open, one with the head and another with the tail, and let's assume neither fails. With that double connection, the library we use sends the writes to the head and receives the **acknowledgment** from the tail. Only when it receives that ack is the write confirmed.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/chain-replication.svg' | relative_url }}" alt="The chain of head, middle and tail, with two clients">
  <figcaption>
    <span class="figura-label">Figure</span>
    chain replication: the chain of head, middle and tail; C₀ writes to the head and receives the ack from the tail, and C₁ reads from the tail
    <span class="figura-ref">whiteboard p. 8 / notes p. 5</span>
  </figcaption>
</figure>

What's the benefit? One is obvious by comparison with the previous scheme: in primary-backup the primary had to send the data to all the backups, so each write went out three times through the same network card, which could get saturated. Here the head receives a write, applies it locally and sends it to a single node. Each link sends out a single copy, so the network cost per machine doesn't grow with the length of the chain.

The other benefit isn't surprising, but it's of great importance: this system is strongly consistent. For it to be so, that is, for it to be linearizable, the requirement is to always read from the tail.

The reason lies in the acknowledgment: the write is confirmed and secured only when that ack arrives. If the system, seen as a box, replies with an acknowledgment to a client and is strongly consistent, any later read has to see what that client wrote. Hence the rule: if another client shows up that only wants to read, it has to read from the tail, at least in the basic version of this scheme.

And what if it reads from a node that isn't the tail? It might read something that isn't confirmed yet, that will eventually finish propagating or that maybe never arrives at all. The case that illustrates it: the client sends the read to the head, the head replies with a value, but fails immediately afterward and never gets to send it to the next link. That piece of data was seen only by that client and nobody else is ever going to see it. In fact, the one who had sent the original write is going to get an error, because it's never going to receive the acknowledgment, and will probably do a retry; and yet the second client read a piece of data that has no backing anywhere.

That can't happen reading from the tail: if the data has already gone through the head and through all the intermediate ones, it's replicated on all the nodes, confirmed, committed. Reading from the tail, the client always gets the most up-to-date version. And that didn't happen in the earlier systems: in primary-backup there was no coordination between the primary and the backups, and if the primary failed the whole scheme was compromised. In that sense, this is considerably more fault tolerant.

All of this can be relaxed. If you're willing to tolerate those errors, there are optimizations that let you read from any node; the price is that the client has to assume it might get stale information. What the tail guarantees, and the middle nodes don't, is that the data is already on all the nodes.

None of this is a theoretical exercise: several companies use it internally, in particular to implement log systems, which have to respect order. The virtue of the scheme is that uncommon combination: it's unusual, but it's very easy to understand.

## Handling failures

The failures of this scheme are several and all of them are interesting. To analyze them one at a time we need a provisional assumption: that there's someone outside the chain who detects the failure and reconfigures the system. How they're detected is a problem in itself, and we're going to analyze it shortly.

The first case is that the head fails. The resolution is the predictable one: we take the node that came after it and promote it to new head. Then there's one more step, which isn't optional: notifying the clients and reconfiguring them, because each one had an open connection with the old head and now has to open it against another machine.

The interesting thing is to ask whether information was lost in that jump. It wasn't, and it's worth going through the scenarios. One is the one we already used: the client sent a piece of data to the head and the head failed before replicating it to the next one. It isn't really a problem, because if it failed before replicating, the client could never have received the acknowledgment: it's going to assume its write was a fail-stop and it's going to retry.

The other scenario is that the head wrote it locally and also managed to replicate it to the second node. Then the second one is going to send it to the third and the third is going to reply. Even though the first one failed, nothing was left inconsistent: the data ended up replicated on the other two, the head is now the second node, the tail is still the same and the client finds out who the new head is. It's elegant: no information is invented or lost.

From all this comes a general guarantee worth keeping in mind: if the client receives the acknowledgment, the data is replicated in several places—except in the extreme case where there are only two nodes and one fails—which means that at least someone has it saved on disk.

The second case is the reverse: the tail fails. The way out is so intuitive it barely needs stating: the middle node becomes the new tail. And again there's a third step, reconfiguring the clients.

Similar problems can come up here. If the system replied to us before the tail failed, we have the guarantee that the data is replicated on the other two nodes. The less favorable case is the other one: if the data is on the first two and then the tail fails, we might end up with a duplicate, and it has to be removed. If the client never received the ack it's going to retry, and at most a piece of data gets duplicated; but we didn't lose information.

The third case is that a node in the middle fails. With three nodes the arrangement is forced, but the same thing could happen at any internal position of a longer chain. The obvious thing is to route around it: the chain is reconfigured to skip it.

But there's an additional precaution. All the operations the head had been sending have to have reached the tail, and that isn't guaranteed. So before that reconfiguration—or immediately after—the head has to ask the tail for its version, to know how far it got, and if it's missing operations the head has to resend them. That's more complex than it looks, because the head can't send the operation and forget about it: it has to keep some in case it has to resend them to another node, that is, it has to keep a small log in memory. If there's a hard case, it's this one.

The flow of information is actually richer than we'd been assuming: the nodes can communicate with each other constantly and check each other's progress. A variation used in practice does exactly that: the write goes down from the head to the middle one and from the middle one to the tail, and the tail replies twice, once to the client and once to the head, letting it know the operation reached the end. That notice propagates and allows some cleanup to be done.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/fallas-de-la-cadena.svg' | relative_url }}" alt="The three failure cases of the chain">
  <figcaption>
    <span class="figura-label">Figure</span>
    the failures of the chain: if the head fails, the second node is promoted; if the tail fails, the middle one becomes the tail; if the middle one fails, it's skipped and the head asks the tail for its version to resend whatever is missing
    <span class="figura-ref">whiteboard p. 8 / notes p. 5</span>
  </figcaption>
</figure>

## Adding nodes

There's one case we haven't analyzed: how a node is added. If we have two or three nodes forming the chain and want to add one more, the simplest way is to add it at the end, behind the current tail, so that the chain grows at the end and the new node is the new tail.

The thing is that a newly added node has nothing and has to catch up. A reasonable strategy is to first send it a snapshot—an image with all the state as it is at a given moment—and then the log, that is, the operations that happened since that moment. We keep sending it log until it reaches the same version—say 10—as the node before it, and only then is the system reconfigured so that it starts replying with the acks to the client. Not before, because it would have nothing to back that confirmation with.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/agregar-un-nodo.svg' | relative_url }}" alt="A new node at the end of the chain">
  <figcaption>
    <span class="figura-label">Figure</span>
    adding a node: the new tail first receives a snapshot and then the log, until it reaches the version of the current tail, v = 10; only then does it give the ack to the client
    <span class="figura-ref">whiteboard p. 9 / notes p. 6</span>
  </figcaption>
</figure>

Analyzed in detail, however, this is much more complex. Stated in one line it seems simple: you send it the files, then the log, then you reconfigure. But these are the hard subtleties of distributed systems: everything has to be coordinated so that no data is lost or duplicated in the process.

This case matters as much as the three before it, and the reason lies in them: in each one a node failed and we were left with one fewer, going from three to two, a single node away from having no fault tolerance left. So after each failure we have to add one, and the typical way is exactly this.

And yet there's something we've assumed so far doesn't exist, and it's not minor at all. Because read this way, the whole algorithm seems excellent: it would seem we solved replication in such a clean way that everything before would have been unnecessary. That's not the case. The problem here is detecting the failures.

---
