---
title: "3. Quorums"
parent: "Lecture 5 — Raft I"
nav_order: 3
traducido_de: 8da776b
---

# 3. Quorums
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Quorum intersection

Everything we've been looking at is almost a special case of something more general: quorums. The word comes from Latin, same as the quorum in the Senate: we borrow the name and nothing else. Distributed quorums are a generalization of the concept of majority, and the sense in which they are one is easiest to see by looking at the property that justifies the word.

Let's go back to the same five nodes as always, with the read quorum and the write quorum both equal to three—the quorum of this system is three, though it could just as well be some other number. Let's say the quorum is the same as the majority, and let's set partitions aside for a moment, because the interesting feature of that configuration is a different one.

If we draw a circle around three of those nodes, that's a quorum, by definition. Now let's pick any other one, also of three. The main property is this: two quorums have at least one element in common. Mapping quorum to majority: two majorities always contain a node in common. It's almost obvious, and still it's worth stopping on. They don't have to be groups drawn close to each other: we can compare the first group of three against any other chosen as far away as possible, and they're also going to share an element. With five nodes and groups of three there's no room to build two that don't overlap.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-05/dos-quorums-se-tocan.svg' | relative_url }}" alt="Two majorities of five nodes that overlap in the middle one">
  <figcaption>
    <span class="figura-label">Figure</span>
    two quorums that touch: with five nodes, two majorities of three always share at least one node, here the middle one
    <span class="figura-ref">notes p. 3 / whiteboard p. 3</span>
  </figcaption>
</figure>

From there comes the corollary we care about: every majority has an up-to-date server, if the write went to a majority. It's easier to take apart with the same scene seen from the clients' side.

We have the five nodes and a client, C1, which sends the write `Wx1` to three of them; a majority answered OK, not all five. Then comes another client, C2, which wants to read. It sends `Rx` to one node, and from there it can get any value, because nothing guarantees that node is up to date: it may well be one of the two that were left out of the write. It sends `Rx` to another, and to a third, and among those three it's going to get the right value. If it read three nodes, it has the guarantee that one of them is going to return an up-to-date value, and that guarantee doesn't depend on luck: it comes from the intersection property.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-05/quorum-lectura-escritura.svg' | relative_url }}" alt="Write quorum and read quorum of three over five nodes">
  <figcaption>
    <span class="figura-label">Figure</span>
    write and read quorums of three over five: C₁ writes x = 1 on three nodes and C₂ reads from another three; the node that is in both quorums returns the current value to it
    <span class="figura-ref">notes p. 3 / whiteboard p. 3</span>
  </figcaption>
</figure>

There's another question left open, which Raft solves in a particular way: how C2 knows which of those three is the up-to-date one. Some versioning mechanism is needed, and that's a separate topic. What matters is that among the three reads, no matter how it picks the nodes, at least one had the most up-to-date version, simply because the write went to three.

Let's give them names: the read quorum—written R—is three, the write quorum—W—is too, and N is still five, the number of nodes we have.

Now the generalization, which we're not going to use in Raft but is worth having seen: quorum systems. Those three values have to satisfy a formula, `W + R > N`, which holds in the example above: 3 + 3 is 6, and N is 5. That makes it possible to design more flexible systems. If we wanted to read from two machines, writing to three is no longer enough: it can happen that the two we read don't have the up-to-date version. And the formula says so before we see it in the drawing, because 3 plus 2 is 5, and 5 is not greater than 5. We'll have to write to one more machine: `R = 2`, `W = 4`, N equal to five, and now the sum comes to 6.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-05/quorum-w4-r2.svg' | relative_url }}" alt="Write quorum of four and read quorum of two">
  <figcaption>
    <span class="figura-label">Figure</span>
    a write quorum of four and a read quorum of two: since W + R = 6 is greater than 5, the read always touches at least one node that has the write, here node 4
    <span class="figura-ref">notes p. 4 / whiteboard p. 4</span>
  </figcaption>
</figure>

The extreme case closes the scale. If we only want to read from one machine and know that it's up to date, the write has to go to all five nodes: with `R = 1`, the only W that pushes the sum past five is five. And that matches intuition: if I want to read from a single place and have what I read be up to date, I write to all of them, and if I couldn't write to all of them, the operation fails, because someone can always come along and read precisely the node that was left out.

{: .nota }
> `W + R > N` is the condition that guarantees that every read touches at least one up-to-date node, which is the corollary we care about here. The paper that gave rise to these systems—*Weighted Voting for Replicated Data*, by David Gifford, SOSP 1979—states two conditions, not one: it also requires `2W > N`, which is the one that makes two concurrent writes intersect and end up ordered. Without it, a system with `W = 1` and `R = 5` would satisfy the first formula and still allow simultaneous writes with no order between them. The three cases above satisfy both conditions, and the one Raft uses, `W = R = M`, always satisfies them.

