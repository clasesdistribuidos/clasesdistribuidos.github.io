---
title: "5. Log compaction and snapshots"
parent: "Lecture 6 — Raft II"
nav_order: 5
traducido_de: 9ee61c5
---

# 5. Log compaction and snapshots
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


There's one last topic left, and it's worth examining carefully because it isn't exclusive to Raft: it shows up in other systems, under other names, solving the same problem. It's called *log compaction*, and it follows directly from the persistence we just saw: it's the uncomfortable consequence of having decided that the log is the only thing that gets saved.

## Log growth and snapshots

If you read the paper with that decision in mind, you find something that's puzzling at first sight: the log is the only persistent thing, and the paper doesn't say a word about the state of the application layer. It may seem strange, and in real systems the application usually has its own persistence, but the paper assumes the worst case: that the application—what we had drawn in the layer diagram, with Raft at the bottom and the application on top, a database or whatever fits—could perfectly well live in memory. And for Raft that's acceptable.

An immediate consequence follows from that assumption: since the log is the persistent part and the layer above isn't, when a server crashes and recovers it has to reapply from the start, entry by entry from index zero, to rebuild the state of the application. That's how we'd been thinking about it, and it's exactly what compaction is going to change. The strategy fits together perfectly: if we keep the log permanently, we can always rebuild the database by applying all the operations again.

There are two obvious problems. The first is that it's very slow to apply from the beginning every time a server recovers; no database does it that way, even though they all do something similar to restore themselves. The second is that the log grows without bound: if there are several operations for each row of the table in the layer above, the log is going to end up much bigger than the application itself, and most of it is going to be old entries that, if everything works correctly, we're never going to reapply.

The technique that solves both problems is *log compaction*, and it's worth drawing: at the bottom the Raft log, the sequence of entries moving forward; at the top the application, with all its rows. It's worth pausing on the layer above, because it's easy to overlook: Raft doesn't care what's in there. It can be a table, a key-value store, a file tree; to Raft it's bytes and nothing more.

The mechanism is that, every so often, Raft stops, takes the log at some point and gets a snapshot of the database. To do that it has to leave its layer and go to the application, asking it for a copy of the state of the database as it is at that moment. That division of labor is what makes the mechanism general: the initiative belongs to Raft, which decides when the snapshot is taken, and the execution belongs to the application, which knows what it contains and how to serialize it. It will have its complications, because it has to be a consistent snapshot: it can't have one half in one state and the other half in another. How that's achieved we'll come back to at the end of this section.

That snapshot is a copy of the bytes of the layer above, and to Raft it's opaque: it doesn't know how to interpret it, it's an array of bytes that it's going to store. The only thing it does do is label it with the position it was at: if we were at indexes 10, 11, 12, 13, it records that 12 is the position up to which the log is applied; that snapshot has, from the start, everything applied up to 12.

And then it takes the log and deletes everything before that point, freeing the space. The log is going to keep existing, because entries kept arriving: the snapshot is taken at the end of the log, but while it was being taken entries kept arriving and the application kept moving forward, which is part of why the way to take the snapshot is a separate matter.

There's a detail of the representation worth clarifying so as not to get confused with the indexes: the deleted stretch is considered to exist conceptually. The numbering doesn't restart; that entry is still 13, and it continues from there. The log was simply deleted from that point backward.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-06/log-compaction.svg' | relative_url }}" alt="The log before and after compacting it into a snapshot">
  <figcaption>
    <span class="figura-label">Figure</span>
    log compaction: the state of the application up to index 12 is saved as a snapshot, and the log is discarded up to there and continues from 13
    <span class="figura-ref">notes p. 4, fig. 1 / whiteboard p. 5, fig. 1</span>
  </figcaption>
</figure>

The advantages are obvious. When a server crashes and has to recover, restoring the application is going to be much faster, because it doesn't have to go through the log from the beginning; it doesn't even keep it, the beginning no longer exists. What it runs is the restore, in two steps: first it takes the snapshot and sends it to the application layer, which, the same way it serialized it, now deserializes it and puts it back in memory; then it takes the log from position 13—because it knows we were applied up to 12—and applies each of those entries again, a replay that brings it up to date.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-06/restore.svg' | relative_url }}" alt="Restore from the snapshot and replay of the log">
  <figcaption>
    <span class="figura-label">Figure</span>
    the restore: first the snapshot of 12 goes back to the application, and then the log from 13 is applied to it
    <span class="figura-ref">notes p. 5, fig. 1 / whiteboard p. 5, fig. 2</span>
  </figcaption>
</figure>

With that the two initial problems are solved, each one in a different part of the mechanism: the slowness is solved by the restore, which starts from the snapshot instead of from the start, and the disk filling up is solved by deleting the old stretch.

It's a technique similar to the one databases use, although there it's harder because the log is also used to roll back transactions. Here it serves only to restore the application.

## InstallSnapshot

There's one last detail left, and it's the one that's going to be the hardest when implementing Raft: deleting entries from the log introduces a considerable problem.

Let's look at a simple example. Two servers, S1 and S2, and the third one will be somewhere. S1 has just two entries; S2 has several, but the first ones are drawn with a dotted line, and that means something precise: that stretch of the log was deleted, it no longer exists, it isn't on disk or anywhere else.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-06/log-eliminado.svg' | relative_url }}" alt="A lagging follower facing an already compacted log">
  <figcaption>
    <span class="figura-label">Figure</span>
    a lagging follower: S₁ has two entries, but the leader S₂ has already deleted the first five of its log and can't send them to it
    <span class="figura-ref">notes p. 5, fig. 2 / whiteboard p. 6, fig. 1</span>
  </figcaption>
