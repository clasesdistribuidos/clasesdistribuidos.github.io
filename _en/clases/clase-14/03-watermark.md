---
title: "3. Watermark"
parent: "Lecture 14 — Stream processing"
nav_order: 3
traducido_de: 1d6f17e
---

# 3. Watermark
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Cutoff point

Let's now take on the central problem we left open: how long do we wait for old events? Let's go back to the drawing from before, which already has all the ingredients. We're still assuming it's eight in the evening. The horizontal axis is processing time—real time, which we abbreviate PT—and the events arrive along it, one after another. We want to group them by a window of, say, five minutes: suppose it goes up to 8:05, again in real time. Some events happened to arrive inside the window, and those would have been easy either way. But there are others, further to the right, that should also go into that window. If we add one for each event, one of the ones that show up later has event time 8:03, for example, and yet it reaches us a bit late.

We want to define a cutoff line, a place from which we're guaranteed that no more late events will reach us on that side. When we can guarantee it, we close the window: we count what came in, we keep counting for a while after the edge everything that kept arriving, and at that line we emit the total count. We emit it to another stream, to another system or to a database that stores it, to build up the chart we've been talking about: one value per window, and the chart extending as the windows close.

That line, for now, we'll call the cutoff point; later we'll see that it has a much more metaphorical and elegant name. What it does is accept up to here and close the window.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-14/punto-de-corte.svg' | relative_url }}" alt="Window from 8:00 to 8:05 and the cutoff point at 8:09">
  <figcaption>
    <span class="figura-label">Figure</span>
    the cutoff point: the events arriving along the processing time axis, the window from 8:00 to 8:05, the late 8:03 event that belongs to it and the vertical cutoff line at 8:09: accept up to here and close the window
    <span class="figura-ref">notes p. 4 / whiteboard p. 4</span>
  </figcaption>
</figure>

There's something about the cutoff point worth examining carefully, because it's the source of a good part of the confusion that's coming: obviously it keeps moving forward as time passes. Suppose the line we drew is the 8:05 cutoff point—things up to 8:05 have arrived there—and that this didn't happen until 8:09. At 8:09 we got the guarantee that we've already received everything up to 8:05. They're two different times for one and the same fact: how far the guarantee reaches, 8:05, and when we got it, 8:09. And the relationship between the two doesn't stay still: as the guaranteed value moves forward, the moment it's obtained also happens later, so the cutoff point slides along both axes at once. It's hard to visualize, and saying it explicitly helps, because that distinction is going to matter in everything that follows.

## Fixed delay and source-reported watermark

To start building intuition, idea one is to introduce the cutoff line by hand, just because: a fixed delay. If we know events don't arrive more than ten minutes late, we take the current time, subtract ten minutes, and say that's the cutoff point. At 8:09, for example, we claim that nothing from 7:59 or earlier will reach us, because a reasonable amount of time has gone by and we've consumed all those events. The same goes for the window: if it runs from eight to 8:05, we give it ten minutes of margin and close it and emit at 8:15.

It can be confusing because so many different times are involved: it's like changing time zones. But it's the easy, trivial way to do it. It could even be applied in micro-batching systems, although you'd have to think about how.

The problem is that it's arbitrary: a delay chosen without any basis, a number nobody guarantees, and the safer we want to be, the bigger it has to be and the longer we'll have to wait. It's enough to measure it against what we set out to do: ten minutes of margin is 600 seconds, and in the first section we set as our goal a latency of a few seconds at most. The fixed delay, for the sake of being safe, runs over the requirement that motivated the whole system by two orders of magnitude. And the other way around, if we want it fast, we bet on a short delay and give up safety. The extreme case is the whole day, 86,400 seconds: if the window closes only at the end of the day, we process everything but put off emitting until then, which means we degrade into a batch process. Exactly what we wanted to avoid.

Idea two is the good one, and it's the one Google proposes in this paper—it probably came from elsewhere, but this was the paper that popularized it: that the source, the emitter of the events, report that cutoff point to us. And now they do give it a name: watermark. The metaphor is that of water rising and falling against a pier, where the mark always stays behind, and it always keeps rising. The watermark has that characteristic: it always moves forward, and it always tells us "I've already sent everything up to this point; it's guaranteed that nothing earlier will arrive." That's what we can use to close the window.

