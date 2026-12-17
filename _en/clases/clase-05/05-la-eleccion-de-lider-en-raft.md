---
title: "5. Leader election in Raft"
parent: "Lecture 5 — Raft I"
nav_order: 5
traducido_de: 9ee61c5
---

# 5. Leader election in Raft
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Terms and the states of a node

The other phase remains: how leader election works. The first point is easy: when the algorithm starts there is no leader, and one has to be elected.

The second is not so obvious. In Raft the leader isn't fixed: it can change, and not on a whim or by taking turns, but when there are network failures, when the leader dies, or when it ends up on the side of a minority partition. Over the life of Raft there is a sequence of leaders succeeding one another. And the hard part isn't the replacement itself, but making it consistent with everything else, so that no information is lost along the way.

To talk about that sequence we need a name: term, which is the word the paper uses. Every time a new leader is elected a new term begins, identified by a number that keeps increasing. The handiest analogy is a president's terms of office, numbered one after another, with a peculiarity the political analogy doesn't capture: there are terms in which nobody ends up being elected. The whole system keeps the counter implicitly, and the idea is worth holding on to because it's the one that orders everything else.

During the election the nodes go through different states, and a new mechanism appears: the election timer, how long any node will tolerate not receiving heartbeats from the current leader. In a system that works well there's a leader constantly sending AppendEntries, which aren't only for appending: they also serve to announce the commit and to announce that the leader is alive. If a node doesn't receive one for a long time, it's going to start an election.

How long that time is is what's called the election timeout. When that many milliseconds go by without anything arriving from the leader, that node switches to candidate mode and is going to try to become the new leader.

All of this is easier to follow as a state diagram, which is how the paper presents it in its figure 4. When a node starts, it's in follower mode. There are details you only fully understand after reading the complete algorithm, but the essence is simple: if a follower receives a heartbeat from a leader, it automatically accepts it. The interesting transition is the other one: if its election timeout expires, it moves to the candidate state. It decides, without consulting anyone, that it wants to be the new leader.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-05/estados-follower-candidato-lider.svg' | relative_url }}" alt="Raft state diagram: follower, candidate and leader">
  <figcaption>
    <span class="figura-label">Figure</span>
    the states of a Raft node: it starts as a follower; if its election timeout expires it becomes a candidate, and with the votes of the majority, leader; the candidate that discovers the leader or a new term, and the leader that discovers a higher term, go back to follower
    <span class="figura-ref">figure 4 of the Raft paper</span>
  </figcaption>
</figure>

And when it wants to be leader, the first thing it does is ask for votes, just like in the quick example we already saw: it votes for itself and sends a RequestVote to all the nodes; it's campaigning, if you like. If a majority of peers answer yes, it becomes the new leader. Under what conditions they answer one thing or the other we'll see later on.

## The full cycle of an election

There's a very good animation at `raft.github.io` where you can see Raft running, with the nodes, the counters and the messages in flight. It's worth spending some time on it: it's one of the best study tools there is. What follows is the full cycle from start to finish, with five nodes.

At the start all five are followers, all in term one, and at every moment each node has two attributes that describe it: a state—follower, candidate or leader—and a countdown of its own, the election timeout. Those timeouts are randomized precisely so that there's always one that fires first.

The node whose timeout expires first increments the term and sends a RequestVote to all the nodes. The order matters: it switches to candidate mode and in doing so increments the term, so that the vote request already goes out with the new term. The votes that come in add up until they reach the majority: if two of those four answer yes, those two added to its own make it leader. That's the easy, happy case.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-05/lider-y-followers-rv.svg' | relative_url }}" alt="A candidate sending request vote to four followers">
  <figcaption>
    <span class="figura-label">Figure</span>
    the election with the roles: the candidate, which moved to term 2, sends request vote to the four followers, and the two that give it their vote bring it to the majority
    <span class="figura-ref">whiteboard p. 7</span>
  </figcaption>
</figure>

Now the interesting case: two nodes switch to candidate mode at almost the same time and both ask to be voted for. Then one of two things happens: either one is elected, or none is, and what decides it is the order in which the messages arrive. The node that receives a request first accepts it, votes yes, becomes a follower and replies `granted: true`.

The candidate that gathers the majority becomes leader and starts sending AppendEntries as a heartbeat. The other candidate, on receiving it, recognizes that this is the leader and submits to it. The election timeout counters keep running—they're never switched off—but the leader eventually sends an empty AppendEntries, and that's enough as a heartbeat. When they receive it, they all reset their counter, and not all to the same value, precisely because of the randomization. As long as those messages arrive regularly, no follower's timer ever expires and nobody runs: the leadership sustains itself, with no renewal ceremony of any kind.

