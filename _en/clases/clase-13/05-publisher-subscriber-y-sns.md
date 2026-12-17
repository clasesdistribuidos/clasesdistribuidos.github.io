---
title: "5. Publisher-subscriber and SNS"
parent: "Lecture 13 — Messaging systems"
nav_order: 5
traducido_de: cf4fa9e
---

# 5. Publisher-subscriber and SNS
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


The second example has two layers: how SNS, Amazon's publisher-subscriber service, works, and how it might work on the inside. For the second part we're going to use a piece we already know: SQS itself.

First, a warning that changes the status of what follows: Amazon never published papers or documentation on how SNS or SQS work. What follows is a hypothesis put together from what can be inferred from the outside: a plausible implementation and not documentation, and the real design may be completely different. That sets this stretch apart from the rest of the course, where we study papers. The value of the exercise isn't in its faithfulness to the original but in the fact that we already know every piece that's going to show up.

## SNS and fan-out

Let's start with the external interface. SNS is AWS's publisher-subscriber service, the second integration model. Its drawing ends up almost identical to that of a queue: producers on the left, a box in the middle, consumers on the right. That's why it's worth drawing that box as a rectangle and not as the queue's cylinder: SNS isn't conceptually a queue, and what changes from one drawing to the other isn't the shape but the explanation.

The publishers do the same as before: they send their messages to SNS. The difference is on the other side: the same message is handed out to everyone. If the producer emits m₁, m₁ reaches the first consumer, the second and the third. The semantics are completely different: in the queue the consumers competed and whoever took the message kept it; here nobody competes, everybody finds out.

The operation that does that is the one to remember from this section: fan-out. A *fan*, in English, is both the electric kind and the folding hand-held kind, and the meaning that helps here is the second one: the message opens out like a fan toward many consumers. It's the main feature of publisher-subscriber and it solves a very common problem: multiplying a message toward several destinations.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/fan-out-de-sns.svg' | relative_url }}" alt="SNS pushes a copy to each subscriber">
  <figcaption>
    <span class="figura-label">Figure</span>
    SNS fan-out with the example from the text: the user system publishes a user's removal, and SNS pushes a copy of the message to each subscriber, over HTTP, over SQS or by email
    <span class="figura-ref">notes p. 4 / whiteboard p. 10</span>
  </figcaption>
</figure>

That settles the question that was left open. A queue doesn't work when several systems have different business logic—the user removal that every microservice has to process—because the first one to consume the message keeps it. That's the case of heterogeneous consumers: different systems, departments, microservices or even companies. If they all have to find out about the same message, you need something with fan-out built in, and that's SNS's reason for being.

There's a second difference, a mechanical one: SNS does push. In SQS the consumer did `receive`, actively asking the queue to hand it something. Here the direction is reversed and it's the service that notifies us. In the easiest case to understand—not the most used, but the one that lets you see the mechanism—each consumer has an endpoint, an RPC, and SNS calls it to inject the messages into it.

That adds complexity, and the problems of push are all variations of a single one: the receiver that isn't available. A consumer registers to listen for deleted-user notifications and gives SNS the URL to call it at, something in the style of a webhook. Suppose the URL came with a syntax error, or there's nothing behind it. SNS calls and fails, tries again and fails. The typical option is to retry N times and then discard: after three or four attempts it gives it up as failed. That's not the most canonical way of using the service—at the end of the section we'll see what that is—but let's start with the obvious one.

And SNS has a peculiarity SQS doesn't: it covers two quite different use cases. One is app-to-app: the user system notifies the payroll system that a user was deleted. The other is app-to-person: the receiver can be an email, an SMS or a push notification, the alert that shows up on the phone's screen. A fan-out can mix machines and people. It's a use case somewhat removed from what we care about, but it comes out of the box, and later on it's going to explain a design decision for us.

The API is just as austere as SQS's. It has no `receive`, because the direction is push. It has a `subscribe`, which is invoked once when connecting, indicating the type of connection and where to send the messages. And on the producer side, the `publish`, trivial: to which topic—or channel—and what message. That does the fan-out to all the previous subscribers.

