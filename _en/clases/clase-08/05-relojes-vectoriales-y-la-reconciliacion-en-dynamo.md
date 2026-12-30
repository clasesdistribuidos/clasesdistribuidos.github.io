---
title: "5. Vector clocks and reconciliation in Dynamo"
parent: "Lecture 8 — Dynamo and logical clocks"
nav_order: 5
traducido_de: ea01b7c
---

# 5. Vector clocks and reconciliation in Dynamo
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Vector clocks

The algorithms built on top of Lamport clocks tend to be complicated, precisely because the relation we have to work with is limited: an implication in one direction only. It would be so much better if it held the other way around, if from `C(a) < C(b)` we could conclude that a happened before b. But it works exactly the other way around: if we know that was the order of the events, then the numbers will come out right; but the numbers coming out right guarantees absolutely nothing about the order.

The solution to that problem is quite a bit easier to understand than what came before. They're called *vector clocks*.

The spirit is the same: we want a mechanism to detect precedence between events. The interesting part is that now the strong property, the one we were left missing, is going to hold: a happened before b **if and only if** `V(a) < V(b)`. In both directions, not just one.

That `V(a)` is no longer a lone counter: it's a vector, an array of numbers, one for each node in the system. If we have three nodes, each vector is going to have three positions, and the numbers it holds will in general differ from one another. The only thing that matters is that the number of elements matches the number of nodes in the system.

There are three rules, with one clarification first: all the counters start at zero. Lamport's also started at zero, even though we didn't say so explicitly; here the starting point is an entire vector of zeros. The first rule is that just before a local event happens the counter is incremented, and the interesting part is which one: the one in the node's own position. If there are three positions, one belongs to this node, and that's the only one it touches; the other two stay as they were. The second is that the whole vector is included in every message, just as with Lamport the counter was sent. And the third is that, on receiving it, you apply the same rule as in Lamport, but treating each position of the vector as an individual Lamport clock.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/reglas-vector-clocks.svg' | relative_url }}" alt="Rules VC1 to VC4">
  <figcaption>
    <span class="figura-label">Figure</span>
    the rules of vector clocks: the vector starts at zero, each process increments its position before each event, each message carries the whole vector, and on receiving you take the maximum component by component
    <span class="figura-ref">rules VC1 to VC4 from Coulouris, cropped on whiteboard p. 8</span>
  </figcaption>
</figure>

It's much easier to see with an example. We have three processes and they all start at `(0,0,0)`.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/vector-clocks-ejemplo.svg' | relative_url }}" alt="Figure 14.7 from Coulouris">
  <figcaption>
    <span class="figura-label">Figure</span>
    vector clocks in Figure 14.7 from Coulouris: each event records its vector; m1 carries (2,0,0) to the second process, which ends up at (2,1,0), and m2 carries (2,2,0) to the third, which had (0,0,1) and moves to (2,2,2)
    <span class="figura-ref">Figure 14.7 from Coulouris, cropped on whiteboard p. 8</span>
  </figcaption>
</figure>

In the first process an event happens: its position goes up to one and the vector ends up at `(1,0,0)`. Then another one happens—sending a message—and that same position goes up to two: `(2,0,0)`. That vector, just as it is, travels along with the message.

On the other side, the second process receives it and has to combine the two vectors, its own and the one that arrived, treating each position as an independent Lamport clock. Its vector was at `(0,0,0)`. For the first position it compares its zero against the two that arrived, and the two wins. For the second, which is its own, it increments it by one; since the message carried a zero there, the one stays. The third stays at zero. The result is `(2,1,0)`.

Further down, in that same process, another local event happens: it increments its own counter, the second, and the vector ends up at `(2,2,0)`. And from there another message goes out, taking that vector along with it.

Meanwhile, in the third process a stray event had happened, one that has nothing to do with any of the above: its vector went from `(0,0,0)` to `(0,0,1)`. When the message from the second process arrives, that receive event has to merge its vector with the one that arrived. It compares its zero against the two and the two stays; it compares its zero against the two and the two stays again; and the third position, which is its own and was one, it increments to two and compares with the zero the message carried: the two wins. The result is `(2,2,2)`.

