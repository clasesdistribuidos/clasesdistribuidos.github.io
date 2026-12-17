---
title: "7. Watermark propagation and MillWheel's successors"
parent: "Lecture 14 — Stream processing"
nav_order: 7
traducido_de: 1d6f17e
---

# 7. Watermark propagation and MillWheel's successors
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


One last piece remains to close the system: how MillWheel handles watermarks internally, where there are a couple of things to consider carefully. The first: who generates the watermarks? There are components that consume from Kafka, called injectors, which are the primary source of watermarks for the whole system. Once the watermark has come in through there, it propagates through the graph.

## Propagation through the computation graph

Let's imagine a simple graph, with three stages: A sends to B, and B sends to C. In the abstract they aren't nodes but computations, each one possibly running on several machines.

Typically, the closer a stage is to the source, the further ahead its watermark is. If A's is at 8:30—A has already received everything up to 8:30—you'd expect the others to be further behind: B at 8:20 and C at 8:10. There's a propagation delay, and it isn't an accident of this configuration: it couldn't be any other way. B can't be further ahead than A, because the one sending it things is A, and B can't have seen newer things than the ones A saw.

The watermark propagates and each stage adds a bit of delay of its own. A sends its things to B; B has them in a buffer and takes a while to process them, and that's where the extra comes from. The ten minutes between 8:30 and 8:20 are exactly that: things B is processing and hasn't yet sent to C.

So the watermark also serves for something that has nothing to do with windows: seeing how far behind each stage is, or whether one is very slow compared to the others. If A is at 8:30 and B at 8:00, it catches your attention immediately: B is saturated, and something has to be done so that it speeds up and gets closer to what comes into it from A.

From this follows an intuitive rule: A's watermark is greater than or equal to B's, and B's greater than or equal to C's. The inequality holds along the pipeline, because no stage can be further ahead than its source. And the formula for computing each value is a minimum between two things: B's watermark is the minimum between the watermark of its source—A—and B's own oldest work, what it has in its buffer or pending. It's a minimum for the reason we already saw: B can't be further ahead than A, but it can be further behind, and what holds it back is its unfinished work. The paper says it more abstractly, talking about the *oldest* work. That's the reason the stages fall further and further behind: the longer the pipeline, the more delay each one adds. With the numbers the paper measured—1.8 seconds of lag in the first stage and less than 200 milliseconds for each following stage—a ten-stage pipeline would end up around 3.6 seconds behind real time: double a single stage, with nine more stages on top.

{: .nota }
> The paper's definition is recursive and matches the formula exactly. Given a computation A, it defines the *oldest work* of A as the timestamp of the oldest unfinished record A has—in flight, stored or pending delivery—and defines the low watermark of A as the minimum between that oldest work and the low watermarks of all the computations that send data to A. It's worth adding the edge case, which the paper clarifies and which helps see why the injectors are the origin of everything: if a computation has no input streams, its low watermark and its oldest work are the same value. Akidau et al., VLDB 2013, §4.5.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-14/pipeline-de-watermarks.svg' | relative_url }}" alt="Three-stage pipeline with its watermarks">
  <figcaption>
    <span class="figura-label">Figure</span>
    the three-stage pipeline from the source, with its watermark: A at 8:30, B at 8:20 and C at 8:10, ten minutes less at each hop, and the inequality among the three
    <span class="figura-ref">notes p. 8 / whiteboard p. 11</span>
  </figcaption>
</figure>

## Watermark authority

The other half is missing: how that value is computed within a stage. It's intuitive. Let's zoom in and imagine that A is two machines and B, to keep it simple, just one. The two nodes of A send things to B; one has the key range from A to M and the other from M to Z. Each one has its own watermark, because it has its own sources and its own pending work, computed with the same calculation. Suppose one is at 100 and the other at 200.

The idea of Kafka partitions comes back: with several streams, you have to take the slowest. The watermark of the whole stage A is the smallest: 100. And that's the value B considers the watermark of its source.

In theory, B could compute that minimum directly. The MillWheel people made a different decision. It's not that the watermark travels to B along with the messages, which could also have been done: they put a third party in the middle, the watermark authority. It's a separate system, with logic similar to that of epochs, so that a zombie doesn't send stale information.

Why like this? From what can be reconstructed, they built it as a global system because the ranges are very dynamic and change. With the authority in the middle, B is prevented from receiving information from a partition that split in two, and you avoid implementing all the complexity of epochs in every computation. All the nodes report their watermarks to the authority, and it reports the watermark to each of the other nodes.

Internally, the authority keeps a table: computation A has two partitions, from A to M and from M to Z; one is at 100 and the other at 200; A's watermark is 100. It sends that 100 to all the subscribed nodes, the ones that want to know where A is. The difficulty comes from the fact that each of those nodes can have a different value.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-14/autoridad-de-watermarks.svg' | relative_url }}" alt="The watermark authority computing A's minimum">
  <figcaption>
    <span class="figura-label">Figure</span>
    the watermark authority: the two nodes of computation A with their ranges from A to M and from M to Z and their watermarks 100 and 200, the authority that computes the minimum, and A's watermark equal to 100 reaching B
    <span class="figura-ref">notes p. 8 / whiteboard p. 12</span>
  </figcaption>
</figure>

It's debatable whether a central authority is the best way, or whether the nodes could report the watermark to B directly so that it computes it. But B isn't a single B either, but many, and one of them may find out that the partitions split and another may not. That's the key: the division of labor isn't one thing or the other, but both at once, split on purpose. The authority aggregates what each process reports and broadcasts one value per computation—the 100 in the example—but the minimum across the different computations that send data to one is computed by the consuming node. The reason is consistency: the authority's values always have to be at least as conservative as those of the nodes, and by having each node compute the minimum of its own inputs it's guaranteed that the authority's watermark never gets ahead of the nodes'.

