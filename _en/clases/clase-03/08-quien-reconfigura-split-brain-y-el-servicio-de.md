---
title: "8. Reconfiguration: split-brain and the configuration service"
parent: "Lecture 3 — Replication and sharding"
nav_order: 8
traducido_de: 0e7ae44
---

# 8. Reconfiguration: split-brain and the configuration service
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


The whole previous section rested on a provisional assumption: that there's someone, outside the chain, who detects the failure and reconfigures the system. It's time to pay off that debt, and for that we need to pin down what we mean by configuration. It's not so much about configuration files as about the basic structure of the system and when it changes: when a node is added, when one is removed, or when we say that this node is the head and that other one the tail. That's called reconfiguration, and it tends to be a problem in itself. The open question can be stated in one line: who reconfigures and who detects the failures. And this is where everything gets complicated, because the conclusion is going to be that it's not trivial for these nodes to detect on their own that another one stopped working.

## Split-brain

If the only problem we had were a single node failing, it wouldn't be so complicated: a node can't communicate with the one after it, it communicates with the one after that and that's enough. The problem is network partitions.

And it's not an unlikely hypothesis: many of these schemes intentionally place the nodes in different data centers, so that if a whole one fails, not everything fails. It's plausible that half the chain is in one data center and the other half in the other, and that at some point the connection is lost. To make it more complicated, let's suppose there are clients on both sides.

Let's put ourselves in the place of the node that's right before the cut. That node can detect that something failed; let's assume the system tries to reconfigure itself autonomously. It's going to try to communicate with the one after it and discover that it doesn't respond; it's going to try with the next one, and that one is down too. And since all of this is a fail-stop, it has no way of telling whether the network failed or those two nodes failed. So it may decide, wrongly, to promote itself to new tail and start operating with the clients on its side, accepting writes and processing them among the nodes it has left.

The same thing, and this is what's serious, can happen on the other side of the cut. The node that was right after it had been receiving heartbeats from the one before, and that's what lets it detect that it stopped receiving them. It's going to try to communicate with the head and the same thing happens to it: it concludes that those two nodes failed, without realizing there's a partition. And it unilaterally starts reconfiguring everything, telling its client that it's now the head and that other one is the tail.

What ends up happening is that this, which conceptually was a single system with a single replicated state, has suddenly turned into two independent systems, and the state starts evolving separately in each one. The operations one of the clients sends never reach the other side, and vice versa. It's a very serious scenario.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/split-brain.svg' | relative_url }}" alt="The chain cut in half by a network partition">
  <figcaption>
    <span class="figura-label">Figure</span>
    split-brain: a network partition cuts the chain between DC1 and DC2, and each half assigns itself the role it's missing and serves its own client; we're left with two independent systems
    <span class="figura-ref">whiteboard p. 9 / notes p. 6</span>
  </figcaption>
</figure>

It's called split-brain, and the metaphor is eloquent: what used to be a single stateful distributed system, by having made wrong decisions, configures itself and splits in two. We're going to come back to it in several lectures, because it's one of the hardest problems to solve, if not impossible. Automatically it can almost never be done: the strategy is to avoid it, and when it happened anyway, the repair is manual. If what was being stored were purchase orders and transfers, that means calling in the lawyers and figuring out whom to give the money back to, because someone may have ended up with a negative balance: they bought in both places at the same time and seemed to have more than they had.

However rudimentary our original version was, the primary with its backups, this can't happen there, and the reason is in the metaphor itself: there's only one brain. If that brain stops working, at worst we'll lose data, but two states evolving in parallel don't appear. And if we had the log outside the system, Kafka doesn't have that problem either, nor do the nodes that consume from it. In other words, split-brain appears when we build something that's in principle very simple, but without defining who reconfigures the system.

## Configuration service

What's the mechanism to avoid it? These chain replication systems are combined with a configuration service. That service keeps monitoring the state of each node and detects when something fails; the new configuration is decided inside that service, and it's the service that communicates it to the others. Nobody promotes themselves on their own.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/servicio-de-configuracion.svg' | relative_url }}" alt="The chain with the configuration service off to the side">
  <figcaption>
    <span class="figura-label">Figure</span>
    the configuration service: it's not on the data path, it keeps the metadata in its own storage and communicates the new configuration to the half that ended up on its side; the other half gives no ack and becomes unavailable
    <span class="figura-ref">whiteboard p. 9 / notes p. 7</span>
  </figcaption>