```python
sns.subscribe(TopicArn=arn, Protocol="sqs", Endpoint=queue_arn)
# Protocol: sqs, lambda, http, email, sms...

sns.publish(TopicArn=arn, Message="hello")
# fan-out to all subscribers
```

{: .fs-2 .text-grey-dk-000 }
SNS operations: subscribing to a topic and publishing to it.

Two details of that code. The first is the `Protocol`, where the two use cases peek through: `sqs`, `lambda` and `http` are machines; `email` and `sms`, people. The second is the value chosen: `Protocol="sqs"` connects SNS with an SQS queue, a very common pattern and exactly where this section ends.

There's one detail left that organizes the last part of the lecture. If we subscribe now, we receive the messages from this moment on, not the ones published before. It looks trivial, but getting messages from the past is a genuinely necessary use case that SNS doesn't offer: it's what we're going to see with Kafka, and one of the reasons for being of the third model.

## Internal architecture of SNS

Now let's examine the system on the inside: if we were at Amazon and had to implement SNS from scratch, how would we do it with what we already know?

Let's follow a publish. The first thing is a frontend, as in almost any of these systems. And around everything that comes next we have to draw a big line: the SNS boundary. From the outside SNS is an abstract box; we're going to open it.

Inside there is, first, an internal message queue, and that queue could perfectly well be an SQS one. That's the most striking thing about the design: using one of the services as a primitive to build the other. The message the frontend drops there carries a topic and the message proper.

On the other side of that queue there's a fleet. Before they were transcoding workers; here they're notifiers. The pattern is the same—a queue with homogeneous consumers competing, as a load balancer—and the interesting thing is that now we use it to implement a fan-out. The piece is the same; the effect we build with it is the opposite.

The piece that says whom to notify is still missing: a subscriptions database, which doesn't need to be anything exotic—a Postgres is enough. The path of the `subscribe` is the simplest: it reaches a frontend—typically the same one—which adds a record to that database. On the publish side, when a notifier takes a message from the internal queue, it fetches the subscriptions for that topic, gets the list of recipients and does the fan-out: to subscriber one, to two, to three. That's where its job ends, and the system's boundary: the subscribers stay outside the line.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/arquitectura-interna-de-sns.svg' | relative_url }}" alt="A hypothesis of SNS on the inside">
  <figcaption>
    <span class="figura-label">Figure</span>
    a hypothesis of what SNS looks like on the inside: the frontend enqueues what was published, a notifier takes it, looks up the topic's subscriptions and sends the message to each subscriber; what couldn't be delivered goes to a retry queue
    <span class="figura-ref">notes p. 5 / whiteboard p. 11</span>
  </figcaption>
</figure>

There's an assumption in that design that makes it work: that a notifier has the capacity to send the message to all the subscribers. If the number were enormous we'd have to think of something else; here we're thinking of something on the order of a hundred subscribers at most, and for that a single worker is enough.

The exercise doesn't claim to guess the real implementation; it serves to demystify: a system like SNS can be built with pieces we've already studied—a frontend, a queue, a fleet of workers and a database. We still owe ourselves the same exercise with SQS, and when we rebuild it a possible explanation of the `ReceiptHandle` is going to show up.

## Slow subscribers and fan-out + buffer

Two topics are left, and they're the same problem seen from two distances. The first: what do we do if one of the subscribers is down or not responding and the others did work? The notifier called S₂ and S₃ without trouble, and S₁ doesn't answer. Trying a couple of times is the minimum, but the worker can't stay blocked: it has to move on to the next message.

The first option is to requeue. The notifier sends the message back to the internal queue, noting that that subscriber is still pending; another notifier takes it later, and a kind of loop forms. It could work and it would be a good design. The problem is that if the down or slow subscribers start failing in large numbers, they fill the queue with retries: the slow messages end up mixed in with the fast ones and everything slows down, including those whose recipients were working perfectly.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/volver-a-encolar.svg' | relative_url }}" alt="What couldn't be delivered goes back to the same queue">
  <figcaption>
    <span class="figura-label">Figure</span>
    option 1, requeue: what a notifier couldn't deliver goes back to the same queue, and the messages whose subscribers respond are left waiting behind the pending ones
    <span class="figura-ref">notes p. 5</span>
  </figcaption>
