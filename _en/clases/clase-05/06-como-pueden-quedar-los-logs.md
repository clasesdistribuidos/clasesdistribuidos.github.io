---
title: "6. Log divergence"
parent: "Lecture 5 — Raft I"
nav_order: 6
traducido_de: 8da776b
---

# 6. Log divergence
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Election restriction

The second of those conditions—vote only for up-to-date candidates—looks like a minor precaution as long as you don't see what happens without it. So we need a couple of examples of what a log can look like after a few failures. The first is the same one used by the MIT course, whose lectures are on YouTube.

Let's start with the state we want to reach. We have three servers, S1, S2 and S3, with each one's log as a row of slots. Let's recall the convention: the number in each slot isn't the data, it's the term in which it was written. S1 has a single entry, from term 3; S2 has two, both from term 3; and S3 also has two from term 3. Something we'll be able to prove later on and that for now we take as given: if two servers have two entries from term 3, their content is guaranteed to be the same. They aren't just any two entries on each one; they're the same ones.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-05/logs-iguales.svg' | relative_url }}" alt="Logs of three servers in which S₁ is missing an entry">
  <figcaption>
    <span class="figura-label">Figure</span>
    the logs after a failure: S₂ and S₃ have two entries from term 3 and S₁ is missing the second; either of the two more complete ones can be the next leader
    <span class="figura-ref">notes p. 8 / whiteboard p. 8</span>
  </figcaption>
</figure>

How do we get there? Let's draw the three timelines, with a square for each entry a server writes to its log, with the term inside, and a cross where a machine dies. Let's assume the leader is S2. It could be S3 as well; with S1 as leader, on the other hand, we don't get anywhere. At the start the three logs are empty. The leader takes the first entry of term 3, stores it in its log and sends it to the other two, which write it. Then a second one comes along: it writes it locally and sends it to one of them, which writes it too. And when it's about to send it to the other, it dies. That leaves us with exactly the three logs described above. That's what matters: that state, which looks like an unlikely accident, is reachable.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-05/replicacion-con-falla.svg' | relative_url }}" alt="The leader replicates two entries and dies before sending the second to S₁">
  <figcaption>
    <span class="figura-label">Figure</span>
    how those logs come about: S₂, the leader, replicates the first entry to both followers and the second only to S₃, and dies before sending it to S₁
    <span class="figura-ref">notes p. 8 / whiteboard p. 8</span>
  </figcaption>
</figure>

What comes next is worth holding on to, because it's the general technique for analyzing these situations: let's have the leader die and come back to life immediately. When it comes back it has forgotten it was leader—it comes back as a follower—and eventually a new election starts among the three.

And here's the key: not just any of the three can be leader, because one of the things the leader does is synchronize the others' logs with its own. If S1, the one with a single entry, were elected leader, what it would try to do is delete the two entries the others have and it doesn't.

What's the problem? It may be that the previous leader already told the client the operation went through, because it already had that entry in two places out of three, a quorum. It may also be that it hadn't answered anything yet: we don't know what the client knows. But the worst case is the first one, and it being possible is enough. We told the client its operation was in, and then we deleted that entry. That can't be done.

The condition we arrive at is that the leader can be either of the two that have both entries, but never S1, because committed entries can't be deleted.

And this way it's very easy to know what's committed, because committing in Raft doesn't depend on the commit messages: it's by definition. If a log entry is in a majority of logs, it's committed and can never be deleted again. The ultimate reason isn't even the client's: if it's committed, it may already have been applied to the layer above, and deleting it would leave the application inconsistent with the log. That's even worse.

{: .nota }
> As a general definition this isn't enough, and that's exactly what figure 8 of the paper shows: an entry from an earlier term replicated on a majority can still be overwritten. Raft requires the entry to be from the current leader's term to consider it committed; those from earlier terms become committed indirectly, when a later entry from the current term is committed. For the case we're analyzing the reasoning holds all the same.

## Divergent logs

The second example is more complicated, and there the log ends up in a stranger state. Let's start from the case we just built and add a couple more failures to it. The state we're going to reach is this one: S1 has a single entry from term 3; S2 has two from term 3 and a third from term 4; and S3 has two from term 3 and a third from term 5. Those last two rows deserve a pause: two servers have, in the same slot, the third, different terms: one a four and the other a five. The logs have diverged.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-05/logs-divergentes.svg' | relative_url }}" alt="Logs with a 4 and a 5 at the same index">
  <figcaption>
    <span class="figura-label">Figure</span>
    divergent logs: at the third index, S₂ has an entry from term 4 and S₃ one from term 5; S₁ is missing the last two
    <span class="figura-ref">notes p. 8 / whiteboard p. 9</span>
  </figcaption>
