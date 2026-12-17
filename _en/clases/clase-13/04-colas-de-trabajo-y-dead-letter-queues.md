---
title: "4. Work queues and dead-letter queues"
parent: "Lecture 13 — Messaging systems"
nav_order: 4
traducido_de: d8daa0f
---

# 4. Work queues and dead-letter queues

Let's look at a complete example of SQS as a load balancer: a video processing system, in the style of YouTube. Anyone who has uploaded a video knows the sequence: you finish uploading the file and a notice appears saying it's being processed. Behind that, the content gets checked—offensive language or sensitive material—its resolution gets changed, it gets edited in various ways. It's a completely offline and asynchronous process, and the question is what SQS has to do with it. We're going to invent the design, which could perfectly well be a job interview exercise.

A user uploads a video, and we want it transcoded afterward—that's the domain's word for it: changing its resolution, compressing it, changing its format. The user talks to a frontend—a web server, an RPC endpoint—which for now isn't SQS. And the frontend has two things to do.

The first is to store the video, the part that has least to do with this lecture but that has to be decided anyway. Typically it goes to an object storage system, although "object" is confusing because in programming it means something else; the more precise name is blob storage, from *binary large object*. S3 is Amazon's product for storing large files, gigabytes in size, and it works like a distributed file system. Other options are the Google File System, the one we studied in Lecture 4, and HDFS, Hadoop's. In a real design this is going to be S3 or one of its equivalents, and the first thing the frontend does is drop the video there.

{: .nota }
> The relationship between those three systems is closer than the list suggests. HDFS—Hadoop Distributed File System—is an open-source reimplementation of the GFS design, built from the 2003 paper we saw in Lecture 4, which is why its pieces map almost one to one onto those of that system. S3—Simple Storage Service, launched in March 2006—is, on the other hand, an object store and not a file system: it has no real directories and no partial writes, even though slash-separated prefixes and the command-line tools make people use it as if it had them. Google's equivalent for this role is Cloud Storage (GCS), its cloud blob service, distinct from the internal GFS.

The second is the one we care about. Transcoding takes forty minutes, so neither the frontend nor the user can sit there waiting. It has to be done asynchronously, by sending the job as a message to SQS: a message that schedules a task. First the video goes to storage, then the request goes to the queue. The message is small: it says "transcode" and carries the video's path in S3, nothing more. The whole video never travels through the queue at any point.

There's a detail in that order worth noting, even though we won't solve it yet. What happens if SQS is down right at that instant and the enqueue fails? The video is sitting in S3 and nobody finds out it needed processing: the job got lost without anything raising an error. And the other way around, if the enqueue succeeds but the store didn't complete, the workers get a reference to a file that doesn't exist. We need a kind of mini distributed transaction between two systems that share nothing, the storage and the queue. It has a solution, and we're going to see it when we build a broker from scratch, because one of the ways of implementing the queue solves it at practically no extra cost.

The other end is still missing: who consumes those messages. On the right side there's a small fleet of transcoding workers—that's what they're usually called—each one with FFmpeg, the library used for this task. They all compete for the messages in the queue, each one trying to take one to transcode the video it points to. While they work they send heartbeats to SQS, the visibility timeout extension mechanism we just saw. And when they finish they store the transcoded version in S3, next to the original.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/pipeline-de-transcodificacion.svg' | relative_url }}" alt="The transcoding pipeline with SQS and S3">
  <figcaption>
    <span class="figura-label">Figure</span>
    the transcoding pipeline: the frontend stores the video in S3 and enqueues just the path in SQS; a worker takes it, extends the timeout with heartbeats while FFmpeg works, stores the transcoded version and, when done, deletes the message
    <span class="figura-ref">notes p. 4 / whiteboard p. 9</span>
  </figcaption>
</figure>

In this example those heartbeats stop being decoration, and the reason is arithmetic. The visibility timeout was sixty seconds and transcoding takes forty minutes: a single job outlives some forty expirations, so the worker has to ask for the extension about forty times per video. Without that, the same video would be requeued once a minute and, by the time the first one finishes, forty different workers would have taken it, all transcoding the same thing. The extend operation isn't a refinement for rare cases: it's what makes the scheme work when the job lasts longer than the timeout, which is the normal case.

