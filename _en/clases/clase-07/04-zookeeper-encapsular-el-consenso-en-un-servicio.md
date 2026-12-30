---
title: "4. ZooKeeper: consensus as a service"
parent: "Lecture 7 — Linearizability and ZooKeeper"
nav_order: 4
traducido_de: 376548d
---

# 4. ZooKeeper: consensus as a service
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Consensus as a library or as a service

Now we finally move on to ZooKeeper. Everything before this is relevant because it's a system very similar to the one we've been studying, and because it doesn't use strong consistency: it's deliberately not linearizable, to get more performance.

When you set about implementing Raft you notice something that shows in the questions that come up: it's hard. It was hard to implement Paxos, it's hard to implement Raft, and consensus algorithms always will be. From there comes a purely engineering question: how do we make it possible for a company, or an open source system, to use a consensus algorithm without implementing it from scratch?

The first option is to put it into a library: you download it, configure it and integrate it into your system. That's how Raft is usually used: as a library, with a key-value store on top, which is nothing too complex.

The other proposal, the one several companies adopted, is to encapsulate the algorithm as an independent service, whose only purpose is to offer different primitives that they call coordination primitives. A coordination system, then. And it's clearer to show examples of what that means than to explain it in the abstract.

The contrast is easier to see in a diagram. Instead of the application with Raft underneath, we have the application on its own, communicating over the network with a service: a black box, the coordination system, which is going to be ZooKeeper. It communicates with RPC, with REST or with whatever protocol, and which one it is makes no difference, because what defines the service is that on the other side of the network there's a well-defined interface, an API. It's comparable to a web server: something separate from the application, with the network in between. We never access the consensus algorithm directly, but through that interface.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/zookeeper-como-servicio.svg' | relative_url }}" alt="The application talking to ZooKeeper over the network">
  <figcaption>
    <span class="figura-label">Figure</span>
    ZooKeeper as a service: the application talks to it over the network, with RPC or REST, a black box of which it only sees the API; inside, in the background, there's a cluster with consensus
    <span class="figura-ref">drawn live; not in the notes</span>
  </figcaption>
</figure>

The diagram can be misleading on one point: that box represents a system, not a machine. It's the one that's going to contain the five nodes communicating with each other.

The practical consequence is considerable: all the hard part of the work has already been solved by the authors of ZooKeeper. If the service fails, you turn to the people who maintain it. As users we have it encapsulated, just as if we were using any other system: that's the goal. In the diagram it's worth writing "Raft" in quotes, because it isn't Raft; in fact, Raft appeared after ZooKeeper. What's there is a consensus algorithm built into a separate service.

All of this is an engineering problem that several companies faced at the same time, each on its own. Google arrived at this solution—the paper points it out—because it needed a distributed lock system, and found that, to make it fault tolerant, it ran into all the problems we've been discussing for three weeks now. So they developed a system that encapsulated them: Chubby. The paper is available, we're not going to read it, but it's interesting. Internally it uses Paxos, the algorithm we didn't see, it's specialized in locks, and it contains an idea that ZooKeeper adopted: it's not a key-value or relational database, but a hierarchical structure presented as a file system, where the keys and the values are stored.

Amazon developed its own system, but didn't make it public: it's internal and it isn't publicly available. It also used Paxos, for exactly the same problem. There's nothing published about it, which is interesting in its own right.

And Yahoo, which is the case we're dealing with today, developed ZooKeeper. Internally it uses Zab, the consensus algorithm they created themselves. What's remarkable is that it's similar to Raft, even though it appeared earlier: for the rest of the lecture we're going to treat it practically as Raft, because they work in a very similar way and offer the same guarantees. Everything we know about Raft applies here.

---

## Coordination services

What all these systems were trying to solve with a coordination service is better shown with examples than in the abstract.

One of the most frequent problems is distributed locks, and today we're going to see an example with ZooKeeper. The concept of a lock isn't new: it came up in several earlier courses, above all in concurrency, and there it's simple because there's shared memory. But the need often comes up to build them in a distributed system too, and there it's much, much harder. That's why they wanted to take the whole problem of persisting those locks and hide it inside a system like ZooKeeper.

The second example is leader election. It looks simple, but at this point, having been implementing Raft, we already know that implementing it correctly is a considerably complex task. What they wanted was to delegate that machinery to a system that implements Raft and use it from outside. We're also going to see that today, and it's an extension of locks.

The third is group membership: a repository where you record which elements make up a group. A particular case is a cluster of machines and the question of what its components are: for the cluster to work, all the machines have to know which the others are and find out if one fails. That's usually called the system's configuration: what machines there are and what connects to what. And it can be delegated to a system like ZooKeeper.

