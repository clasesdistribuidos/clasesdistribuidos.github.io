---
title: "3. Writes"
parent: "Lecture 4 — Google File System"
nav_order: 3
traducido_de: 10b4ea9
---

# 3. Writes
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Chunk replication

There's an assumption that was left implicit: the replicas of a chunk, the copies that live on each chunkserver, are all the same. We're going to see that they aren't necessarily, but for now let's stick with the simple version.

From that assumption follows something we already used without saying it: if the three copies are the same, we don't need any special or privileged chunkserver, we read from any of the three. That's why the read was so straightforward to tell.

For writing, the situation is different. Let's start with the wrong approach, with the way to do it badly, because understanding why it fails is what justifies the whole mechanism that comes after.

Let's imagine two replicas—chunkserver 1 and 2—and two clients that want to write. A bad option would be for each client to send the write to all the chunkservers: the read traced over, but in reverse. We ask the coordinator for the replicas, it returns the complete list and, instead of reading from just one, we write to all of them; the client updates the value in each copy and takes care on its own of keeping them in sync.

At first it would work. Client 1 wants to write the value 1 at position x, which we're going to write down as `write(x, 1)`, and it sends that operation to both chunkservers. Then client 2 does the same with the value 2. Four messages, two per client, and apparently everything is in order.

What matters is the order in which the operations arrive. We're modifying the same value on two different servers, and that order does change the result. Chunkserver 1 may have received `write(x, 1)` first and then `write(x, 2)`, so it ends up with x equal to 2; chunkserver 2 may have received them the other way around, and it ends up with x equal to 1. And we're left with two replicas that should be identical copies of the same chunk and hold different values. The premise we'd been working with—that it doesn't matter which replica we read from—collapses.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-04/anti-patron-de-escritura.svg' | relative_url }}" alt="Two clients writing in different orders to two chunkservers">
  <figcaption>
    <span class="figura-label">Figure</span>
    the write anti-pattern: each client sends its write to the two replicas on its own, the writes arrive at each one in a different order, and x ends up equal to 2 on one chunkserver and 1 on the other
    <span class="figura-ref">whiteboard p. 3 / notes p. 2</span>
  </figcaption>
</figure>

Order is important, and that's where the logs we talked about last lecture came from. But for this case there's an easier solution, which is the one they use: a replication mode called primary-backup. GFS uses a version of primary-backup.

Let's go back to the replicas, and imagine for simplicity that inside each one there's a single chunk. We have to choose one of the three as the primary; the other two are going to be secondaries, or backups.

Who decides that? That's where the coordinator reappears: it's the one that designates one as primary and the other two as secondaries. And in turn there's a permanent monitoring mechanism: each chunkserver sends it heartbeats, beats that signal it's still working. Or maybe it's the other way around, maybe it's the coordinator that asks; the direction isn't decisive.

The coordinator is solving two different problems with that. On the one hand, choosing a leader: it's a variation of the leader election problem. On the other, failure detection, because it monitors each member of that set, which we're going to call the replica group, or group of replicas: several replicas, one of them privileged, the primary. It also has to guarantee that there's one and no more than one, because if there were two we'd be back to the split brain we saw last lecture. That too is going to be solved by the coordinator.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-04/coordinador-y-replica-group.svg' | relative_url }}" alt="The coordinator with its naming structure and the replica group of a chunk">
  <figcaption>
    <span class="figura-label">Figure</span>
    the coordinator and the replica group: the coordinator's naming structure, from the file to its chunks and from chunk 3 to the three chunkservers that hold it, and those three chunkservers, one primary and two secondaries, sending it heartbeats
    <span class="figura-ref">whiteboard p. 3 / notes p. 2</span>
  </figcaption>
</figure>

With this structure in place, writes start at the primary and from there go to the secondaries.

The coordinator plays three roles in all of this, and all three are going to come up again and again. The first is being a naming service, in the broad sense: internally it has a structure with the whole configuration of the system. For any file it knows all the chunks that make it up—chunk 1, chunk 2, chunk 3—and for each chunk, which physical machines it's on: chunk 3, for example, on chunkservers 1, 2 and 3. Finding out where something is consists of querying that internal database.