This is also a form of replication we hadn't talked about, and one that is embedded inside the Raft protocol, even though it doesn't show up under that name: quorum replication.

In Raft's case we're not going to use anything unusual: we're going to use a majority. We have the special case where `W = R = M`, with M the majority. And one additional consideration is needed for everything to work well: N odd. With those three elements we can build a solid system, one that combines two properties.

## The operating principle of consensus algorithms

The two properties each hold on their own. The first: in the face of node failures or network partitions—if they all fail, the system can't operate—there's always a partition left with a majority, and that comes simply from the number of nodes being odd.

What we didn't give is the counterexample, which makes the need for that odd number obvious. With `N = 4` the majority is three, and the network can get partitioned right down the middle, leaving two nodes on each side: then neither of the two halves is any use.

And the odd number isn't an engineers' superstition: the fourth machine adds nothing. With three nodes the majority is two and the system tolerates one crashing. With four, the majority becomes three, so it still tolerates only one crashing. You pay 33% more hardware for exactly zero additional tolerance, and on top of that you open up the 2-2 split that didn't exist before.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-05/cuatro-nodos-n4-m3.svg' | relative_url }}" alt="Four nodes split two and two">
  <figcaption>
    <span class="figura-label">Figure</span>
    four nodes split two and two: with N = 4 the majority is M = 3, and neither half reaches it, so both are left in the minority
    <span class="figura-ref">whiteboard p. 4</span>
  </figcaption>
</figure>

Can it happen that there's more than one partition and no majority is left? It can, and Raft wouldn't tolerate that; though it depends on how the network gets partitioned. With five nodes, if the two cuts leave one group with a majority, that group is going to be able to keep operating; if they fall some other way, none of them will, and the system blocks until connectivity is restored. What matters is that Raft isn't going to behave incorrectly: none of the three groups is going to be able to elect a leader or make progress. One partition it's guaranteed to tolerate; two, it depends.

And there's an even more awkward case, even if it's a side note. In all of this we assume the partition is bidirectional. Let's imagine a client can send a message to a machine but the response can't come back. There the situation is ambiguous, and in Raft those cases are assumed not to exist: a partition is always, and in both directions, "I can't communicate with the other one and the other one can't communicate with me." If it were in one direction only, the case is doubtful, and Raft probably doesn't work.

The second property is just as interesting, and it's what all consensus algorithms are going to solve: the majority partition has at least one up-to-date node. Raft is based on the combination of those two properties.

Let's go back to the leader election example. If there are three nodes and the network gets partitioned down the middle, and besides electing a leader we do the writes waiting for a majority to let us know, then not only was that half able to elect a leader: on top of that, some node inside it is up to date.

And that's no small thing: that node is the one we're going to use to restore the whole system. What would be problematic is the opposite, having been able to elect a leader in the big half while the most up-to-date node—the one on whose account we already told the client OK—ended up on the other side of the cut. These algorithms work if the half that keeps working has the information we need.

That's why the majority shows up in two different places: when leaders are elected and when data is written. In both cases we're going to require a majority of responses, for different reasons, and it all fits together very elegantly.

That way of fitting together is also the reason distributed algorithms are hard. They're a puzzle that you understand as a whole when all the pieces fit, and that's where all the properties come from. You come up with a problematic scenario, and the answer is that the algorithm provides for another action that makes that case impossible; then you come up with another one, and another part of the algorithm shows up that prevents it too. That's why it's worth underlining this paper and reading it several times: it is, in that sense, the hardest of them all. There are going to be many moments when you think the algorithm is wrong, and then understand why it does work. The happy case, which comes next, is very simple; the failure cases are the complicated ones.

## How many failures can be tolerated

All of this is for tolerating failures, so it's fair to ask what tolerance we get. Thinking about individual nodes that fail, what we're going to tolerate is at most a minority failing.

The numbers are straightforward. With `N = 3` at most one node can fail: the majority is two, so the minority is one. If two out of three fail, we can no longer make progress, and the situation is similar to a network partition. With five we tolerate two failures; with seven, three.

The number of failures we want to tolerate defines, then, how many nodes we want. And the more we want to tolerate, the more expensive the solution becomes, on two fronts. On the one hand you have to provision seven machines to tolerate three failures: 133% more hardware than the three with which you tolerate one. On the other, with seven the algorithm has to exchange many more messages: the majority is four, so each write goes from waiting for two responses out of three to waiting for four out of seven. The hardware doubles and the number of machines that have to take part in each operation doubles, all to go from tolerating one failure to tolerating three.

What you see most in practice is `N = 3`, and `N = 5` in some very important cases. Systems with seven nodes are practically never seen.

---
