---
title: "2. Log synchronization"
parent: "Lecture 6 — Raft II"
nav_order: 2
traducido_de: 4785865
---

# 2. Log synchronization
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


In the previous scenarios the same move showed up several times: the new leader, as soon as the system stabilizes, sends its log to the others, appending entries they didn't have or deleting the ones they had in excess. We said that the leader's log is the log, without explaining how that's carried out. It's time to examine that synchronization in detail, which is the hardest part of all this. We're going to give it a name: rollback. The paper doesn't use that term; it describes the mechanism as the leader forcing the followers' logs to duplicate its own (section 5.3).

## AppendEntries fields and the Log Matching Property

It helps to scale things down. This example is going to have three servers, S1, S2 and S3, and we're going to look at only four positions of the log: indexes 10, 11, 12 and 13. We already saw the state we start from last lecture. At index 10 there's an entry on each of the three, all three from term 3. At 11 there are two, on S2 and on S3, also from term 3. At 12 there are two again, but they don't match: on S2 one from term 4 and on S3 one from term 5. And at 13 there's just one, on S3, from term 6.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-06/log-rollback-appendentries.svg' | relative_url }}" alt="The logs of three servers and the leader's AppendEntries">
  <figcaption>
    <span class="figura-label">Figure</span>
    the AppendEntries that doesn't match: the leader S₃ sends the 6 to S₂ with prevLogIndex = 12 and prevLogTerm = 5, but at index 12 S₂ has an entry from term 4, not 5, and rejects it
    <span class="figura-ref">notes p. 2, fig. 1 / whiteboard p. 2, fig. 2</span>
  </figcaption>
</figure>

The first thing is to convince ourselves that this is perfectly possible: there's no anomaly yet; it's the normal operation of the algorithm. Let's reconstruct how you get to a state like this.

At index 11, one of those two servers was the leader; let's suppose it was S2. It's sent a new request, appends it to its log, passes it on to S3, S3 appends it too, and S2 fails. These cases are easy to analyze if we accept something we should already have internalized: that machines fail and recover frequently. S2 crashes and recovers right away; on recovering it doesn't remember that it was the leader, so a new election takes place and it's elected again itself. Right as it's elected it's sent another request, which it appends at index 12—that's the entry from term 4—and it crashes again. Now the one elected is S3: as soon as it's elected it's sent a new request, which shows up at its index 12 as the entry from term 5. It crashes. It's elected again itself, and the 6 appears.

This is a network that works very badly: machines disconnect and reconnect all the time. And there's a relevant detail: as soon as a server connects it can start receiving requests, and those requests are never answered to the client, because they never reached a quorum, a majority.

Then the situation stabilizes. The 6 is accepted, and the leader is now S3. That new entry reaches it, it appends it to its log, and it has to send it to the others: what we're after is for the log to end up identical on S1, on S2 and on S3.

And there lies the central idea of the mechanism: in Raft `AppendEntries` is put to use for everything, and log synchronization is no exception. What the leader sends to S2 is, on the one hand, the entry—the one from term 6, although what we draw is the term and the data item goes inside, and how it's structured doesn't concern us here—and, on the other, two more fields that will have to be implemented: `prevLogIndex` and `prevLogTerm`. In this case `prevLogIndex` is 12, because we're sending index 13 and the previous one is 12; and `prevLogTerm` is 5, because 5 is the term at that index 12 in the leader's log. Those two fields, more than the entry itself, are what the receiver of the `AppendEntries` is going to use to decide whether it can append the data item correctly.

It remains to justify why those two numbers are enough, and the justification is a property: the Log Matching Property, section 5.3 of the paper, page 7, the log matching property that was left pending when we were talking about inherited entries. It states that if on two different servers an entry has the same index and the same term, we have the guarantee—because that's how Raft works—that the command it contains is the same. And in its full form it states something stronger still: that all the entries before that one are also the same.