With the leader in place, let's look at a write. When the application sends a request to Raft, the leader adds that entry to its log. And here there's a convention in the paper that's disconcerting: the number the entry carries isn't the data, it's the term in which it was written. That will make more sense next lecture.

With the entry in its log, the leader sends everyone an AppendEntries with that entry for that term. They all accept it, put it in their log and reply `success: true`. It could also be `success: false`, and in what cases that happens is a topic for next lecture. When the leader gathers a majority of those replies, the entry is committed. Then it sends another heartbeat, and the commit index travels in that heartbeat; on receiving it, they all commit and apply the entry to the layer above. If more requests are added, the number on the new entries doesn't change, because they're from the same term. That's how the system moves forward, and eventually everyone is up to date.

So far nothing has failed. If the leader fails, what happens is that nothing happens: it stops sending heartbeats and that's all. It's the absence of messages that triggers everything else. One of the other four expires first, increments the term, asks to be voted for, everyone votes yes, and the system is working again with a new leader. If requests come in meanwhile, everyone moves forward except the one that was left behind, which is stuck with the shorter log.

The next case is the most intriguing one: what happens when the crashed node comes back to life. It still believes it's in the previous term, the term in which it died. But the other one gets there first: it sends it an AppendEntries, a simple heartbeat, and since that message carries a term greater than its own, the node automatically knows it has to stop being leader and accept the new one, and it updates its own term. Nobody needs to tell it that it was deposed: comparing terms is enough. From then on it catches up on the entries it missed, until its log is the same as the leader's. The details of that exchange are also for next lecture.

A natural question comes up: if the node went to sleep believing it was leader, how did it stop believing it? The answer is a detail of the algorithm worth keeping in mind: when a machine dies and comes back to life, it comes back as a follower, not in the state it was in. With that the problem disappears almost before it's posed: all the returning node is missing is finding out what the current term is and who holds the leadership.

And then there's the truly interesting case: instead of dying, the leader's network gets cut. Then the messages going out to all the others are blocked. The leader is alive, it keeps receiving requests, it keeps putting them in its log, and it can't send them to anyone: none of those entries is going to gather a majority. On the other side, meanwhile, on one of the nodes the timeout expires first, it runs, and a new term appears, greater than the isolated leader's.

What happens next is what makes everything fit. The node that had uncommitted entries, on receiving a vote request with a greater term, accepts it. And when the former leader sends something with its now-outdated term, that packet is rejected: nobody accepts it, because the term it carries has been left behind. The new leader announces to all the nodes that it's the leader now, and that's where the work of restoring the logs begins: the entries that weren't committed end up being deleted. With the first request that comes in after the change, those logs are rearranged and the system once again has all the replicas matching. How exactly that's done is the topic of next lecture.

There are thousands of cases like these, and they all work. That's what's remarkable about the algorithm: it's mathematically consistent on every front, and however many combinations of failures, restarts and partitions you build, the system converges to a single leader and a single log. You can spend a considerable amount of time trying to break it—killing the leader at the most awkward moment, leaving entries half replicated, cutting the network just as the messages were going out—and the result is always the same: a new term appears, someone gathers the majority, and the log converges. Hence the recommendation to experiment with the animation.

## Split vote and timeout randomization

With the full cycle seen, we can go back to the pending detail: why the timeouts are slightly different from each other. What we want to avoid has a name of its own: the split vote.

With all those timers perfectly synchronized, the following would happen. We have the usual five nodes and a leader among them. That leader dies, and since the others are synchronized, or nearly so, their timeouts expire practically together: two simultaneous candidates can appear. One sends a RequestVote to one neighbor and the other to another, at the same time. And once those neighbors have voted, if the other candidate asks them for their vote they deny it—it travels back with `granted: false`—because they already cast their vote for that term.

The result is predictable: each candidate got one vote and the system is stuck. Neither gathers the majority of three, so the leadership stays vacant during that term. It's a situation you can also provoke in the animation, by synchronizing the nodes manually, and it's not a rare pathological case: it's what would happen by default if nobody had desynchronized the timers.

The situation unblocks itself, though with a delay. The election timers keep running, and at some point the cycle starts again. If the terms had gone one, two, three, it can happen that four stays vacant and everyone starts a new election in five. What you'll see in the logs is that that term was skipped: a term without a leader is a term without entries.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-05/voto-dividido.svg' | relative_url }}" alt="Split vote between two candidates">
  <figcaption>
    <span class="figura-label">Figure</span>
    the split vote: the leader goes down and its two neighbors become candidates at the same time; each one gets a vote and is denied the other's, so neither reaches three and term 4 stays vacant
    <span class="figura-ref">notes p. 7 / whiteboard p. 7</span>
  </figcaption>
