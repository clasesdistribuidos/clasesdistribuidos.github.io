---
title: "4. Transactions in DynamoDB"
parent: "Lecture 10 — Distributed transactions"
nav_order: 4
traducido_de: 1cca2e5
---

# 4. Transactions in DynamoDB
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Transactions across replication groups

We saw the structure of DynamoDB last lecture, and going over it again makes clear what we want to solve. The client sends the request to a request router, which has a partition metadata hanging off it that tells it where the partitions are. The router sends a put to a group of storage nodes, typically three, so the client's put ends up as a put on the corresponding replication group.

With that picture, a transaction in DynamoDB is one that does puts in different places. If they all land on the same replication group, the problem is easy: all the puts are sent together to that storage node and it applies them right there. The interesting part shows up when several storage nodes are involved.

Just as before we had the tickets system and the seats system, in DynamoDB the systems to coordinate are the different replication groups. We want that put to reach all three together or none of them.

And it's not a far-fetched case, because the keys are spread out all over the place. The system had a table of ranges and storage nodes—a range from zero to a thousand, for example, and so on—and different keys end up in different entries. We want to write atomically to all of them or to none.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/arquitectura-de-dynamodb.svg' | relative_url }}" alt="The DynamoDB architecture: request router, partition metadata and groups of storage nodes">
  <figcaption>
    <span class="figura-label">Figure</span>
    the DynamoDB architecture: the request router queries the partition metadata, which knows which group of storage nodes has each key range (1), and sends the put to that group (2)
    <span class="figura-ref">notes p. 5 / whiteboard p. 6</span>
  </figcaption>
</figure>

For a very long time DynamoDB had none of this: whoever wanted a write like that simply didn't do it. There was a semi-official Amazon repository that explained how to build transactions on top of DynamoDB with the techniques we've been seeing. Today it's deprecated: it was archived in 2024. It's worth looking at anyway, because it explains how to implement them by hand and it's a good distributed system to study. But eventually they made them official, inside DynamoDB, and that's today's paper.

{: .nota }
> The repository is *awslabs/dynamodb-transactions*, a Java library that handled transactions on the client side; it was archived on September 6, 2024, and its README points to the native transactional APIs, available since November 2018. The paper is *Distributed Transactions at Scale in Amazon DynamoDB*, by Idziorek, Keyes, Lazier, Perianayagam, Ramanathan, Sorenson III, Terry and Vig (USENIX ATC 2023); the listings and figures the lecture goes through on screen come from there.

## Transactional API and two-phase commit in DynamoDB

The interface defines the problem. DynamoDB's operations are few and basic: put, update, delete and get. Today it has a few more, but those are the single-item ones, not transactional. What they added was `TransactGetItems`, `TransactWriteItems` and a check operation, `CheckItem`.

{: .nota }
> `TransactGetItems` is the read-only transaction and `TransactWriteItems` the write one, and they can't be mixed with each other; `CheckItem` can be mixed with `TransactWriteItems`. Those are the paper's names: in the public AWS API the check appears as a `ConditionCheck` action inside `TransactWriteItems` itself, alongside `Put`, `Update` and `Delete`.

For anyone who knows SQL transactions, DynamoDB's are far more limited. You can't chain operations. You say "I want to write this one, this one and this one, and read this one, this one and this one", and you send them all together. You can't read values, do a calculation and write based on the result. There's none of SQL's versatility. The interface is, in a word, one-shot: a bag of updates, puts, deletes and checks sent all at once, with no explicit `begin` or `commit`.

The paper has lots of examples in code: it takes an operation that updates an item, another that does a put, and puts them side by side in the same transaction. There's also the check operation, which is like a read that checks something and based on that writes or not; it also goes in the bag. It's basically a bag of operations with the instruction to execute all or nothing. That's the first thing to understand, and to notice that it's much easier than solving a general transaction like SQL's.

