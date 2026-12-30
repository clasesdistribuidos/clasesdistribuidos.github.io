---
title: "1. Election restriction"
parent: "Lecture 6 — Raft II"
nav_order: 1
traducido_de: 9ee61c5
---

# 1. Election restriction
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


We pick up the question that was left open last lecture: when a candidate asks for a vote, in which cases is it granted and in which is it not? The rule can be stated in two lines, but stated that way it doesn't let you understand why it has to be that one and not another. We're going to take the opposite road: build a system that works and then subject it to failures. The examples we break it with work as a catalog of what can happen when new leaders are elected.

## Network partition and apparent split brain

There are two restrictions on the vote, an obvious one and a subtle one. The obvious one already came up last lecture: if the node that receives the request has already voted for someone in that term, it doesn't vote twice.

The subtle one is the one we're concerned with. For a node to answer a candidate that it accepts it as the new leader, the candidate has to show the voter that its log is at least as up-to-date as the voter's: you can't vote for someone who is out of date. What exactly "more up-to-date" means we're going to define precisely later on; for now the intuitive notion is enough, because the first thing we have to build is the intuition for why the restriction has to exist.

Let's start with the usual example of five nodes, with which almost everything can be seen clearly. Outside there's a client that sends a request to the leader, a `put`, for example. We represent that request with a green mark drawn inside the node, and it means something precise: that the node managed to store the request in its log, in a fixed and persistent way.

The leader sends that entry to two neighbors with an `AppendEntries`. Both append it to their log and answer affirmatively. With those two responses the leader commits the entry, and only then does it reply OK to the client. That OK means that the entry is committed, that is, that it is on at least a majority of nodes.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-06/cluster-put-y-ack.svg' | relative_url }}" alt="The leader receives a put and replicates it on two nodes">
  <figcaption>
    <span class="figura-label">Figure</span>
    the replicated put: client C₁ sends a put to the leader S₁, which passes it on to S₂ and S₅ with AppendEntries and, with their OKs, replies to the client; the entry, in green, ends up on three of the five nodes, a majority
    <span class="figura-ref">notes p. 1, fig. 1 / whiteboard p. 1, fig. 1</span>
  </figcaption>
</figure>

The detail that the leader sent the entry to two neighbors and not to all four is deliberate: if it sends it to all of them, there's nothing left to analyze. Let's suppose it was going to send it to the other two, but that something is going to happen first.

Let's pin down the state before introducing the failure. The leader is up to date and two of its neighbors are too, at least in the log. And something else happened when the leader replied: besides answering the client, it sent the entry up to the application layer. If there's a database on top of Raft, that write has already been applied there. That detail is going to matter shortly.

The first failure we introduce is a network partition, such that the leader ends up on one side with a single neighbor and the other three end up on the other side.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-06/cluster-particionado.svg' | relative_url }}" alt="The cluster of five split in two, with a leader on each side">
  <figcaption>
    <span class="figura-label">Figure</span>
    the partitioned cluster: on the two-node side is the old leader, S₁, and the client is still talking to it; on the three-node side, S₅ is already the new leader
    <span class="figura-ref">notes p. 1, fig. 2 / whiteboard p. 1, fig. 2</span>
  </figcaption>
</figure>

The first thing to check is whether we're protected from split brain, that is, from two systems springing up and running in parallel. And to see it we have to be rigorous about what a node can possibly know: the partition happens quickly and we don't know how to detect it properly in real time. There's no instant at which someone announces that the network was cut; messages simply stop arriving.

On the minority side there can still be clients sending requests to the leader, and that leader is going to keep considering itself the leader for as long as the partition lasts. A leader steps down when it gets a message with a term newer than its own—we'll see that in a moment—but on that side none arrives. With no one to contradict it, it keeps believing it's the leader indefinitely, and since it believes it's the leader it keeps working: another request arrives, it writes it to its log, sends it to the neighbor left on the same side, and the neighbor answers affirmatively. Seen from inside, that half apparently kept working.

The other half, meanwhile, stopped receiving heartbeats. The three nodes are going to start a new election, and since they're a majority—three out of five—they're going to elect one of themselves and a new leader is going to appear. The previous leader never gets to find out that it stopped being one.

The key to the scenario is that the previous leader is never going to get a majority of responses, because on its side it has a single peer. Its log is going to keep advancing, and so is that peer's, but the entries are never going to be committed, and since they're never committed the client is never told OK either. What the client sees are timeouts or errors: it sends a request, the leader passes it on to one node, tries to pass it on to the other three, fails, retries a couple of times, and the client ends up giving up or getting an error. The client receives no confirmation, and that's the important thing to hold on to.

That's why, although it might look like there's split brain—two leaders at once—what we have is a partial split brain: there is a leader, yes, but it can't make the application on top of it advance. Its log can advance considerably, but none of that reaches the application layer. And afterward, if the partition heals and the two halves come back together, we're going to have to repair that log.

