---
title: "3. The criterion for a more up-to-date log"
parent: "Lecture 6 — Raft II"
nav_order: 3
traducido_de: 9ee61c5
---

# 3. The criterion for a more up-to-date log
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


The first section left two explicit debts: we said that to vote for a candidate you have to check that its log is more up-to-date than your own, and both times we made it clear that the precise definition would come later. The notion we had been using informally is now stated precisely, and then we're going to apply it to the most complex example the paper has.

## Election restriction

The restriction has a name of its own, the *election restriction*, and it consists of two conditions that are applied in an order that turns out to be significant.

The first: the term of the last entry in the candidate's log has to be greater than the term of the last entry in my log. Greater, or more precisely greater than or equal, because if it's equal there's still something left to decide. The second condition settles that case: if we're both in the same term, the longer log wins, or one of equal length.

Stated that tersely, it confuses more than it clarifies. Let's look at an example with three servers, without indices because they aren't relevant: the only thing that matters is the terms. S1 has three entries, from terms 5, 6 and 7; S2 has two, from terms 5 and 8; S3 has the same as S2. The contrast is what's interesting: S1 is the longest, but its last entry is from term 7; the other two are shorter, but their last entry is from 8.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-06/logs-567-y-58.svg' | relative_url }}" alt="Logs 5 6 7, 5 8 and 5 8">
  <figcaption>
    <span class="figura-label">Figure</span>
    three logs for the election restriction: S₁ has the longest one, but its last entry is from term 7; S₂'s and S₃'s are from 8, and that's why they're the ones that can be elected
    <span class="figura-ref">notes p. 3, fig. 1 / whiteboard p. 3, fig. 2</span>
  </figcaption>
</figure>

Suppose someone was the leader, that it crashed, and that now the three are going to elect a new one. If S2 becomes a candidate, S1 says yes because term 8 is greater than 7: the first condition, and that's enough. With S3, 8 is equal to 8, so the first one doesn't decide anything; the second one comes in, and since both logs have the same length—and being equal is enough—S3 also says yes. S2 can be elected, and so can S3, because it's in the same situation.

The one that won't be able to is S1: the other two reject it because 7 is less than 8. S1 will never be able to be leader, despite having the longest log of the three.

What's left is to see how you get to a situation like this and why the rule makes sense. At first the system had been running normally and S1 was the leader. At some point it crashes suddenly and recovers right away; on recovering it receives a request and puts it in its log, which is the entry from term 6. It crashes and recovers again, becomes leader once more and puts in the 7. So far it hasn't managed to make anything progress: those two entries are only on it. Then it crashes again, and one of the other two, it doesn't matter which, is elected leader.

The immediate line of reasoning is wrong, and it's worth watching it fall apart. You might think that for another one to be elected, S1 has to stay down for a while, because otherwise it would run and the other two would reject it. But that's not necessary: in a cluster of three, a single vote is enough. One rejects it, the other votes for it, and with that one vote from someone else it becomes leader even though the other one is up and running.

And with that we're already in term eight. How do the nodes know? Because they were exchanging messages while voting earlier, and those messages kept telling them the term.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-06/traza-cronologica.svg' | relative_url }}" alt="The sequence of crashes and elections that leads to those logs">
  <figcaption>
    <span class="figura-label">Figure</span>
    how you get to those logs: S₁, the leader, replicates the 5; then it writes the 6 and the 7, each in a different term, and crashes before replicating them; in term 8 S₂ is elected leader and its 8 reaches S₃
    <span class="figura-ref">notes p. 3, fig. 2</span>
  </figcaption>
</figure>

And what does that situation imply? That we have an 8 in two places, and if an 8 is in two places in a cluster of three, it's already on a majority. Maybe the client hasn't been told, but we have no guarantee about that either way: that 8 may have been committed, and if it was committed, we can't delete it.

That's where you see why the order of the conditions is what it is. If the restriction were simply the longest log, S1 could become leader at this moment, and in doing so it would delete those two 8s to put a 6 and a 7 in their place. The serious part is that it would delete an 8 that was already committed. That's why the term goes first and the length second.

