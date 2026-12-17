---
title: "7. Event streaming and partitioned logs"
parent: "Lecture 13 — Messaging systems"
nav_order: 7
traducido_de: cf4fa9e
---

# 7. Event streaming and partitioned logs
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Persistent log

That leaves the last model, the one we announced as event streaming, in its concrete form: partitioned logs. The two names aren't synonyms and you have to use them carefully: event streaming is a kind of use, not an architecture, and it isn't always implemented with partitioned logs. What we're going to look at is Kafka, which really is a partitioned log and which is used a great deal for event streaming. They're so closely associated that people mix them up, but one doesn't imply the other.

Let's start with the use case, which is what gives the design its meaning. What is an event stream? The Kafka paper is full of examples, but one close to home is enough. When someone browses a web page, everything they do gets recorded: every click, every interaction, everything they open, with a concrete purpose: to offer them products and advertising later on. At Twitter that flow had a name: every time a user saw a tweet, liked it or opened it to read the whole thing, it was written down, and the set of those signals is called engagement. That stream is sent through a messaging system, and on the other side a neural network consumes it, learning what each person likes so it can show them similar things.

Now the main difference from what came before, from which almost all the others follow. In the two previous models messages are ephemeral. What changed was who each one reached—in fan-out everyone, in the queue just one—but in both cases the message is read and disappears: they're transport systems, they move messages and don't keep them the way a database does. This third model doesn't work like that. What there is is a log, and the log is persistent: all the messages stay there. Eventually it'll have to be cleaned up, because disk space is finite, but the idea, in theory, is a potentially perpetual log.

A couple of properties come out of that persistence, and the first is order. The messages in a log are ordered; they're necessarily FIFO. That's going to be qualified shortly, because with partitions not all messages have an order among themselves, but there is a notion of order and it's real. That enables something impossible with a queue: a log of all of a user's events, in the exact order in which they happened. It's useful for seeing how their behavior evolves, and also for the problems that already came up in this lecture: if a user is modified and then deleted, the order of those two things is exactly what we need so as not to leave inconsistent data behind. It's a log in the most traditional sense, the same sense in which the word has been showing up throughout the course.

One of the texts we recommended in the first lecture is by Jay Kreps, the inventor of Kafka, and it's precisely about this idea of the log: this is the place to reread it.

{: .nota }
> Jay Kreps is a co-creator of Apache Kafka at LinkedIn, together with Neha Narkhede and Jun Rao, and later co-founder and CEO of Confluent. The text is "The Log: What every software engineer should know about real-time data's unifying abstraction," published on the LinkedIn engineering blog on December 16, 2013, and later expanded into the book *I ❤️ Logs* (O'Reilly, 2014). The definition it opens with is exactly the idea of this section: "A log is perhaps the simplest possible storage abstraction. It is an append-only, totally-ordered sequence of records ordered by time".

If the log is persistent, the second property appears on its own: several consumers can read the same log at different places, each one at its own position. Typically they all read from the end, looking for what's new, and in that regime the system behaves like the publisher-subscriber fan-out. But nothing prevents something else: since the log is persistent, a consumer can start reading from a month back and reprocess everything since then. That operation is called replay, and the use case is concrete: a database broke and it has to be rebuilt, sometimes by reprocessing from the beginning all the messages that built it up. Consumers can start reading from anywhere, or rewind and replay the old stuff.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/log-y-consumidores.svg' | relative_url }}" alt="A log with three consumers at different offsets">
  <figcaption>
    <span class="figura-label">Figure</span>
    the log with its numbered positions, the producer appending at the end and three consumers, each one at its offset: one up to date, another further back and the third rewound to the start to replay
    <span class="figura-ref">notes p. 7 / whiteboard p. 16</span>
  </figcaption>
</figure>

The third consequence solves the problem from the previous section almost effortlessly: fan-out becomes trivial. There's a single log, many consumers hook onto it and each one consumes it. There's nothing to multiply, because the message isn't destroyed when it's read.

Let's compare the two paths against the problem from the beginning: many services that want to find out about another one's updates. With what we had, the producer sends the message to SNS, SNS does the fan-out to one SQS queue per consumer, and each one consumes from its own. It works, but every new consumer forces you to set up and connect another queue. With a log, the producer does a single thing: it tells the world that its events are in such-and-such topic—that's what these logs are called in Kafka—and that's where its responsibility ends. Whoever's interested comes along, hooks onto the topic and keeps up with it. Since consuming doesn't remove the messages, many can hook on and all of them get what they're interested in: quite a bit more powerful than the previous versions.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/fan-out-con-colas.svg' | relative_url }}" alt="Fan-out with SNS and one queue per consumer">
  <figcaption>
    <span class="figura-label">Figure</span>
    fan-out with queues: SNS hands out to one queue per consumer, each one deletes what it reads, and a new consumer forces you to set up another queue
    <span class="figura-ref">notes p. 7 / whiteboard p. 16</span>
  </figcaption>
