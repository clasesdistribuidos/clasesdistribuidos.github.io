---
title: "2. Linearizability"
parent: "Lecture 7 — Linearizability and ZooKeeper"
nav_order: 2
traducido_de: 9ee61c5
---

# 2. Linearizability
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Definition: a single copy and points of execution

Eventual consistency, as we've laid it out, allows almost any behavior. The opposite has a name—strong consistency—but that name means different things depending on whom you talk to. We're going to adopt the concrete definition used in distributed systems books: linearizability.

It's concrete because it came out of a paper: Herlihy and Wing's, from 1990, *Linearizability: A Correctness Condition for Concurrent Objects*, which defined a criterion for what strong consistency can look like in a distributed system, meant for designing systems.

Strong consistency doesn't emerge on its own: you design the system deliberately so that it's linearizable. Later we're going to see how to guarantee that Raft is, in contrast to what we just observed when reading from a follower; and we're also going to see that ZooKeeper deliberately doesn't do it, to get more performance.

The informal definition—very informal, but it gets us close to the other one—is that the system behaves as if there were a single copy of the data. The example is a conventional database, MySQL, Postgres, any of them: it's linearizable because it doesn't behave *as if* it had a single copy, it actually has one. That behavior is the one we'd like to get in a system we design ourselves. We're going to see that it isn't simple and that it's costly—there's a very marked tradeoff with performance, because many more checks are required—but it's possible.

There's a key to the analysis that's worth keeping in mind from the start: what we observe is several clients at the same time. The system as a whole is linearizable or it isn't; it's not a matter of it being so from the perspective of one client. Everything all the clients did, and how they interacted, has to have been strongly consistent.

Let's start with the simple case, that of operations separated in time, the non-concurrent ones. One client writes one and another reads, and it must read one. If the first one's operation started and finished before the second started its own, the only possible option is that one: `Wx1` first and `Rx1` after.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/operaciones-no-concurrentes.svg' | relative_url }}" alt="Two operations that don't overlap">
  <figcaption>
    <span class="figura-label">Figure</span>
    non-concurrent operations: C₂ starts reading after C₁'s write has finished, so the only possible order is Wx1 → Rx1
    <span class="figura-ref">notes p. 2, fig. 1</span>
  </figcaption>
</figure>

What wouldn't be linearizable is for a zero to have been read there: in that case the system doesn't behave like a single database, with the data in one place, not replicated. If that happened to a database, we'd say without hesitation that it's broken. And it can perfectly well happen if we read from a Raft follower: if we do that, we're not taking Raft as a linearizable system. With non-concurrent operations there's no possible doubt: the things that were written earlier must be read in that order.

With concurrent operations the situation is more complex, because operations in a distributed system take time: they're sent and eventually return. If each one were an instantaneous point, the criterion would be obvious and everything would be ordered as before. But concurrent ones are those that overlap, even slightly: client two started sending its operation before client one received the response.

And this is the point where the paper defines what to do. Operations are considered as if, within that range between the request and the response, they had executed at one specific point. It doesn't matter which: what matters is that it's possible to find points in time where the operations make sense. Let's place a vertical red mark inside each segment, positioned so that the write's falls before the read's. That way the history makes sense and the result is logically consistent, because the read is reading what the write wrote before. It would seem obvious, and indeed this is linearizable.

That's where the counterintuitive part comes in. Same situation, same overlap, with only one difference: the first client wrote `Wx1` and the second read zero, `Rx0`. Could that execution correspond to a linearizable system? The question calls for caution, and rightly so, because everything suggests the answer should be no. The answer is yes.

The following may have happened. Client two sent the read and got it back late, but that stretch may have been absorbed by a network delay, and the actual read on one of the replicas executed before the write. Then the order is first `Rx0` and then `Wx1`, with the marks reversed, and the logical order also makes sense: first we read an earlier value and then we updated to the new one. Contrary to what you'd imagine, this is also linearizable, and that's the intuition behind it all: both orders are legal.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/operaciones-concurrentes.svg' | relative_url }}" alt="Two cases of concurrent operations with their points of execution">
  <figcaption>
    <span class="figura-label">Figure</span>
    concurrent operations: with the same two overlapping segments, each operation's mark can fall at any point; if the write goes first the read gets Rx1, if the read goes first it gets Rx0, and both orders are legal
    <span class="figura-ref">notes p. 2, fig. 2</span>
  </figcaption>