There's a reasonable doubt left: what happens when there are two essentially equivalent candidates, with the same term and everything else equal. The paper doesn't set any priority between them: each node votes for at most one candidate per term, the first one that asks (section 5.2). The authors considered a ranking system among candidates and discarded it because it created subtle availability problems; they preferred randomized timeouts because they're easier to understand. What matters, in any case, is that anyone can be a candidate, that many are eligible, that the final outcome of the log is going to be different depending on which one is elected, and that Raft is still going to be correct regardless of who wins, as long as the condition is respected. And the condition, stated from the voter's point of view—which is the best way to remember it—is this: the one I'm voting for can't have a term lower than mine, and if the terms match, I can't be the one with the longer log. With that condition everything works, and it's proven.

## The paper's extended example

Now let's look at the paper's most extensive and complex example: Figure 7. A cluster of seven machines, which is perfectly valid. The top machine, the leader, crashes, and we're left with the considerably tangled configuration the paper draws. You have to study it for a good while to convince yourself, but you can end up in a mess like that.

Let's pin down the state, because without keeping it in mind none of what follows can be followed. Six machines are left and we're going to look at indices 1 to 12. The one that crashed had ten entries: three from term 1, two from 4, two from 5 and three from 6. A has nine: the same, except it's missing the last one, so its last entry is from term 6. B has four: the three 1s and a 4. C has eleven: everything the crashed machine had plus one additional entry from term 6, four 6s in total, so its last one is also from 6. D has twelve: up to index 10 the same as the crashed one, and then two entries from term 7. E has seven: three 1s and four 4s. And F, the bottom one, has eleven, and they're the ones that stray furthest from the rest: three 1s, three 2s and five 3s, so its last entry is from term 3.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-06/ejemplo-extenso-estado.svg' | relative_url }}" alt="The logs of Figure 7 of the paper">
  <figcaption>
    <span class="figura-label">Figure</span>
    the extended example, Figure 7 of the paper: seven machines, the crashed leader on top, in gray, and the logs of A to F over indices 1 to 12
    <span class="figura-ref">added to the notes from Figure 7 of the paper; not on the whiteboard</span>
  </figcaption>
</figure>

The question is which of those six could be elected leader, and we're going to analyze them one by one. First, the arithmetic: with seven machines you need four votes, one is its own, so three machines have to vote in favor.

Let's start with A. B votes in favor: its last entry is from term 4 and A's is from 6, so the first condition decides it without further ado. With C the case gets interesting, because it's the first time the second condition actually comes into play. At first glance it would seem that it also votes in favor, but no: the term is the same, a 6 in both cases, and when they match the longer one wins. C has eleven entries and A has nine, so it rejects it. D also rejects it, and that case is straightforward: its last entry is from term 7. E and F vote in favor, because both have older terms. Three votes from others: A could be leader.

And what happens when A syncs with the others? By definition, all of its entries are eventually going to be committed. But it's also going to delete entries: entries of C, entries of D, and everything of F's, because none of that matches its version. And here's the point: none of the ones it deletes were on a quorum, on a majority. On the other hand it's not going to delete any of the 4s or any of the 5s, and to do that count right you also have to count the machine that crashed, because its log existed. That means that, in the end, it doesn't compromise anything.

The difference between A and C is where you trip up: they seem to be in the same situation and they're not. The condition applies first one part and then the other. The voter votes in favor of the candidate if it has a greater term; but if the term matches, the one with the longer log wins. Put the other way around, which is how it's best seen: same term, and if I ask for the vote and the other one has a longer log than mine, it's going to reject me.

And does that imply that one has more entries to commit than the other? What the condition guarantees is something else: if it's respected, whoever is elected leader can't delete anything that's committed. The paper proves it by contradiction in section 5.4.3: the committed entry is on a majority and the new leader received votes from another majority, so at least one node has the entry and also voted for it; the election restriction makes it impossible for that leader not to have it. F's case makes it obvious: it has entries from term 2 and from term 3 that appear only there, nowhere else. If the condition were only the length, F—with its eleven entries—would become leader and produce a catastrophic result, deleting everything that was already committed.