</figure>

Obviously, for this not to be the chicken-and-egg problem all over again, that service has to withstand partitions. And there are several ways to solve it.

The simplest way is for that side component to be a single machine. It seems too elementary, but it's what Google File System ends up doing: a single machine that serves several functions, and one of its important roles is to decide, when something fails, how the system is reconfigured.

Isn't this a kind of proxy, which when a node fails sends the request to the next one? No, and the distinction matters: write and read requests don't go through the configuration service. What that service has internally is a storage that keeps how each component has to connect with each other component. If it detects that a machine failed, it first saves the current state and then tells all of them how they have to reconfigure. It's much more like a database with metadata than something the data flows through.

In some places we're going to find this called the control plane, as opposed to the data plane, which is where the data is. There's no need to dwell on that too much now, it's terminology; when we see concrete examples it'll be obvious which is which.

The systems used for this have names we're going to look at carefully later. ZooKeeper is used a lot, and so is etcd, which is what Kubernetes uses to store the state of where each piece is. They are, ultimately, storage systems.

Let's go back to the simplified version, the one with the service as a single machine, to see what happens with the partition. Being a single machine, it's going to end up on one side or the other, and what it observes is that all the machines on the other side stopped working. So it reconfigures the half it has available: it tells the client on that side that the head is now this node and the tail that other one. And so the whole network on one side can keep working, and the one on the other side can't.

What happens to the half that was left isolated? It isn't reconfigured. The client on that side sends writes, they reach the end of its half, but nobody sends it the acknowledgment, because the tail doesn't exist on that side and that half can't decide on its own to reconfigure. The result is inelegant: the client keeps doing retries and that half stays inconsistent and non-operational for a while, until the connection is restored and the service tells them how to recover.

But that's the point: split-brain didn't happen. We eliminated a whole half of the system and kept operating with the other one. It seems drastic, and it is, but it tends to be the standard way of avoiding it: when the network splits, one half moves forward and the other becomes unavailable.

The other interesting way is for the configuration service itself to be partition tolerant: instead of a single node with an internal database, it can be implemented with Raft. If we look at that component in detail we'll typically find three or five nodes. Let's take five: if a partition leaves three nodes on one side and two on the other, Raft decides that the half left with the majority continues. That way the service configures itself and tolerates failures—if any of those nodes fails it keeps working—and on top of that those three are enough to later update the state of the other two.

And along the way it becomes clear why those numbers are odd. With five the majority is three, so it survives two crashes; with four the majority is still three, so it survives only one: the fourth machine costs the same and adds no additional tolerance. It's an idea we're going to come across again several times: Raft in the role of configuration service.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/raft-como-servicio-de-configuracion.svg' | relative_url }}" alt="The configuration service with five Raft nodes">
  <figcaption>
    <span class="figura-label">Figure</span>
    Raft as a configuration service: five nodes that a partition leaves three on one side and two on the other; the majority keeps operating
    <span class="figura-ref">whiteboard p. 9 / notes p. 7</span>
  </figcaption>
</figure>

One last point remains: sharding and replication almost always go together. Next lecture we're going to see a system that uses both at once, a distributed file system where files are split into chunks—that's the sharding—and each chunk is replicated in three, four or five places, without that number needing to be odd. It's Google File System, and it avoids split-brain with a centralized coordinator, the simplest form we were talking about.

If we look back, there's a single question underneath all the answers: who decides the order. The external log solves it by letting Kafka decide; primary-backup, by letting the primary decide, unilaterally; the chain, by letting the head decide and the tail confirm. Split-brain is what happens when nobody defined who decides and two halves believe they have that right at the same time. And the configuration service doesn't escape the question: it raises it again one level up, because now someone has to decide who decides. That regress could go on indefinitely, and the interesting thing is that at some point it stops: when a group of nodes manages to agree among themselves without anyone outside arbitrating. That agreement is what we had already named when distilling replication—deciding which is the next operation—and it's the big problem we're going to devote the following lectures to.
