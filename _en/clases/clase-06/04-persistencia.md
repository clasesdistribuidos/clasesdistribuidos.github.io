---
title: "4. Persistence"
parent: "Lecture 6 — Raft II"
nav_order: 4
traducido_de: 9ee61c5
---

# 4. Persistence
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


The whole lecture rested on an assumption we used without examining it: that machines fail and recover frequently and that, when they recover, they keep certain information. That assumption is called persistence, and it has a cost. We have to answer which data must survive a server failing and recovering, and in what order the operations have to be carried out for that data to survive.

## Persistent state

We already know the data that has to be saved to disk: it's listed in figure 2 and we kept using it throughout the lecture. What's missing is explaining why it matters, and the answer is that there's data that must survive servers failing and recovering.

The simplest example is the vote. A candidate sends a `RequestVote` to a node and the node votes yes. Then that node crashes and recovers. In the meantime another candidate shows up, sends a `RequestVote` to it as well, and it votes yes again. That node voted twice in the same election without breaking any rule of the algorithm: it crashed and recovered in between, and when it recovered it had no memory of anything. The state has to be kept even when servers restart or get partially disconnected.

The interesting thing is that, looking at figure 2, there are only three pieces of data that have to be saved to disk for this reason. The first is `currentTerm`: when servers fail and recover, they have to remember what term they were in before. The second is `votedFor`, which is the case from the previous paragraph and the easiest to justify. And the third is the log, which is fundamentally the persistent part: whenever we reply yes to whoever sends us an entry, we first have to guarantee that if we fail and recover we haven't lost it. In all the examples we kept saying "this entry arrives, it crashes, it recovers": for the entry to still be there, it has to be persisted to disk.

Everything else can be rebuilt from the messages the servers start exchanging. And here we pay off a debt from section 2: how the commit index is rebuilt. A leader that recovers isn't going to know how far its log was committed; figure 2 says that `commitIndex` is initialized to zero. It's going to find out from the first `AppendEntries` it sends to the others, depending on how much of a majority replies. It does know the position of the index, because the log is persistent and complete. It sends the `AppendEntries`, a majority replies yes, and by definition that's the `commitIndex`; so it updates it and tells its neighbors, who may already have known it. What matters is that it can be inferred. The same happens with `lastApplied`: it's what has already been applied in the layer above, and it also rebuilds itself.

That leaves `currentTerm`, the subtlest of the three. Let's go back to the scheme of the three servers with terms 5, 6 and 7 on one and 5 and 8 on the other two. One way a recovering node might try to infer the current term would be to look at how far its log goes: if it has 5, 6 and 7, infer that we're in term 7. That's not correct, because for the other two servers, if they had crashed at that point and recovered later, the system is already at 8. The node has to remember it, because at some point there was a vote in which the term moved forward even though no leader was elected, and in which no log entry was received. At some point that node knew it had gone through 6 and through 7; and when it becomes a candidate, instead of saying 6 or 7 it's going to have to say 8.

## Writing to disk before replying

There's a principle that matters not just for Raft but for distributed systems in general, and it's the order in which operations are carried out. Whenever we establish that a piece of data has to be persistent, the order is this: first to disk—or to persistent storage, which can be an SSD or any other device—and then the reply. Never the other way around.

Let's look at it on the case we've been using throughout the lecture. The client sends a request to the leader, the leader saves it, sends an `AppendEntries` to the follower, and the follower saves it in its log—literally: for it to reply yes to the leader, we first need a guarantee from the operating system that the entry is on disk. If it replies yes and the write fails afterward, everything ends up inconsistent.

The concrete scenario is the worst thing that can happen to us: the follower replies yes to the leader, crashes and recovers immediately. The leader counted that reply and concluded that the entry was on a majority, when in fact it isn't saved on the disk of the node that just recovered. It was left convinced of something that isn't true, and all the majority reasoning we did rested on that yes being true.