The result can't be seen at a glance, because in some cases they vote in favor and in others against; the general proof is in section 5.4.3 of the paper. But there's something very important to take away from the figure: there isn't a single possible result, there isn't a single possible leader. Several can be elected, and depending on who it is, some entries get deleted and others don't. The guarantee is that something that had already been written on a majority is never going to be deleted; but entries that were in only one place can also get written.

D's case shows it clearly. The machine with the 7s can also be elected, and in fact the whole cluster votes for it without exception, because its term is the highest in the figure. If D wins, it's going to rewrite a good part of the cluster: on one it puts a 6 and two 7s; on another it deletes an entry and puts a 7 and then another 7; and on the bottom one it deletes everything and puts the complete sequence. Some machines that would seem unable to be leader can be, and change everything else. And yet, if you go over everything D wrote, nowhere did it delete anything committed.

Let's look at the same diagram from another angle and ask ourselves which entries were committed. The first three, the ones from term 1, are on all the nodes. The 4 is in many places. The two 5s are on four machines, which out of seven is still a majority. And the two 6s also reach a majority, and for that count you have to count the machine that crashed. From indices 1 to 9, then, everything is committed, and those are the entries that could never be deleted. From index 10 on there's no guarantee at all.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-06/ejemplo-extenso-comiteadas.svg' | relative_url }}" alt="The committed entries of the extended example">
  <figcaption>
    <span class="figura-label">Figure</span>
    what's committed in the extended example: up to index 9, the leader's entries are on a majority of the seven, counting the crashed machine's log; from 10 on there's no guarantee
    <span class="figura-ref">added to the notes from Figure 7 of the paper; not on the whiteboard</span>
  </figcaption>
</figure>

Whoever is elected leader and changes the other logs will never be able to touch those marked entries. And the other way around, which is the other half of the observation: despite being committed, there are servers that didn't have them, so whoever is elected, those positions are going to have to be rewritten with the correct values: where a 4 is missing a 4 will have to be put, and where the 5s are missing, the 5s. That's what's remarkable about the math that underpins all this: what was already committed is going to stay committed regardless of who is elected.

To finish, the rest of the candidates. B is going to lose in every case: A, C and D reject it, and so does E, because with the same term 4 in the last entry E is longer. The only one that votes in favor is F, and two votes counting its own aren't enough. E doesn't make it either: B and F vote in favor, but A, C and D reject it. And F, obviously, doesn't either, because it's very out of date: no node votes for it.

So the possible leaders are A, C and D, and all three have in common at least the committed entries we marked before. That's an important property of the algorithm, and that figure deserves to be studied carefully.

## Repairing the followers' logs

About that same example some questions were left pending, and it's worth addressing them because they take on a case the previous section didn't cover.

The first: if A is elected leader, when does it sync its log? Let's go over what it deletes: C's extra 6, D's two 7s, and all of F's divergent entries. It deletes them safely, because none were committed: to be committed an entry has to be on four machines. The 6 at index 10 is on three—counting the crashed one, and it's worth stressing that it gets counted, because the system keeps running with one machine down but its log existed—and three wasn't enough. D's 7s and F's divergent entries appear in only one place, so they can be deleted without consequences.

But the specific question was something else: does it delete that as soon as it's elected leader, or as new entries come in? The latter. As soon as it's elected it doesn't delete anything. When new entries come in and it tries to do `AppendEntries`, the followers are going to answer that they can't accept them because they're out of date, and that's where it starts backing up in each of those logs, one entry at a time, and eventually sends them everything at once.

Let's look at the concrete exchange. As soon as A is elected, A tries to send entries to C and to D. You have to pay attention to the term: if A is elected, we're already going to be in term eight, because to run it had to increment it. So what it sends is a new entry from term 8, with `prevLogIndex` 9 and `prevLogTerm` 6, which are the index and term of its last entry.

And here something shows up that we hadn't seen before, and it's the most valuable part of the walkthrough. The reasoning you make at first is that C is going to reject it, because index 9 is not index 11: the leader points to a position that isn't C's last one, C is further ahead, and so they'd have to back up. For a moment it looks as though Raft doesn't work in this case. But there's nothing to back up: C notices that at position 9 it does have a 6 and that what it has extra comes after that point. Up to index 9 the match is perfect, so it can accept the entry directly and restore itself on its own. The only thing it needs to check is what's before the new entry, and that's correct.

