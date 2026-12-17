---
title: "5. Unsynchronized clocks and TrueTime"
parent: "Lecture 11 — Spanner"
nav_order: 5
traducido_de: cf4fa9e
---

# 5. Unsynchronized clocks and TrueTime
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## The reader ahead and the reader behind

We've reached the question that was pulsing underneath everything before: what happens when the clocks aren't synchronized?

The first answer is reassuring: for the read-write ones, nothing. The read-write ones had nothing to do with time; serializability and external consistency were guaranteed by two-phase locking. That half of the system is taken care of.

The problem shows up when time comes into play: MVCC and clocks spread all over the world. If the clock we use to write is different from the one we use to read, they may be out of sync, and the result may be incorrect.

For the read-only ones there are two cases, and they aren't equally serious. The first is the reader ahead. There the read is correct—technically correct, no trick—but slow, because it has to wait for safe time. If it's 7 in the evening and we send a read that says 9 at night, it has to wait until something is written with a timestamp greater than 9, that is, until it's 9 and someone writes something afterward. It's going to be correct: technically we'll be reading a snapshot from 9 at night. But for that we have to wait for 9 to come around. That case isn't so terrible, and deep down it's simply a matter of performance: we want everything as synchronized as possible so it runs fast.

The second case is the reader behind, and that's where the problem is. We send a read with a timestamp in the past: even though we want the value from now, it's as if we labeled the transaction with 12 noon. With the wrong time, we read things from the past.

The examples are exaggerated on purpose, but a difference of a few milliseconds is enough to break what we had imposed on ourselves: the read is inconsistent, because it isn't linearizable.

An everyday example: a website updates a form field through one client, which labels the transaction with its timestamp; then we want to read it right away and come in through another client with a timestamp that's behind. We won't see the form we just sent.

In some systems that's acceptable. Dynamo works that way: you write, read right away, and maybe you don't see it. In Spanner, by design, it's unacceptable, because it has to be strongly consistent: if I sent a write, it replied, and a microsecond later I read it, I have to see it. Achieving that is the whole half of the lecture we have left.

And this is the point that matters most: we impose it on ourselves. In Dynamo it's acceptable; in Spanner it isn't, as a design requirement. That's why so much effort goes into avoiding it, and not because the system stops working. With a reader behind we would actually have a version of eventual consistency: eventually the reader moves forward and we see what we're supposed to see.

Let's do it with numbers. Transaction one, at timestamp 0, writes x = 1. Transaction two, at 10, writes x = 2. This is real time. Then we send transaction three, which reads x.

Looking at real time, this read should return the value of transaction two: we write x = 1 and it's confirmed; we write x = 2 and it's confirmed; we read x, it has to come back 2.

But this machine is behind and has timestamp 5. Even though the read was executed after both writes, MVCC is going to look for a version below 5; since the write of x = 2 is at 10, the read falls in the middle and returns x = 1. That's wrong: it should have fallen after the write at 10. One machine with its clock behind invalidates all the guarantees.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/lector-atrasado.svg' | relative_url }}" alt="Reader behind: T3 at timestamp 5 reads T1's value">
  <figcaption>
    <span class="figura-label">Figure</span>
    a reader with its clock behind: T3 reads at 5, so it sees T1's write, from 0, and not T2's, from 10, even though in real time it arrived after both
    <span class="figura-ref">notes p. 5 / whiteboard p. 5</span>
  </figcaption>
</figure>

How is it solved? The clocks have to be synchronized. And the problem is that it's impossible, as we discussed in the Lamport lecture: it isn't physically possible to synchronize clocks exactly, there's always a difference left that we can't get rid of. It's worth rethinking that lecture with this in mind, because everything before rests on perfectly synchronized clocks, and they aren't.

## TrueTime

What Google invented was an innovation of the paper, and they called it TrueTime. It isn't a technique general enough to use in several places, but it's good for illustrating and for reinforcing the Lamport lecture, because it shows the complexity of the mechanism they had to build to make a system based on synchronizing physical clocks, something that in theory is impossible.

The key idea is that time is no longer a scalar, but an abstract data type, an ADT, and that ADT is an interval with two values: the earliest and the latest.

It has several primitives. One is `now`, which returns the true time of now, that is, that interval. The idea is that the real, exact, physical, internationally sanctioned time is some value inside that interval.

It looks a lot like a confidence interval, and the comparison helps. In a confidence interval there's a high probability that the value is inside. Here what's guaranteed is that the current time is greater than the earliest and less than the latest. Why it has to be an interval and not a single value, we'll see shortly.

There are two more primitives in the paper. One is `after`, which takes another time and returns true if it has already passed. Let's think about how it's done. On a timeline we put two intervals, each with its earliest and its latest: the one `now` gave us at an event 1 and the one it gives us now, at an event 2. To be sure event 1 has already happened, the earliest of event 2 has to be greater than the latest of event 1: the intervals must not overlap. That's what `after` asks when we pass it that latest. If they don't overlap—and here lies the whole power of the invention—we have the guarantee that event 2 really happened after 1. We don't know exactly when, but we know it was after, and that's the basis of the whole solution.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/tt-after.svg' | relative_url }}" alt="Two TrueTime intervals that don't overlap">
  <figcaption>
    <span class="figura-label">Figure</span>
    if the TT.now() intervals of two events don't overlap, event 2 definitely happened after 1: that's what TT.after(latest₁) asks
    <span class="figura-ref">notes p. 5 / whiteboard p. 6</span>
  </figcaption>