The design looks like nothing much, but it's quite powerful, because it lets you scale the fleet elastically. Adding capacity, that is, machines doing the processing, is trivial. Suppose a massive event happens, like a World Cup, and a huge number of users upload videos about it: the queue fills up with messages. And that's observable: you can monitor how many pending jobs there are and, based on that number, add servers automatically to parallelize more.

Scaling the workers is the easy part. The question that comes up on its own is the other one: if the queue fills up, what policy applies? There are two overlapping answers. The first is that filling it is hard, because the messages are small: just the path in S3. The second is the general case: if the system implementing the queue runs out of disk, the send is going to fail, the frontend gets an error, and what to do with it is the policy of whoever programmed it. Like any queue, when it has no capacity left it starts rejecting messages. It's like when a database fills up: there isn't much of an alternative.

In practice, cloud systems like SQS never fill up, because they always scale: what happens is that they charge more, because they charge for storage. The ones that do fill up and drop messages are the ones you install on your own machines, and there the problem belongs to whoever implemented it and how they anticipated it in the frontend.

Either way, all these systems give you tools so you don't find out too late. You can see how many messages are in the queue and how old they are, or whether there's a stuck one nobody can consume. Besides the three primitives, SQS and its relatives have many operations for inspecting the queue, and they emit metrics to monitoring systems that let you detect these problems automatically. Monitoring is a topic in itself, and the course covers it at the end.

It's very unlikely that we'll ever have to implement a DynamoDB, unless we work at Amazon, but this isn't far at all from the work we actually are going to do. A fleet of workers consuming from a queue, used not so much as a messaging system but as a repository of pending work from which to take one item at a time, is so common that it's almost strange not to run into it. It's probably the second most frequent kind of distributed system, after one that many people don't even call that even though conceptually it is: a web server connected to a database. In second place comes this, SQS as a job distributor, or any variation of it.

The workers are independent of each other and don't work all the time: if there are no videos, they sit idle. As soon as a message appears, the first one to get it takes it and starts processing it. When it finishes it's obliged to tell the queue: in SQS with `delete`, in other systems with `acknowledge`, which amounts to the same thing. And if something fails in the middle—a video with some problem arrives and the worker dies—nothing special is needed: the visibility timeout expires and another server takes the message.

Hidden in there is a more interesting case, that of messages whose problem is deterministic. If the video breaks the worker because of something in the video itself, any worker that takes it is going to fail, and the visibility timeout, which existed to save us, turns into a worker-destroying machine: the message reappears, another one takes it, it dies too, and so on. For that, all these systems have what's usually called a dead-letter queue, with variations. Every time the system delivers a message it increments an internal counter for that message, and you configure how high it can go at most. If it went up more than once, the original consumer failed and the message is being delivered to another one; if that one fails too, to a third. When the counter reaches the configured maximum, say four, SQS removes it from its queue and does whatever it was told to do: send it to another queue—the dead-letter queue proper—or discard it.

{: .nota }
> In SQS the mechanism is configured with what AWS calls a *redrive policy* on the source queue, which carries the ARN of the dead-letter queue and a `maxReceiveCount`. The counter described here is visible as the message's `ApproximateReceiveCount` attribute, and when it exceeds the `maxReceiveCount` the service moves the message to the dead-letter queue. A clarification about discarding: SQS doesn't offer direct discarding as an alternative to the dead-letter queue—with no redrive policy configured, the message keeps reappearing until the queue's retention period runs out, four days by default and fourteen at most—so discarding it is a policy you implement by purging or ignoring the dead-letter queue.

That kind of message is called a poison pill: a message that, if it isn't removed from the queue, makes every worker fail systematically and indefinitely. And that "indefinitely" has a number, which explains why cutting it off at four attempts is worth it: with a visibility timeout of sixty seconds, the message reappears once a minute, and the four days of default retention are 5,760 minutes. With no counter and no dead-letter queue, that single message gets delivered more than five thousand times before it expires, and every delivery kills a worker. You have to automate some way of pulling it out and reporting it to the administrator, because typically what's behind it isn't a problem with the message but a bug in the worker.

There's one last thing. The whole scheme makes a *best effort* not to repeat messages, but it can deliver the same message to two workers, who transcode the same video for nothing. That's why these systems are said to have at-least-once semantics, the same ones we saw in Lecture 1 with the failure semantics of RPC: the message is delivered at least once. It may arrive repeated, and dealing with that is the responsibility of the consumer, which has to be idempotent. What the system promises is just one thing, firmly: at least once, the message arrives.

---