The second role, which isn't exactly the same thing, is choosing the leader: it's not enough to know that chunk 3 is on those three machines: you also have to point out which of them plays that role. The third is monitoring, failure detection. And the three are linked, because when monitoring detects a failure a new leader will have to be chosen for each chunk that was left without a primary.

The granularity is easy to overlook. This structure of one primary and n secondaries is per replica group, and each replica group is associated with a chunk, not with a file: the important structure, the one that comes up again and again, is the chunk.

The consequence is that the chunks of a single file can be spread over different replicas. A file of 100 or 1000 chunks—6.4 GB in one case, 64 GB in the other—isn't going to sit entirely on the same three machines, and it wouldn't be desirable for it to: if one fails, the whole file is affected and we lose the property that failures are partial. With a thousand machines, those chunks are going to be scattered all over the system, always in groups of three, and out of each three one is selected as primary: the one that's going to coordinate the whole write process.

## Write flow

Let's get to what ties everything together: figure 2 of the paper, the one that says how a write is carried out. There the client and the application appear combined in the same box—which isn't relevant—and the numbers indicate the order of the steps.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-04/flujo-de-escritura.svg' | relative_url }}" alt="The flow of a write, figure 2 of the paper">
  <figcaption>
    <span class="figura-label">Figure</span>
    the flow of a write, figure 2 of the paper: the client asks the master who the primary is and who the secondaries are, pushes the data along the chain of replicas, and the primary orders the write, collects the secondaries' replies and answers the client; the thin arrows are control and the thick ones, data
    <span class="figura-ref">whiteboard p. 4 / notes p. 3</span>
  </figcaption>
</figure>

The first two steps are already familiar from the read: the client asks the master for metadata for that file and that chunk, and the master returns the chunk handle. But the most interesting thing it returns now is who the primary is and who the secondaries are for that particular chunk.

The third step is curious, and it's an optimization: you shouldn't think of it as something essential to the write algorithm, but as the device that makes the commit very fast. GFS asks for the data to be sent first and only afterward the order to write.

In step three the client sends all the data it wants to write to any replica, for example a secondary. That replica isn't going to write it: it keeps it in memory, in an LRU buffer—least recently used—and holds it there until the client tells it it can write it.

The interesting part is how that data propagates. So that the client doesn't have to send it to all of them, something is built that's essentially similar to the chain replication of last lecture. It isn't that, because it's missing many things, mainly that it's not writing the data itself; but the mechanism is the same: it's sent to the closest replica, that one sends it to another, and that one to the third. At this stage it doesn't matter who's primary and who's secondary; the only thing that matters is that they all end up having, in memory or in a temporary file on disk, the data we're going to write later.

How the client finds out that this has already happened is something the paper doesn't explain well either. Presumably each replica replies to the one that passed it the data and, when the replies start coming back, the client knows they all have it.

The first interesting thing about the write is that the master has nothing to do with it: the master was metadata. The client talks directly to the primary, and it knows which one that is because the master told it in step two. In step four it sends it a write request.

The primary does two things, in this order: first it applies the change locally, then it sends it to the secondaries, to one and to the other. The secondaries confirm, and only then does the client receive the definitive reply: that's the happy case.

It's worth pausing on a role of the primary that the figure doesn't draw. Potentially it's receiving requests from many clients for the same chunk: the system is designed so that there can be several. And the most important thing it does is sequence them, or serialize them: say which request came first and which came after, precisely what we couldn't do with the crossed-arrows scheme.

The order it chooses doesn't matter so much; what matters is that it be a well-defined order, decided in a single place. It assigns each request a serial number and sends it to the secondaries, which apply everything in the same order as the primary. That settles the consistency problem of the anti-pattern.

Steps six and seven are the replies: in six the secondaries reply to the primary, and in seven the primary replies to the client. That last one has two outcomes: if all the replicas replied okay, the client gets an okay; if any replied with an error, the client gets an error. With that error begins what comes next.

---