In short: the minority half can't advance because its leader is never going to receive a majority when it tries to do `AppendEntries` to its neighbors. What's interesting is what happens on the other side.

## Election in the majority partition

The majority half is going to try to elect a leader. One of those three is going to have an election timeout that expires first—they're randomized, and that's why there's always one that gets there first—and that node starts the election.

Before that we need an important property of all of Raft, because without it the cases can't be told apart. Whoever is elected leader, as soon as the system stabilizes, sends its log to the other nodes. Whatever the leader has is the log, by definition: there's no negotiation or merging of versions; the leader's log is copied downward.

With that, two things can happen. Let's first imagine that the candidate is one of the two nodes that don't have the green mark. It sends a `RequestVote` to one of its companions and that one answers affirmatively; to the other, the same. With those two votes it becomes the leader, and when it synchronizes its log with the node that had the green mark, it deletes that entry.

And that outcome would be very serious. That entry was already on a majority of nodes, which means a client had already been told OK, and it had probably even been applied in the application layer. It's a disastrous outcome: it's not that the system falls behind, but that it lost something it had already promised to the outside world.

The conclusion is immediate: that node can't be leader because it's out of date, because it has old information. There, in one line, is the reason the election restriction exists.

The symmetric situation shows how the algorithm avoids the disaster. The out-of-date node becomes a candidate and asks for votes. It asks one of its own for its vote, which is also out of date, and that one answers affirmatively. It asks the one that has the green mark for its vote, and that one rejects it: on receiving the `RequestVote` it notices that the candidate's log is more out of date than its own. With its own vote and the other out-of-date one's it gets to two, and that's not enough. That term is left vacant: there was no election, no one was elected, and we have to wait for a new timeout.

There's a detail that stays hidden: what a previous leader does if someone asks it for its vote. In this half there's no leader—there were three followers and one became a candidate—but if a new candidate managed to send a `RequestVote` to the previous leader, that leader would stop being leader and would give it its vote.

The reason lies in the terms. Let's suppose the whole system was in term seven and all five nodes knew it. When the network is cut, the candidate, on becoming a candidate, increments the term: it moves to eight. And a general rule of Raft, one that puts many other things in order, is that if a node is sent a message with a term newer than its own, it must assume that we're now in that term. If a message from term eight reaches the previous leader, it has to stop being leader, and then answer affirmatively or negatively depending on the state of its log.

From that rule follows an engineering warning. The system is sensitive to the timings being well chosen: with an election timeout that's too short, candidates are going to keep appearing all the time, interfering with the leader's work. And if a machine wants to cause failures deliberately, the procedure is simple: increment the term every so often and send `RequestVote` to the others; that's enough to depose the leader over and over and keep the system busy electing instead of working. It's worth clarifying that Raft assumes non-Byzantine failures, so it isn't designed to defend itself against malicious nodes. The paper does deal with a similar, non-malicious case in section 6: servers removed from the cluster can disrupt the leader this way, and the paper mitigates it by having a server ignore `RequestVote` if it heard from a current leader less than the minimum election timeout ago.

Let's go back to the partition, with term eight vacant. What follows is the predictable case, the one that makes the system recover: at some point the node that has the green mark is going to be the first one whose timeout expires. It's worth stressing that this is random: in theory this half could be left without a leader indefinitely as a matter of probabilities. Eventually the up-to-date node is going to try, and it's going to win.

When it runs, it moves to term nine, and not to eight, because when the previous candidate sent it its `RequestVote` that message told it we were in eight: it answered negatively, but it updated its internal term. This is exactly what the paper's figure shows where there are terms in which no leader appears and that consist only of an election phase.

The rest of the process is orderly. The candidate sends `RequestVote` to the other two and reports the state of its log; both answer affirmatively because it's up to date. It becomes the leader, and since the leader is the one with the up-to-date information, that green mark eventually propagates to the other two.

The direction of the asymmetry is easy to confuse looking at the diagram. The node that has the green mark never votes for the out-of-date candidate: it always rejects it. It's the other way around: it's the out-of-date ones that vote for the up-to-date one.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-06/eleccion-en-la-mitad-mayor.svg' | relative_url }}" alt="The election on the majority side of the partition">
  <figcaption>
    <span class="figura-label">Figure</span>
    the election on the majority side: S₄, out of date, runs; S₃, also out of date, gives it its vote, but S₅, which has the entry, denies it. On the other side of the partition, in gray, S₁ and S₂
    <span class="figura-ref">added to the notes; not on the whiteboard</span>
  </figcaption>
</figure>

And now the conceptual point. The entry marked in green was already committed; it was already on a majority since before the partition. Whatever the later outcome, what had to happen for the system to keep working is exactly what happened: that in the half that was restored the entry appeared on every node. If it was committed before, it's still committed now.

