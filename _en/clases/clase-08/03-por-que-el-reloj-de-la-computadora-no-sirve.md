---
title: "3. Limitations of physical clocks"
parent: "Lecture 8 — Dynamo and logical clocks"
nav_order: 3
traducido_de: ea01b7c
---

# 3. Limitations of physical clocks
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Lamport's paper and unsynchronized clocks

The one who sat down to think about this problem was Leslie Lamport, in a paper that wasn't the required reading for this lecture but could well have been. It's very much worth reading: it's the most famous paper in distributed systems, and some say it's the one that started the discipline. He wrote it in '78; a foundational paper in the strong sense of the word.

{: .nota }
> The full reference is Leslie Lamport, *Time, Clocks, and the Ordering of Events in a Distributed System*, Communications of the ACM, vol. 21, no. 7, July 1978, pp. 558-565.

What he did there—and it's better to say he sat down to think about it than to say he discovered it, because the merit lies above all in having formulated the problem—was the following: if we want to order the operations of a distributed system using the timestamp, the computer's clock, everything goes wrong.

The example that shows it isn't Lamport's, it's one built to understand the matter, but it's enough. Suppose two separate processes, a process one and a process two, with time running from top to bottom. At some point in process one an event happens, E1. Further down, in process two, another one happens, E2. Since we're looking at it from the outside, with a global view that no process has, we know with complete certainty that the first happened before the second.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/relojes-desincronizados.svg' | relative_url }}" alt="Two unsynchronized clocks">
  <figcaption>
    <span class="figura-label">Figure</span>
    why the machine's clock is no good for ordering: e1 happens before e2, but P1's clock is ahead and stamps it 10:03, while e2 gets 10:00
    <span class="figura-ref">whiteboard p. 5, fig. 1</span>
  </figcaption>
</figure>

Now let's use each computer's timestamp to record when each one happened. It can perfectly well happen that E1's time is 10:03 and E2's is 10:00 sharp. The natural reaction is to suspect a mistake in writing down the numbers, but there isn't one: that can happen simply because the clocks of those two computers aren't synchronized. Even though E1 happened before E2, machine one can be five minutes ahead. It's hard to think about, because intuition insists that the clock tells the truth.

And then this happens: if a third party receives those two events and orders them by clock time—the source of the time was different for each one, the clock each machine has in its own hardware—it's going to conclude that machine two executed its event first, when we know it's the other way around.

In such an isolated example the problem seems minor. But we're going to gradually reach places where things get complicated.

## Clock skew

How could we solve it, and why is the problem hard in general? The first thing you'd try sounds reasonable: compute how out of sync the two clocks are. That difference is usually called *clock skew*, and it's convenient to write it as an ε, as if it were an error. If we manage to compute it, we've practically solved the problem: if we know the other machine is five minutes ahead, we subtract five minutes from everything it replies to us.

The problem is that this ε can't be determined precisely, and the failed attempt to do it explains the matter better than the statement does.

We have a process one and a process two. We need to compute the time on one side, T1, and on the other, T2, at the same time; with those two numbers, ε is simply T2 − T1. In theory the calculation is flawless. What happens is that we're in the physical world. Let's say the one doing the calculation is process one's machine: to know the value of T2 it has to send a message to the other one—a `get_time`—and the other computes its time and at some point replies with an ok and the value it got.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/round-trip-get-time.svg' | relative_url }}" alt="The get_time round trip">
  <figcaption>
    <span class="figura-label">Figure</span>
    why clock skew can't be measured: with the same TA and the same TB, the T2 of the other clock may have been read at any point of the trip, and the estimate in the middle, T1, is only right if the way there and the way back took the same time
    <span class="figura-ref">whiteboard p. 5, fig. 2 / notes p. 4, fig. 2</span>
  </figcaption>
</figure>

And what there's no way of knowing is how long each half of the trip took: how long the way there and how long the way back. The message may have gone quickly, had the time computed on the other side and come back quickly; or it may have gone slowly on the way there and quickly on the way back; or any other way. The only thing we know is the total. That's the reason why measuring ε is hard, practically impossible.

The only thing we can do is measure the two ends of the interval against our own clock—let's call them TA and TB, the instant the request left and the instant the response arrived—and then estimate that the calculation on the other side happened around the middle. We take the average of TA and TB, compare it with what the other machine replied, and with that we have an estimate.

That is, in essence, what NTP does, the Network Time Protocol, the one used to synchronize clocks: a considerably more complicated protocol that deep down does the same thing, sending several messages and computing a sort of average across all the responses to estimate how different the clocks are. But that ε will always remain, there will always be a small error; we'll never know it exactly.