Compared with other things you come across in the degree, the logic is simple. What may not be so easy to see is why it works, and we're not going to go into that. What does matter is how two of these vectors are compared, because that's where all the interesting stuff is: by comparing them the right way we get exactly what happened before what, and what is concurrent with what.

Informally, for there to be a precedence relation between two vectors two conditions have to hold: all the elements of one have to be greater than or equal to those of the other, position by position, and at least one has to be strictly greater. The second is needed because if they were all equal we'd be talking about the same event, and that can't happen.

On the example it checks out right away. The event that ended up at `(2,2,2)` happened after the one that ended up at `(2,2,0)`: two is greater than or equal to two, two is greater than or equal to two, and two is greater than zero. All greater than or equal, and the last one strictly greater: there's precedence. Something similar happens comparing `(2,1,0)` with `(2,2,0)`: the two and the two are equal, the one is less than the two, the zero and the zero are equal, so there's precedence too, in the expected direction.

The interesting case is the other one. Let's compare `(2,1,0)`, the receive event of the second process, with `(0,0,1)`, the stray event of the third. Two is greater than zero, yes. One is greater than zero, yes. But zero is not greater than one. There the comparison didn't come out right, and when it doesn't hold that all of them are greater than or equal, what we have are two events that were concurrent.

That's what makes the mechanism truly powerful: it not only lets us detect precedence, it also lets us detect which events were concurrent, which ones have no relation at all between them. It's far more powerful than Lamport clocks.

Written more mathematically, there are two statements. The first is that `V(a) < V(b)` if and only if a happened before b, and we call that **causality**. The second is that if `V(a)` is not less than or equal to `V(b)` and `V(b)` is not less than or equal to `V(a)` either, then a and b are concurrent, `a ∥ b`, and we call that **concurrency**. The second has an oddity: with ordinary numbers it couldn't happen, because given any two of them one is always less than or equal to the other. With vectors it can happen that neither of the two comparisons holds.

Both names are worth remembering, causality and concurrency, because they're exactly the two cases Dynamo needs to tell apart. The whole lecture was to get to this point: what follows is how Dynamo uses them to detect when there was causality between two writes and when there was concurrency.

## Writing without conflicts: one clock per key

Back in Dynamo, we already have the ring with its nodes, we already know that a key falls at some point on the circle, and we've already defined the replication group in charge of it. For what comes next let's draw those three nodes separately: they're still on the ring, but the ring no longer matters.

Writing something new works like this: one of the three is chosen, it's sent the value you want to write—a `put(k1, v1)`—and that node writes it locally. And here a point comes up that we hadn't mentioned yet and that's where the clocks come in: each key is associated with a vector clock. Since `k1` didn't exist until just now, Dynamo internally stores the key, the value `v1`, and in addition initializes a clock of its own for that particular key.

The chosen node is what the paper calls the coordinator, and what it does is increment its own position among the three numbers of the vector. If the one chosen was the middle one, the clock ends up at `(0,1,0)`. Then it replicates: it sends its two fellow nodes the key `k1`, the value `v1` and the same vector `(0,1,0)`, and they write it too.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/primera-escritura.svg' | relative_url }}" alt="The first write in Dynamo">
  <figcaption>
    <span class="figura-label">Figure</span>
    the first write of a key: the node that receives the put becomes the coordinator, increments its position, ends up at (0,1,0) and replicates key, value and vector to the other two
    <span class="figura-ref">notes p. 9, fig. 1 / whiteboard p. 9, fig. 1</span>
  </figcaption>
</figure>

Why does the one receiving that accept it? This case is easy: it sees that it doesn't have that key and accepts it directly. But the reasoning that matters is the hypothetical one: if it did have it, it would have a vector associated with it, and that vector would come before the one it's being sent, so it would end up accepting it anyway. That's where you start to see what these vectors are going to be good for.

That's the happy case of a new item. And everything that follows is also going to be the happy case.

## Update and opaque context

Updates in Dynamo can't be done blindly. You always have to get the key first, modify it, and only then put it back; it's similar to what we saw in ZooKeeper with optimistic locking. We can't take for granted that the key exists and send the new value directly.

