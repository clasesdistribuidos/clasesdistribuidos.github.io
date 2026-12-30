---
title: "2. Majorities"
parent: "Lecture 5 — Raft I"
nav_order: 2
traducido_de: 8da776b
---

# 2. Majorities
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Majority and an odd number of nodes

The trick for deciding which half moves forward and which doesn't is a single concept: the majority. Everything else comes from there.

In a distributed system, a majority is half the nodes plus one. If there are three machines, two; if there are four, three; if there are five, also three. Calling N the number of nodes and M the majority, M is N/2 + 1, and that's the whole definition.

The intuition we care about is more specific: the systems where we use majorities and the number of nodes is odd. Why odd?

With three nodes, N is three and M is two. The property of odd systems is this: if we partition the network in any way, there's always one half with a majority and one with a minority. With five it's easier to see because there are more possible cuts. If the cut isolates a single node, there's one half with four and another with one; if it falls closer to the middle, one with three and another with two, and seen from the other side they're the same two cases. In all of them there are at least three nodes on one side, and that's the half that would continue.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-05/particion-mayoria-minoria.svg' | relative_url }}" alt="Majority and minority partitions with three and five nodes">
  <figcaption>
    <span class="figura-label">Figure</span>
    majority and minority partitions: three nodes split two and one, and five split three and two; in both cases the majority ends up on a single side and the minority on the other
    <span class="figura-ref">notes p. 2 / whiteboard p. 2</span>
  </figcaption>
</figure>

This is the basic principle all these algorithms are going to have to guarantee consistency even with network partitions. The half with the majority moves forward, and the other works in degraded mode: it responds with stale information, if that's tolerable, or it stops responding. One is called the majority partition, and the other, the minority partition.

The important thing is that the odd number, combined with the definition of majority, already gives us an asymmetry, and it's that asymmetry that lets the nodes decide unilaterally what to do, because they're not going to be able to communicate anyway.

There's another important concept that can be confusing at first. N and M, in each system, are a design or configuration parameter. N doesn't change as servers go down. If we have three machines and one dies, it's not that N is now two: N is still three. In fact, that case is equivalent to the network being partitioned leaving one node on one side. The other two are going to be able to keep operating, because they're still a majority. The one that died isn't going to operate even in degraded mode: it simply isn't going to be available. But N doesn't change, and consequently neither does M.

DynamoDB serves as an example. There N is three—almost a design parameter—so every partition is always split into three replicas.

And that's why we distributed systems engineers are so obsessive about odd numbers. Anyone who has worked with Amazon will recognize the structure: it's distributed into regions, and each region has what they call availability zones, which are, essentially, data centers: facilities full of servers. By design, when they create a new region they set up at least three separate ones, because having three is what lets them implement this kind of algorithm. DynamoDB, which always has three replicas, is going to end up with one in each data center. And that matters because it's quite likely for the data center as a whole to go out of service: a power outage, an infrastructure failure. With the replicas in separate facilities, the system keeps operating.

It's also common to have network partitions between data centers, because they're connected by fiber optics. A typical case: a construction crew between two data centers cuts the fiber cable that joins them with an angle grinder. Even if there are redundant routes, losing one link can degrade communication so much that the data center is practically out of service.

The odd number of data centers that Google and these companies use is related, then, to being able to implement these algorithms: having a bit of artificial asymmetry so that one part of the network keeps working and the other doesn't.

## Leader election: a first approximation

That asymmetry is easier to see with a preview of what's coming: leader election. Let's take five nodes—we're always going to use five in the examples, because that's where it's clearest—S1 to S5. Let's suppose there's no leader and one has to be elected. This is also a preview of how Raft is going to do it, although Raft later has some particularities of its own.

One of those nodes is going to announce that it wants to be leader, for reasons we'll see later. It becomes a candidate, and what it does is ask the others for votes. The servers respond, and when the candidate receives a majority of votes it becomes leader. Let's count carefully: the candidate typically votes for itself, so it needs two votes from others to reach the majority of three.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-05/candidato-request-vote.svg' | relative_url }}" alt="A candidate asking the other four nodes for their vote">
  <figcaption>
    <span class="figura-label">Figure</span>
    the vote request: S₁, the candidate, sends request vote to the other four nodes; its two neighbors give it their vote, and with its own it reaches three, the majority of five
    <span class="figura-ref">notes p. 2</span>
  </figcaption>
</figure>

Now let's look at the same situation with a partition in the middle: two nodes got separated from the rest and the need arises to elect a new leader. Let's consider the complicated case: two simultaneous candidates, one on each side of the cut.

On the big side, the candidate asks a neighbor for a vote and it says yes; it asks the other one and it does too. One, two, three: it becomes leader. On the other side, the candidate asks its only neighbor, which says yes, counts itself, and it's one vote short. It's going to try to communicate with the rest and it won't be able to.

The count on that side is where the confusion usually happens. That candidate has two votes: its own and the neighbor's. It needs three, because the total system is five. It needs two external votes and it got only one.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-05/eleccion-con-particion.svg' | relative_url }}" alt="Leader election with the network partitioned">
  <figcaption>
    <span class="figura-label">Figure</span>
    the election with the network partitioned: on the three-node side, S₁ gathers three votes with its own and becomes leader; on the two-node side, S₄ doesn't get past two votes, fewer than M = 3, and that half is left degraded
    <span class="figura-ref">notes p. 3 / whiteboard p. 3</span>
  </figcaption>
</figure>

Here you can clearly see how the idea of majorities solves leader election naturally, without forcing anything. The small half simply can't move forward with the algorithm, which is as simple as this: I become a candidate and a majority votes for me. A partition is already enough for that not to happen, and that's why that half is going to be the degraded one, and the other, the not degraded one. In Raft the mechanism is a bit more complex, but this already serves to build the intuition of how the properties of the majority show up almost automatically, with very few elements.

And how does the degraded half know it can't go on with the vote? It has to know all the nodes of the original system, and it knows them by design: they all know from the start that there are five, and we assume each one knows the IP—or the name—of all the others. In this scheme the configuration is fixed; adding or removing nodes as failures happen is a separate problem. Concretely, the node on the small side is going to try to communicate with the other three and only one is going to respond. It knows it needs two votes it's never going to get; if it's programmed correctly, it doesn't become leader with only one. If it were programmed badly and took that single vote as enough, that's where split brain happens: that leader can start accepting requests, and there lies the big problem.

What's normally done in that case? The degraded half can't do much; in some cases it can't do anything at all. With Raft it's going to start responding with an error, first of all because it knows it isn't the leader. But it could happen that the node left in the minority is the leader: the network gets partitioned and the leader ends up on the small side. Raft contemplates that case too, and that leader is going to start responding with an error because, for another reason we'll see later, that half isn't going to be able to move forward.

At most two things are going to be possible. A write is never going to be accepted. A read depends on how relaxed the consistency criteria are: maybe it's answered, taking for granted that whoever requests it knows it may be stale. It's going to be a read that at some point was in the other half; dealing with stale data is up to whoever reads.

And here there's a subtlety of the paper that's important: Raft opts for unavailability, not for inconsistency. A read in the small half returns an error. The intuition we're going to be left with is that Raft could perfectly well answer a stale read, and whoever decides to do so can, but the paper in theory doesn't allow it. We'll come back to the case of reads next lecture.

---
