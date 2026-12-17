---
title: "3. Direct messaging, message brokers and SQS"
parent: "Lecture 13 — Messaging systems"
nav_order: 3
traducido_de: cf4fa9e
---

# 3. Direct messaging, message brokers and SQS
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Direct messaging and ZeroMQ

The cylinder in the middle is abstract, and when it comes to building it there are two very different paths for the code to behave as if that queue were there.

The first is for the queue not to exist anywhere. The producer and all the consumers put it together among themselves, abstractly. In reality the producer communicates directly with each consumer, with no service in the middle; what there is is a library, an abstraction layer that makes our code believe there's a channel in the middle, a message queue. The drawing of the cylinder is still faithful to what the programmer sees, though not to what happens on the network. We call this scheme direct messaging.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/mensajeria-directa.svg' | relative_url }}" alt="What the code sees and what happens on the network">
  <figcaption>
    <span class="figura-label">Figure</span>
    direct messaging in two panels: what the code sees, a queue between the producer and the consumers, and what happens on the network, where the libraries connect directly and that queue doesn't exist
    <span class="figura-ref">notes p. 3 / whiteboard p. 4</span>
  </figcaption>
</figure>

The typical example is ZeroMQ, also written ØMQ. Without a separate service for the queue, it emulates the behavior of having one. Its authors took the sockets API, which is always point to point—you open a socket to another machine and that's it—and starting from that design they built a considerably more complicated messaging system.

It's worth looking at a minimal example, not for the code but to see that inheritance. On the consumer side:

```python
# consumer.py
import zmq

context = zmq.Context()
socket = context.socket(zmq.PULL)
socket.bind("tcp://*:5558")

while True:
    print(socket.recv_string())
```

{: .fs-2 .text-grey-dk-000 }
Consumer with ZeroMQ: it waits for messages on a PULL socket.

And on the producer side:

```python
# producer.py
import zmq, time, sys

name = sys.argv[1]
context = zmq.Context()
socket = context.socket(zmq.PUSH)
socket.connect("tcp://10.0.0.31:5558")
socket.connect("tcp://10.0.0.32:5558")
socket.connect("tcp://10.0.0.33:5558")

for i in range(10):
    socket.send_string(f"{name}: task {i}")
    time.sleep(0.3)
```

{: .fs-2 .text-grey-dk-000 }
Producer with ZeroMQ: it connects to the consumers with a PUSH socket and spreads messages among them.

The first thing that jumps out is the object's name: it's called `socket`, but it isn't a socket; rather, it represents the queue, the box in the middle of the drawing. The difference from a real socket is in the three `connect` lines: that single object is connected to many places at once, one consumer per line. Then the producer simply sends messages to the object, and each consumer brings up its own `socket`, which stays listening.

The question you should ask yourself with any of these systems comes up: when the producer does a `send_string`, do all three consumers receive the message, or only one? The shape of the code doesn't say, because the call is identical in both cases. The answer is in the type of socket chosen: with a `PUSH` on one side and a `PULL` on the other, only one receives it.

{: .nota }
> The official `zmq_socket` documentation confirms that reading. `ZMQ_PUSH` declares *round-robin* as its outgoing routing strategy: the messages are spread among the connected peers and each message goes to only one. The manual's sentence—"messages are round-robined to all connected downstream nodes"—is easy to misread if you skim it, because the "all" describes whom the distribution reaches over time and not how many recipients each message reaches. On the other side, `ZMQ_PULL` receives from all the connected producers with fair queuing, *fair-queued*. The pattern that does fan out is PUB/SUB: of `ZMQ_PUB` the manual says that "messages sent are distributed in a fan out fashion to all connected peers." The choice of socket type in ZeroMQ is, then, the same pair that structures this whole lecture: PUSH/PULL is distribution and PUB/SUB is multiplication.

## Message brokers

The other way of implementing the queue, the more interesting one today, is a dedicated system: the nodes don't connect to each other; instead there's a separate system that is the messaging system. Both versions are distributed, but this second one is the one we're going to study, because it's the one you run into when solving a real problem.

These intermediaries are called brokers, or *message brokers*: it's the technical name of the box in the middle. One or several producers send things to the broker, and the broker sends them to those who want to receive them, to all of them or to just one depending on the integration model.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/message-broker.svg' | relative_url }}" alt="Without a broker and with a broker">
  <figcaption>
    <span class="figura-label">Figure</span>
    the message broker: without it, two producers and three consumers need six crossed connections; with it, each one connects only with the broker, which is in turn a distributed system
    <span class="figura-ref">notes p. 3 / whiteboard p. 6</span>
  </figcaption>
</figure>

The names in the family are few. SQS and SNS are Amazon's two, our examples of the first two models. Google Cloud has Pub/Sub. Those three are cloud services: you use them, you don't install them. To set up a system of your own, the two classic names are RabbitMQ and ActiveMQ; the acronym "MQ" usually marks a dedicated messaging system that you have to install and operate yourself.

