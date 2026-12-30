---
title: "7. Limitations of GFS"
parent: "Lecture 4 — Google File System"
nav_order: 7
traducido_de: 712e2ce
---

# 7. Limitations of GFS

The weak spot is the coordinator, the same one that had already come up in MapReduce: it's a single physical machine, and if it fails, everything fails.

It uses two techniques to avoid that outcome. The first one we already saw: writing the log and the snapshots to disk, so it can restore from them.

The second is that it also implements a primary-backup scheme, just like the replica groups of the chunks, but with an important difference: it's fixed, not dynamic. There are no roles that get reconfigured on the fly depending on which machines are still running. There's a coordinator and a backup coordinator, and it's always those two. The backup has all the structures we just went through and the log as well; and what the main one does is send it that log over the network, so that the same thing gets applied on the other side.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-04/coordinador-y-backup.svg' | relative_url }}" alt="The coordinator and its standby backup">
  <figcaption>
    <span class="figura-label">Figure</span>
    the coordinator and its backup: two identical machines, each one with its log, and the coordinator's log traveling over the network to the standby's
    <span class="figura-ref">whiteboard p. 8 / notes p. 6</span>
  </figcaption>
</figure>

The backup, meanwhile, does nothing. It's what's usually called a standby: a machine that consumes resources without serving a single request and that exists only for the case where the main one fails. When that happens it's promoted to full coordinator and the system carries on; later, when the broken machine is restored, maybe that's the one that becomes the backup, and so they take turns. It has no active role except in failover. It's another version of primary-backup, but rigid, without the dynamic reconfiguration of the replica groups: the way to mitigate the single point of failure that in these systems is always the coordinator.

With the log on disk and the standby, the coordinator is reasonably covered. But that doesn't make the whole thing reliable: is it just the foundation, with protocols already implemented on top that take care of the rest, or would you have to redo everything by hand every time you want to build something on top of it?

The honest answer is that the system was built this way and the people who used it knew about these problems. It could fail on many fronts; when machines fail, unexpected behaviors show up and the system takes a while to recover, but eventually it does.

The main problem, however, wasn't the one you'd expect. It wasn't split brain: that's relatively easy to avoid, waiting is enough, because the mechanism is synchronized by time. The real problem was partial failure: when the machine doesn't stop working completely but a write fails—it gets overloaded, for example—and since there's no atomic write, different information is left on each replica.

That's the point that deserves a judgment and not just a description. In the rest of the systems we're going to see, it's rare for the replicas not to be exactly replicas. What makes this one seem unreliable is that: that they're almost replicas, fairly similar copies, and that it's the client that has to detect duplicates and gaps and live with that situation. In Raft that simply can't happen, because the system itself prevents it.

There's a 2009 interview in which Kirk McKusick talks with Sean Quinlan, who was the tech lead of the Google File System, and there Quinlan says exactly that: that the consistency of append was deliberately designed to be very loose and that, in retrospect, "that turned out to be a lot more painful than anyone expected." What was left isn't eventual consistency either: that term, somewhat informal, rests on the state eventually being restored, and here it's never restored. A repeated record is left in one case, a gap in the other, and they stay that way indefinitely. This is, if you like, weakly consistent, or almost consistent.

And yet—this is the counterweight not to lose sight of—it's a good example of engineering. From a strictly formal point of view it may be unsatisfying; for Google it was enough, for years, to index the whole web, run MapReduces, and build everything else on top. It worked.

Why did they do it this way? Because it was easy. And the contrast with Raft sheds light on both halves of the matter: the Raft paper is harder to understand and implementing it is notoriously laborious, but it's more solid because it's airtight on every side: they have the exact algorithm, it covers every case, and it's mathematically proven to work. In the GFS one there are things they surely solved but didn't publish.

So we can take inventory of what went wrong, and it's worth doing it in the past tense, because as far as anyone knows this system is no longer used: it was superseded by Colossus, which partly solves some of these problems.

The first one we already have: the centralized coordinator. If that one fails, everything fails, and the fault tolerance the log and the standby provide is small.

The second is more prosaic: they ran out of memory. Since all those structures lived in RAM, the coordinator wasn't very scalable, and back then there wasn't that much memory available; there came a point where not one more table fit and the system stopped working. In Colossus, apparently, the coordinator is sharded: the entire file system is probably partitioned into regions of files, each with its own coordinator, so that it too scales horizontally.

The third is the weak consistency we already mentioned, that of not having an atomic write. For batch processes you can live with that, with the unique IDs and the checksums. But as soon as you want to build something more sophisticated on top, a database, a key-value store, not being able to trust whether a write was duplicated or not becomes much more costly.

The fourth is a consequence of the previous one, though strictly speaking it's a separate problem, and Raft avoids it too: stale secondaries, out-of-date replicas. The network gets partitioned and a secondary is left stranded on one side, with a client that has it cached and keeps reading from it. Even if there's no split brain, the rest of the system kept moving forward and that client is reading from an old secondary, without the latest updates, and from that isolated subnetwork there's no easy way to detect it. It's a brief problem, which eventually resolves itself, but while it lasts it's really serious.

All those weak-consistency problems—the centralized coordinator is another matter—are solved by Raft, by moving the burden elsewhere. Raft gives us, in principle, strong consistency: atomic writes and a way to read knowing that what we read is the most up-to-date thing there is, plus variations that let you read not-so-up-to-date information in exchange for more performance. But what changes at bottom is that everything the client had to take care of here—detecting the duplicates, skipping the holes, distrusting whatever replica it happens to get—moves to the system's side. That's the difference between weak consistency and strong consistency: not how many guarantees are offered, but which side of the interface the one who has to deal with the mess is on.
