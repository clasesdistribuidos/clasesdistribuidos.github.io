---
title: "2. Decoupling and integration models"
parent: "Lecture 13 — Messaging systems"
nav_order: 2
traducido_de: 9ee61c5
---

# 2. Decoupling and integration models
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


With the NASDAQ example we already have the intuition for why to put something in the middle. Before classifying messaging systems it's worth isolating the idea they all share: indirect communication, as opposed to the direct communication by RPC that we've been using throughout the course. The mechanism by which it's achieved has a name: decoupling. When you call another system by RPC, the two end up tightly coupled: even though they run on different machines, there's a direct invocation of one on the other. With a messaging system we seek to increase that separation, and there are three concrete types of decoupling that we're going to achieve.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/tres-desacoples.svg' | relative_url }}" alt="The three decouplings on timelines">
  <figcaption>
    <span class="figura-label">Figure</span>
    the three decouplings on timelines with publisher, event service and subscriber: in space, the publisher only knows the service; in time, publisher and subscriber don't need to be up at once; in synchronization, the publisher keeps going without waiting for a reply
    <span class="figura-ref">whiteboard p. 3</span>
  </figcaption>
</figure>

The first is *space* decoupling, the one we already saw in the example: the publisher doesn't need to know all the recipients. You send the message to a *topic*—that's what these channels are usually called—and it's the system that knows the recipients and gets it to each one. Eugster and his coauthors give it, metaphorically, that spatial name.

{: .nota }
> The three decouplings and the figure come from Patrick Th. Eugster, Pascal A. Felber, Rachid Guerraoui and Anne-Marie Kermarrec, "The Many Faces of Publish/Subscribe," ACM Computing Surveys, vol. 35, no. 2, June 2003, pp. 114-131. The three names are verbatim from the paper—space, time and synchronization decoupling—and the caption of figure 2 is "Space, time, and synchronization decoupling with the publish/subscribe paradigm." It's also worth looking at its Table 1, which crosses those three dimensions against eight interaction paradigms—message passing, RPC/RMI, asynchronous RPC, futures, notifications, tuple spaces, message queuing and publish/subscribe: the only one that achieves all three is publish/subscribe.

That same decoupling has a second reading, an organizational one: the team that develops the publisher doesn't need to know all the teams that consume its messages. If the publisher had to send a direct RPC to each consumer, each new interested party would have to come and talk to us, and we'd have to look at the project calendar to see when that new call gets scheduled, and so on with each one. Messaging systems decouple exactly that: we publish the message to the messaging system, and it distributes it to all the subscribers. The main example we're going to see is Amazon's SNS.

The second is *time* decoupling: the receiver doesn't need to be active when the message is emitted. This is extremely important, and it's appreciated by contrast. With an RPC you do a couple of retries, but if the other service is down, all you're left with is an error. Today's messaging systems are usually persistent: the message stays stored in the system, and when the receiver connects again, only then does it receive it.

That decoupling has an obvious problem, which tends to be overlooked when adopting these systems: if something fails, it also fails decoupled in time. With an RPC, the service that receives it validates and returns the error on the spot. With a messaging system, the intermediary stores the message in a buffer and the receiver fails later; we're going to find out about that failure some other way and at some other time: asynchronously.

The third, quite related, is *synchronization* decoupling. RPCs are usually synchronous calls—gRPC has options so that they aren't, but it's the usual case: you send the message and the response comes back to you; that's almost the classic definition of RPC. Here there's no need to receive the response on the spot, and that's another reason to turn to these systems.

## Integration models

Starting from these decouplings we can ask ourselves what semantics can be built on top of an intermediary. We're going to call them basic integration models, and there are three. The first is *producer-consumer*, the distributed variation of something we already know from other courses; we're going to start with it. The second is *publisher-subscriber*, the one from the NASDAQ example. And the third we call *event streaming*, the one with the least established name.

These three models are used a great deal, and it's very likely that we'll come into contact with them as soon as we work at a company with several teams, because they're the mechanisms by which those teams communicate. We already know one, RPC, the synchronous version: my team wants data from another, I call it by gRPC or REST. When you want to reverse that direction—for it to be the other team that notifies of the changes—the solution necessarily falls into one of these three categories, using one of the products that already exist.

We're going to see an example of each: SQS for producer-consumer, SNS for publisher-subscriber and Kafka for event streaming. The first two are less widespread because they're quite a bit older, and Kafka is better known, but all three are important.

Let's preview the shape of each one. In producer-consumer, a producer sends messages to a *message queue* and on the other side many consumers compete to get them. In the second, the producer sends the message to a system that distributes it to many people, so the message is multiplied, unlike in the first case. And in the third, the producer writes to a log, in the sense we already know, and different consumers connect and read it in order. They're three variations of asynchronous messaging.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/modelos-de-integracion.svg' | relative_url }}" alt="Queue, topic and log with the same input">
  <figcaption>
    <span class="figura-label">Figure</span>
    the three integration models with the same input, three colored messages: in the queue, each message goes to a single consumer; in the topic, each consumer receives all three and nothing stays; in the log a single copy stays, which each consumer reads at its own pace from its offset
    <span class="figura-ref">whiteboard p. 3</span>
  </figcaption>
</figure>

## Producer-consumer

Let's start with the one that is perhaps the most practical. In the literature it's also called *point-to-point*; the two names are interchangeable. There's a producer, a queue—the typical term is *message queue*—and a consumer on the other side.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/producer-consumer.svg' | relative_url }}" alt="Producer, queue and consumer, and the ways of receiving">
  <figcaption>
    <span class="figura-label">Figure</span>
    the producer-consumer scheme, with an RPC on each side of the queue, and below it the ways of receiving: blocking and polling, which are pull, and push and notify
    <span class="figura-ref">notes p. 2 / whiteboard p. 4</span>
  </figcaption>
</figure>

It shouldn't strike us as strange: a program with pipes, like the ones you see in the Operating Systems course, has exactly this shape, only the three pieces live on the same machine. The interesting part appears when there are many producers and many consumers, and we'll get to that.

The main characteristic is that the message is deleted when it's consumed. It seems obvious, but it isn't always so: in Kafka each consumer consumes a message and the message is still there. In a queue, when a consumer takes the message, another one no longer finds it.

About order: the queue isn't necessarily FIFO, even though the drawing suggests it. Some systems guarantee order; in others there's more of a big bag of messages that tries to deliver the more or less recent ones, without committing to the exact sequence.

And there's an issue hidden in the drawing. If this is asynchronous messaging, what are the two arrows, from the producer to the queue and from the consumer to the queue? They're the same arrow as always: an RPC to send messages to the queue and another to consume them, when the consumer calls the queue. It's common to abstract away to the point of believing that the RPC was replaced by "sending a message to a queue." But the queue, which we draw as a single shape, is typically a distributed system, and to talk to it you have to send it an RPC. That's why we devote so much attention to RPC: it's the primitive on which everything else is built, asynchronous messaging included.

On the producer side there's almost always a push style, with the producer sending messages to the queue. On the consumer side there are alternatives. The operation is a `receive`, which can be blocking—the consumer stays blocked until a message appears—or polling—if there's nothing, the consumer asks again every thirty seconds, every ten, every one. Blocking or non-blocking, the non-blocking one being polling. Classic SQS is an example of the second variant.

And the direction of the communication can go, depending on the design, one way or the other. It can be push: the queue pushes the messages to the consumer. It can be notify: the queue tells it there's a new message and the consumer comes to read it. Or the consumer comes and reads them without anyone telling it, which is the case of SQS.

---