The concrete sequence goes like this. First we do a `get(k1)`, and that returns two things to us: the value and the vector clock that key has associated with it at that moment. The clock doesn't come on its own, and here there's a detail the paper takes the trouble to explain: it comes inside an opaque field it calls the context. Opaque means we have no reason to interpret it and no right to depend on its format: to us it's a string of bytes with no meaning. Why does it send it to us, then? So that we end up giving it back.

Then, when we do the `put(k1, v2)`, we have to send it the same vector clock it had originally given us: the context goes and comes back intact. That serves, in principle, to know whether there are two clients modifying the same key concurrently: it's the same idea as optimistic locking.

But the interesting part is what happens when that request arrives. We have the three nodes again, and to complicate it a bit let's imagine that this time a different coordinator from the previous one is chosen, and that the `put` lands there.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/update.svg' | relative_url }}" alt="The update with the context">
  <figcaption>
    <span class="figura-label">Figure</span>
    the update with context: the get returns v1 together with the vector (0,1,0), the client returns it intact in the put of v2, and the coordinator that receives it ends up at (1,1,0) and propagates it; the replicas see that (0,1,0) precedes it and replace the version
    <span class="figura-ref">notes p. 9, figs. 2 and 3 / whiteboard p. 9, fig. 2</span>
  </figcaption>
</figure>

On receiving it, that coordinator sees that the clock we're sending it is `(0,1,0)`, and that's consistent with the one it has stored, which is also `(0,1,0)`, because the coordinator from the previous time had sent it. And here there's a difference from the general vector clock mechanism worth pointing out: on receiving a replica nothing is incremented. The node stored the clock just as it came, without touching it; the increment doesn't happen on receipt.

It happens only on accepting the write. At that point it not only accepts it, it also updates its own clock: since it's now the one coordinating, it increments the position that belongs to it within the vector. The other two stay as they were, and the vector goes from `(0,1,0)` to `(1,1,0)`.

And then it propagates. It sends the new vector to its neighbor, which had `(0,1,0)` and now receives `(1,1,0)`. The neighbor checks precedence component by component: one is bigger than zero, and the other two are equal. There's precedence, which means what it's being sent came after what it had stored, and it accepts it without any problem. The same happens with the third, which had also been left with `(0,1,0)` and does the same check.

So far, the case is simple.

## Concurrent writes and reconciliation

What's left is the concurrent case, which is the interesting one. Let's go back to the three-node replication group, which it's now convenient to name: S1, S2 and S3. And let's start from the state before the update, because we're continuing with the same example: the key held `v1`, with `(0,1,0)`.

Now someone comes along and issues a put to S1. And at the same time someone else issues a put to S3. Both are accepted, and the question is why. They're accepted because there's no coordinator of coordinators: the two writes arrived at different places, and each of the nodes receiving them reasons exactly the same way: if it receives a write, it takes on the role of coordinator. It doesn't check whether there's another one, no leader is elected, there's no additional coordination whatsoever. Every node is *always writable*, as we said from the beginning. Dynamo attempts some optimizations so that clients always send to the same node, but aside from that there's no restriction that prevents the opposite.

S1 does what we already know a coordinator does: it stores the value locally and increments its own position, the first one, so its vector ends up at `(1,1,0)`. S3 does the same with its own, the third, and ends up with `(0,1,1)`. And then each one does the other thing it has to do, replicate: S1 tries to replicate to S3 and, at the same time, S3 to S1. One sends `(1,1,0)` and the other `(0,1,1)`, and the two messages cross on the way.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/escrituras-concurrentes.svg' | relative_url }}" alt="Two concurrent writes">
  <figcaption>
    <span class="figura-label">Figure</span>
    two concurrent writes: S1 ends up at (1,1,0) and S3 at (0,1,1), and when each one gets the other's vector, neither precedes the other
    <span class="figura-ref">notes p. 10, fig. 1 / whiteboard p. 9, fig. 3</span>
  </figcaption>
</figure>

When one of the two gets the other's vector, it does the usual comparison. It has `(1,1,0)` stored and receives `(0,1,1)`: in the first position the one it has stored is ahead; in the third the one that just arrived is ahead. Neither precedes the other, and what it deduces is that they're concurrent. That is, in essence, the big problem.

