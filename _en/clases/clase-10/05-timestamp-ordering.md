---
title: "5. Timestamp ordering"
parent: "Lecture 10 — Distributed transactions"
nav_order: 5
traducido_de: ea01b7c
---

# 5. Timestamp ordering
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Serial order defined by timestamp

We've reached the most interesting part, because it's our chance to see optimistic concurrency control—OCC—in concrete form. The variant that shows up is very old and it's called timestamp ordering. It's in a paper by Bernstein, another important name in the field, who also has a couple of books on transactions. It doesn't use locks: it guarantees serializability optimistically.

{: .nota }
> This is Philip A. Bernstein. The reference work is *Concurrency Control in Distributed Database Systems*, by Bernstein and Nathan Goodman (ACM Computing Surveys 13(2), June 1981), where timestamp ordering is laid out systematically alongside the other families of concurrency control; the books are *Concurrency Control and Recovery in Database Systems* (with Hadzilacos and Goodman, Addison-Wesley, 1987) and *Principles of Transaction Processing* (with Eric Newcomer).
>
> Bernstein isn't the only one credited with the technique. The DynamoDB paper, when it introduces it (§3.2), cites two works that predate the survey: *Timestamp-Based Algorithms for Concurrency Control in Distributed Database Systems*, by Bernstein and Goodman (VLDB, 1980), and *Implementing Atomic Actions on Decentralized Data*, by David P. Reed (SOSP, 1979; the full version came out in ACM Transactions on Computer Systems in 1983). Akshat Vig, one of its authors, tells it the same way in the talk he gave at QCon London 2023: the technique "has been credited to both David Reed and Phil Bernstein", and it's about forty years old. Reed's paper comes out of his MIT doctoral thesis (1978), which also describes what today is called *multiversion concurrency control*; the 1981 survey cites it when presenting that variant, which is the one we'll run into again in Spanner.

What's the central idea? The serial order of the transactions is defined a priori, by timestamp. The one who defines the timestamp is the transaction coordinator. Let's picture a serial order of transactions that kept arriving one after the other. Each one is now marked with a timestamp, and this is probably the part that's actually new. When the transaction starts, the coordinator establishes that "this transaction happens at ten thirty at night" and marks it with that value. Let's use small numbers: this one has 11, this other one 12, and so on. Even though there's no log of transactions anywhere—the drawing is just for illustration—conceptually they happened in the serial order their timestamps define.

Where does the optimistic part come in? A new transaction comes along, the coordinator marks it with 14 and tries to execute it. It's going to be accepted, because it came after 12. Now another one comes and the coordinator marks it with a slightly older value—it's easier to think about if you imagine they all arrived at almost the same time—and it got 13. The last one executed was 14. So this one is going to be aborted, simply because it has an older timestamp than the last one that was executed.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/orden-serial-por-timestamps.svg' | relative_url }}" alt="Transactions ordered by timestamp, one accepted and one rejected">
  <figcaption>
    <span class="figura-label">Figure</span>
    the serial order by timestamps: the transaction with 14 arrives after 12 and goes in at the end (1); 13 arrives when 14 has already executed and doesn't get in (2)
    <span class="figura-ref">notes p. 6 / whiteboard p. 7</span>
  </figcaption>
</figure>

Where are those checks done? In the participants themselves. If a participant receives an operation with an older timestamp, it rejects it. There's no coordinator of coordinators checking the order; each component checks each individual operation. Since the timestamp travels attached to the operation, the check can be done at any point in the system, without anyone looking at the whole picture. And since everything happens inside two-phase commit, in the prepare, the participant tells the coordinator directly that it got an old operation and that the transaction can't go on; the coordinator aborts everything. That's the basic idea of the mechanism.

## Using physical clocks

There's a detail worth holding on to. We spent an hour and a half on Lamport clocks and on why using real-time timestamps is a serious problem. This case is interesting precisely for the opposite reason: the mechanism also works with physical clocks.

Why? Because we don't need coordination or causality between these transactions. Each transaction coordinator can pick whatever timestamp it wants—without asking anyone, without prior agreement with the others—and by definition that's going to be the global order for everyone. The timestamp doesn't try to reflect any cause-and-effect relationship between events on different machines: it's a label someone picks and everyone obeys. That's enough, because a total order gets defined either way.

