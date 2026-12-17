---
title: "3. Two-phase commit"
parent: "Lecture 10 — Distributed transactions"
nav_order: 3
traducido_de: 474cf77
---

# 3. Two-phase commit
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Participants, coordinator and the phases of the algorithm

Let's move on to the other big topic, the most interesting one from the point of view of distributed systems: atomicity, all or nothing, also when there are failures. We want the atomic write we already mentioned, and the way to get it is the famous two-phase commit. Since it's also covered elsewhere, several things are going to sound familiar; it's worth going through them anyway, relatively quickly.

The scheme introduces participants. The two systems in the example—tickets and seats—are participants; we call them participant one and participant two. And there has to be a new entity, the transaction coordinator, which orchestrates all the participants. It can be the frontend itself, but typically it's a dedicated system, because implementing it has its complications. There are variations, but in general the one that executes the transaction is the coordinator.

First there's a phase in which the coordinator sends individual operations to the participants: a write here, a read there. Beforehand it told them that this write belongs to a transaction that's starting, and that creates a transaction ID. All those messages have to be groupable, so the TxID travels with the operations: the TxID is included in every RPC. And to send those operations the coordinator already had to obtain the corresponding locks on each participant.

None of that is two-phase commit yet. What gives the algorithm its name is what happens when doing the commit: it's done in two phases. First the coordinator sends prepare to everyone, and each one replies OK, or not. It asks the first one, which says OK; the second one, which also says OK. That's the happy path. With all the replies comes the next phase: it sends the commit to the first one, which replies OK, and to the second one, which also replies OK. That last OK isn't as critical as the other one, but it matters too. Those are the two phases.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/two-phase-commit.svg' | relative_url }}" alt="Sequence diagram of two-phase commit">
  <figcaption>
    <span class="figura-label">Figure</span>
    two-phase commit: the coordinator sends the operations with the TxID, then the prepare to each participant, and only with everyone's OK does it send the commit; each participant is bound from the moment it replies OK to the prepare until the commit reaches it, its point of no return
    <span class="figura-ref">notes p. 4 / whiteboard p. 5</span>
  </figcaption>
</figure>

Why in two phases? Because of what happens when some participant, instead of replying OK to the prepare, replies no. The key to the algorithm is that in the first phase all of them—underlined—have to be OK to proceed. Some texts say that all of them have to vote positively, and the word vote can be misleading: if it's a vote, it's unanimous. There are no quorums. Only when the coordinator receives an OK from absolutely every party does it move on to the commit phase. A single one saying no is enough to cancel the transaction for everyone.

## The participant's point of no return

That seems obvious. The most important part of the algorithm shows up when you look at it from each host instead of from above. There's a point on each participant's lifeline that's worth naming, because it's the key to everything: the point of no return.

Before replying OK to the prepare, the participant can abort whenever it wants. It can crash; it may have kept everything in memory and break; nothing happens. It can abort unilaterally without harm. But replying to the prepare is a commitment: it has to be able to commit if the coordinator asks it to. From then on the coordinator can send it a commit or an abort. With the abort nothing happens, it discards everything. But if it sends it the commit and the participant can't commit, the whole algorithm gets blocked: some additional mechanism would have to be invented to unblock it. Everything rests on the participant being able to commit.

That's why, typically, before replying to the prepare it has to write to disk. And if we want something stronger than the disk—as in a distributed system, as we're going to see—at that point it has to be guaranteed that the value is replicated.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/regimenes-del-participante.svg' | relative_url }}" alt="The participant's two regimes, before and after the prepare">
  <figcaption>
    <span class="figura-label">Figure</span>
    the participant's two regimes: before replying OK to the prepare it can abort unilaterally; once it has written to disk and replied, it's bound to commit
    <span class="figura-ref">notes p. 4</span>
  </figcaption>
</figure>