</figure>

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/fan-out-con-log.svg' | relative_url }}" alt="Fan-out with a single log">
  <figcaption>
    <span class="figura-label">Figure</span>
    fan-out with a log: a single topic that nobody deletes, each consumer reads from its own position, and a new one hooks on and can start from the beginning
    <span class="figura-ref">notes p. 7 / whiteboard p. 16</span>
  </figcaption>
</figure>

"Perpetual" still needs qualifying, because in practice nobody keeps everything forever. These systems usually have a retention period: maybe after a week the old messages start being deleted. What matters is that the scale is long—weeks, even months—precisely so that any consumer can replay old messages.

## Partitioning the log

With the conceptual model in place, the usual question: how does it scale. A single machine with a single log wouldn't keep up. And it isn't enough to make it fault tolerant: with a Raft behind it we'd still have a single log absorbing the whole load. It has to be partitioned, and that's where the model's name comes from: partitioned logs are pretty much Kafka's innovation.

The unit in Kafka is the topic: a log is a topic, and the topic identifies it. Each topic is partitioned, with a number of partitions that's configured when it's created. Topics separate different business logics: "user updates," "engagements," any event stream that makes sense to treat separately.

On the producer side the operation is a `send` with three parameters: topic, key and payload. The topic is the log being written to; the payload, the message. And the purpose of the key, at this point, is predictable: to shard, with the technique we've known for many lectures now, `hash(key) % N`, with N the number of partitions of the topic. The result is the partition the message goes to.

What you gain by choosing the key well is the interesting part, and the rule is that it should be representative of the business. If we're sending a user's updates, the key is going to be the user ID. That way everything about the same user falls into the same partition and, within it, stays ordered in the real order in which it happened. Between different users, on the other hand, they're unordered, because nothing relates the positions of one partition to those of another. That's the system's guarantee, in these exact words: FIFO per partition. If you want to consume in order, order is consumed per partition.

The two pieces together—the modulo and the per-partition order—explain why the number of partitions is decided when the topic is created and why it's so expensive to touch afterward. If you go from ten to eleven partitions, the remainder of the division changes for almost every key: only about one in eleven keeps its partition, 9%, so more than 90% of the keys move. It's the same arithmetic as rehashing with modulo from Lecture 8, the reason consistent hashing exists. But here the cost isn't just moving data, and this is the costliest part: since order only holds within each partition, moving a key breaks the order of its messages. The old ones stay in one partition, the new ones land in another, and nothing relates the two positions.

Partitions are typically spread across different machines, the system's brokers—the same term we've used throughout this lecture, now applied to the machines of a Kafka cluster. That's where scalability comes from: a log with a lot of load is partitioned into ten, the ten partitions sit on ten machines, and each one absorbs a tenth of the traffic. Within each one, things are still in order.

The flip side is a point that tends to cause confusion: there's no way to combine the partitions and get a global order. There's no total order of a topic; it's always relative to the partition. A natural question comes up: if order only holds per partition, when you look at the end of the log, the operation just before the last one isn't necessarily the one that precedes it in time. Exactly. Within each partition the order is the real one, but there's no such thing as "the log" when consuming, and this is another key idea of the design: no abstraction lets you consume an entire log as if it were a single sequence. Consumers are aware of the partition; the partition isn't abstracted away. How it's consumed shows that it couldn't have been any other way.

## Consumer groups and coordinator

Producing is simple: logs that get appended to in parallel. Consuming is where all the complexity is. The Kafka library and its variants aren't a simple RPC library, like the ones in the previous cases: it has quite a bit of logic, all of it in the service of consuming from many partitions at once in a coordinated way.

The basic rule is just one: N partitions are consumed by one consumer. One consumer can read several partitions, but the opposite can never happen, two consumers reading the same partition at once, competing for its messages. Parallelism is per partition, and that's the unit of distribution.

The reason follows from the property that makes everything else possible: since the consumer doesn't take the message out of the log, two consumers on the same partition would read the same messages, which would be repeated. With a single-partition Kafka, the idea is to have a single consumer. Having each partition read by exactly one consumer is the most elementary way imaginable to avoid duplication.

Hence the practical sizing rule: you want more partitions than consumers. With one partition and two consumers, one sits idle, with no free partition to assign it. The ideal is to have many partitions and fewer consumers, each partition read by exactly one.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/figura-11-3-kleppmann.svg' | relative_url }}" alt="The producer picks the partition by the key">
  <figcaption>
    <span class="figura-label">Figure</span>
    what matters in Kleppmann's Figure 11-3, on the producer side: hash(key) % 3 picks one of three partitions, the events of the same user stay together and in order, and across partitions there is no order
    <span class="figura-ref">whiteboard p. 17</span>
  </figcaption>
</figure>

{: .nota }
> The figure is Figure 11-3 from Chapter 11, "Stream Processing," on page 448 of the first edition of Martin Kleppmann, *Designing Data-Intensive Applications*, O'Reilly, 2017—the book that in class is identified by the boar on its cover, an *Indian wild boar*. Its caption is "Producers send messages by appending them to a topic-partition file, and consumers read these files sequentially".