Problematic things can happen, of course. If, when assigning the 14, that machine was way ahead and assigns 70, it puts a 70 in the row, and all the others, with normal time, are going to be rejected. Since the timestamps are real time, the damage is measured in real time: if that coordinator's clock is an hour ahead, the items it touched reject every write for an hour, until the rest of the world catches up with the recorded mark. That's why, even so, we try to keep clocks more or less synchronized. But the algorithm, apart from that case, works by assigning arbitrary timestamps.

That's the answer to why here we can use normal clocks and don't need logical clocks. A coordinator with its clock way ahead can cause problems; that's the only problematic thing.

{: .nota }
> The DynamoDB paper says it in the same terms (§3.2): serializability holds even if the coordinators' clocks aren't synchronized, and more accurate clocks improve only two things, that more transactions succeed and that the serial order respects real time. For that the coordinators take the time from the AWS synchronization service, which keeps them within a few microseconds of each other. The second one is worth holding on to, because a serializable order that also respects real time is exactly Spanner's *external consistency*: DynamoDB doesn't guarantee it, it gets as close to it as its clocks allow, and Spanner is going to guarantee it with TrueTime. The paper adds that not even perfect clocks would be enough for transactions to arrive in order: network delays or the recovery of a crashed coordinator scramble them anyway, and that's why each storage node has to validate the order with the timestamps it keeps.
>
> What the paper doesn't spell out is how to defend against the coordinator that's running ahead. A simple defense, worth keeping in mind in any implementation of timestamp ordering with physical clocks, is for the storage node not to accept timestamps from the future: it compares the timestamp the operation carries with its own clock and, if it's ahead by more than a tolerance window—the maximum error expected between clocks, plus a margin—it rejects it. The cost is small: that transaction aborts and is retried, maybe from another coordinator. In exchange, the 70 never makes it into the row and a runaway clock no longer leaves items rejecting transactions for an hour. It isn't a question of correctness—without that check the algorithm is still serializable—but of availability. The symmetric case, a coordinator that's behind, doesn't need anything special: its transactions arrive with old timestamps, the validation we'll see next rejects them, and the only thing you notice is a higher abort rate.

## Validating the timestamp at the storage node

The mechanism lands on the storage nodes, which are the ones that apply it. We have storage node one with a table of key, value and one more column; for now it has k₁ with value v₁. A prepare arrives with the operation—a put of k₁ with value v₂—and a third piece of data, the timestamp: 11. The coordinator, before sending the prepares, decided on a timestamp for the whole transaction, and it sends that same 11 to all of them.

The storage node keeps, for each item, the last timestamp it was written with: that's the extra column, and in our row there's, say, a 10. When it receives the prepare it compares the timestamp it received with the one in the row. Since it's later, there's no conflict: this transaction happened after the last one that wrote that value. It replies OK. If instead we send it a `prepare(k₁, v₃, 9)`—a coordinator that's somewhat behind—it replies no: that transaction can't go forward.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/validacion-del-timestamp.svg' | relative_url }}" alt="Two prepares against an item's timestamp at the storage node">
  <figcaption>
    <span class="figura-label">Figure</span>
    validating the timestamp at the storage node: a prepare on k₁ with 11 is accepted because it's greater than the row's 10, and one with 9 is rejected
    <span class="figura-ref">notes p. 7 / whiteboard p. 7</span>
  </figcaption>
</figure>

So, at the level of the prepares, each node can check timestamps and decide unilaterally whether the transaction goes forward. With a single old value, it can already reject the whole thing.

Two questions with consequences come out of this. The first one is about ordinary puts, the ones that don't use the transactional logic: shouldn't the timestamp also be updated when writing them? Because otherwise, we do a put, update the value, and then a transaction comes along to modify it. According to the paper, yes: an ordinary put also sets the timestamp, which means a non-transactional put can make a transaction abort. These are rare cases. And it's worth anticipating something we'll come back to at the end: the timestamp one isn't the only rule a participant evaluates when it receives a prepare. There are four, and the others are quite a bit stranger; that part isn't from the algorithm either, the Amazon engineers came up with it.

