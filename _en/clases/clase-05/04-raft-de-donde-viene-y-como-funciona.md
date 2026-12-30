---
title: "4. Raft: origins and how it works"
parent: "Lecture 5 — Raft I"
nav_order: 4
traducido_de: 9ee61c5
---

# 4. Raft: origins and how it works
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Paxos, Viewstamped Replication and understandability

The chronology of the problem says a lot about how hard it is, so what follows is a historical detour.

A distinction is needed first. A plain consensus algorithm is very easy, and we've probably already seen one in Concurrent Programming: agreeing on a value among several participants doesn't present much difficulty. What we're after is something else: a consensus algorithm that tolerates network partitions and a given number of failures. That problem wasn't solved at the beginning of computing.

There were two original attempts, independent and almost simultaneous. One we've probably already heard of: Paxos, solved in 1989. That may sound like an eternity, but you have to put it in perspective: computers have existed since the fifties, and the first algorithms able to solve consensus didn't appear until the late eighties. It's very recent. And Paxos was solved by Lamport, who has already come up in the course and is still active, another sign of how young the field is.

Almost at the same time the other attempt appeared, which we're not going to cover either: Viewstamped Replication, from 1988, which solves basically the same problem. Its authors are Oki and Liskov, who should ring a bell from another course and who made other important contributions.

{: .nota }
> The dates are worth taking with care. Viewstamped Replication was published at PODC in 1988. Paxos circulated as a technical report in 1989 and was only published in ACM TOCS in 1998, so Viewstamped Replication predates Paxos by both measures, even though Paxos ended up as the historical reference for the problem.

After that a long time went by, with many companies solving it in different ways, several of them implementing Paxos. Paxos has a reputation for being very hard to implement; in reality it's very hard to understand, which isn't the same thing. The idea isn't that hard: reading the paper, you find it. But Lamport is a mathematician and the paper is very mathematical, and if you set out to implement it you're going to find many details the paper doesn't settle. And those parts, unlike Lamport's, aren't mathematically proven. Paxos is: it's proven that there can't be failures if certain conditions hold.

Paxos is also very abstract, and it splits the nodes into three roles: the ones that propose a value, the ones that accept it and the ones that learn the decided value. It's complicated, with messages from everyone to everyone, just to decide a single value. That's where the friction with the replicated state machine lies, because we don't want to decide a value but a sequence: what the next operation is that the three machines are going to apply. In Paxos you'd have to build a separate algorithm for that, and each accepted value would have to be a whole Paxos of its own. There were variations—the ones that worked for a long time—that tried to avoid all the steps: something was done once and then there was a leader that afterwards chose the different things. But they were more complicated.

The third on the list is Raft, which was also a doctoral thesis. The author is Ongaro, and his advisor was Ousterhout, who is famous and has many books, among them *A Philosophy of Software Design*, recommended even though it doesn't deal with topics from the course. Ongaro became famous for this protocol, whose stated goal is to be easier to learn: as part of his doctorate he did a study of a psychological kind in which he presented Paxos and Raft to different people and found that they learned Raft more easily. That conclusion has been disputed; Lamport, for example, questions it.

{: .nota }
> Lamport says so in the interview *Thinking Clearly, Paxos vs Raft, Working With Dijkstra*, available at `https://www.youtube.com/watch?v=U719vQz-WFs&t=2817s`.

The theory behind that ease—and this the paper already says—is that Raft has two well-defined phases: in one the leader is elected, and the other is everything used to accept the requests.

The plan, then: first the algorithm in general in the happy case, then how the leader is elected, and finally what happens when something fails. That last part is what interests those of us who work on distributed systems the most, and it's mainly the topic of next lecture.

## Architecture: application, Raft and log

The basic structure of Raft is the one we already previewed several lectures ago, and it's worth reading it knowing that it's a simplified version.

Raft is meant to be a library that you put in as the lower layer. There are two layers: Raft below, the application above. That application can be of any kind; typically, variations of a database. To fix ideas, a small table with two columns: a key-value database.

ZooKeeper serves as a contrast: although it doesn't use Raft but another protocol that is very similar but different, its structure is that of a file system, completely different from a key-value store. And yet it's also a storage system.

The condition on that storage system is that it meet those of the replicated state machine: it has to be deterministic. There's no random data; the order of the operations defines the final state. If two of those tables start from the same state and receive the same operations in the same order, they end up identical. It's the same thing we saw in Lecture 3 with the log.