</figure>

To keep that from happening all the time, randomization is added, which is what you see in the animation with the uneven countdowns. Each node handles two values: a minimum election timeout, and a random value—the jitter—that's added to it to determine its actual timeout. There's nothing more sophisticated to it: `ET = ET_MIN + random(0, max jitter)`. Each server does that calculation on its own; the minimum is the same for all of them, and what differs from node to node is the random number.

The result is the one we were after: each server falls at a different moment, one of them is going to have its timeout expire first, and that one starts the election. The others recognize it as a candidate before their own timeouts expire, so the second in line never gets to run.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-05/election-timeout-jitter.svg' | relative_url }}" alt="Election timeouts of three servers with their minimum and the jitter">
  <figcaption>
    <span class="figura-label">Figure</span>
    the election timeout with jitter: from the last heartbeat, each server waits the same minimum, ET<sub>min</sub>, plus a random jitter, so the timeouts expire at different moments and the first one, here S₅, starts the election on its own
    <span class="figura-ref">notes p. 7 / whiteboard p. 7</span>
  </figcaption>
</figure>

That minimum has a design constraint: it has to be set so that the heartbeat comes well before it. With the values the MIT Raft lab asks for, the leader sends ten heartbeats per second, one every hundred milliseconds, and the minimum election timeout is three hundred: a follower has to miss three heartbeats in a row before it ventures to run, and with a minimum of six hundred, six. That margin of three to six heartbeats is the slack, and you can see what happens if it's reduced: if the most delayed heartbeat lands on the timeout, the system is going to spend all its time assuming something failed and trying to elect a new leader. It'll work, but it won't be able to make progress, permanently busy electing. You can see it clearly in the animation: the messages were clearly more frequent than the timeout, and you had to block several in a row for the shortest one to expire.

{: .nota }
> The paper recommends election timeouts of 150 to 300 ms. The MIT Raft lab explicitly asks for values larger than those, because its tester limits heartbeats to ten per second, and that's where the three hundred to six hundred milliseconds come from.

With this, figure 5 of the paper, the one with the terms, which until now was just a drawing of rectangles, makes a lot more sense. It shows the succession of terms, and within each one two stretches of different color: one for election and one for normal operation. If the system works well forever, it stays in normal operation indefinitely: there's no term of office that expires. But if the leader dies or gets partitioned, a new election takes place and the system keeps moving forward in the next term. And there's a term there in which no leader emerged, so it's skipped and the election is redone in the next one.

A natural question comes up about the cost: if the timeout has to be short, isn't it very expensive in terms of network, especially with servers like Amazon's, which aren't on a local network?

The framing is what's misleading, because this isn't an internet network. Those nodes are inside Amazon's own network, in data centers connected by Amazon's own optical fiber: a private network—albeit a distant one—of several gigabits per second. And besides, AppendEntries, especially heartbeats, are messages of a couple of bytes. The network is very fast, and that's what lets the system restore itself quickly.

The trade-off of the parameter is direct: the longer the election timeout, the longer the system takes to restore itself. If the timeout were ten seconds, the system would be down for ten seconds; against that, the three hundred to six hundred milliseconds used in practice are between seventeen and thirty-three times less. Under a very high load of requests you might see a small spike in the graphs, but it restores itself right away. And there's an additional reason for everything to be short: the more the logs diverge, the harder it is to reconcile them afterward.

## The follower's voting rules

Followers answer a vote request sometimes yes and sometimes no. In the happy case yes, but there are two conditions the voter has to meet before granting its vote.

The first is of the utmost importance: one vote per term. Just like in an election, whoever has already voted can't vote again for someone else. And the reason is the usual one: if one of those followers cast two different votes for two candidates, the whole construction of majorities breaks, because it stops adding up mathematically: two different candidates could gather a majority in the same term.

It's so important that it has a direct implementation consequence: it has to be persisted to disk. Next lecture we'll see which things are persisted and which aren't; almost nothing, but the log is, and so is who each node voted for. Before replying to the candidate, the voter has to save to disk who it gave its vote to. Otherwise it could die, come back to life, not remember who it voted for, and end up voting twice in the same term just because it died in between. The vote cast is, along with the log, one of the very few things Raft writes to disk.

The second condition is to vote only for up-to-date candidates, and "up to date" means that its log is at least as up-to-date as one's own. It has to do with quorums: if someone asks us for our vote, we're probably in the half with the majority and that candidate is probably more up to date than we are. If it is, we vote yes; if we have information it doesn't have, we say no.

This is worth taking with caution, because it's complicated and there are numerous subcases. For now the general idea is enough: only vote for someone who is up to date. The complete rule, with all its subcases, is for next lecture.

---