{: .nota }
> The paper itself acknowledges, in its related work section, where the idea comes from. Its mechanism, which it always calls *low watermark* and not simply watermark, is analogous to the *punctuations* of Tucker et al. (2003) and the *heartbeats* of Johnson et al. (2005) used in systems like Gigascope; and the concept of low watermark, together with the decision to compute it in a global aggregator instead of operator by operator, comes from the OOP system of Li et al. (VLDB 2008), which the paper cites as the place where these low watermarks are already defined. What MillWheel contributes is the implementation at scale, not the idea. Akidau et al., VLDB 2013, §9.

## Watermark of a partitioned log: perfect and heuristic

To bring down to something concrete what it would mean for the source to report the watermark to us, the case of Kafka helps. Let's imagine a Kafka with three partitions and a single processor that has to consume from all three. Last lecture we said that typically one processor is assigned per partition, and that's still true; but if we have to aggregate everything, across all partitions, things change. If the key we use to send an event to a partition isn't the key we want to aggregate by—for example, because we want the total sum of all events—this processor is going to have to consume from all of them.

Within each partition, each event has a timestamp, and Kafka can guarantee us that it's ascending within the partition. It can, and not always: the guarantee holds when it's Kafka that puts the stamp on when writing the message, and everything that follows depends on that condition. Let's use small numbers: in one partition we get a 9 and then an 11. Kafka guarantees they'll always be ascending because a single machine put them in, stamping them in ascending order. Partition by partition, then, the timestamp of the message itself is already the guarantee that nothing later will come. If I received a message with timestamp 10 and I read another one from that same partition, a 9 isn't going to come: the 11 can come, or the 12, or the 400, but nothing earlier.

But we consume from three, and the processor is at a different place in each one: the positions don't have to coincide. If from one partition I consumed the event with timestamp 12 and already added it to a window, do I have the guarantee that nothing older will reach me? No, because in another partition there could be a message with a 9. We have to combine the information from all three to know the global watermark of the stream.

The rule comes in two levels. Per partition: if I already saw timestamp T₁, all the following ones will be greater, because each partition is monotonically ascending; the partition's watermark is the timestamp of the last message seen. But for the stream as a whole—the three partitions together—we have to take the minimum: the stream's watermark is the minimum of the timestamps of each partition. It's always the slowest one that guarantees the watermark of the whole stream, and that's the one the aggregator cares about. With our numbers: if one partition has already seen the 12 but another is at 9, the stream's watermark is 9, because the one at 9 can still deliver a 10 to us, and if we closed above that we'd be closing a window that still has events on the way.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-14/watermark-log-particionado.svg' | relative_url }}" alt="Three Kafka partitions and the minimum as the watermark">
  <figcaption>
    <span class="figura-label">Figure</span>
    the watermark of a partitioned log: the three Kafka partitions with the last timestamp seen in each one and the minimum, which turns out to be the stream's watermark
    <span class="figura-ref">notes p. 4 / whiteboard p. 4</span>
  </figcaption>
</figure>

This idea is going to come up again: with many sources, the watermark in general is that of the slowest one, because having seen a faster source doesn't guarantee that the slowest one won't give me something older. That way of reasoning will come back.

Two kinds of watermark follow from this, because we're not always going to have a system as orderly as Kafka. The perfect watermark is the one computed without estimating anything, because it comes out of the guarantees of the messaging system itself: the example is Kafka, and precisely with the timestamp Kafka assigns when it receives an event in a partition, taking the minimum over all partitions. The other one is the heuristic watermark, the estimated one, which is often a mix of estimation and some amount of time. Suppose we have Kafka, but what we care about isn't its stamp but the time generated by the producers of the messages. Those producers are probably out of sync with each other; but if they synchronize against a time server in the data center, they'll be off by a couple of milliseconds at most, a second at most. So we take Kafka's watermark and add a delta to it, a second, for example. That's already heuristic: there isn't such an exact guarantee, but we can put it together. And most watermarks end up like that, without the precision we'd been working with.