Where can we see this in the diagram: at index 11. Those two entries are in the same position of the log of two different servers and both are from term 3, so if we could open that cell and see the command it contains, it would be exactly the same. That's the favorable case, and it's the one the algorithm is going to look for.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-06/caso-favorable.svg' | relative_url }}" alt="Two logs that match at index 11">
  <figcaption>
    <span class="figura-label">Figure</span>
    the favorable case: at index 11 both logs have an entry from term 3, so they match up to there, and the leader's 6 is written right after, at index 12
    <span class="figura-ref">notes p. 2, fig. 2</span>
  </figcaption>
</figure>

At index 12, on the other hand, we have the same position but different terms: a 4 in one and a 5 in the other. There we're not going to have the same command: they're going to be different commands, which the client sent on two different occasions. And precisely because of that, the worst thing we could do is also the simplest: write the 6 at index 13 of S2, consider the log synchronized and move on. It would be a serious mistake, because we'd be left with two divergent logs, one with 3, 3, 5 and 6, and the other with 3, 3, 4 and 6, and the state machine each one has on top would be different.

## Rewinding the log and announcing the commit

Taking advantage of that property, let's see what the follower actually does. S2 receives the 6 and before writing anything it checks the value it had before. The previous index it was sent is 12, and so is its own: it matches. The previous term it was sent is 5, and the one it has at that position is a 4: it doesn't match. So it rejects the `AppendEntries`. What exactly it replies—a fail, an incorrect status, some other form of refusal—is an implementation detail; what matters is that it rejects it.

It rejects it because accepting it would produce the problem we closed the previous subsection with. Put into words, it's telling the leader that it can't accept that entry, that it's missing data and that it needs the ones before the 6. The follower isn't in a position to know at exactly which point the two logs diverged; the only thing it can state is that at the position it was pointed to there's no match, and that therefore the responsibility for going back lies with the other side.

The leader, faced with that rejection, starts rewinding. The pointer it keeps for that follower—`nextIndex`, in the paper's vocabulary—goes from 13 to 12. And now it's going to send it two entries: it takes the 5 and the 6 and sends them together in a single message. The pair of fields that were 12 and 5 shifts one place back: `prevLogIndex` 11, because now the entry before what it's sending is the one at index 11, and `prevLogTerm` 3, the term at that position in the leader's log. That's the pattern: every time an `AppendEntries` is rejected, the leader goes back one index and the bundle of entries it sends grows by one.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-06/rebobinado.svg' | relative_url }}" alt="The leader rewinds one index and replaces the entry from term 4">
  <figcaption>
    <span class="figura-label">Figure</span>
    the rewind: the leader goes back one index and sends the 5 and the 6 together, with prevLogIndex = 11 and prevLogTerm = 3; at 11 the logs match, so S₂ discards its 4 and ends up the same as the leader
    <span class="figura-ref">notes p. 2, fig. 3 / whiteboard p. 3, fig. 1</span>
  </figcaption>
</figure>

S2 receives it and checks again. `prevLogIndex` 11: it matches. `prevLogTerm` 3: it matches. This it can accept. And it's at this point that it starts discarding old entries: it discards that 4 it had at index 12 and puts in its place the 5 it was sent; and the 6, at index 13, where it had nothing, it simply writes.

Why could it discard that 4? It becomes obvious if we go back to the original situation: that 4 wasn't committed, it was in a single place, and it could have survived just as it could have not. If S1 had stayed down, S3 would have been elected leader anyway and that 4 would have been lost all the same. We're not losing anything that was promised to the outside world.

Let's keep going, because the commit hasn't shown up yet. When the follower answers affirmatively, the leader can draw a conclusion: since S2 was able to append the 5 and the 6, now the 3 as well as the 5 and the 6 are committed. They are because it has them and someone else has them, and this cluster has three servers: two out of three is a majority, and a majority is enough. The 3 at index 11 counts without anyone having sent it again: it was already in both logs, below the point where they matched.

