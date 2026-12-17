---
title: "6. Exactly-once semantics"
parent: "Lecture 14 — Stream processing"
nav_order: 6
traducido_de: 1d6f17e
---

# 6. Exactly-once semantics
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


What comes next is exactly-once semantics, another guarantee the system gives us that we hadn't mentioned: each record is executed only once.

It's useful precisely for doing the count, counting how many Britneys people searched for: the problem we've been dragging along since the beginning and that led us to build the whole machinery of windows. If duplicate records come in, or they get duplicated internally by retries—and there will be retries—the system guarantees that they are counted and processed only once.

## Delivery semantics in RPC

This closes the circle with the first lecture of the course. Back there we said that in an RPC two machines connect to each other, and that on top of that send there are three possible semantics regarding how many times a message arrives: at-most-once, at-least-once and exactly-once. What separates them is a single implementation decision: whether to retry or not.

At-most-once is without retry. The other end receives the record at most once, and to guarantee that it's enough not to retry. The record can get lost along the way without any contradiction: at most once can also be zero. In general nobody likes that idea very much; one of the other two is usually preferred.

At-least-once is with retry. The promise is "I'm going to send it to you at least once, until you reply with an ACK." If the other side didn't respond, we sent it again, insisting until it replied that it had received it. We guarantee that it arrived at least once, although it may have arrived five hundred times. That's more satisfying because we know the message arrived, but it's no good for a count: if the sender sent the same record five times, we count it four times too many, and the value of that window ends up inflated without any of that having happened in reality.

What we wanted was the third one, exactly-once: we send it once, the other side confirms, and the problem is solved. But we said that it's impossible, in theory and in practice, and also that approximations can be obtained. This system obtains one so good that in practice it ends up being exactly-once. First we'll see how it does it, and then what Kleppmann—author of *Designing Data-Intensive Applications*—calls it, since he gives it an interesting name. What they build is a small protocol, not so much of transactions as of atomicity.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-14/semanticas-de-entrega.svg' | relative_url }}" alt="Table of the three delivery semantics">
  <figcaption>
    <span class="figura-label">Figure</span>
    the three delivery semantics in a table: what the sender does—no retry, with retry, with retry and an ID—what can happen between the two machines, and how many times B processes the record
    <span class="figura-ref">notes p. 7 / whiteboard p. 11</span>
  </figcaption>
</figure>

Let's go back to how an exactly-once could be achieved according to that lecture. If the service was idempotent, we retried and it didn't matter how many times the message arrived: the effect was the same. If it wasn't—the clearest example is a counter—we had to synthesize an idempotency ID: a long random number, a UUID, anything like that will do. We tag the message with that ID and send it to the other side.

## Idempotency check and atomic update

In a timing diagram, with one lifeline per participant, the mechanism starts with a `send` from A to B with the record and that ID. The record is what we put together in the programming model, with key, data and timestamp; at this level the key doesn't matter so much anymore, because we're looking at another layer of the system. And that ID is not the key: it's the idempotency ID.

B, so as not to process the record more than once, checks whether it has already seen that ID: if it has, it discards it; if not, it processes it. And it checks it against the store, the same backing store where we keep the state: on top of everything else, we also keep the IDs there. But the order is what makes everything work: first we don't save it, first we check it with a `check`. The check comes before anything else, even before touching the user's code, because that's what ensures that a repeated record never gets executed.

Obviously it isn't exactly like this: it's optimized, and the system caches things so as not to query the store for every record. The paper mentions some optimizations and uses a mechanism called bloom filters, which we don't have time to look at.

{: .nota }
> It's worth being precise about the direction in which that filter helps, because it isn't exactly a cache. The paper keeps a bloom filter of the fingerprints of the known records to have a fast path for the records it has **certainly never seen**; when the filter misses, the backing store has to be read anyway to determine whether it's a duplicate. The IDs of past deliveries are then garbage-collected: they are cleaned up once the system can guarantee that all internal senders have finished retrying—typically a few minutes after they were produced—and for injectors that frequently deliver late data that collection is delayed by a margin on the order of a few hours. Akidau et al., VLDB 2013, §6.1.1.

If the ID was in the store, we've already processed that record, so it's discarded and that's the end of it. The interesting case is the record we see for the first time. That's where `process_record`, our function, gets called: it's where the system ends up actually calling the user's code.

And `process_record` clearly has side effects. The distinction between pure functions and functions with side effects comes back. This one isn't pure, and it's easier to see with the global-variables version: it updates a global variable and, sometimes, even through the timers, it produces records. It does both things. The timers, for their part, are processed along more or less the same path.

Here is the key piece of the mechanism. All the state that `process_record` saves and all the records it emits don't go out at that moment: it accumulates them in an in-memory buffer, remembering the pending operations. When processing finishes, it takes all those operations and tries to send them to the store with an `update`.

