---
title: "2. Sloppy quorum and hinted handoff"
parent: "Lecture 9 — Dynamo II and DynamoDB"
nav_order: 2
traducido_de: 9ee61c5
---

# 2. Sloppy quorum and hinted handoff
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Strict quorum and read overlap

The idea of quorums is already familiar to us from the Raft lecture. What we perhaps didn't know is that the original formulation comes from a 1979 paper by Gifford, and it's exactly the formula we know: R + W has to be greater than N. The replicas we query in a read, plus the replicas where we record a write, have to exceed the total number of replicas.

Why it works is a counting argument, the pigeonhole principle: if the inequality holds, a read and any recent write always overlap in at least one node. We have N pigeonholes; the write marks W and the read visits R, and if R + W exceeds N those two sets can't be disjoint. There's at least one node that took part in both operations, and that node tells the reader what the writer did.

In Raft that quorum was fairly strict. If a write didn't get a quorum, an error was returned to whoever was writing, and eventually Raft discarded those entries, precisely because they had never reached the quorum. Or the opposite could happen: that they eventually got there and the quorum came together after the fact. Dynamo is much more relaxed.

## Write coordinator and write quorum

Dynamo's typical values are N = 3—configurable, but three is the usual—W = 2 and R = 2. Gifford's formula holds by the narrowest margin: two plus two exceeds three.

Let's start from a simplified version of the sloppy quorum, which we'll correct later. Suppose I write to myself and try to write to two neighbors. If neither responds, I answer OK to the client anyway. The data item was stored in only one place, with half the promised durability. That's *best effort*: an attempt at getting a quorum that, when it doesn't get one, settles for whatever came out and moves on.

The real mechanics are a bit different, and that's where the trick is. Instead of answering the client having written in only one place, Dynamo takes the next node and writes there. If it can't write where it belongs, it writes somewhere else and leaves for later the task of relocating the data item. The important thing is that the data item ends up durable in two places, and only then does it answer the client. Hence the name: a disorderly quorum, one that settles for what's available.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/anillo-preference-list.svg' | relative_url }}" alt="The ring with the preference list S1, S2, S3 and node S4">
  <figcaption>
    <span class="figura-label">Figure</span>
    the preference list: the key's hash lands on the ring, and following it, the first three nodes, S₁, S₂ and S₃, store its replicas; S₄ is the next one, the one that receives the write when one of the three doesn't respond
    <span class="figura-ref">notes p. 1 / whiteboard p. 1</span>
  </figcaption>
</figure>

Writes go through a coordinator, and the same mechanism is going to serve us for reads. The client knows which three nodes of the ring belong to its key: the three consecutive ones following the ring from where the hash lands, the preference list. It sends the write to one of them and, in effect, assigns it the role of coordinator. By default it's the first of the three, and if the write reaches a node that isn't among them, that node forwards it to the first; but always having the first one coordinate spread the load unevenly and ended up violating the SLA, so any of the three is allowed to coordinate. The coordinator writes locally and tries to write to the other two. If one is down, it picks another node and sends it the data item. With that it has the value in two places and has reached the quorum; but even when it doesn't reach two, it picks some other node and sends it the value.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/escritura-con-quorum.svg' | relative_url }}" alt="put(k, x) enters S2, which replicates to S1 and S3">
  <figcaption>
    <span class="figura-label">Figure</span>
    the write with a quorum: put(k, x) enters the coordinator S₂, which writes locally and replicates to S₁ and S₃
    <span class="figura-ref">notes p. 1</span>
  </figcaption>
</figure>

With names it becomes clearer. Suppose the coordinator is S2—which one it is doesn't matter much. The preference list would be S1, S2 and S3. We manage to write on S2 and on S1, but S3 isn't available, so the write goes to the next available one, S4, and the client gets an OK. S4 isn't just any node: a key's preference list is longer than N, it has spare nodes so that there are always N healthy replicas, and S4 is the first one of that extended part. Every operation is executed on the first N *healthy* nodes of that list, not necessarily the first N on the ring, and that's what's disorderly about the quorum.

This can produce inconsistencies, and in a moment we'll see an example. None of this is as mathematically strict as Raft, which is a very sophisticated algorithm: Dynamo is deliberately less rigorous, and that's precisely its proposal.

## Read quorum and old versions

Reads also work with a coordinator. You don't read from a single machine: the read quorum is two, same as the write quorum, so you have to read from two places.

Now suppose the first two nodes of the preference list are down. They may really have failed, or the network may have been partitioned: maybe they're perfectly alive and we're the ones left in the half that can't reach them. The first one to receive the read request acts as read coordinator and sends the request to two neighbors that are up. And here's the catch: those two aren't the ones you would have expected. The coordinator detected that the first two don't respond and, just as in the write, keeps going down the extended preference list until it gathers the healthy ones.