Having everything up to the 6 committed, in a later message it takes advantage of the next `AppendEntries` to send it `leaderCommit`, the field that says up to what point the log is committed. When the follower receives it, only then does it find out that the 3, the 5 and the 6 are committed, and only then can it send them up to the application layer.

You might ask who tells that application that something was committed. It's Raft: it sends it a message telling it that it must commit all those new entries. And there's an assumption behind this that's important: Raft assumes that this application isn't persistent, that it's built up as things get committed. The log advances sequentially and the application follows behind it; when the leader tells it that the commit advanced, the follower moves the pointer forward, applies the 5, applies the 6, and so the application catches up.

If all this seems confusing, the confusion has an identifiable source, and it's one of the parts you have to analyze carefully when reading the paper: there are several pieces that happen in different places and at different times. At one moment the leader synchronizes the follower's log, and at another, later moment it tells it that those entries it sent before are committed.

## The cost of rewinding

A natural question remains about the extreme case: what happens if the index and the term never match on the first try? The rule is this: you always send the index and the term of the entry before the one you want to write, and you keep comparing them against what the other side has at that position. At some point the other side is going to answer affirmatively, and from that point on it appends everything in a single step. If it doesn't match, the leader keeps rewinding one entry at a time.

S1 is the one that fell furthest behind: it has a single entry, the one at index 10. The leader sends it the 6 with `prevLogIndex` 12, and S1 answers that it doesn't even have 12. It rewinds one and sends it the 5 and the 6 with `prevLogIndex` 11, and S1 answers that it doesn't have 11 either. It rewinds again and sends it the 3, the 5 and the 6, with `prevLogIndex` 10 and `prevLogTerm` 3. There it does match, and S1 appends the three entries together.

From that walk-through comes the problem the algorithm has: it's slow. The base algorithm advances one entry at a time and it works, and that's its virtue. But if the follower is far behind the cost becomes significant: if there were a thousand entries of difference, they're going to have to exchange a thousand messages to catch up.

There are optimizations to reduce that exchange. The idea is that the follower, besides answering negatively, sends information about its own log, so that the leader doesn't have to discover it by way of rejections. Specifically, the paper proposes including in the negative response the term of the conflicting entry along with the first index the follower stores for that term. With that the leader can skip all the conflicting entries of that term in one go, and the cost becomes one `AppendEntries` per conflicting term instead of one per entry. But it's not as simple as it looks, because there are three different cases. The first is that the follower's log is shorter and has nothing at that position: there's no conflicting term to report, so it answers with the length of its log and the leader goes back to there. The second is that the follower has an entry from a term the leader doesn't have: all the entries of that term are surplus, and the leader goes back to the first index it was given. And the third is that the leader has entries from that term too: the two logs may match on some of them, so it goes back only to its own last entry of that term and compares again from there.

What you have to hold on to is the basic algorithm: one entry at a time, comparing index and term, and it works because of the Log Matching Property.

A detail that comes up in passing and is worth keeping is which information determines all this: what matters is the index and the term, not the commit. Commits come later, because it's the leader that announces when it committed the entries, and so there can be entries that have a quorum and aren't marked as committed anywhere. Let's suppose an entry reaches the leader, it writes it locally, two followers write it too, and they all crash: the leader didn't get to find out that those two had written it, but at the moment it crashed there was a quorum, and that should be committed. The commit index, in fact, is rebuilt when the servers recover, and we're going to see that later on.

In the paper, that optimization is introduced by pointing out that, if desired, the protocol can be optimized to reduce the number of rejected `AppendEntries`, and then, in a short paragraph, it explains how to avoid so many round trips. The authors present it as optional and note that they doubt it's necessary in practice, because failures happen infrequently and it's unlikely that many inconsistent entries will pile up. It's worth reading the paper in detail; it's quite clear.

---