</figure>

From there a more general idea emerges: until the operations respond, systems are usually in an ambiguous state, in which they may respond one thing or the other. We had already observed it in another way: the firm guarantee appears when the client that sent the write has received confirmation that it finished. Now we're formalizing that idea following the paper.

With that we can state the definition, which has two conditions. The first is that the order of the operations respects real time. We're the ones who decide where the red marks go, and that's going to be the order; if it doesn't work, we can try flipping the mark, and we're going to find that in many cases it isn't possible. And that's not enough. The second condition, the most important one, is that the order be logically valid: following that sequence, if we write something, afterward we must not read an earlier value. And, again, it's a global view: if any client writes something, another client has to read that.

With the two conditions laid out, the obvious example of something not linearizable is the one we'd already mentioned: one client writes `Wx1` and the other reads `Rx0`, with no overlap. One necessarily happened first, so we have no choice about the order: there are no marks to move. Condition one holds; two makes no sense, and that's where it fails. In red: it isn't legal to read earlier values.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/contraejemplo.svg' | relative_url }}" alt="Wx1 and then Rx0, with the check of the two conditions">
  <figcaption>
    <span class="figura-label">Figure</span>
    a counterexample: C₂ reads Rx0 after Wx1 has finished; the order respects real time, but it isn't legal, because the read should return 1
    <span class="figura-ref">notes p. 2, fig. 3</span>
  </figcaption>
</figure>

And if the write happens first and the read follows, isn't that read required to read the new information? Yes, and that's why that system isn't consistent: if it was presented to us as consistent, we have solid grounds to object. But in a system like the one in the previous section, where the warning is given from the start, it simply means that it isn't linearizable: that its consistency is eventual and not strong. It can happen and we accept it, because we're reading from a stale follower. That's the premise: if we run into this situation, we're not dealing with a system with strong consistency.

We're going to use the word linearizable, which is the formal one, with a direct mental mapping: linearizable is equivalent to strong consistency, in the sense that all operations must be ordered. And the remarkable thing about distributed systems is that we often accept a system that doesn't meet that condition because it's useful anyway: we're going to see that ZooKeeper is useful without that property.

---

## Examples: linearizable and non-linearizable histories

In the four examples that follow we're going to place those red marks in different places to determine whether it's possible for the system to be strongly consistent. They aren't original: they appear in the MIT videos. Redoing them is useful anyway, because after going through them the red-mark criterion stops being a definition and becomes a procedure.

In the diagrams, each line represents a client. And there's something easy to forget: what we observe is a global, hypothetical view, hard to get from a real system. If we could see the whole system and what all the clients receive at the same time—or if each of them had a log and these were then merged into a single one—then a graph like these could be put together and we could check whether the execution was consistent. The diagrams are the analysis tool, not something observable from the inside.

The first example: one client sends `Wx1` and then `Wx2`; another client reads and gets `Rx2`. What's peculiar is that this read slightly overlaps the write of `x = 2`, and seen like that it looks strange. But there's a possible order. The first write can take effect at any moment in its segment; it makes no difference. The key is in the other one: `Wx2` has to happen before the read, and it can, because the two overlap. From left to right, the three marks come out as `Wx1`, `Wx2`, `Rx2`.

The mental procedure is the same one we're always going to use: go through time from left to right, place the red marks as they appear, and then look at the sequence and check whether it's in logical order. Here it is, and you can say it almost out loud: we wrote one, overwrote it with two, and read two. It's linearizable, and the only thing we had to do was assign the points of execution.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/ejemplo-1.svg' | relative_url }}" alt="History of example 1">
  <figcaption>
    <span class="figura-label">Figure</span>
    the first example: Wx1 and Wx2 back to back in C₁, and Rx2 in C₂, overlapping Wx2; the marks give the order Wx1 → Wx2 → Rx2, and the history is linearizable
    <span class="figura-ref">notes p. 2, fig. 4</span>
  </figcaption>
</figure>