</figure>

So when S2 is elected leader—or when it notices that the other one is behind because it sent it an `AppendEntries` and got a negative reply—it's going to try to write to it. It sends it one entry, the other one rejects it; it sends it two, then three; and eventually it notices that the other one is so far behind that it no longer keeps any of the entries it would need to keep rewinding. The rewinding, which in section 2 always ended up finding the point where the logs match, here runs out of material, and if nothing is done S1 could never catch up.

The solution requires an additional mechanism, which the paper presents in section 7 together with log compaction. It makes sense, but it adds complexity.

Let's imagine the leader and the out-of-date follower. The leader has its log, a snapshot it had saved earlier, and the application in the layer above with the information up to date; the follower's log is short, it doesn't contain anything relevant. When the leader notices that it can't keep rewinding, how does it bring it up to date?

It sends it a different operation, `InstallSnapshot`. Up to this point the whole dialogue between leader and follower had been carried out through `AppendEntries`; this is a new operation that exists only for this case. The leader tells it that it can no longer move forward the usual way and sends it the whole snapshot it had saved, which, following the previous example, was labeled with 12.

The receiver does two things. The first: in the usual case its log is no longer of any use to it and it can delete it completely. There's an exception: if the snapshot covers only a prefix of its log—for example, because of a retransmission—it keeps the entries that come after the snapshot (figure 13 of the paper). The second: it receives the snapshot, stores it somewhere—maybe it doesn't even store it—and hands it to the application layer, which has to restore it. At that point we're going to be at a snapshot at position 12 of the previous log, because that 12 is what tells us so. And then what's missing is everything from 13 onward, which the leader has to send it so it can apply it. That travels separately: the new operation carries only the snapshot, along with the index and the term up to which it's applied, and if the snapshot is large it's split into chunks and travels in several messages. The following entries come back through the usual `AppendEntries`, with the mechanism we already know, once the follower has been positioned at 12.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-06/install-snapshot.svg' | relative_url }}" alt="The leader sends its snapshot to the follower with InstallSnapshot">
  <figcaption>
    <span class="figura-label">Figure</span>
    InstallSnapshot: the leader sends the follower its snapshot of 12, which goes to the application, and then sends it, through AppendEntries, the entries from 13
    <span class="figura-ref">notes p. 5, fig. 3 / whiteboard p. 6, fig. 2</span>
  </figcaption>
</figure>

Besides, the paper itself acknowledges that the snapshot mechanism departs from the strong leader principle, because each follower compacts its log without the leader's involvement; the authors justify it by pointing out that, when compacting, consensus has already been reached (section 7). The flow ends up like this: if it can no longer keep rewinding, a snapshot is sent, the other one restores it, and then the log is applied to it the usual way. With that the follower can keep moving forward.

## Conditions for taking a snapshot

There's another interesting aspect: each machine can decide when it takes snapshots, at any moment. Depending on the ones it has, it manages unilaterally how long it wants its log to be. But with one condition: the data has to be committed and applied.

The two halves of the condition are justified differently. What gets deleted has to be applied for the snapshot to make sense: if an entry hasn't been applied yet, the snapshot doesn't contain it, and deleting it would amount to losing it. And it has to be committed, because if we deleted uncommitted entries we'd be left with the snapshot and could never commit them. It should be obvious, but it's fundamental and worth stating separately: entries that are already committed can be deleted at any moment, and each machine manages when it does so.

Obviously the operation is going to be expensive, because the database in the layer above can be very large. Each implementation will have to optimize it as best it can: take a full snapshot every time, or develop some form of incremental snapshot that's built on top of the previous one by saving the difference. The paper doesn't impose any, but it does discuss alternatives (section 7): it mentions incremental approaches such as log cleaning and LSM trees, suggests taking the snapshot when the log reaches a fixed size in bytes, and proposes copy-on-write techniques—for example, `fork` in Linux—to write the snapshot without holding up normal operation.

What the paper does specify is that each server takes its snapshots on its own, independently of the others, and always over the committed entries of its own log. And from that it follows that, since anyone can become leader, anyone must have saved a snapshot before compacting. That's where you understand what the purpose of the whole mechanism was: one reason is to restore itself if it restarts; the other is to be able to transfer it to a lagging machine, because if we hadn't taken the snapshot information would have been lost. It isn't easy to understand, and it's going to be hard to implement.

There's one doubt left for the end that's worth addressing, because it's where distrust comes in. If there's a leader election with a log that has already been deleted, can't we end up in an inconsistent state? The answer is in the condition: whenever it deletes entries from the log, it deletes committed entries, and if they're committed there will already be other nodes that have them. It's never going to delete partially committed entries.

The objection insists, and rightly so: what if it deletes something committed, which was on a majority, and then in the election that no longer makes up a majority because it was deleted? That's not possible. The node knows for certain that it's committed and that it was on a majority, and it can't be wrong about that. If it deleted entries and a lagging node shows up that didn't have those values, it sends it the snapshot and brings it up to date as needed.

And there the ultimate reason for the condition comes into view: it can't delete uncommitted entries because it has no guarantee that there's some other node that keeps them. Let's imagine it takes the snapshot anyway, deletes entries that weren't committed, and then crashes, and it turns out that was the only machine that had them. There information can indeed be lost.

---
