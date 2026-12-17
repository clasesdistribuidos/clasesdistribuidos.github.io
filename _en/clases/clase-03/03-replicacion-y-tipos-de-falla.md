---
title: "3. Replication and failure types"
parent: "Lecture 3 — Replication and sharding"
nav_order: 3
traducido_de: 9ee61c5
---

# 3. Replication and failure types

Any generalization of this kind is probably imprecise, but let's take this one anyway: in general, replication is harder than sharding. It's not that sharding is easy—it's complicated too—but that replication is hard for several reasons that will come up as we go.

What it means for a system to be replicated is best explained by contrast. In sharding there are many machines and each one holds different data: the dataset is split and each fragment lives in one place. In replication there are also many machines, but we take the same data and put copies on several of them: if the data is x = 1, we're going to have that x = 1 on several machines at once.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/replicas-desincronizadas.svg' | relative_url }}" alt="Three replicas with the same data, one of which gets out of sync">
  <figcaption>
    <span class="figura-label">Figure</span>
    out-of-sync replicas: three replicas of the same data item, x = 1, and a write x = 2 that reaches only one of them
    <span class="figura-ref">whiteboard p. 3 / notes p. 2</span>
  </figcaption>
</figure>

The immediate benefit is evident: if one of those machines is lost, there are two others to get the data from. On that basis you can build interesting strategies: having those three replicas in different data centers, spread across different places in the world, so that if a natural disaster destroys an entire data center—an earthquake, a hurricane—not all the data is lost.

In the most basic case, the case of almost every system we're going to see, replication is a copy of the data in each place. A parenthesis is in order, because it's not the only way. Anyone who knows RAID—*redundant array of inexpensive disks*—will have seen that there isn't always a direct copy there: one of its modes is mirror, but there were also modes with error-recovery codes, Hamming codes, where no copy is stored. The advantage is in space, and the arithmetic is compelling: storing a terabyte with three replicas costs three terabytes, and two of them are wasted; with those mechanisms you could have five machines storing the equivalent of three, an overhead of 67% instead of 200%. We're not going to go deeper there: for us they'll always be copies.

And there's an important twist: the problem, from here on, isn't going to be that the data takes up a lot of space, but that those machines stay in sync with the same data. That kind of problem is going to come up constantly.

What kind of failure does having the data in several places protect us from? There are two broad classes, and only one of them will concern us.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/tipos-de-falla.svg' | relative_url }}" alt="The tree of failure types">
  <figcaption>
    <span class="figura-label">Figure</span>
    the failure types: fail-stop, which can be a crashed machine or a network partition and is the one we're going to deal with, and Byzantine failures, which we're not
    <span class="figura-ref">whiteboard p. 3 / notes p. 2</span>
  </figcaption>
</figure>

The first is similar to what we saw with RPC. When you send a request and the other machine doesn't respond, we don't know what happened: it may have received the request and the response failed, it may have received it and stopped, or it may never have received it. It's total uncertainty. That whole category—including the network partition, which is going to be important in everything that follows—we're going to generalize as fail-stop: the problems that show up as not getting a response.

There's something that resembles it and isn't the same. If the system responds with an error—we try to write and it tells us the record is a duplicate—that's already an error in the business layer. Fail-stop is the other thing: we send and get no response, because the machine stopped working or because the system is partitioned.

The machine stopping working is easy to picture: the disk burned out or the power went out, and in the drawing it gets a cross over it. The network partition is the truly problematic one. Suppose the connection to a data center breaks: a cable, a switch. From a client on this side there's no way of knowing whether what failed is the network or the machine. That's why we group both cases together: the other side didn't respond, and we have to do something.

The problem we're left with, then, is how we maintain replicas if we don't know whether the other side is up. It's the interesting problem, and we're going to give it a lot of attention when we get to Raft, which exists precisely for that. There's an even more awkward case, even with a heartbeat: the network gets only partly partitioned, and a machine keeps seeing some of the others and stops seeing the rest.

All this is in contrast to the other kind of problem. If there are bugs in the implementations—if a machine, when replicating, stores x = 2 instead of x = 1—there's not much we can do. These are machines that don't follow the protocol, or even a malicious machine trying to deceive us, because they don't all have to be ours. Those are called Byzantine failures, and there are other techniques for them, covered in a separate lecture.

Raft, when we get to it, is going to rely heavily on all machines implementing the algorithm correctly: if one strays from the protocol, or if it's implemented wrong, all its guarantees stop holding. And we're going to experience that when implementing it, because a bug of our own falls into this category, and there Raft won't protect us.

The simple definition is the one we're going to use from here on: fail-stop is when we can't communicate with a machine. We don't know why, but the messages don't arrive. What remains to be seen is what mechanisms achieve replication.

---
