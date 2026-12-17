---
title: "1. Dynamo's motivation"
parent: "Lecture 8 — Dynamo and logical clocks"
nav_order: 1
traducido_de: 711c69b
---

# 1. Dynamo's motivation
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## The shopping cart and the writer going down

The system we're going to study is Dynamo: the original one, Amazon's 2007 paper. It's worth making clear right from the start that, in principle, it has nothing to do with DynamoDB, which is the better-known name. DynamoDB is, above all, a commercial name: the Dynamo paper was one of the most famous in distributed systems—several came out one after another in that period, Google's, the MapReduce one, the Google File System one, and this was one of the very few from Amazon—and it was so successful that they later gave that name to a product, a cloud database that has almost nothing to do with the paper. The comparison between the two is useful anyway, because they're two very different ways of building a database.

Amazon's motivation for building what is, in essence, a distributed database was very concrete: they needed storage for the shopping cart, for user sessions and for the product catalog. This was in 2007, so they already had a significant volume of everything. If the cart database went down, what they lost was measured in millions, because they were billing at an enormous scale.

So what mattered was extremely high availability and predictable latency. The second requirement isn't obvious and deserves attention: a very erratic latency is almost as problematic as a system without high availability, because the queues fill up. With a lot of throughput and without low, predictable latency, the system saturates. It had to be fast and stable, with small variations.

The way Amazon, like the rest of the industry, stored data was a relational database. And how do you distribute a relational database? It's a good review. The typical approach is replication with what's usually called a writer and some readers: a variation of primary and secondary. In its favor, it's easy to implement. You always write to the writer, which transmits all the modifications to the readers; reads, which are supposedly more frequent than writes, are served from below.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/primary-backup.svg' | relative_url }}" alt="A writer replicating to three readers">
  <figcaption>
    <span class="figura-label">Figure</span>
    primary-backup replication: all writes come in through a single writer, which replicates them to the readers, and reads are spread among them
    <span class="figura-ref">notes p. 1, fig. 1 / whiteboard p. 1, fig. 1</span>
  </figcaption>
</figure>

The scheme has several problems, and the main one is the writer: when it fails, the impact is large. You can recover by promoting a reader to writer, but not with the speed Amazon wanted: between detecting the failure, promoting someone and reconnecting everything, several minutes go by with the system down.

And on top of that, the writer is hard to scale in itself. If the number of writes grows—and this is precisely the case, because the shopping cart is read a lot but also written a lot—at most you can give it a bigger machine. You can partition it into shards, but the problem remains.

What matters in all this is the following: if the writer fails, writes stop being accepted. And that was exactly what they wanted to avoid.

## Write availability: CAP and split brain

The key design goal is worth writing down just as they wrote it, because everything else follows from it: always accept writes, and accept them above consistency. With that hierarchy made explicit: it matters more that the write gets recorded than that the system always shows something consistent. Today that doesn't seem so strange, but in 2007 the whole universe was relational databases, and relational databases are consistent: you run a transaction, then you read it, and the transaction is there. Eventually consistent systems arise from that goal.

This paper, along with a few others but mainly this one, is also the one that popularizes the CAP theorem. It's a widely known name, and other courses cover it in more detail. We're not going to look at it in detail here, because the theorem isn't that interesting: it doesn't say anything all that surprising, and its content can be deduced intuitively in other ways. It's worth keeping in mind because at the time it was enormously fashionable and because it places Dynamo's decision well.

It's drawn as a triangle with three vertices. The C stands for consistency, the A for availability and the P for partition tolerance. What it states is that you can have two of the three, and never all three at the same time. Stated like that it seems easy; really understanding it is quite a bit harder.

{: .nota }
> Eric Brewer himself later qualified that formulation. In *CAP Twelve Years Later: How the "Rules" Have Changed* (IEEE Computer, February 2012) he writes that the "2 of 3" formulation was always misleading, for three reasons: partitions are rare, and while there's no partition there's no reason to give up either C or A; the choice between C and A can be made many times within the same system and at a very fine granularity, even depending on the operation or the data; and the three properties are continuous rather than binary. The reading that follows—that P isn't negotiable and that the trade-off appears when there's a partition—is precisely the corrected version.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/triangulo-cap.svg' | relative_url }}" alt="The CAP triangle">
  <figcaption>
    <span class="figura-label">Figure</span>
    the CAP theorem: of consistency, availability and partition tolerance you can have two at a time, never all three
    <span class="figura-ref">whiteboard p. 1, fig. 2</span>
  </figcaption>
</figure>

The key to understanding it is a single one: P isn't negotiable. Partition tolerance always has to be there, because networks get disconnected and partitions are going to happen whether we like it or not. Saying that a system isn't partition tolerant makes sense in only one case: an ordinary database, running on a single machine, where there's no network in between and nothing that can be split. There, yes, things can be strongly consistent and always available at the same time. The problem appears as soon as there's a network.