Here a change of perspective helps put the whole matter in order: these situations always have to be analyzed from the client's point of view, and in this case we have to consider that the leader is the client that's sending data to the follower. If the follower replies OK, the leader has that guarantee: the OK means the entry is on the other node's disk, not in its memory.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-06/lider-persiste-y-responde.svg' | relative_url }}" alt="The leader persists the entry, replicates it and receives the OK">
  <figcaption>
    <span class="figura-label">Figure</span>
    the leader as the follower's client: it receives the entry from C₁ and saves it to its disk; it sends it to the follower, which also saves it to its own, and only then replies OK
    <span class="figura-ref">whiteboard p. 4, fig. 1</span>
  </figcaption>
</figure>

Concretely, and these are the two guarantees that have to be implemented: an `AppendEntries` returning OK means the log is on disk; and a `RequestVote` replying guarantees that the vote is on disk.

A natural question comes up here about the synchronization of the logs: when it starts, whether it can also happen in response to a heartbeat or only when the leader receives a new operation. Let's imagine a server that rejoins after a long time, with its log out of date. Since it's a follower it isn't going to take the initiative; it stays listening. At some point the leader is going to send it a heartbeat, and that empty `AppendEntries` will probably reach it well before one with an entry. What it has to do, having just rejoined, is check whether the term it's being sent is greater than its own. If it is, it updates its `currentTerm`, and with that it already knows it was out of service: first it persists that term, then it replies yes to the leader, and when replying it checks the logs and reports that it's missing entries. So yes, the synchronization also starts in response to a heartbeat.

And in fact it's better not to think of it so much as a heartbeat, because the only thing that exists is `AppendEntries`, which works as a heartbeat when it goes empty. The two are going to start synchronizing even with the empty message: if they don't match, the follower is going to reply no, and the leader is immediately going to start sending it log entries until it's up to date.

About that first negative reply there's a precise detail of write order. The server that crashed was probably in an old term, because the term moved forward while it was out of service, so before replying no it has to save the term to disk. After that it doesn't need to update anything else, and it's worth going over the three persistent pieces of data: it just updated `currentTerm`; it doesn't modify `votedFor`, because we're not in a vote; and it doesn't modify the log either, because nothing has been sent to it yet. Only when the logs line up does it receive the block of entries in a single send, save it to disk first, and then reply yes.

There's one last correspondence between the messages and the persistent data. `AppendEntries` is the opportunity to update the log on disk and the term; `RequestVote`, for the vote on disk and probably also for the term, because the term can be updated in any message. Figure 2 establishes that too: whenever someone sends me a message with a greater term, I assume that I'm out of date and the other one is right, because I assume the algorithm is working properly.

What's left is the most interesting stretch from the implementation point of view: what it means for data to be written to disk. It's a matter of performance. It's common to think that calling `write` is enough for the data to end up on disk. However, `write` doesn't guarantee that the data is on disk: it guarantees that it's in a buffer and that it will probably be written eventually. For Raft that isn't enough: it doesn't matter whether it's in Raft's memory or in the operating system's, it has to be on the disk that survives the failure. That's guaranteed with another system call, `fsync`, which flushes all the buffers. Both operations have to be called before replying OK, a `write` and an `fsync`; otherwise the persistence property breaks, and according to figure 2 that's a requirement for the correctness of the algorithm.

And that's where the performance problem comes from, because `write` uses buffers precisely so that everything is fast. The bandwidths involved give the scale of what's being avoided: memory moves on the order of 50,000 MB per second, an SSD on the order of 10,000 MB per second, and a mechanical hard drive about 80 MB per second. Using buffers means operating at the first of those numbers; calling `fsync` means dropping down to the one of the device that actually survives. If an `fsync` has to be called for every log entry, especially in a system that receives many requests, the result is going to be very slow.

The right thing to do is to group the writes into batches. Every implementation is going to receive many requests, write them as they come, and eventually call one `fsync` for the whole set; and none of them can be replied to until that `fsync` completes. It keeps ordering them, writing one after the other, so the order is defined, and only when it has them on disk can it go on and write to the peers. It's an optimization to keep in mind in real systems: if the requirement is persistence, it has to be persistence, and that turns out not to perform very well. The strategy consists of accumulating many requests in memory before the `fsync` and then replying to all of them together.

---