What Raft implements internally is a single structure: a log. And we're going to talk about that log for a long time, because it's precisely what Raft solves: making it consistent on all the machines, which are going to be at least three.

The drawing is repeated three times, once per machine. Each one has the table on top—the same in all three—and a log below. And one of the three is going to be the leader, elected dynamically. For the example, let's say it's the one in the middle.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-05/estructura-basica-raft.svg' | relative_url }}" alt="Three servers with the application on top and Raft below, and the messages of a put numbered">
  <figcaption>
    <span class="figura-label">Figure</span>
    the basic structure of Raft: each server has the application, with its database, on top of Raft, with its log; the messages of a put, numbered in order, are the client's request to the leader, the handoff to Raft, the append entries to the followers and their acks, the commit on the leader, the response to the client and the commit on the followers
    <span class="figura-ref">notes p. 5 / whiteboard p. 6</span>
  </figcaption>
</figure>

The clients, when they want to write to that key-value store, are going to send it the message with the operation: a `put` with the key and the value. That isn't Raft yet.

The essential thing in the whole matter is that the application isn't going to apply that operation directly to the key-value store. It's going to hand it to the layer below, to Raft.

To Raft the command is something opaque. It doesn't care what it's about, because Raft doesn't know anything about key-value stores: it has to be able to work with any application. It treats it as an array of bytes that it places in the log. It appends it to its own log, and here comes the key part: it sends it to the fellow Rafts on the other side. That operation is called AppendEntries, and that's also what it's called in the paper. The name is worth remembering, and so is why it matters: Raft has only two operations. One is this one, and the other is the one used to elect the leader. With those two the whole protocol is solved.

Let's recap. The client sent the operation to the application, the application called the Raft library, and the client still hasn't gotten a response: it's waiting. Raft sends the entries to all its fellows.

Up to here the majority hadn't come up: the leader appended the entry to its log and handed it out. But Raft is going to wait for a majority to answer. Suppose one answers that everything is fine; before answering it has to save the entry in its log. And there we already have a majority. Why, if only one answered? Because you have to count the leader too. We have the entry in two different places, and that's already enough for Raft to tell the layer above that this entry is now settled and to apply it: "I don't know what you wanted to do with these bytes; I'm giving them back to you, they're safe now." The application applies it and only then answers OK to the client.

It answers OK for two reasons. One, because it's already saved at the application level. The other, because the log entry is already on a majority of machines, and that guarantees that one way or another it's going to be recoverable.

There are important details worth noticing. It was applied only on the middle machine, not on the ones at the sides, and that isn't a problem: the client already gets OK because, although it isn't applied in the other two applications, it is in their logs. There are two logs where that command is, so Raft will eventually be able to re-execute them—similar to what a database does—and apply it in the places that were missing if something fails. The third one will probably answer too, but by then its answer is incidental.

Once Raft has had a majority, that entry is considered committed. It isn't the commit of a relational database: it's simply the concept of an entry for which the leader received a majority of responses, and being committed is what means it can be applied. Then the leader tells the others about the commit, and that lets the followers apply it too, because when they answered with the ack that entry already had to be in their log.

## Commit by majority

There's a step that's easy to overlook: the exact moment when the leader hands the bytes to the application. It happens when it receives a majority of acks, then and not before, because it can't hand it over without having nodes that have confirmed they hold that data.

Let's imagine the leader puts it in its own log, hands it to the application, answers OK to the client, and then dies. The only one that had the data was the leader, and it died with the only disk where that entry was written: we had already told the client OK, but the other two don't have that information and it's lost forever.

If instead we have it on at least one other machine, the story is different. When the middle one dies, that other one eventually becomes leader and applies the commit above. Then it sends that data to the one left at the other end, which applies it, and with that the whole system is restored automatically, without anyone stepping in manually.

What matters is the guarantee the client gets. When it receives OK, it has the guarantee that that data can't be lost unless two machines fail together; that case falls outside what the system tolerates. But if only one fails, the client that received the OK knows that data isn't going to be lost in any way. And what if we want two to be able to fail? Then you have to provision five replicas, and coordination becomes more expensive: two have to answer us before we confirm.