In a network, where you necessarily have to tolerate partitions happening and the system has to keep working despite them, you have to choose: either the result is always consistent—linearizable, in the precise sense in which we've used that term—or the system is always available. Thought of from Raft, the trade-off becomes very clear. For a system to be strongly consistent, when a partition appears there's a part that will have to stop being available, precisely so that the other half can remain consistent; and later, when the network is restored, that part is restored too and the whole remains consistent.

Dynamo chose exactly the opposite, and that's where the interesting part is. It chose to be always available: any node, regardless of where the partition fell, can always be read and written. What it won't have, in exchange, is consistency: the system isn't going to be linearizable.

The other term this paper popularizes is NoSQL. NoSQL databases are also a well-known name—Cassandra, DynamoDB, the best known of all—and also a term with a bit of marketing to it. More than a definition, NoSQL is an anti-definition: defining it consists of starting from SQL and taking things away, precisely so that the system can be distributed. It's defined by what it lacks.

The three key ideas the engineers settled on can be listed from the start. The first is eventual consistency: the system is definitely not linearizable.

The second is that it always accepts writes, and that brings an unexpected consequence. When we talked about Raft, and also about Google File System, split brain was the scenario to avoid at all costs, the thing the entire system was designed against. Here the system supports it, and that deserves to be underlined because it's very unusual. The system can split in two and both halves keep evolving, each on its own side. Then it has a mechanism to reconcile them when they come back together, and that's the key to this whole lecture: how a system that split manages to reconcile itself.

The third is closely related: the system allows conflicting writes. If a set of nodes is split down the middle, you can keep writing things on one side and on the other; you can even keep writing the same element, the same row, in both halves at once.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/split-brain.svg' | relative_url }}" alt="Two nodes accepting writes to the same element">
  <figcaption>
    <span class="figura-label">Figure</span>
    tolerating split brain: two different nodes accept writes to the same element, v1 on one and v2 on the other, and then each one passes its version to the other
    <span class="figura-ref">whiteboard p. 1, fig. 3</span>
  </figcaption>
</figure>

Later, when the network is restored and the two halves see each other again, there's a way for them to come to an agreement. There's nothing magical about it, it's worth saying ahead of time; but it's enough for the system to keep working coherently.

## Giving up SQL and transactions

At the cost of what is all this achieved? The first cost is significant: Dynamo has no SQL; literally, it doesn't offer that language.

Looked at carefully, SQL is a peculiar language. For general-purpose programming there are thousands of languages: over the course of a computer science degree you work with at least five. But for operating on databases there's practically no other: SQL displaced all the rest and became the language par excellence. Why?

There must be a set of reasons, but the one that matters here is versatility. The relational model combined with SQL is enormously versatile: it lets you formulate practically anything, even unreasonable queries. A strange query may run very slowly, but at least it can be posed: the language has the expressive power to formulate any strange query within its relational model.

Dynamo's engineers didn't remove SQL because they didn't like it, but because, if they don't even try to implement such a versatile language, the implementation becomes much, much simpler for them. The direct consequence is a system that's much less versatile for queries, and that's the general consequence of all non-relational databases, not just Dynamo.

The point is so central that it works as an interview question. When a candidate says they'd use a NoSQL database and you ask them what its disadvantages are, one of the things they have to answer is precisely this: that it doesn't have as much versatility for running every query that might occur to you. To bring in a non-relational database and have it work afterward, you need to have the design much more thought out in advance.

You lose the versatility of queries, and you lose something else, a sacrifice that at first seems reasonable and later turns out to be very costly: there are no transactions. In the ACID sense, the acronym that will be familiar to anyone who has taken databases: atomicity, consistency, isolation and durability.

Durability is granted, always: we're building a database, and the things that are written and confirmed stay durable. That isn't negotiable. But the other three fall far short: it doesn't offer atomicity, or consistency, or isolation, at least not at the level of a relational database. What it does offer is those three properties at the level of each individual item, mapping each item as if it were a row in a relational database. Writes are going to be atomic, yes, but each row independently of the others.

On that minimal base, things were built and improved. DynamoDB ended up getting a kind of transactionality, deficient compared to SQL's but transactionality all the same. And Spanner, Google's database, also has transactions, in a different way, though with its own disadvantages compared to a pure relational database. The thing is that the big disadvantage of a pure relational database is the one we already mentioned: it's hard to distribute. If you take away SQL and take away transactions, what's left is something much simpler to distribute. That's exactly the reason they invented Dynamo.

That's where the revolution is, if you like. It's quite bold to say "I'm going to build a database, but one that isn't SQL and doesn't have transactions" at a time when every database had them.

There's a very well-known scientist from the database world, Michael Stonebraker, who has been a harsh critic of the whole NoSQL movement; together with David DeWitt he signed an article saying that MapReduce is a major step backwards in the progress of databases, and he's worth mentioning because the explanation we just gave comes from there: the recipe for making a NoSQL database is to take an SQL one and remove the parts that are hard to implement and to distribute, at the cost of taking away features that tend to be extremely useful.

{: .nota }
> The article is *MapReduce: A Major Step Backwards*, published on the blog The Database Column in January 2008.

Put another way: without SQL or transactions, many of the difficulties are shifted onto the programmer, who has to be more skillful and solve their problems without those two very important features.

---