The first thing Dynamo does to resolve these cases is already done, and it's no small thing: with vector clocks it was able to detect the concurrency problem. And how does it resolve it? By accepting both. It's striking, but it works: both S1 and S3 are going to store the two values. They don't choose between one and the other, they don't discard either.

What could be going on can be seen with the paper's classic example: the shopping cart. What S1 is trying to do is a put on user one's cart. Whoever sends it has already read the value: the cart had bread in it, and they want to add cheese, so the cart ends up with bread and cheese. At the same time, on S3 that same cart is being updated in a different way: it also starts from bread, but adds milk, and ends up with bread and milk. The two writes got out of sync.

What ends up happening is that both servers are left with both versions. Bread and cheese is stored associated with the vector `(1,1,0)`, the value it was stored locally with, and bread and milk is also stored associated with the other vector, `(0,1,1)`, the one the other node sent and that was accepted anyway. Both versions hang off the same key, user one.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/ambas-versiones.svg' | relative_url }}" alt="The two versions stored on S1 and S3">
  <figcaption>
    <span class="figura-label">Figure</span>
    the two stored versions: since the writes were concurrent, S1 and S3 don't choose either one and store both under the same key, each with its vector
    <span class="figura-ref">added to the notes; not on the whiteboard</span>
  </figcaption>
</figure>

All of this ends up being reconciled when someone does a get. The client does a get of user one, and what Dynamo responds is the interesting part, because it doesn't respond with a value: it responds with all the versions it has—bread and cheese, and bread and milk—and in addition a vector that, as the paper puts it, *subsumes* them. It's not an everyday word, so it's worth spelling out: to subsume is to supersede, to be ahead of both versions. That vector is `(1,1,1)`, and it's obtained by taking the maximum component by component of the two vectors: where one has a one and the other a zero the one stays, and where both have a one the one stays. It's a kind of merge, and the result is ahead of both versions at once.

The client then receives that somewhat odd response: a vector, which strictly speaking it doesn't care about because it's opaque—it'll only care when it gives it back—and two values. And that's where Dynamo hands the problem over to the client: these are all the available versions, and combining them according to the business logic is its job.

The shopping cart is a good example precisely because it's easy to arrive at a logical criterion for combining those values. If one list is bread and cheese and the other bread and milk, and the system guarantees us that the two were concurrent, what the client does when it updates is a put of user one with the merge of the two lists: bread, cheese and milk. And it sends the vector it had been sent, because that context always has to be given back.

Why a merge of lists and not some other operation? Because that's what suits whoever is using Dynamo. If the values weren't lists but an integer, a counter for example, maybe it would make sense to add them up, although the counter is harder and isn't a good example. What stands firm is the other thing: the client has to use some logic of its own to resolve the merge.

Dynamo can't make any reasonable decision, and the reason is fundamental. To Dynamo, what we see as lists is data: it's bytes. The user sent bytes and the system returns the bytes the user sent. The one who interprets that it's a list is going to be the user, and the one who interprets that if two versions come back they have to be combined is also going to be the user.

Seen from above, what are we solving with all this? A split brain. If there were a network partition this would definitely happen, and the two halves would start moving forward each on its own; eventually the client has to use business logic of its own to reconcile them.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/split-brain-reconciliado.svg' | relative_url }}" alt="The split brain reconciled">
  <figcaption>
    <span class="figura-label">Figure</span>
    the split brain reconciled: during the partition each half accepts its own write, v1 or v2; when the network returns all the nodes end up with both versions, and the client combines them into v3
    <span class="figura-ref">notes p. 10, fig. 2</span>
  </figcaption>
</figure>

So there were two forms of reconciliation. One is that of the happy case: the stored version came before the one being sent, and there it's obvious what Dynamo has to do, replace the previous version with the new one. They call that syntactic reconciliation; the name isn't that important, because the Dynamo people made it up. The other, the one we just went through, is called semantic reconciliation, and one can guess why: because it involves what the values themselves are and how they behave. You need to know what the operation is that merges two versions in order to end up with a single one and not be left with several coexisting.

There's still something to say that reorders the whole journey in hindsight. About Dynamo itself we said practically nothing. The excuse for putting it here was to be able to talk about Lamport clocks and vector clocks, which are the big theoretical topic.