The second question is whether it can happen that a single node warrants rejecting the prepare while the rest are fine, and whether everything gets rolled back because of that one node. Exactly. With just one out of date—or, more precisely, with just one that has already received a newer transaction—that node rejects all the others. It's a restrictive criterion, and that restriction leads to what comes next.

## Thomas write rule

On top of that restriction there's an optimization that the DynamoDB paper doesn't mention by name, but that in Bernstein's original paper appears with a curious name: the Thomas write rule. It goes in as a side note.

{: .nota }
> The rule is named after Robert H. Thomas, who introduced it in *A Majority Consensus Approach to Concurrency Control for Multiple Copy Databases* (ACM TODS 4(2), June 1979). Bernstein and Goodman's 1981 survey picks it up under that name, and that's where it's cataloged as a variant of timestamp ordering.

Suppose that at the end of an item's history there's a write with timestamp 8 and then another with 10, and that this last one was a put. In DynamoDB puts overwrite the value completely: they don't update a column, they replace the old value with a whole new one. Now a prepare arrives with timestamp 9, also a put. With the previous rule it would be rejected, because we already have a write with 10. The Thomas write rule relaxes that a bit.

The reasoning is: if I had accepted that value and then executed the put that overwrote it, I could have accepted it anyway. It doesn't matter what the old prepare writes: the next operation overwrote the value. So, to avoid blocking unnecessarily, if there was a put afterward it accepts it anyway: the prepare with 9 replies OK. It's a conclusion we'd probably have reached on our own. The Amazon engineers make this one and another batch of optimizations, but this is perhaps the most ingenious.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/thomas-write-rule.svg' | relative_url }}" alt="The Thomas write rule">
  <figcaption>
    <span class="figura-label">Figure</span>
    the Thomas write rule: the prepare with 9 arrives late, but the write with 10 is a put that overwrites it entirely, so it's accepted anyway and never gets materialized
    <span class="figura-ref">notes p. 7 / whiteboard p. 8</span>
  </figcaption>
</figure>

The full reasoning: the operation with timestamp 10 overwrites the value of the one we'd be rejecting, so we accept it; if the transaction ends up committing, we simply don't apply the operation, we discard it, and the result is correct. If it were an abort, we discard it too. The interesting one is the commit where we don't apply the operation, because the later one would have overwritten it anyway.

## Deletes, max delete timestamp and the prepare rules

There's another case, exclusive to what the Amazon engineers did, but interesting to analyze: what happens with deletes?

In principle it's the same. If a delete happened before and now a put comes, we can revive the value, writing something with the same key that had been deleted. The problem is that a delete makes the row disappear, and there's no value left to compare against. That's the subtlety: when a row was deleted and now a value comes, we don't know whether that value would have been newer or older than the delete. If the delete came after the transaction, it should be rejected; if it came before, accepted. Without the row, we don't know which case we're in.

There are two ways to solve it. One is tombstones, also called logical deletion: never delete, but instead add a `deleted` field set to `true` to the record, for example. That way the same algorithm as before applies. Sometimes, instead of a boolean, they put a `deleted_at` with the deletion date; that's implementation. The Amazon engineers point out that doing that with everything people want to delete would be an enormous waste of space, and that on top of that they'd have to keep charging the user for what they deleted. So they do physical deletion, and with physical deletion they can't use timestamp ordering the way we presented it.

The solution they put together is exclusive to this paper: keep the max delete per partition, per storage node. With an example: a table with k₁, k₂ and k₃, values v₁, v₂ and v₃, and write timestamps 8, 10 and 7. The deletes come, each inside its own transaction and with its own timestamp: k₁ is deleted with 11, k₂ with 15 and k₃ with 9. They arrive out of order, because they come from different coordinators. A delete is just another write: it goes through the same prepare, so its timestamp has to be greater than the row's—11 against 8, 15 against 10, 9 against 7. The storage node, besides the table, keeps the max delete, the largest timestamp it has seen among the transactions that deleted. When deleting k₁ it sets it to 11. When deleting k₂, to 15. When deleting k₃ it doesn't update it, because 15 is already larger than 9. It always keeps the largest delete seen in the partition.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/max-delete-timestamp.svg' | relative_url }}" alt="The max delete timestamp and the prepares it accepts or rejects">
  <figcaption>
    <span class="figura-label">Figure</span>
    the max delete timestamp: each key lives from its write to its delete, and the max delete sits at the largest delete, 15; the prepare with 16 gets in and the ones with 14 and 12 are rejected, the one with 12 as a false positive, because k₃ was deleted at 9
    <span class="figura-ref">notes p. 7 / whiteboard p. 8</span>
  </figcaption>