{: .nota }
> Two more details of the mechanism, to complete it. What the authority builds with what the processes report to it is a map of key intervals per computation, and if some interval is missing it keeps the last known value for it instead of leaving a gap. And it attaches a *sequencer* to each low watermark update—the same device as the epoch from the previous section—so that only the current owner of a key interval can update it. The authority can also be sharded across several machines: empirically it scales to 500,000 key intervals with no loss in performance. Akidau et al., VLDB 2013, §7.2.

{: .nota }
> MillWheel ruled out sending the watermark along with the data; Flink chose exactly that, and a paper signed by people from both projects compares the two designs: Akidau, Begoli, Chernyak, Hueske, Knight, Knowles, Mills and Sotolongo, ["Watermarks in Stream Processing Systems: Semantics and Comparative Analysis of Apache Flink and Google Cloud Dataflow"](https://vldb.org/pvldb/vol14/p3135-begoli.pdf), PVLDB 14(12): 3135–3147, 2021. In Flink the watermark travels *in-band*, as one more message through the data channels, and it isn't persisted: on a failure, the whole pipeline goes back to the last checkpoint. Dataflow, MillWheel's heir, persists it and aggregates it outside. Flink wins on latency—about 100 ms per shuffle stage, versus 500 to 1,000 ms—and Dataflow on recovery: a single node is replaced, which reads its state and carries on. That's what Borg demands, where evicting tasks by priority is the norm, and it's the other half of the reason for the central authority. Akidau et al., PVLDB 2021, §5.2 and §6.

## Watermark as a metric, Dataflow and Apache Beam

The last thing about watermarks is figure 15 of the paper: a pipeline similar to the one in the example, with stages 1, 2 and 3 instead of A, B and C, and the watermark of each one. The delay is the difference between real time and the watermark: the further from the axis, the slower the node is going. You can see that the further we get from the source, the slower we process, and the difference between each peak is what each node contributes to the slowness of the whole system.

{: .nota }
> That figure has numbers, and they're worth having because they give the scale of the phenomenon. The experiment ran a three-stage pipeline on 200 CPUs, querying the low watermark of each computation once per second. The first stage's was **1.8 seconds** behind real time, and from there each stage added **less than 200 ms**: the averages are 1,795, 1,954 and 2,081 milliseconds. That is, the bulk of the lag comes from the source, not from the depth of the pipeline—the jump of the first stage is nine times larger than what each following stage adds—and the paper notes that reducing that lag was an area of active development. Akidau et al., VLDB 2013, §8.2.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-14/low-watermark-lag.png' | relative_url }}" alt="Low watermark lag in three stages, figure 15 of the paper">
  <figcaption>
    <span class="figura-label">Figure</span>
    the propagation delay of the watermark measured in a three-stage pipeline
    <span class="figura-ref">figure 15 of the MillWheel paper</span>
  </figcaption>
</figure>

The watermark isn't only useful for windows: it's also a metric of the pipeline's efficiency. If one stage is in one place and all the others much further along, that stage is running very slowly and has to be optimized to bring it closer to the others. It has that double function: closing windows and measuring the efficiency of the pipeline, something we've practically not talked about. If there's one thing to remember from this last part, it's that the watermark also serves to see how fast or slow everything is running.

What's left is to mention what happened next. MillWheel evolved into Windmill, and from there into the system Google Cloud offers today to run these things: you implement the `process_record` and the `process_timer`—actually not exactly, and we'll see why in a moment—upload it to Google Cloud, and they run it as a service. That's called Dataflow.

Dataflow added two things: the managed service, which we just saw, and a higher-level programming model, which is what its paper describes. The example we showed is interesting, but—and this answers the question left pending with the programming model—it's unnatural to think of everything in terms of `process_record` and `process_timer` when the use cases are so different. That programming model evolved and was implemented as an open source project: Apache Beam. You program with Beam, that gets "compiled" into the same functions we saw, it's uploaded to Google's cloud, and they run it on this version of Windmill, a sort of MillWheel that doesn't have a solid executable but executables into which your code is injected. That picture is fairly faithful to how it works today. Windmill sits underneath Dataflow's Streaming Engine, which takes execution off the user's machines and moves it to Google's backend, split in two. Our code runs on a worker that stores nothing of its own: it applies the transformations and builds the windows there, and it asks Windmill for the state and the timers, which is what stores them and guarantees consistent processing. The windows, once again, sit on top of the primitive.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-14/genealogia-de-millwheel.svg' | relative_url }}" alt="Apache Beam over Dataflow, Flink and Spark Streaming">
  <figcaption>
    <span class="figura-label">Figure</span>
    what came after MillWheel: Apache Beam, the programming model, on top of the engines it runs on—Dataflow, Flink and Spark Streaming—and Dataflow on the inside, with the worker and Windmill, MillWheel's successor
    <span class="figura-ref">whiteboard p. 12</span>
  </figcaption>
</figure>

And Beam ended up being a sort of standard: the same program can run on Google's Dataflow, on Flink or on Spark Streaming. Today nobody programs the `process_record` and the `process_timer` directly anymore, although it wasn't always like that: while MillWheel was an internal system, Google's teams did program against that API, and the paper tells what they used it for: stream joins for Ads, billing—which depends precisely on exactly-once—anomaly detection, network monitoring and even image processing for Street View.

What changed is that today you program one level higher, and that's what to remember: the programming model was standardized and broke away from the engine that runs it. MillWheel's primitives are still down there, guaranteeing exactly-once with the check and the atomic update, but they ended up on the infrastructure side, just as mappers and reducers ended up underneath what came after MapReduce. On top sits the description of the computation, indifferent to who runs it.