</figure>

If they overlap, on the other hand, there's no certainty. The real time of each event is at some point in its interval, but we don't know which, and in the zone they share either of the two could have been first.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/tt-after-solapado.svg' | relative_url }}" alt="Two TrueTime intervals that overlap">
  <figcaption>
    <span class="figura-label">Figure</span>
    if the intervals overlap, either of the two events could have been first, and TT.after(latest₁) is false
    <span class="figura-ref">added to the notes; not on the whiteboard</span>
  </figcaption>
</figure>

The other one is `before`, which is the same but the other way around: it checks that the interval comes first.

With that we can already see why atomic clocks are needed. Without going into too much detail, the architecture is like this: there's your server, and some servers called time masters, a kind of chain of servers physically connected to an atomic clock or to a GPS.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/arquitectura-de-truetime.svg' | relative_url }}" alt="Server, time master and atomic clock or GPS">
  <figcaption>
    <span class="figura-label">Figure</span>
    each server asks the time master for the time every 30 seconds and gets back an interval [earliest, latest]; the time master gets it from a GPS or an atomic clock, with minimal drift
    <span class="figura-ref">notes p. 6 / whiteboard p. 6</span>
  </figcaption>
</figure>

How an atomic clock or a GPS gets the exact time is more a matter of electronics. What they have, more than a more precise absolute time, is very little drift. Drift is how much a clock falls behind over time. A mechanical clock had to be adjusted every so often, because it fell behind; a quartz one isn't a big problem for us, but it also drifts. By how much? Spanner doesn't bet on each machine's actual figure: it adopts a deliberately pessimistic bound of 200 microseconds per second and always reasons with that. That number, which looks like an implementation detail, governs everything that follows.

The mechanism is this. When we do a `get time`, it returns an interval with its earliest and its latest, which we keep locally and move forward with the machine's quartz clock. But since it's quartz, the uncertainty keeps growing: the interval, small at first, keeps widening—by milliseconds or microseconds—and it has to be allowed to grow. That's why every 30 seconds get time is called again, a small interval is obtained once more, and that's how it's kept in check.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/drift-local.svg' | relative_url }}" alt="The TrueTime interval opening up between two get time calls">
  <figcaption>
    <span class="figura-label">Figure</span>
    between two get time calls, the server advances the interval with its quartz clock, which can run fast or slow: the interval opens toward both sides, from ε ≈ 1 ms to 7 ms in 30 seconds, until the next get time closes it again
    <span class="figura-ref">added to the notes; not on the whiteboard</span>
  </figcaption>
</figure>

And here you can see where the 30 seconds come from, because the two numbers multiply: thirty seconds at 200 microseconds per second is exactly 6 milliseconds of widening. That's what the interval can accumulate right before the next query, and it explains the shape of the uncertainty in production: a sawtooth that starts narrow after each get time, grows to about 6 milliseconds and drops again. Add the millisecond that communication with the time master costs, and the interval goes from 1 to 7 milliseconds, and stays at 4 most of the time.

{: .nota }
> According to the paper (section 3), that millisecond is the uncertainty the time master returns along with its time—almost zero for the GPS ones—plus the communication delay. How the delay comes in is spelled out neither in the paper nor in Google's documentation; this is a reconstruction using the NTP technique, which the paper cites: the daemon measures the round trip with its local clock and, since it doesn't know how long each leg took, the real time lies between the master's time minus its uncertainty and that time plus the uncertainty plus the round trip.

Those 4 milliseconds are the currency we're going to pay for everything that comes after with.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/diente-de-sierra.svg' | relative_url }}" alt="TrueTime's uncertainty as a sawtooth from 1 to 7 milliseconds">
  <figcaption>
    <span class="figura-label">Figure</span>
    the uncertainty ε over time: it grows from 1 to 7 ms between two get time calls and drops again with each one, so it's almost always around 4 ms
    <span class="figura-ref">added to the notes; not on the whiteboard</span>
  </figcaption>
</figure>

The atomic clock part isn't essential for our lecture, but it's interesting: it's there so that the source of truth doesn't keep stretching its interval, but keeps it small and reliable. All the drift is local to us, and by asking every 30 seconds we keep updating. It's a curious technical detail; the paper devotes a large portion to it, which doesn't matter that much to us.

{: .nota }
> The numbers in this passage—the applied rate of 200 microseconds per second, the 30-second polling interval and the sawtooth from 1 to 7 milliseconds—are in section 3 of the paper, which also explains that each machine runs a daemon that polls several time masters, from its own data center and from others, and that before synchronizing the local clock it discards the ones that don't agree with the rest using a variant of Marzullo's algorithm (Marzullo and Owicki, "Maintaining the time in a distributed system", PODC 1983).

---