</figure>

What happens when writing? After deleting everything, a prepare arrives for k₁ with a new value and timestamp 16. We compare 16 against the max delete's 15 and accept it, because it comes after. It doesn't matter that we deleted that key: everything that was deleted in the partition was deleted with a timestamp of at most 15, so the new thing gets written afterward. Nor does it matter what timestamp k₁ in particular was deleted with: 16 is larger than 15 and, therefore, than the 11 of its deletion. That's the key to all this.

The same with k₂: a prepare arrives with timestamp 14, we compare it against the max delete's 15 and reject it. And it's right to reject it, because that transaction is earlier than the deletion of k₂: if we accepted it, a write that in the serial order goes before the delete would revive the key after it.

The interesting case is the third one: a prepare arrives for k₃ with timestamp 12. With a tombstone, without deleting the row, the row would keep the timestamp of the deletion, the 9; we'd have compared that 12 against the 9, and since it comes from a transaction after the deletion, we'd have accepted it. But since we don't want to keep all the values, we compare against the max delete, the 15, and reject it unnecessarily. There can be false positives in what we reject, and that's fine. The paper acknowledges it (§3.3): "transactions may be cancelled in instances where they would not have been cancelled if tombstones were maintained for deleted items", although in practice that affects an insignificant percentage of transactions. Even though it's very specific to DynamoDB, it's worth it as an exercise in thinking about this kind of algorithm.

That leaves what we put off: the strange rules. The paper has four rules for the prepare. We presented only timestamp ordering because it's the most interesting part as an algorithm. The first two aren't that interesting: that the preconditions the transaction brings are met, and that writing the item doesn't violate any system restriction. The third is the one we've been looking at: that the transaction's timestamp is greater than that of the item's last write. And the fourth changes the picture quite a bit: the storage node can't accept more than one transaction at a time on the same item. It prepares one at a time, and if it has already prepared one and another prepare arrives, it rejects it.

That's in itself like a separate lock mechanism, and it makes the rest unnecessary: the last two conditions—timestamps and no more than one prepared transaction—end up doing the same thing. They say so themselves in the paper: *note that these last two conditions are overrestrictive*. What isn't clear is why they added the two together. With both in place, the algorithm works; but there's no case in sight where one needs the other. They look like two rules that do the same thing twice.

The listings read differently with this in mind. There's one that shows how a prepare is processed, and it does exactly that: it evaluates the conditions, the system restrictions, the timestamps—timestamp ordering—and that there's no ongoing transaction, that is, nothing prepared. Maybe in some other semester the case where the two rules together are necessary will turn up. If anyone thinks of it, it's worth saying; in principle it looks unnecessary.

```python
def processPrepare(PrepareInput input):
  item = readItem(input)

  if item != NONE:
    if evaluateConditionsOnItem(item, input.conditions)
       AND evaluateSystemRestrictions(item, input)
       AND item.timestamp < input.timestamp
       AND item.ongoingTransactions == NONE:
         item.ongoingTransaction = input.transactionId
         return SUCCESS
    else:
         return FAILED
  else: #item does not exist
    item = new Item(input.item)
    if evaluateConditionsOnItem(input.conditions)
       AND evaluateSystemRestrictions(input)
       AND partition.maxDeleteTimestamp < input.timestamp:
         item.ongoingTransaction = input.transactionId
         return SUCCESS
  return FAILED
```

{: .fs-2 .text-grey-dk-000 }
Listing 3 from [*Distributed Transactions at Scale in Amazon DynamoDB*](https://www.usenix.org/system/files/atc23-idziorek.pdf): the prepare phase at the storage node.

---