A natural question comes up about the order of the sends. You might imagine that the leader does the AppendEntries to one replica, that one answers with the ack, the leader takes the entry as accepted, and passes it to the other one afterwards. That's not how it is: it sends it to all of them simultaneously, and the first one to answer is already enough to answer the client.

That leaves an awkward case open. There can be a machine to which we sent entries for which the quorum of responses was never gathered, and we're eventually going to have to delete those entries. Again, it'll make sense when we see the full algorithm, but it's worth writing down.

The natural objection is the one you'd make right away: if this were an RPC, you'd expect an error when the timeout expires, or the leader to answer the client that it couldn't and that it should retry. Sometimes that's how it is, but not always. It's easier to see with five machines, where two acks are needed: it can happen that the leader replicates the entry on only one and dies right then. We're left with a machine with a log entry that isn't anywhere else and isn't committed. From there it may be that that machine becomes leader and updates the others with that entry, or that another one becomes leader and tells it to delete it. We're going to get to that point.

To recap: that's the happy case, the one with no failures. And what matters is what guarantees the client has when it receives an OK, and there are two. The first is that the operation is persisted on a majority of nodes. The second is that it's applied on the leader.

## AppendEntries and RequestVote

There's an observation that comes up naturally when looking at that AppendEntries: it's a routine packet, in the style of the heartbeat the coordinator of the earlier systems had. And indeed several things are combined in this protocol: AppendEntries also serves as a heartbeat, to tell the replicas the leader is still alive.

The sense in which it's routine is worth pinning down, because you'd say the routine part is that it's sent frequently, and in reality it's the other way around. Whenever a client sends a request, the application hands it to Raft and Raft, at that moment, sends the AppendEntries. If no client is sending updates, Raft is required to send an empty one just as a heartbeat, so the others know it's alive.

It could have been done differently, and that makes it a design decision: the heartbeat could have been implemented separately, and then we'd have three operations, AppendEntries, RequestVote and heartbeat. And even the commit is included inside AppendEntries, although it has nothing to do with appending entries. That's what's called piggybacking: including in a single network message several different pieces of data the system needs, precisely so as not to have three kinds of messages. Kept separate, the algorithm would probably still be correct mathematically, but the choice was to unify everything into a single message.

That incidentally answers an open question: if the commit is a notice the leader sends, then Raft didn't have just two messages. The commit doesn't count separately, precisely because it travels inside AppendEntries. The two messages are AppendEntries and RequestVote.

And there's the famous Figure 2 of the paper, which is going to keep us company over the coming weeks and of which we'll probably end up somewhat tired: it's the one that states the rules that have to be implemented, besides the state. The two operations are there. AppendEntries includes fields we haven't talked about yet, but among them is leaderCommit. The leader takes the opportunity to say two things at once: "append this entry," and while it's at it, "I've been applying up to this point; this point is safe, so if you have it, apply it too." It may be that the other one doesn't have it, and we'll see that next lecture; if it has it, it can apply up to there, because that stretch is safe and it'll be asked to anyway eventually. The other important element is the entries, and there's something interesting there: it's optimized, because it can send many together. Beyond whatever we say in class about that figure, the paper has to be read anyway.

That leaderCommit is also the catch-up mechanism. If a machine was dead for a while and then came back, the other two are going to have a more advanced commit, and the one that came back is going to take a while to apply all the log it's missing. What the leader tells it is where the commit point is: if it's missing entries, the leader keeps sending them, and it applies them up to that point.

And there's the opposite case: entries that are placed but haven't yet received a majority. If a machine gets the entry but not the commit, it isn't allowed to apply it in the layer above. And there's something that seems simple but isn't intuitive: there can be entries that get appended to the log, that eventually get deleted and that never get applied. That's why the commit doesn't say "apply this" but "you can apply up to here," precisely because the ones that arrived later may get deleted.

With all this we come full circle to the first thing we saw: the leader waits for a majority of responses because of everything we saw before. If it gets it, then if there's a partition a new leader can be elected, and the half that has the leader is going to have the up-to-date log entry, the very one for which the client was told OK.

One last observation remains: the logs can diverge. It's not that the process is orderly and the logs all advance in lockstep. Especially when there are many failures, the logs diverge, and part of the Raft algorithm is bringing them back in sync without the layer above getting out of sync: the state machine can't get out of sync. That's going to be the point of next lecture.

---
