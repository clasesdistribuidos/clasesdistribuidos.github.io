---
title: "2. Read-write transactions: two-phase commit and locking on top of Paxos"
parent: "Lecture 11 — Spanner"
nav_order: 2
traducido_de: cf4fa9e
---

# 2. Read-write transactions: two-phase commit and locking on top of Paxos

Let's start with the read-write ones, and this is to a large extent a review of two-phase commit. Let's imagine two participants—in a real system the list will surely be longer, but two are enough to see the mechanics—and the client, which is the one that sends them things. The client is us using the system: a frontend, any program that queries the database.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-11/two-phase-commit.svg' | relative_url }}" alt="Sequence diagram of two-phase commit between the client, P1 and P2">
  <figcaption>
    <span class="figura-label">Figure</span>
    Spanner's two-phase commit between the client and two participants, each one a Paxos group: first the reads, with read locks; then the client sends the commit with the writes, P2 prepares, the coordinator P1 records the commit and tells everyone, and only when applying are the locks released
    <span class="figura-ref">notes p. 2 / whiteboard p. 2; the order corrected according to the paper (§4.2.1)</span>
  </figcaption>
</figure>

About the participants there's something that holds up everything else: each replica group—each Paxos group or replication group—is a participant. When you send it commands, the lowest-level layer is actually replicating and getting the quorums. When we say "we write this in this step", we're actually writing it replicated, and therefore it's fault tolerant. It's going to be essential that it is, because that's what makes the whole system work.

The transaction is implemented like this: the client can do anything inside, but first it sends all the reads, gets the values from the different participants, does the computations locally, keeps storing the final values locally in a buffer, and then sends all the writes together. And this uses two-phase locking: when we send a read to a participant, we have to get a read lock on the record we're reading. On the other participant, another read lock.

So far the coordinator hasn't shown up. In the two-phase commit we saw there was a coordinator, and what's done with it is going to be interesting, but for now the client simply keeps sending reads to each replica group, and those read locks are kept locally: they're not replicated. They're kept at the group's leader: of the participant's three replicas, one is the leader, and that's where the locks are kept as the reads arrive. And what if that leader dies? The transaction is aborted. Nothing has happened yet—we haven't even sent the writes—so we can abort everything if there's a leader change.

Eventually the client wants to commit, and then it has to choose: among the participants it picks one that's going to be the commit's coordinator, the transaction coordinator or TC. There's no separate system that's the coordinator, as in DynamoDB, nor a global transaction coordinator: among all the participants—and each participant is ultimately a shard of the database—the client picks one, and that one orchestrates everything else. It's worth placing this step carefully, because the choice isn't a separate message. The client sends each participant a commit message, and in that message tells it who the TC is; that's how the TC finds out that it is one, and how the others find out whom they have to reply to. Besides the shard's data, that TC is going to have some internal structures in which to save its state changes. Up to that moment it wasn't saving anything; from the commit on, there will be state to write down.

In that same commit message go the values the client wants to write, the ones it had been keeping in the buffer of intermediate values: each participant receives together the commit request, its writes and the identity of the TC. The algorithm is somewhat intricate, but it's worth following it to the end. The important thing is that, before writing, the participant has to get a write lock, and that's the first thing it does when that message arrives. The write lock is usually called an exclusive lock, because to get it there can't be anyone holding any lock of any kind. Read locks, on the other hand, can be held by several at once. If two transactions got the read lock and both want the write lock, a deadlock occurs, and one of them must be aborted. How to resolve deadlocks is a topic for the Concurrent Programming course, and getting into it would take us away from the subject.

Why does the client do things in this order, a bit counterintuitive? To minimize communication. Reading the initial values is enough: it read them and took their locks, and since it holds the lock it knows nobody is going to modify them. It can modify them locally as much as it wants, and when it has the final values it sends them. For the same reason the writes travel with the commit and the client sends them directly to each participant: if it sent them to the TC for it to hand them out, each value would cross the network twice, and between data centers that's expensive.

Now the two-phase commit from last lecture really starts, with a twist. In the one we saw, the coordinator sent the prepares and collected the replies. Here the TC doesn't send any prepare: the client's commit message already plays that role. Each participant that isn't the TC, as soon as it gets its write locks, prepares on its own: it saves it in a persistent log, and whenever it saves it in the log it saves it on the three replicas, because that log is the Paxos one. Only then does it tell the TC that it's prepared. The TC also gets its write locks, but it skips the prepare, because it's the one that's going to decide; what it has to do is keep saving the replies as they arrive. As we already saw, if the coordinator failed midway through the process everything got blocked, because the prepared participants are left waiting for the commit. The guarantee that the mechanism doesn't stay blocked indefinitely is that everything is replicated and tolerates failures.

Eventually the TC receives everyone's confirmation: it records the commit—also in its replicated log—and sends it to the other participants and to the client, which up to that moment doesn't know whether its transaction went through. Each participant records the commit, applies it, and then releases the locks. Releasing them at the end was the two-phase locking part: strict two-phase locking forces us to release the locks after the commit.

Up to here it's a fairly typical two-phase commit with pessimistic locking, with two oddities. One we already saw: the one that sets it in motion is the client, not the coordinator. The other is that it doesn't use an external coordinator but one of the participants, surely to save machines: there could be an external coordinator that replicates its own state with Paxos, and the system would work just the same.

There's something interesting in this exchange, which serves as a review. Two-phase locking guarantees serializability. It's not linearizability, although in this case it guarantees both things—we'll get to that. Serializability was the property of transactions: even though the machines run many transactions at once and the individual operations interleave, the result has to be as if they had run one after the other. In particular, we have to be left with consistent snapshots between one transaction and the next. Why does it guarantee it? Because it's been mathematically proven; it's one of the things proven by Jim Gray, whom we were talking about last lecture.

{: .nota }
> The result was published in "The Notions of Consistency and Predicate Locks in a Database System" (Eswaran, Gray, Lorie and Traiger, 1976); Gray is one of the four authors.

Spanner is famous for TrueTime and the atomic clocks, but this part has none of that. It's still a fairly standard database system, just distributed. And having every state change persisted with Paxos on the replicas is what keeps two-phase commit from being unstable. Traditionally people avoided doing two-phase commit in a distributed system, because if the coordinator broke halfway through all the participants were left blocked waiting for the commit. Since here the state is replicated, if the coordinator breaks a new leader is elected, which keeps sending the messages: the algorithm doesn't block forever.

This also resembled DynamoDB. DynamoDB did have a separate transaction coordinator, but that coordinator kept its state in a special DynamoDB table. It was somewhat circular, but since that table also replicated with Paxos, the two indirectly use the same strategy so that distributed two-phase commit doesn't block.

But this is slow. According to the paper, it takes between 10 and 100 milliseconds, which for the transactions of an online system is relatively slow.

{: .nota }
> The numbers come from table 4 of the paper, which measures two-phase commit by number of participants: a mean of 17.0 ms with just one, 42.7 ms with fifty and 150.5 ms with two hundred. And table 6 measures the latency perceived by F1, Google's advertising system that runs on Spanner, over twenty-four hours of production: 72.3 ms for a single-site commit and 103.0 ms for a multi-site one.

---