{: .nota }
> The distinction between the two Kafka cases is exactly the one that separates its two kinds of timestamp, configurable per topic with `message.timestamp.type`. With `LogAppendTime` the stamp is put on by the broker when it writes the message to its log, and that's why it's monotonically increasing within the partition: that's the case of the perfect watermark. With `CreateTime`, which is the default, the stamp is put on by the producer and the API accepts any value, so the timestamps can come out of order within the partition: that's the case that forces the heuristic. It's also worth clarifying that MillWheel's own heuristic watermark is another mechanism, different from the one in this example: the central authority can discard the extreme values and offer, for example, a 99% low watermark, which corresponds to the progress of 99% of the timestamps in the system, for pipelines that care more about speed than accuracy. Akidau et al., VLDB 2013, §7.2.

## Event time versus processing time chart

There's a kind of chart that's hard to understand at first but that highlights something important; it's used a lot by another paper that was going to be in this lecture and was left out, the one on the Dataflow model, the direct successor of MillWheel. On the horizontal axis goes event time and on the vertical one, processing time.

{: .nota }
> The full reference is Akidau et al., "The Dataflow Model: A Practical Approach to Balancing Correctness, Latency, and Cost in Massive-Scale, Unbounded, Out-of-Order Data Processing," VLDB 2015. That's also where the names *perfect watermark* and *heuristic watermark* that we use here come from. And a clarification about the axes: the horizontal one measures completeness in event time, that is, up to what moment all the data has been observed, and the vertical one the progress of processing time, the wall clock as the system sees it while it runs.

It's hard because you have to imagine real time flowing upward: each horizontal slice is a snapshot of what was going on at one instant. And each event comes tagged with its event time, which is read on the horizontal axis.

If we draw the 45-degree diagonal, the events that fall on it are the ones with perfect timing: it happened at eight and we processed it at eight, it happened at 8:05 and we processed it at 8:05. That line is the reference for the theoretical case. We don't consider a machine with a wrong clock sending us events from the future; technically it could happen, but we leave it out. Things always arrive from the past, so a whole half of the chart, the one on one side of the diagonal, is ruled out. With a horizontal slice it's easier: if it's eight o'clock, things from 7:50 reach us, from 7:55, and nothing from the future.

That line tells us that events arrive to the left of the diagonal. And at some point we have the watermark's guarantee, which is like a bound: the source tells us that nothing with an event time earlier than the watermark can arrive, and we already said that nothing from the future can arrive. The events are confined to the band in the middle. The watermark, as time moves upward, keeps moving, and we can draw its progress as an ascending but irregular curve. In theory the events show up between the diagonal and the watermark curve, as points between those two lines. Some straggler may fall on the other side, but those should be the fewest: if the system works well, and above all if the watermark is perfect, the vast majority falls between the two lines. It's an unusual chart and it's worth analyzing it carefully, getting familiar with the two axes, with the watermark and with how it moves forward.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-14/event-time-contra-processing-time.svg' | relative_url }}" alt="Event time versus processing time with the watermark curve">
  <figcaption>
    <span class="figura-label">Figure</span>
    the event time versus processing time chart, with the perfect time diagonal, the ascending, irregular watermark curve and, between the two, the band where events can fall
    <span class="figura-ref">notes p. 5 / whiteboard p. 5</span>
  </figcaption>
</figure>

And here's the key to everything: the watermark is what we use to close the window. To catch all the events of a window, we draw event time versus processing time again, the reference diagonal and the watermark they keep reporting to us. The point where the watermark equals the edge of the window—when it's 8:05, and it has just happened—is the point where the system tells us we can now close it. All the events caught in between are the ones we compute and emit. With a bit of thought you can see that it's exactly like that.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-14/cerrar-ventana-con-watermark.svg' | relative_url }}" alt="The watermark crossing the edge of the 8:05 window">
  <figcaption>
    <span class="figura-label">Figure</span>
    the same chart used to close the window: the watermark crossing the 8:05 edge and the events left caught between the curve and the diagonal
    <span class="figura-ref">notes p. 5 / whiteboard p. 5</span>
  </figcaption>
</figure>

---