Here the missing terminology shows up: the group of consumers that splits up the partitions of a topic is called a consumer group. Conceptually, a consumer group is an application: a service that wants to find out about all user updates runs many consumers—many processes, many machines—and they all form a consumer group. The Kafka library gives them the synchronization to split the work without stepping on each other.

With three partitions and two consumers, for example, the first consumes two and the second the third. If a third consumer showed up, the assignment would be redistributed and there'd be one partition for each. What can never happen is for two in the group to read the same partition.

That raises the important question: who decides which consumer goes to which partition? Some sort of coordinator is needed, whose form has evolved, but the process is always the same. The consumer asks the coordinator for work, and the coordinator, which has the three partitions written down, answers, say, number one. It asks for another, and gets number three. It asks for another, and gets the one that's left. If the other consumer then comes asking, it gets nothing, because they're all already assigned.

So there's a coordinator subsystem, and we have to note what it costs: the simplicity is over. The producer still does an append to a file, but the consumer needs a lot of logic to distribute the partitions and redistribute them when the set changes.

The first version was built with pieces we've already studied. The Kafka library used ZooKeeper—the one from Lecture 7—as storage for the state. The coordinator's logic didn't live on the server but in each consumer, and ZooKeeper was where they coordinated to see which partition was free. A consumer got a partition atomically by creating an ephemeral node, the mechanism we saw in that lecture; when it died, its ephemeral node disappeared and the partition was freed. The others found out through ZooKeeper's asynchronous notifications, the watches, and redistributed the load. The consumers also send checkpoints to the coordinator with their progress, so that the position from which to keep reading isn't lost when the partition changes owner.

Today the mechanism is the same—consumers ask a coordinator for partitions and the assignment is kept in replicated storage—but ZooKeeper isn't used anymore: the coordinator is built into the Kafka service itself, and what replaced ZooKeeper is called KRaft. What you have to take away is the asymmetry: logs are much simpler than you'd expect—they're produced in parallel and that's it—but consuming them is far more complicated, and rebalancing when a node dies isn't solved with a trick: it requires a separate subsystem dedicated to distributing the load among the consumers.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/consumer-group-y-coordinador.svg' | relative_url }}" alt="The consumer group before and after losing a consumer">
  <figcaption>
    <span class="figura-label">Figure</span>
    the consumer group before and after a consumer crashes: the coordinator has the assignment of the three partitions written down, and when C₂ dies it reassigns C₂'s partition to C₁, which resumes from the last checkpoint
    <span class="figura-ref">notes p. 8 / whiteboard p. 18</span>
  </figcaption>
</figure>

## Fault tolerance

One last topic, covered in broad strokes, almost as context. To get a sense of where the system comes from: the first version of Kafka had no fault tolerance.

The one it has today is a kind of primary-backup, partition by partition. For each partition, one replica is the primary and the others are backups. The primary receives the write, sends it to the backups, and they confirm that they have it. Only then does the primary consider the message committed and start showing it to the rest of the world; until then it isn't served to any consumer. That threshold has a name: the primary notifies the followers of the high-watermark, the position up to which the log is committed, and only what's below it is visible.

What's at work there is a kind of simplified Raft, and the simplification is in the quorum: there is no quorum. With N replicas, the primary doesn't write to a majority but to its in-sync followers—the *in-sync replicas*, ISR—and only when all of them have confirmed does it commit; one that falls behind leaves the group. On a failure, the reconciliation looks like Raft's: there's a leader election—with ZooKeeper in the old versions, with KRaft in the new ones—and the new leader forces its log on the others. But there's a difference that's the elegant part of the design. Raft needs a leader eligibility condition: not everyone has all the committed entries, and the vote has to rule out the ones that are behind. Here it isn't needed: since the commit required confirmation from everyone, all the replicas by definition have all the committed messages, and any of them can be the new leader. Writing to everyone instead of to a quorum is paid for in write availability and paid back in the simplicity of the election.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/replicacion-de-particiones.svg' | relative_url }}" alt="A partition with its leader, two followers and the high-watermark">
  <figcaption>
    <span class="figura-label">Figure</span>
    the replication of a partition: the leader copies each message to the two followers, and the high-watermark stays where the furthest behind got to; what's behind that line is committed
    <span class="figura-ref">whiteboard p. 20</span>
  </figcaption>
</figure>

That closes the third model and the lecture, which is different from the previous ones: probably the most practical of the course in terms of what you run into in real life. The rest of the course is about how distributed systems work on the inside; this one was about primitives we can use directly to build things.

And there's the moral, after having opened the three boxes. Modern messaging systems, with brokers, are a very special use case of a storage system. All they did was store messages in different ways: in a table, in a randomly sharded bag, in a log that gets appended to. Very specialized databases, and much simpler than a Postgres. They have two faces, messaging and storage, and it's the second that explains them and that closes the tour of storage systems we'd been making: they're databases that were asked for just one thing—keep a message just long enough to be able to let it go—and it's because they gave up everything else that they can afford to be so simple.