What are all these systems, essentially? A kind of database, with very marked peculiarities. The first is that they generally delete the messages when they deliver them, the opposite of what a database is designed for: here the data is stored in order to be let go. The second is that they aren't relational; if "database" drags that association along, it's worth taking it apart: the more generic term is storage systems. The third is that the messages are ephemeral, at least in the first two models: they last very little and as soon as they're delivered—to the consumer that took them, or to everyone who wanted them—they're deleted. The fourth is that they have no indexes, or not sophisticated ones, because nobody queries that data by any criterion other than taking out whatever is there. And the last follows from the previous ones: they aren't designed for a large volume of storage, but for having few messages stored, as an intermediate buffer where the life of each message is short.

Classically this was software you had to install. Today every cloud provider offers a service that does basically the same thing, which in the old terminology would be a message-oriented middleware, even though nobody calls it that anymore and even though it's consumed as a cloud service and not as a process on a server of your own.

Do these systems impose a model or do they let you choose? With RabbitMQ or ActiveMQ, can we decide whether to send the same thing to all the consumers—publisher-subscriber style—or whether the first one that takes the message keeps it—producer-consumer style? The reasonable thing is to expect those two to have the versatility for both modes depending on how they're configured. Of ZeroMQ we can say it for sure: it's called MQ but it's different from the rest, because it's a library that goes inside the program and not a separate system, and depending on how it's configured it does one thing or the other. Amazon chose the opposite path: two separate systems, SQS on one side and SNS on the other. Google's is more mixed and can be used one way or the other.

## SQS API

Let's go to the case study, SQS, and to its API: the RPCs you'd have to use in real life. The first S stands for *Simple Queue Service*, and the name doesn't exaggerate.

It has three operations: send, receive and delete messages—and each operation, endpoint or API is, you have to imagine, an RPC. That's all. The only one that sounds strange is the delete, because in other systems it isn't called `delete` but `acknowledge`, which better describes what you're doing; in SQS they invented it that way.

The parameters aren't a mystery either. To send you have to give what Amazon calls the *queue URL*, which is really its name: a user can create many queues for different purposes, and that identifier says which one the message is sent to. It plays the role of a variable's name. To receive, the same: you pass the name of the queue and, if there are messages, the service returns them—generally a group and not just one. If there aren't any, in the most basic case it returns zero and you have to ask again some thirty seconds later. It can be configured so that the call stays blocked waiting and you don't have to keep asking "is there a message?" constantly, but we're going to look at the simplest version, to emphasize how little you need to know.

When it's sent, a message comes with an ID and an MD5—a hash of the body—neither very important. When you receive it, three fields come: the ID, the body and a `ReceiptHandle`. This last one is the only one that deserves attention, and not because it's needed for the conceptual model but the other way around: it looks like a consequence of how SQS is implemented inside. It's a value that the service returns when it delivers the message and that you have to pass back to it when deleting it. There's no obvious reason for it to exist: with the message's ID and the queue's name it would seem to be enough to point out which one to delete. It stays noted down as a mystery; a possible explanation appears when we build a broker from scratch, in one way of distributing the messages among machines.

```python
sqs.send_message(QueueUrl=url, MessageBody="task 1")
# returns: MessageId, MD5OfMessageBody

sqs.receive_message(QueueUrl=url)
# each message carries: MessageId, ReceiptHandle, Body

sqs.delete_message(QueueUrl=url, ReceiptHandle=receipt)
# receipt = ReceiptHandle returned by receive_message
```

{: .fs-2 .text-grey-dk-000 }
SQS operations: sending, receiving and deleting a message.

## Visibility timeout

Let's see how the model is expected to be used: it seems obvious, but up close a couple of questions come up.

On the right side of the queue there are many consumers doing `receive` constantly, every thirty seconds or blocked, depending on the configuration. They all compete for the messages. When a producer sends a message, the service delivers it to the consumer that does its `receive` and not to the others. That serves so that the consumers don't process the same message several times, and it's exactly what sets this model apart from the other two. What you get with that exclusivity is a load balancing effect: the messages are spread among the available consumers without anyone deciding which one goes to which.

{: .nota }
> The framing as load balancing is Martin Kleppmann's, *Designing Data-Intensive Applications*, O'Reilly, 2017—the book that in class is identified by the boar on its cover—in the subsection "Multiple consumers" (pp. 444-445). There he names the two patterns and contrasts them in his figure 11-1: *load balancing*, where "each message is delivered to *one* of the consumers," and *fan-out*, where "each message is delivered to *all* of the consumers." It's exactly the distinction between the model in this section and the publisher-subscriber one.