To move on to more concrete examples, it's worth going back to the Google File System. There we had several chunkservers and the master, which held all the general information about the system. The problem was that the master was the weak point: if it failed, the whole system failed. That can evolve: the master stops being the only one that keeps that state and delegates it to a small distributed system, with consensus inside. That system could be ZooKeeper, or Chubby, or Amazon's internal system, and that way you add fault tolerance: if the master crashes, another one can take its place and find the state intact. Apparently it's something along those lines that they did with the next version of GFS, called Colossus.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/google-file-system.svg' | relative_url }}" alt="The GFS master on its own, and backed by ZooKeeper">
  <figcaption>
    <span class="figura-label">Figure</span>
    the GFS master: on its own, it's the single point of failure; the evolution is for it to delegate its state to a coordination service like ZooKeeper, so that another master can take its place
    <span class="figura-ref">drawn live; not in the notes</span>
  </figcaption>
</figure>

In fact, these coordination systems are everywhere and it's inevitable that they show up; what you want is for them to stay well hidden, because they're the hardest part. It's simple, for example, to solve a leader election with a database: the first one to write its name in a DynamoDB table gets elected. But if you dig into it, you find out that inside DynamoDB that table is replicated in three places that coordinate with an algorithm that's also similar to Raft. It's always there, even if you can't see it: you can hardly build a fault tolerant system that doesn't include something like this somewhere.

The key to the design is to organize it so that not every participant has to run Raft with all the others, but instead that information can be delegated to a small, isolated database. A system's configuration, for example, can be stored in ZooKeeper: there's no need to implement it, it's enough to use it to keep this data, and that's fault tolerant. And it also applies to MapReduce, which had the same problem of the single point of failure in the upper layer.

---

## Architecture, API and design goal

With that we know what it's for. How it works holds few surprises (it'll fill in as we go along): in principle, ZooKeeper also operates with a system of majorities and quorums.

Let's draw three machines, and give each one two halves. The upper one we can call ZooKeeper proper, and the lower one implements Zab. On top the structure is a somewhat hidden storage: you'd imagine a big database, but what's there is a small database with the structure of a file system. Underneath, the main element of Zab is a log. Those logs communicate with each other and the operations are applied in the upper layer—each node's file system—in the same way as in Raft. It's the structure of a system replicated with Raft, and every replica contains exactly the same thing.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/arquitectura-de-zookeeper.svg' | relative_url }}" alt="Three machines with the znode tree on top and the log underneath">
  <figcaption>
    <span class="figura-label">Figure</span>
    the architecture of ZooKeeper: three identical replicas, each with the znode tree on top, which is ZooKeeper proper, and the Zab log underneath; what communicates between them is the logs
    <span class="figura-ref">notes p. 4, fig. 2</span>
  </figcaption>
</figure>

The paper says exactly that: the figure illustrates the hierarchical structure of the nodes, which look a lot like a file system. Each node can hold a piece of data besides its name, and the paths are formed just as in a file system. And there's an important point: that makes no difference at all. It's simply the way that storage in the upper layer is implemented, and the optimization of how to make it efficient is another topic we're not going to get into.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/arbol-de-znodes.svg' | relative_url }}" alt="Hierarchical tree of znodes with two subtrees">
  <figcaption>
    <span class="figura-label">Figure</span>
    the znode tree: nodes are named with paths, as in a file system, and each one can hold a piece of data besides its name
    <span class="figura-ref">figure 1 of the ZooKeeper paper, §2.1</span>
  </figcaption>
</figure>

With the diagram in mind we can give a first approximation of the API: what that black box exposes. We're going to examine it in detail later on, so there's no need to go through it operation by operation. There's a primitive to create a node, which you pass the path, the data and some flags that are going to turn out to be relevant later. There's one to delete, one to check that a node exists, another to get the data and another to list the children. And there's sync, which we'll see if there's time left and which isn't that relevant: it's used to synchronize the eventual consistency that runs through the whole system.

Listing the children deserves a separate comment. It's the only one specifically tied to the fact that this is a file system: if it weren't, the concept of children wouldn't exist. And the children are going to be useful for implementing, for example, locks.

What's remarkable about the API is its simplicity, how unspecific it is and, above all, what it doesn't include. Nowhere is there a "create lock" operation. We're going to be able to implement locks, yes, but with these primitives. There's no leader election, no group membership, nothing like that: we have those primitives and nothing more.

And we come to an interesting point, a property of the design set as a non-functional goal: ZooKeeper is a read-dominated system. The paper points out that it depends on the application: at the very least, twice as many reads as writes; at the most, about a hundred times more. At that extreme reads make up 99% of the operations, so the system has to be highly optimized for reading and not so much for writing.

And how do you get that much performance? By relaxing the linearizability Raft offered: everything we explained earlier, that the leader had to check with the others that it was still the leader in order to return a reliable read. That gets thrown out. With linearizability on, the five nodes in the box were five copies of the same funnel; without it, all five can answer reads in parallel.

These are the two moves. Conceptually, ZooKeeper gives up linearizability—which should always be read as strong consistency. And in practice, that's implemented by allowing reads from the followers. We're going to see that everything we need can be achieved without strong consistency, even the operations that would seem to require it, like electing a leader or taking a lock.

---