In the example, S1 and S2 had the data item and are down, so S3 coordinates the read and asks S4 and S5 for the value. The quorum comes out of their responses: with the vector clocks we see which version is the most recent and we return that one.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/lectura-version-vieja.svg' | relative_url }}" alt="S1 and S2 down; S3 coordinates the read against S4 and S5">
  <figcaption>
    <span class="figura-label">Figure</span>
    the read that returns an old version: S₁ and S₂ have the data item but are down, so S₃ coordinates the read and asks S₄ and S₅; S₅, which has the old version v₁, responds first
    <span class="figura-ref">whiteboard p. 2 / notes p. 2</span>
  </figcaption>
</figure>

Now, if S5 responds first and doesn't have the most recent version, we return an outdated version to the client. And that, in principle, is fine. The contract with this system is exactly that: every now and then it can return outdated information, but eventually it has to be restored.

Along this path unexpected situations can arise. Since the two nodes that are supposed to have the data item don't respond, the coordinator continues along the ring and asks the next two. Maybe one of them had it outdated, and that's what it responds with. Maybe they don't even have the data item and respond with whatever they have. And maybe the outdated one was precisely S3, the one coordinating. The result depends on which replicas respond, and that's where eventual consistency comes from.

## Consistency in the absence of failures

The interesting thing is that, when there are no failures, this is almost stronger than a Raft in which you don't always read from the leader. There you picked a replica, which could be outdated, and returned whatever it had. In ZooKeeper that was explicit: you read from any replica, even if it was behind.

Here we're doing something we had never done: a read quorum. Before, we read from a single machine; now we try to read from all of them, and when the ones we need respond, by the overlap we infer that one of them has the most up-to-date version. We don't know in advance which one, but we detect it with the vector clocks and return that one.

The conclusion is that, when there are no serious failures affecting large portions of the network, it works very well. It's eventual consistency, but a pretty good one. For inconsistent reads to appear without any failure there has to be a lot of concurrency: different clients writing the same key at the same time through different servers, and reading at the same time. And with failures, even rare ones, in which large parts of the network are lost, this keeps working; even with the split brain we saw last lecture. What remains to be understood is how those exceptional situations get resolved.

---

## Hinted handoff and temporary failures

Dynamo has several methods for recovering from those situations. They're not exactly patches, but mechanisms that were added to it so that the system gradually fixes itself over time. The first one deals precisely with the case we just saw: the write that didn't complete the quorum where it belonged.

In the example, we had to write on S1, S2 and S3, and S3 is down. We write on S1 and S2, and we send the data item to S4. But we don't send S4 just the key and the value: in the same message we also send it S3. The message tells it something precise: that data item doesn't belong to S4, which must keep it available in case someone asks for it and hand it over to S3 as soon as possible. That attached piece of data, the name of the recipient that couldn't receive it, is the *hint*, and the mechanism is called **hinted handoff**.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/hinted-handoff.svg' | relative_url }}" alt="The hinted handoff from S2 to S4, with the hint S3">
  <figcaption>
    <span class="figura-label">Figure</span>
    the hinted handoff: the coordinator S₂ replicates to S₁, but the write to S₃ is lost; the data item then goes to S₄, the first of the extended preference list, with the hint that it was meant for S₃, and when S₃ comes back, S₄ hands it over
    <span class="figura-ref">whiteboard p. 2 / notes p. 1</span>
  </figcaption>
</figure>

S4 is going to check on S3 every now and then to see whether it recovers, or just to see whether it's reachable from S4: maybe S3 was never down, it's just that the other two couldn't get to it, and S4 can. When S3 becomes available again, S4 sends it the pending key and value. The data item ends up on S3, where it belonged from the start; everything restores itself.

None of this resembles the sophisticated algorithms we saw before, like Raft: it's a pragmatic mechanism so that data, even if it wasn't written where it belonged, eventually gets restored.

The handover has one detail. When S4 writes to S3 the usual criteria apply to see whether the incoming value is more up to date than the one S3 already has. Maybe S3 recovered a while ago and someone wrote it an even more recent value; in that case it rejects what S4 sends it. If not, it accepts it.

The whole mechanism rests on an idea about how these systems fail. More than a theory it's a hypothesis, with no mathematical definition behind it: most failures are temporary. The typical case is a router that starts dropping packets but eventually restores itself, and the server shows up again. It went down for a few seconds, or a few minutes, and came back.

What the hypothesis says, above all, is what the failure is not: it's not a server that burned out. When we imagine failures in distributed systems we imagine cases that aren't as common as you'd think: that the disk or the computer got damaged, or that a natural disaster destroyed the entire data center. Those catastrophic events aren't that frequent. Much more frequent are temporary problems: the machine gets saturated and can't accept more requests, its database is full, and so the requests time out until that restores itself and the machine starts accepting messages again.

That's where the design decision comes from. Triggering the complete replacement of the machine over a small latency wouldn't make sense. The bet is the opposite: if something failed, we first assume the machine is going to come back, we send the data item to a peer, and that peer eventually gives it back.

---
