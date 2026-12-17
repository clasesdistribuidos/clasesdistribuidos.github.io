---
title: "6. How the coordinator works"
parent: "Lecture 4 — Google File System"
nav_order: 6
traducido_de: 10b4ea9
---

# 6. How the coordinator works
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## The coordinator's state

It's worth opening up the coordinator and examining what it keeps inside, because from here on we're going to deal with what happens when things fail: a chunkserver, entire services, the coordinator itself. What it can recover from and what it can't depends entirely on what information it handles.

The first decision is about the data structures, and it's made with speed in mind: the coordinator keeps practically all its structures in memory, surely lots of hash tables. That's where the answers it gives the clients come from. And it also has a persistent part: a log, in the database sense, of which snapshots are taken every so often.

That log stores every operation that reaches it: every new file, every new chunk, every change. And it isn't only for the coordinator itself: it's also for sending to a backup, which we'll deal with shortly.

The underlying idea is that, if the coordinator fails and has to restart, it won't need all the information it had in memory: part of it can be rebuilt, another part necessarily has to be persistent. Telling them apart is the interesting exercise, because losing something you can find out again by asking isn't the same as losing something that isn't anywhere else.

What necessarily has to be persistent is the mapping between file names and chunks. If that's lost, everything is lost, and it's also the only thing that can't be rebuilt by asking anyone. That's the information that lives in the log: every so often a snapshot of memory is created, and when the machine starts up again that snapshot is loaded and—just like in a database—the last entries of the log are reapplied.

What isn't so obvious, and is also a design decision, is the other mapping: the one that says which machines each chunk is on. That one isn't kept on disk, and the interesting part is what that decision implies: that the authority on what each machine contains is the chunkservers themselves. When the coordinator restarts, it asks all of them which chunk handles they host and rebuilds the list on the spot. It doesn't persist it: it puts it back together every time.

The last piece is a version number per chunk. It's incremented every time the coordinator designates a primary for that chunk, not when it renews its permission, and it serves to detect one specific situation: the chunkserver that failed and came back up two days later. When it reappears it carries a much older number, and that's enough to know it's out of date. The other replicas, the coordinator, and the clients all use it.

## Leases and split brain

And how does the coordinator choose that primary? It's the last important piece, and with it we pay off a promise made when we introduced writes: there had to be one primary and no more than one, because if there were two we'd fall into split brain.

The mechanism is a system of leases, based on time. A lease is a permission to act as primary. In some translations it's called *arrendamiento*—a rental—and the image fits, because the coordinator grants that permission for a bounded time: 60 seconds, a value fixed by convention. The replica that receives the lease commits to stop being primary when it expires, and it can also renew it if everything is still in order.

Let's start with the normal case: the coordinator and three chunkservers, one primary and two secondaries, all three sending it heartbeats. If the primary fails, we want the coordinator to determine that it no longer is one and to promote one of the two secondaries.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-04/promocion-de-primary.svg' | relative_url }}" alt="The coordinator promoting a secondary to primary">
  <figcaption>
    <span class="figura-label">Figure</span>
    promoting a primary: the three chunkservers send heartbeats to the coordinator; the primary fails, and the coordinator promotes one of the secondaries to primary
    <span class="figura-ref">whiteboard p. 7 / notes p. 5</span>
  </figcaption>
</figure>

The question is why that can't be done directly, without waiting for anything. And the answer is that there's another situation, almost identical as seen from the coordinator, in which doing it immediately turns out to be very problematic.

Let's go back to the same scene, but now it's not the machine that fails but the network connection. A pattern is starting to show: it's not only machines that fail, connections do too. And since the first lecture we've been insisting that, for the coordinator, a failed primary, a failed router, or a failed network are indistinguishable.

What can happen is that that single connection is cut while on the other side activity carries on: clients that keep talking to that primary with no trouble, and a primary that may still be connected to the other replicas. If the coordinator rushes and designates one of the secondaries as the new primary, the result is a confusing situation. A machine that still thinks it's the primary, because with the connection cut the coordinator could never tell it otherwise. Clients that, with the cached information, keep treating it as primary. And new clients that asked the coordinator and go to the other one. Partly because the network failure isn't uniform and partly because of the caching, we end up with two primaries. That's split brain, and it's exactly what we don't want.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-04/split-brain.svg' | relative_url }}" alt="Two primaries at once on the two sides of a network cut">
  <figcaption>
    <span class="figura-label">Figure</span>
    split brain: the connection between the coordinator and the primary is cut, and the coordinator promotes another chunkserver; the old primary, on the other side of the cut, still believes it's primary and serves its clients, and there are two primaries at once
    <span class="figura-ref">whiteboard p. 7 / notes p. 5</span>
  </figcaption>
</figure>

The serious part isn't only that the copies evolve in parallel: it's worse, it turns into widespread chaos. The two primaries are going to send writes competing with each other, they're going to generate lots and lots of inconsistent regions, they're going to answer the clients on each side with errors, and the clients, which have to retry when they get an error, are going to keep retrying, which leaves even more inconsistent regions.

The way to avoid it is simple and basic. If the coordinator, instead of hurrying, waits for a minute to go by, there's something it knows for certain: that the original primary, once that minute has passed without it being able to renew the lease, automatically stopped being primary and accepting writes. It committed to that when it took the lease, and the commitment doesn't depend on anyone notifying it. That's where the elegance lies: without exchanging a single message with the previous primary, just by waiting, the coordinator can safely designate a new primary somewhere else.

That part of the network may still be cut off, but on the favorable side of the cut a subnetwork forms with two machines and a primary, while the rest is left unable to make progress. When the connection comes back we'll have to see how things are reconciled, but in the meantime the data doesn't diverge. The client that was left on the cut-off side is going to get an error of another kind, one that tells it that server is disconnected and not to retry. That's the main function of leases.

On top of that come the version numbers. Every time the coordinator grants a new lease the number is incremented—renewing it doesn't change it—and the clients can use it to know whether they're talking to an out-of-date machine: they receive from the coordinator the list of machines and the current number, and if one later answers with an older number, they ignore it. The same number coordinates the machines among themselves: if one connects with an older number, the coordinator tells it that it's out of date and has to sync up with the rest before it can rejoin the replication group.

This is the most confusing part of the paper: exactly how the version numbers and the errors work isn't fully clarified. But the essence can be summed up in one sentence: the lease is a mechanism against split brain, and all the coordinator has to do, if it can no longer communicate with the current primary, is wait a minute and then give the role to another machine with complete safety.

---