That update is where all the changes that were in memory materialize, and it carries several things. The mutable state we explicitly modified—the counters in the example. The productions, the records this step has to emit: they haven't gone out yet, and before emitting them we save them in persistent storage, which means we effectively make a checkpoint of what we have to do, without emitting anything yet. The new timers, if the processing scheduled things. And finally the idempotency ID that everything started with. All of that is saved in one go, atomically, in persistent storage.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-14/protocolo-exactly-once.svg' | relative_url }}" alt="Sequence diagram of the exactly-once protocol">
  <figcaption>
    <span class="figura-label">Figure</span>
    the sequence diagram of the protocol: A generates the unique ID and does the send with the record, B checks the ID against the backing store, runs process_record in memory, does the atomic update with the mutable state, the productions, the timers and the ID, sends the ACK to A, and only afterwards sends the productions to C, which confirms with its ACK; only then does B delete the pending productions from the backing store
    <span class="figura-ref">notes p. 7 / whiteboard p. 11</span>
  </figcaption>
</figure>

The key is that all the state and all the side effects are saved together with the ID. If the ID was in the store, that record was already executed and we already have all its output saved, so we don't need it anymore. If it wasn't, and the process ran but failed before the update, nothing happens, because that execution had no effects: everything happened in memory. Everything is saved together—the idempotency check and all the outputs—or nothing is saved.

So, even though we say exactly-once, the processing part could be executed several times. But if we never get to save the mutable state, nothing happens, and we can execute it as many times as needed. With the zombies from the previous section exactly that can happen: a node executes the same thing several times, but since it fails when saving the state, it doesn't break anything. The two parts are closely related and it's best to think about them together.

Only when we have the guarantee that the mutable state was saved, and that we aren't a zombie, do we send the sender an ACK telling it the record is safe. And after the ACK, if there were pending productions, we send them with a `send` to another node, which we'll call C. That small protocol guarantees atomicity: the record is processed only once and isn't counted too many times. It's worth remembering the name the paper gives it, because it names the piece that makes it work—saving the checkpoint of the productions before emitting them: *strong productions*.

## Effectively-once

Kleppmann calls this *effectively-once*, and the name is a definition: effectively-once is at-least-once plus idempotency. The idempotency is provided by the check against the store: if the ID is already there, it isn't executed again. So everything ends up being idempotent, even though `process_record` isn't at all. If we executed it and the output were saved every time, the result would be wrong. But the complete procedure, the check at the top with the update at the bottom, is idempotent as a whole.

{: .nota }
> The term is in chapter 11 of *Designing Data-Intensive Applications*, in the section on fault tolerance, and the sentence is "This principle is known as exactly-once semantics, although effectively-once would be a more descriptive term." But Kleppmann doesn't claim it for himself: he cites as the source **Viktor Klang**, who coined it on Twitter on October 20, 2016 with this formulation—"I'm coining the phrase 'effectively-once' for message processing with at-least-once + idempotent operations"—which is word for word the equation the lecture writes on the whiteboard. It's also worth noting where the book introduces it: in the streams chapter, but starting from batch processing, because MapReduce's transparent retry is the cleanest case of the idea—records may be processed several times, but the visible effect in the output is as if they had been processed only once. And the book lists what has to be assumed in order to rely on idempotency: that on restart the same messages are replayed in the same order, that the processing is deterministic, that no other node concurrently updates the same value, and that *fencing* may be needed so that a node that is thought to be dead but is actually alive doesn't interfere. Those last two conditions are exactly the problem of zombies and the epoch from the previous section.

The other half, the at-least-once, closes the mechanism on the sender's side. We already know that sending the same record twice doesn't modify the state twice; what happens if the send fails? It's the sender's responsibility to wait for the ACK and try again. If a machine does a `send` and never receives the ACK, every so often it resends the record, and sending it several times has no consequences. Sending many times, and a mechanism to guarantee the idempotency of the send. It isn't exactly-once in the strict sense, because that's impossible, and hence what's good about the other name: the net effect is that things are counted and processed only once.

And if this node in turn does retries—if C isn't available and the same record is sent to it several times—C works exactly the same way: it checks idempotency and processes it only once. The mechanism repeats on every send, and that way the whole graph ends up covered link by link.

This procedure has a cost, and the paper measures it (Akidau et al., VLDB 2013, §8.1). With the checkpointing of productions and exactly-once disabled, the median delivery latency of a record is 3.6 milliseconds and the 95th percentile is 30; with both guarantees enabled, the median jumps to 33.7 milliseconds and the 95th percentile to 93.8. The median is multiplied by more than nine: the check against the store, the buffer and the atomic update are paid for with an order of magnitude of latency, and that number is worth keeping at hand when the count doesn't need to be exact down to the record.

There's another optimization in the paper that we won't develop because it strays from the topic: *weak productions*, intended for computations that were already idempotent to begin with: since they don't need exactly-once, they emit their productions without saving them first. For now we'll leave it aside.

{: .nota }
> They're the counterpart of the strong productions we already named: downstream deliveries are transmitted optimistically, before persisting the state, and the paper explains that this relaxation isn't free: the completion times of consecutive stages become coupled, waiting for the downstream ACKs, and with that end-to-end latency gets worse with the depth of the pipeline. With a 1% probability of a machine failing in any given minute, a pipeline of depth 5 has nearly a 5% chance of waiting on at least one failure per minute; MillWheel compensates by checkpointing a small percentage of the straggler productions. Akidau et al., VLDB 2013, §6.1.2 and §6.1.3, and figure 11.

---