Now the question that comes up immediately, the big theme of the whole course: what happens if a consumer takes a message, starts processing it and fails? We don't want the message, because it was consumed, to have disappeared from the queue without anyone processing it. Systems solve it with variations of the same idea, and SQS's is called *visibility timeout*.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/visibility-timeout.svg' | relative_url }}" alt="The visibility timeout in three moments">
  <figcaption>
    <span class="figura-label">Figure</span>
    the visibility timeout in three moments: <em>a</em> takes m₁, which stays invisible in the queue while the 60 seconds run; <em>a</em> fails before deleting it and <em>b</em> doesn't see it; the timer expires, m₁ becomes visible again and <em>b</em> receives it
    <span class="figura-ref">notes p. 3 / whiteboard p. 7</span>
  </figcaption>
</figure>

When a consumer gets a message—m₁—the service doesn't delete it: the message is still in the queue. What it does is start a timer on it, the visibility timer, for example of sixty seconds. While it runs, the other consumers don't see that message, precisely so that several don't take it at once. If the consumer that took it fails, the timer expires, the message becomes visible again and the next `receive` is going to get it.

From that you can read the correct use when nothing fails: the consumer reads the message, processes it and, only when it's done, invokes the third operation, the delete. Receive, process, delete. If it failed in the middle and never called the delete, the timer expires and another consumer takes the message automatically. It's the simplest fault tolerance mechanism in the course: a timer is enough for the lost work to reappear. How that timer is implemented in a distributed system is another story, which we're going to look at later.

The problem of the slow consumer appears. If processing the message takes more than sixty seconds, the timer expires while the consumer is still working, another one reads the same message and the work is done twice. There are two things to do. The first is that these systems usually have an operation to extend the visibility timeout—in SQS, `ChangeMessageVisibility`—a way of saying "I'm alive and still processing it," a kind of heartbeat on the message. The second is to accept that, even so, things can fail because of concurrency errors.

On this point these systems are explicit and repetitive: the SQS documentation stresses all the time that there can be duplicates. This whole class of systems allows delivering the same message more than once, and the obligation falls on the consumer side: it has to be idempotent, written assuming that duplicates may arrive. When we rebuild a broker like SQS we're going to find an even more awkward case: an internal failure of the service can reset the timeout and a few seconds later deliver the same message to another consumer, with the two processing it in parallel. That problem is the user's, and the documentation makes it clear; another example of a system that shifts the hard problem onto whoever uses it.

{: .nota }
> The above holds for SQS *standard* queues, which are the ones we use throughout the lecture: AWS documents verbatim that "standard queues provide at-least-once delivery" and warns that duplicate copies of a message may be received, which is why applications have to be idempotent. Since November 2016 there are also *FIFO queues*, which offer what AWS calls *exactly-once processing*, with producer-side deduplication within a five-minute window. The nuance deserves precision: AWS calls it exactly-once *processing* and not *delivery*, and the mechanism doesn't make the business effect and the `DeleteMessage` atomic, so a consumer of a FIFO queue can still run the same code again if the visibility timeout expires before it gets to confirm.

With that you can read the code at both ends. The producer's is trivial: it sends messages and forgets about them. The consumer's needs a loop:

```python
# consumer.py
while True:
    resp = sqs.receive_message(QueueUrl=url)
    messages = resp.get("Messages", [])
    if not messages:
        continue
    msg = messages[0]
    process(msg)           # your logic
    sqs.delete_message(QueueUrl=url,
                       ReceiptHandle=msg["ReceiptHandle"])
```

{: .fs-2 .text-grey-dk-000 }
SQS consumer: a loop that receives a message, processes it and only then deletes it.

It always calls the receive operation. When it receives, the available messages come to it—up to a cap, which in SQS is ten per call. If there aren't any, the loop keeps spinning; in a real program you'd have to put in a `sleep` so as not to consume CPU excessively. If there are, it processes it—what processing means depends on the case: reading it, adding it to a database, among other possibilities—and then deletes it. Receive and, when done, confirm: those are the two things the consumer has to do.

SQS is a fairly typical example. If the operation isn't called `delete` it'll be called `acknowledge` or something else, but the structure is always the same: receive a message and then tell the broker "this message has already been processed and can be deleted," so that it doesn't give it to any other consumer.

One question remains, because it's the most frequent design mistake with this model: what happens if there are several consumers with different logic that have to handle the same message? Is it right to delete it when done? The answer is that that isn't a good use case. In a queue all the consumers have to be on an equal footing, because when one consumes the message it disappears for the others. Suppose the message notifies that a user unsubscribed and that all the microservices have to delete them from their data. Pure SQS doesn't work: the first one that consumes the message deletes the user on its side and the rest of the world never finds out. For different business logic there are better ways, and we're going to see them. The example coming up now is the opposite one, and that's why it makes the usefulness of the queue clear: homogeneous consumers, all doing exactly the same thing, with the queue as a load balancer of jobs.

---