And the culprit is the network. In those requests and their responses, the routers may be congested; the way there may take one path and the way back another, and we don't know that either; and there may be queues in between, with everything queues do to the predictability of a delay.

It can be approximated much better when the latency is predictable: cables with a well-defined latency, where you know how long it takes to go and come back, or synchronization over electromagnetic waves like radio waves, which is what the world's atomic clocks use. Someone who needs to synchronize two machines connected by an ordinary Ethernet network, on the other hand, can at most use NTP in one of its precision layers—it has several, and we'd be using one of the least precise—and get an approximate value, which will never serve as a guarantee.

And there's the punch line. We can approximate as much as we want, but if what we're after is mathematical correctness that these two clocks are synchronized, we'll never be able to claim it. If they're off by just a nanosecond, and we can't know whether it's forward or backward, we can no longer rely on that to solve an algorithm.

That said, there are distributed systems that use physical clocks, and back then everyone synchronized that way. Lamport sat down and figured that couldn't work, and he gives the reason himself, in the paper and also in an interview: he's familiar with the theory of relativity, and one of its properties is that clocks can't be synchronized, because light takes time to propagate; the information from one clock takes time to reach the next.

{: .nota }
> The connection with relativity is explicit in the paper, and not only in the interviews. When defining the precedence relation, Lamport writes that this definition "will appear quite natural to the reader familiar with the invariant space-time formulation of special relativity," and refers to J. T. Schwartz's *Relativity in Illustrations* and Taylor and Wheeler's *Space-Time Physics*. In the same passage he points out where he departs from physics: in relativity the ordering of events is defined in terms of the messages that *could* be sent, whereas he considers only the ones that actually are sent, because he wants to be able to decide whether a system worked correctly knowing only the events that did occur.

Obviously the latency of `get_time` isn't due to the speed of light—it's because the routers are saturated—but the idea is the same. Since the two processes are separate and the information has to be transmitted from one clock to the other, it's a circular problem: we never have a clock that we can definitively synchronize with the other machine's.

## Centralized sequencer

There's a way of synchronizing things that we've already seen before, though not under this name, and that comes before Lamport: having a centralized place that gives us sequence numbers. Forget about timestamps that come from our own clock and use a sort of timestamp in quotes, sequence numbers that a server gives us. We can call that server a timestamp server or, as it's sometimes found in the literature, a centralized sequencer.

What it does, deep down, is the resource we turn to every now and then, the same one we saw in MapReduce and in the Google File System: this is hard to solve in a distributed way, so I don't solve it distributed. You take one machine and declare that it's the timestamp machine; all the others, when they want to stamp a message with a value, have to ask it for one.

The minimal example is three lifelines: in the middle the timestamp server, and on either side process one and process two. Process one asks it for the time, the server replies with T1, and with that it creates its event and associates that timestamp with it. Process two does the same, receives T2, and creates its event with that other timestamp.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/secuenciador-centralizado.svg' | relative_url }}" alt="The centralized sequencer">
  <figcaption>
    <span class="figura-label">Figure</span>
    the centralized sequencer: instead of using its own clock, each process asks the sequencer for a timestamp and puts it on its event, so T1 and T2 come from the same clock
    <span class="figura-ref">whiteboard p. 5, fig. 3 / notes p. 5, fig. 1</span>
  </figcaption>
</figure>

In this very simple scheme you can already glimpse what Lamport is going to propose, which is the conceptual turn of the whole lecture: real time doesn't matter that much in these systems. If we obsess over clock time we're in trouble. What matters are sequence numbers that tell us which thing happened before which other, that reflect the order and not so much the real time, because the interesting problem is rarely the real-time one. A note on notation is in order: these numbers, even though they're written with a T, aren't physical time. They're a global sequence number, and they're global because there's one physical machine issuing them.

We already saw the concrete case in the Google File System. Of the three replicas, one was the primary, the one holding the leases; and that one, when it sent the mutations to its peers, put the sequence number on them, and the others had to apply things in the order in which they came numbered. The problem of order already showed up there, solved in a centralized way.

The scheme has two problems. It's a single point of failure: if that server fails, everything that depends on it fails. And it isn't distributed, so it doesn't perform well.

None of that is enough to rule it out. Google itself used it, and there are other systems that use a central sequencer, or a subsystem dedicated to generating these incremental timestamps.

What remains from this tour is something else: that the focus shifts from physical time—that's what the paper calls it—to this other concept, which is the one that matters: which thing happens before which other thing.

---