The rule, stated all at once, is this. The leader is rejected when the leader has to send it more entries. But if the log has extra entries, the tail of that log is truncated and the new entry is accepted directly. At index 9 there's a 6, which is exactly what the leader indicated, so the term-8 entry is placed at index 10. And the two 6s left over at the end? They get deleted, and that's correct: if we elect A as leader, one way or another those entries were going to be lost, because syncing goes in that direction.

There are two operations that are easy to confuse, because you tend to imagine that the follower keeps overwriting as each packet arrives. Truncating the tail is direct: the follower notices that it matches at the point the leader pointed it to, discards what it has after it and writes the new stuff, all in a single step. Rewinding backwards is the other operation, and that one does go one entry at a time.

The other two followers are cases of rewinding proper. Let's start with F, the most obvious because it's the most divergent. The leader tells it index 9, term 6, and F rejects it; index 8: rejected; index 7: rejected; index 6: rejected; index 5: rejected; index 4 doesn't work either, because there F has an entry from term 2. And only with index 3, term 1, does it accept: those first three entries are the only ones both share. Then it sends everything at once and they sync up. It has to go backwards, one entry at a time, but when it reaches the matching point the complete block travels in the same message: the 4, the 5, the 6 and everything after it all at once. And the entries F had further ahead it deletes directly.

Something similar happens with E, although the walk is shorter: it keeps rejecting until it reaches index 5 with term 4, where the two logs match, and there it deletes what it has extra. There E deletes the rest and writes the correct sequence, the 5s and the 6s it was missing.

There's an objection to this result that's worth taking seriously, even if it doesn't have a definitive answer. It's striking that entries get lost from the servers that are furthest ahead: if one of those were elected leader, practically no data would be lost and the long-term loss rate would go down. The paper doesn't discuss exactly that alternative, but it does explain the design criterion behind it (section 5.4.1): other algorithms, like Viewstamped Replication, allow electing an incomplete leader and then transferring the entries it's missing to it, at the cost of additional mechanisms. Raft prefers the leader to already have all the committed entries from the moment it's elected, so that entries flow in only one direction, from the leader to the followers. And there's also a consequence to keep in mind: entries that had never been confirmed to the client are going to be committed, because those 6s that were on three machines could never be confirmed to it.

And since everything is connected to everything, this example closes back on the first one of the lecture. Suppose several of the machines that had the correct information crash and only one is left with the up-to-date log—and up-to-date log means, by definition, the one that has what was committed. The only option is for that one to be elected leader. It resembles the first diagram at the beginning of the lecture, the one with the partition where a single node on the majority side had the committed entry: the others will never be able to be elected, because it's going to reject all of them. There the algorithm adjusts itself so that only whoever has the committed entries can be leader.

And if that machine also crashes, the last one that had the complete log, then no leader is going to be elected anymore, because the majority limit is exceeded: three machines are left running and we need at least four to be able to keep making progress. At that point the system is stuck, without a leader. And that's what matters: it's not that a leader gets elected that deletes committed entries, but that none gets elected.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-06/ejemplo-extenso-truncado.svg' | relative_url }}" alt="A, now leader, syncs C and F">
  <figcaption>
    <span class="figura-label">Figure</span>
    truncating and rewinding: A, now leader, sends C the term-8 entry with prevLogIndex = 9, and C, which matches there, discards in a single step the two 6s it had extra; with F it backs up one index at a time down to 3 and then sends it the whole block from 4 on
    <span class="figura-ref">added to the notes from Figure 7 of the paper; not on the whiteboard</span>
  </figcaption>
</figure>

All of this resembles a puzzle where Raft is always right, because it's mathematically proven that the system is going to work. You still keep analyzing cases, to see what happens in one situation or another, and the system always restores itself on its own, if it's correctly programmed. What's left is the asymmetry of truncation: going forward you truncate directly, in a single step; going backward you have to go one entry at a time, with the optimizations we already discussed.

---