And what if after the prepare the participant decides it can't commit? That's a serious problem, because it already said yes and the coordinator is counting on it. But the hardest case is a different one: the participant replies OK and never hears back from the coordinator. Neither commit nor abort. It's left in that intermediate period, unable to decide unilaterally. It may be that the coordinator already sent a commit to someone—the transaction is already partially committed—and then broke; or that the message didn't arrive; or that we just happened to get partitioned. That's why, after the point of no return, the participant has to stay blocked, and on top of that holding the locks if it uses pessimistic locking, because it can't commit yet. The algorithm is delicate precisely because of that: it can block the whole system indefinitely.

A natural question: couldn't the participant time out and assume the other one died? It can't, and that's the important thing. No participant can time out on its own, because it doesn't know whether the transaction was already applied somewhere else. The coordinator breaks and the participant is left waiting. Let's suppose it times out, and that timing out means rolling back, discarding the transaction. It may be that the coordinator did communicate with someone, and that that someone did commit. Half the transaction is left committed and the other half isn't, exactly what we don't want.

It's easier to see in the example. If one of them decides that a lot of time has gone by, that the coordinator must be dead, and rolls back, it may be that the coordinator managed to talk to the other one before dying: the ticket ends up issued and the seat not reserved. The same goes the other way around: if one decides to commit on its own after a timeout and the coordinator really did die, that participant is the only one that committed: the seat got reserved but the ticket wasn't issued.

One nuance: the participant already flushed to disk before replying to the prepare, but that may have been to a temporary place; it's not that the data is already visible to everyone. The point is a different one: if the coordinator doesn't tell it whether the transaction was aborted or committed, the participant can't decide on its own. Eventually the coordinator will be able to send it a "catch up" when it reconnects, but until then there's nothing for it to resolve on its own.

## Coordinator fault tolerance

So we arrive at the central point: the coordinator has to be highly fault tolerant. The mechanism rests on two things. One is the one we saw: the participant must be able to commit after the prepare. The other is worse: the coordinator must tolerate failures and, if there are any, be able to restore itself.

Let's first sort out the participants. Throughout the first part, if something fails anywhere, nothing happens: the participant hasn't replied OK yet. If it fails, comes back and doesn't remember the transaction, when it's asked to prepare it won't recognize the transaction: it replies no, and the coordinator can roll everything back, because it didn't commit anywhere. From then on it does have to tolerate failures: even if all the components fail, it has to be able to commit when it's asked to.

And the coordinator? It sends prepares to everyone and then commits. It has to keep saving each reply to disk—or to a fault-tolerant distributed system—so that if it dies and we bring up another one, that other one can read the state. Typically it's a log: I sent prepare to so-and-so, they replied prepare OK, and so on for the whole sequence. Whoever replaces it has to be able to inherit that state; otherwise the system stays blocked with the locks held.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/coordinador-persiste-estado.svg' | relative_url }}" alt="The coordinator saving its state to disk between the prepare and the commit">
  <figcaption>
    <span class="figura-label">Figure</span>
    the coordinator persists its state: with all the OKs it writes it to the log before the first commit, and if it crashes, on recovery it reads it from there to carry on
    <span class="figura-ref">notes p. 4 / whiteboard p. 5</span>
  </figcaption>
</figure>

There's an especially critical moment: before sending the first commit, the whole state has to be persisted. That way, if we bring the coordinator back, we know that everyone replied to the prepare, that we started sending commits and that it has to be sent to everyone. Sending repeated commits isn't so terrible: whoever already committed can indicate that it already received that commit and do nothing. What matters is that once the commit phase starts, it's commit for everyone. When in doubt we can send aborts, but if we send an abort to someone we have to send it to everyone, without mixing it with any commit.

Maybe it'll be clearer when we see how DynamoDB implements it, but the coordinator has to be fault tolerant. If it isn't and it loses the state—if it had it in memory and it's lost when it crashes—it's a serious problem: the whole system is left blocked and the transaction has to be repaired manually, with some criterion.

---