The second example has three clients. The first wrote `Wx1` and then `Wx2`; a second read `Rx2` and a third read `Rx1`. They're arranged like this on purpose, symmetrically, to make it striking: two clients at almost the same time read different values, in a strongly consistent system. Could that be possible? It's worth trying to work it out before going on. The answer is yes, and the order that justifies it is the following: the first write takes effect at some point in its segment, then the read of the client that read one, then the second write, and finally the read of the one that read two. We're left with `Wx1`, `Rx1`, `Wx2`, `Rx2`, and it works: each read returned the last value written before its own mark.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/ejemplo-2.svg' | relative_url }}" alt="History of example 2, with three clients">
  <figcaption>
    <span class="figura-label">Figure</span>
    the second example: with three clients, a long Rx2 that spans both writes and a shorter Rx1; the marks give the order Wx1 → Rx1 → Wx2 → Rx2, and the history is linearizable
    <span class="figura-ref">notes p. 3, fig. 1</span>
  </figcaption>
</figure>

Let's make it a bit more complicated. The third example is similar: on top the same two writes; below, a read that got two, starting during the first write, and then another that got `Rx1`. Is it linearizable? Here too the first write can be placed anywhere. The key is in the other one: `Wx2` must always happen before `Rx2`. In the worst case we place them as close together as possible, to leave the maximum free space to the right. And then `Rx1` necessarily comes after, as close as you like but after. That's the problem: the sequence comes out `Wx1`, `Wx2`, `Rx2` and only at the end `Rx1`, and there's no other way to arrange the marks. This history isn't linearizable.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/ejemplo-3.svg' | relative_url }}" alt="History of example 3">
  <figcaption>
    <span class="figura-label">Figure</span>
    the third example: Rx2 starts during Wx1 and then comes Rx1; even with the marks in the best possible place, the order ends Wx1 → Wx2 → Rx2 → Rx1, that last read isn't legal and the history isn't linearizable
    <span class="figura-ref">notes p. 3, fig. 2</span>
  </figcaption>
</figure>

The fourth and last example has two parts. In C₁, `Wx0` and then `Wx1`; in C₂, somewhat shifted, `Wx2`, overlapping `Wx1`; and below C₃, which reads `Rx2` and then `Rx1`. It's deliberately counterintuitive. Is it linearizable? It is too. The way to see it is to reorder mentally: placing the marks well, `x = 0` is written, `x = 2` is written, `x = 2` is read, `x = 1` is written and `x = 1` is read. Perfectly valid.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/ejemplo-4.svg' | relative_url }}" alt="History of example 4">
  <figcaption>
    <span class="figura-label">Figure</span>
    the fourth example: Wx0 and then Wx1 in C₁, an overlapping Wx2 in C₂, and C₃, which reads Rx2 and then Rx1; the marks give the order Wx0 → Wx2 → Rx2 → Wx1 → Rx1, and the history is linearizable
    <span class="figura-ref">notes p. 3, fig. 3</span>
  </figcaption>
</figure>

It's worth admitting that the example is misleading, and the confusion lies in the numbers chosen: why call `x = 2` what appears first in the final result? That's confusing, even though the history still works out. But keeping the top part and changing the bottom one, the second part of the example appears: the same writes, and below one more client, C₄, with the crossed reads: `Rx1` first and `Rx2` after. The first case is linearizable and the second isn't. It takes a bit to see it, although intuition should be enough: there's no way for C₃ to read `Rx2` and then `Rx1` while C₄ reads `Rx1` and then `Rx2`. With the crossed reads, the marks of the two bottom clients become incompatible, and that breaks the scheme.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/ejemplo-4-lecturas-cruzadas.svg' | relative_url }}" alt="History of example 4 with the crossed reads">
  <figcaption>
    <span class="figura-label">Figure</span>
    the fourth example with the crossed reads: the same writes, and C₄, which reads Rx1 and then Rx2, the other way around from C₃; there's no way to place the marks of both, and the history isn't linearizable
    <span class="figura-ref">notes p. 3, fig. 3</span>
  </figcaption>
</figure>

In the MIT course they present a more mathematical proof: if you find an order that forms a graph and that graph has a cycle, then it isn't linearizable. It's a compact criterion and it serves to prove it rigorously, but we're not going to go deeper into it, because it goes beyond the scope of the course.

---