</figure>

The second option is more ingenious: another queue alongside, for slow ones or retries. If there's a problem with a subscriber, the message goes there, and that queue is consumed too—maybe by a subset of the workers—until it's resolved. The main queue, the fast one, which assumes everything works, isn't hurt: they're queues of different speeds. It's a possible design, and with the same honesty we have to say it might work or it might not.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/cola-de-retry.svg' | relative_url }}" alt="A main queue and a retry queue">
  <figcaption>
    <span class="figura-label">Figure</span>
    option 2, a separate retry queue: what couldn't be delivered goes to a second queue with its own notifiers, and the main one doesn't stall
    <span class="figura-ref">notes p. 5</span>
  </figcaption>
</figure>

The second topic is the same problem seen from further away. If at the tip of one of those arrows there's an application of ours directly, it's very likely to fail, and that's why it's rarely connected that way. The call is synchronous, so the receiver has to be available at the exact moment SNS calls it. If it isn't, SNS retries, maybe moves it to the slow queue, but if in the end it isn't available—the logic tries about three times—it discards the message.

To avoid that there's a pattern—now it's a pattern and not a system—usually called fan-out + buffer: don't put our application at the tip of the arrow but a buffer in front of it. The producer does its `publish`, SNS does the fan-out as always, but each arrow ends in an SQS queue and each subscriber consumes from its own queue. SQS is designed for high availability, so the messages pile up there without getting lost and the subscriber takes them when it can. The decoupling in time from the beginning of the lecture comes back right where push had lost it.

And along the way another problem gets solved. If a subscriber doesn't have a single consumer but several that want to split the load—the most common case—the SQS queue in the middle fits perfectly, because that's what it's for: it's a load balancer. Fan-out outward, load balancing inside each subscriber: the first two models combined, one behind the other.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/fan-out-mas-buffer.svg' | relative_url }}" alt="SNS with one SQS queue per subscriber">
  <figcaption>
    <span class="figura-label">Figure</span>
    the fan-out plus buffer pattern: SNS sends a copy to each subscriber's queue, and inside each subscriber a single consumer takes it
    <span class="figura-ref">notes p. 5 / whiteboard p. 11</span>
  </figcaption>
</figure>

This is the basic pattern for combining Amazon's two services. And the order in which they appeared isn't what you'd expect from two pieces designed to fit together: the queue came first, by several years. SQS is one of the three services AWS was born with, and SNS appeared almost four years later, when the queue was already an established piece. Pub/sub, in Amazon's catalog, came after the queue, just as in the history of the paradigms we went through at the beginning.

{: .nota }
> The dates. Amazon SQS became generally available on **July 13, 2006**, as one of the first three AWS services along with EC2 and S3, and its public beta is earlier still—from November 2004—which makes it the first AWS service to reach users' hands, before S3. The source is Amazon: in the retrospective for the service's twentieth anniversary it writes, "On July 13, 2006, we launched Amazon Simple Queue Service (Amazon SQS) as one of the first three services available to customers, alongside Amazon EC2 and Amazon S3." Amazon SNS was launched, in beta, on **April 7, 2010**, according to that day's press release. Dates of July 11, 2006 also circulate for SQS's general availability; here we go with the one Amazon gives.

What's notable is that the buffer stays outside SNS, and that was a design decision, not an omission. Google Pub/Sub does it the other way around: it implements the pattern directly, with the queue inside each subscription, so you already have your buffer without building it. The whole matter is how far the dotted boundary line goes: SNS could have included the queue, and Amazon decided to leave it on the user's side. Probably because of the curiosity from before: since SNS also sends emails, SMS and push notifications, they wanted to give everyone the versatility to choose what they connect to. Google Pub/Sub, on the other hand, is designed for app-to-app messaging, and for a system that only talks to other systems it's natural to integrate the queue, because there's no receiver that can't have one.

---