</figure>

How do two logs end up different? Let's go back to the three timelines and assume the first leader is S3. It writes the first entry of term 3 and sends it to the other two, so all three end up with it. Then a second one from term 3 comes along, and it manages to send that one to only one of them, S2, which writes it. And then it dies, and nothing is heard from it for a long time.

Eventually a second leader is elected, which is going to be S2. A request reaches that leader, it stores it in its log as an entry from term 4—the term is different because there was an election in between—and dies immediately after writing it, without managing to send it to anyone. Now both leaders there have been are dead.

Then the first one comes back to life, just at a moment when there's no leader. A new election starts, it's elected leader again, and it writes an entry from term 5 in the same slot where the other had written its four. And that's as far as it gets: it dies again without sending it to anyone. Then all three come back to life, and that's how we reach the state drawn above. The walk-through serves to show that it's possible to reach states as unintuitive as this one, with machines that die and come back to life constantly.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-05/dos-lideres-y-falla.svg' | relative_url }}" alt="Two successive leaders that crash leaving divergent logs">
  <figcaption>
    <span class="figura-label">Figure</span>
    how the divergent logs come about: in term 3, S₃ replicates two entries, the second only to S₂, and dies; in term 4, S₂ writes a 4 and dies without sending it; in term 5, S₃ comes back, writes a 5 and dies again
    <span class="figura-ref">notes p. 8 / whiteboard p. 9</span>
  </figcaption>
</figure>

From that point several things can happen, and the details are a topic for next lecture, but the setup can be laid out here. For the same reason as before, the four and the five aren't committed: neither is in a majority of logs. That means two things. First, that S1 can't be elected leader under any circumstances. Second, that the two remaining candidates have different contents at the end of their log.

What Raft does at this point is interesting: the election algorithm can elect either of the two. Suppose it elects the one with the four, S2. It's worth being precise about what makes it eligible, because it isn't having the most up-to-date log of the three: S3's beats it, because it ends in a five. The rule asks that its log be at least as up to date as that of a majority of nodes, and S2 meets that: it's more up to date than S1, and with its own vote plus S1's it gathers two out of three. S3 wouldn't vote for it, and it doesn't need to.

And what does that new leader do? With S1 it's easy: it sends it the entries it's missing, the second from term 3 and the one from term 4. With the other the case becomes less obvious. It sees that the first two match, and here comes the counterintuitive part: it deletes the entry from term 5 and puts a 4 in its place. Seen from outside it looks controversial. And it works.

Why does it work? We have to go back to the situation in which the three logs were left divergent. The four's entry wasn't on a majority of nodes, and even so its owner was elected leader. And if it isn't on a majority, we never answered OK to the client: it got absolutely no answer, so it doesn't know whether that entry was committed. And the same goes for the five's.

Since neither of the two was approved—nobody was told it was committed—what Raft can do, and this is the hard part to accept as legitimate, is pick either of the two and decide after the fact that that's the one that will end up committed.

In the example, the four's entry ends up committed and the client never found out. And from its point of view it makes complete sense: it sent the entry and received no reply. What Raft is telling it by not replying is that maybe it committed it and maybe it didn't, and that it can't say anything about it. At most the client can do a retry, or a read to check whether it's committed. But without an OK, the client doesn't know.

And that holds in both directions, which is what closes the argument. The client didn't know whether the four's entry was there or not, and it ended up committed. It didn't know about the five's either, and it was decided that it doesn't stay committed. In both cases the client was in the same ignorance, and in both Raft was free to settle it either way. The end result is that the three logs end up synchronized with the same three entries: two from term 3 and one from term 4.

Everything we saw today is a consequence of a single arithmetic fact: an odd number of nodes, combined with the half-plus-one rule, produces an asymmetry. Any cut of the network yields exactly one half with a majority and one without, and that lets each one decide on its own, without communicating with the other, which of the two it's meant to be. Everything else follows from there. The candidate needs a majority of votes because two majorities can't coexist in the same term, and from there also comes the voter casting one vote per term and only for up-to-date candidates. The leader waits for a majority of ACKs before committing because any future election is going to contain at least one node that has that entry. And even the freedom to delete S3's five comes from there: if the entry never reached a majority, nobody could have received an OK for it, and what nobody promised can be undone. The other half of the algorithm—how logs like the ones we just described get synchronized—is for next lecture, and by then the paper should already have been read: understanding it takes at least a week of reading, so it's worth starting now.