```java
//Check if customer exists
Check checkItem = new Check()
        .withTableName("Customers")
        .withKey("CustomerUniqueId")
        .withConditionExpression("attribute_exists(CustomerId)");

//Update status of the item in Products
Update updateItem = new Update()
        .withTableName("Products")
        .withKey("BookUniqueId")
        .withConditionExpression("expected_status" = "IN_STOCK")
        .withUpdateExpression("SET ProductStatus = SOLD");

//Insert the order item in the orders table
Put putItem = new Put()
        .withTableName("Orders")
        .withItem("{"OrderId": "OrderUniqueId",
                    "ProductId": "BookUniqueId",
                    "CustomerId": "CustomerUniqueId",
                    "OrderStatus": "CONFIRMED",
                    "OrderCost": 100}")
        .withConditionExpression("attribute_not_exists(OrderId)")

TransactWriteItemsRequest twiReq = new TransactWriteItemsRequest()
        .withTransactItems([checkItem, putItem, updateItem]);

//Single transaction call to DynamoDB
DynamoDBclient.transactWriteItems(twiReq);
```

{: .fs-2 .text-grey-dk-000 }
Listing 1 of [*Distributed Transactions at Scale in Amazon DynamoDB*](https://www.usenix.org/system/files/atc23-idziorek.pdf): a purchase that, in a single call to `TransactWriteItems`, checks that the customer exists, marks the book as sold and creates the order.

How is it solved? With two techniques: a two-phase commit with a few particularities, and optimistic locking. Before the two-phase commit it's worth looking at the paper's architecture figure. We already know the authentication system and the metadata system. What they did was add a new component: the transaction coordinator.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/dynamodb-transaction-coordinator.svg' | relative_url }}" alt="The DynamoDB architecture with the transaction coordinator, according to the paper">
  <figcaption>
    <span class="figura-label">Figure</span>
    the DynamoDB architecture with the transaction coordinator, figure 1 of the paper: the coordinator is the new component; transactional operations go through it, and it talks to the storage nodes and to the metadata system
    <span class="figura-ref">figure 1 of the DynamoDB transactions paper</span>
  </figcaption>
</figure>

The request router is smart enough to tell the cases apart. An ordinary put goes straight to the storage node, and the difference in messages is large: a single put is one round trip, while a transaction over three replication groups is twelve messages—three prepares, three replies, three commits and three replies—plus the writes to the ledger between one phase and the other. Sending through the coordinator a put that doesn't need it would cost an order of magnitude more. If it's one of the `Transact…` operations, the router sends it to the transaction coordinator, which coordinates the whole transaction.

And what does the transaction coordinator do? A two-phase commit almost the same as the one we saw. What's missing is the first phase, in which the coordinator sent individual operations. Instead it uses the prepare itself to send them, which is the interesting thing about the design: inside the prepare go the puts, deletes or whatever, along with a timestamp—which we'll deal with when we look at optimistic concurrency control. The storage node evaluates whether it could apply those operations and replies OK, or not.

Why like that, and not a general SQL-style system? According to them, because the times have to be predictable. If any odd operation can be executed, the latency can be anything. By sending the whole package of operations, the latency is predictable. That's why there isn't even a phase for sending custom operations: the prepare goes with all the operations inside.

The rest is the same. It sends the prepare to the other participant with its operations, the other one says OK, and eventually it sends the commit to both.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/two-phase-commit-dynamodb.svg' | relative_url }}" alt="DynamoDB's two-phase commit between the coordinator and two storage node groups">
  <figcaption>
    <span class="figura-label">Figure</span>
    DynamoDB's two-phase commit: there's no operations phase, each prepare carries those of its storage node group, and with all the OKs the coordinator sends the commit
    <span class="figura-ref">notes p. 5 / whiteboard p. 6</span>
  </figcaption>
</figure>

Apart from using the prepare to also carry the operations, it's an ordinary two-phase commit, with one more particularity in the locks: the coordinator doesn't obtain pessimistic locks but optimistic ones, which is what we'll see in the last part.

## Coordinator recovery: ledger and recovery manager

The paper also shows how they solved the fault tolerance of the transaction coordinator, and how they wrote the code: it includes a listing with the implementation, inside the coordinator, of a write items operation.

```python
TransactWriteItem(TransactWriteItems input):
  #Prepare all items
  TransactionState = PREPARING
  for operation in input:
      sendPrepareAsyncToSN(operation)

  waitForAllPreparesToComplete()

  #Evaluate whether to commit or cancel the transaction
  if all prepares succeeded:
     TransactionState = COMMITTING
     for operation in input:
         sendCommitAsyncToSN(operation)
     waitForAllCommitsToComplete()
     TransactionState = COMPLETED
     return SUCCESS
  else:
     TransactionState = CANCELLING
     for operation in input:
         sendCancellationAsyncToSN(operation)
     waitForAllCancellationsToComplete()
     TransactionState = COMPLETED
     return ReasonForCancellation
```

{: .fs-2 .text-grey-dk-000 }
Listing 2 of [*Distributed Transactions at Scale in Amazon DynamoDB*](https://www.usenix.org/system/files/atc23-idziorek.pdf): the `TransactWriteItem` protocol in the transaction coordinator.

The first thing that jumps out is a state machine: `PREPARING`, `COMMITTING`, `CANCELLING`. The coordinator, for that transaction, goes through different states. It starts in `PREPARING`, and with a for loop it sends the prepare to everyone; then it waits for the replies.

That's where the fate of the transaction is decided: if everyone replied OK, it's going to be a commit; if anyone didn't, it cancels. If everything is in order, it moves to `COMMITTING` and sends the commit to each participant. It waits for everyone's OK, moves to `COMPLETED` and returns success. It is, in code, exactly what's in the diagram.

The emphasis is on those stages and on who replied what. But even that detail can be reconstructed: what has to be remembered no matter what is which stage we're in, preparing, committing or canceling.

How did they do it? The coordinator writes its state to a database, and that database is DynamoDB itself: the transaction coordinator is implemented on top of DynamoDB. Instead of Postgres or some other engine, it keeps the state there, in what is conceptually a ledger, another way of saying the operations log. Every time it changes state it updates it.

The paper doesn't say so, but you can infer that the table looks more or less like this. It has the transaction ID; it has the state, and by state we mean the whole state—not only whether it's in committing, but also who has been replying OK—which is what's going to let it recover; and it has a sort of `updated_at`.

The key is that every time the state is modified, `updated_at` is updated too. That field is there to see whether the transaction is making progress. And since the latency is so predictable, `updated_at` should get updated quickly and often.

In another part of the system there's another component, which isn't in the figure, called the recovery manager. Every so often it does a scan of the ledger looking at the `updated_at` values. If it finds a record that exceeds a certain threshold, a transaction that looks stuck because its state hasn't been updated for a while, it takes another transaction coordinator and sends it the transaction ID it has to inherit. The new coordinator reads the state from the table and continues from where the other one died.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-10/ledger-y-recovery-manager.svg' | relative_url }}" alt="The ledger, the recovery manager and two transaction coordinators">
  <figcaption>
    <span class="figura-label">Figure</span>
    the ledger and the recovery manager: the coordinator writes its state to the ledger and dies (1); the recovery manager scans the ledger (2), finds the stuck transaction and sends its TxID to another coordinator (3)
    <span class="figura-ref">notes p. 6 / whiteboard p. 7</span>
  </figcaption>
</figure>

The whole system is designed so that, even if it's a pathological case, there can be two transaction coordinators coordinating the same transaction. The storage nodes implement prepares and commits idempotently, so if two coordinators send two prepares and two commits at the same time, the storage node is going to notice that it's odd, but it doesn't break.

In the common case another coordinator shows up when the first one died and stopped moving the operation forward. But the technique matters in general, because it solves the problem that was left open: if the coordinator dies, the storage nodes eventually have to receive an abort or a commit, because otherwise everything stays blocked. This component is the key: a third component that checks that all the transactions keep making progress.

Obviously there must be many recovery managers, and a chicken-and-egg problem shows up: now the recovery manager has to be made fault tolerant. But that's easier; in general it's enough to have several replicas scanning the table. It's a clever approach that comes up again in several designs.

The two key concepts, then: one, the third party that constantly scans looking for old and possibly blocked transactions; the other, a coordinator design that allows, in some case, two of them to coordinate the same transaction. It should never happen, but if because of a network problem the other one carries on while the first one comes back, it doesn't matter much: both send coordination messages to the storage nodes and everything keeps working.

---