You might think it was a lucky coincidence that a copy happened to be left in the majority half. But it's not a coincidence: it's that mathematical condition we were talking about last lecture. The condition for committing is that a majority responds, and about majorities we said that any partition, wherever the cut falls, leaves only one half with a majority, and that that half is going to have at least one up-to-date node if the entry was written to a majority. It's not a lucky accident: it's guaranteed.

And the counterfactual closes the argument. If the commit hadn't been reached—if the leader had sent the entry to a single neighbor and at that moment the network had partitioned—that half was lost and the entry disappeared. But in that case the client couldn't have been answered either. The system doesn't lose anything it has promised.

## Uncommitted entries

Let's add another scenario, interesting for different reasons. The same cluster of five. The previous leader receives a request from the client, writes it locally and manages to write it on just one more server. And now another kind of failure happens: instead of the network partitioning, the leader crashes, which is equivalent to a partition with the leader alone on one side and everyone else on the other.

The four remaining nodes stop receiving heartbeats and are going to start an election among themselves. And here the situation is different from the previous one, which is what makes the case interesting: the green mark is on a single node; that entry was never written to a majority. If it were on two, it would be the story of the previous scenario.

Let's number the nodes: S2, S3, S4 and S5 are the four still running, and S2 is the one with the green mark.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-06/lider-caido.svg' | relative_url }}" alt="The cluster of five with the leader crashed">
  <figcaption>
    <span class="figura-label">Figure</span>
    the leader crashes: S₁ crashed with the entry stored only on it and on S₂, two out of five, so it never got committed
    <span class="figura-ref">notes p. 1, fig. 3</span>
  </figcaption>
</figure>

One possible case is that S2, the most up-to-date one, is the one that tries to become a candidate. It's worth stressing: it's random; any of those four can do it. If it's S2, it sends `RequestVote` to everyone and everyone votes for it, because its log is more up-to-date than the others'. S2 becomes the new leader and eventually sends that entry to everyone.

And here's the important observation, easy to overlook: that entry wasn't committed; it never was. And yet S2 has every right to be leader, and when it is, it sends the entry to everyone. That the entry ends up in everyone's log and committed is a direct consequence of having elected it. That tells us something relevant about Raft: an entry that wasn't committed can end up committed simply because the node that had it won the election, without any other node having had a say about it.

The mechanism by which it gets committed isn't the one you'd expect. The new leader doesn't declare it committed for having replicated it on a majority: Raft counts replicas to decide the commit only for entries from its own term. The ones it inherits from earlier terms become committed indirectly, when the leader manages to commit some entry of its own and, by the log matching property of the next section, everything before it is committed along with it. The fate of the green entry is the one we described, but the exact moment is when the new leader commits something of its own.

And why doesn't that compromise the correctness of the system? We have to analyze it from the client's experience. The client sent the request and never received a reply, because the entry wasn't committed anywhere, so it doesn't know whether it was committed or not. At most it's going to retry, and maybe a duplicate shows up. But since it was told neither that it was there nor that it wasn't, the system is free to decide.

And what Raft's authors decided is precisely that: that this leader can determine on its own that its log is the log. What would be serious is for it to delete entries that were already committed; here it doesn't delete anything committed, it adds entries that weren't.

That's the first case, and the more striking of the two: it shows well the unexpected situations that can come about.

The simple case is that the candidate is, for example, S3. It sends `RequestVote` to everyone. S2 rejects it, because S3 isn't more up-to-date than it is, but S4 and S5 vote for it, and with those two votes it becomes the new leader. Three of the four are already in sync with each other, so there's nothing to do with them; with the remaining one there is: the new leader is going to delete that entry from S2.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-06/candidato-si-y-no.svg' | relative_url }}" alt="Candidate S₃ receiving two yeses and one no">
  <figcaption>
    <span class="figura-label">Figure</span>
    the vote request with the leader crashed: S₃ runs; S₄ and S₅, which don't have the entry, tell it yes, and S₂, which has it, tells it no
    <span class="figura-ref">whiteboard p. 2, fig. 1</span>
  </figcaption>
</figure>

And why is it allowed to delete it? For the same reason as before: the client had sent it and hadn't received any reply. It may have been committed or it may not, and the client doesn't know.

And there lies the most uncomfortable point of the two scenarios: it depends on which timeout fires first. If S2 is elected first, the entry ends up committed and propagated to all five; if S3 is elected first, it ends up deleted. It's a practically nondeterministic outcome. But from the client's point of view we're not violating any restriction we've communicated to it, because we didn't communicate anything to it.

It's counterintuitive for two reasons at once: that both things can happen depending on who gets elected, and that a new leader can impose on the others entries they don't have and that end up committed. And yet it's exactly what the algorithm allows, and no inconsistency arises.

---
