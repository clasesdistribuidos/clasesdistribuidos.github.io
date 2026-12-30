---
title: "4. Scaling and synchronizing caches"
parent: "Lecture 12 — Cache consistency"
nav_order: 4
traducido_de: cf4fa9e
---

# 4. Scaling and synchronizing caches
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Sharding the memcache cluster

When we described the architecture we said the memcache cluster is sharded and left the how for later. A frontend accesses many memcaches, but they aren't replicas: they don't have the same information. There's a division: different keys deterministically assigned to different memcaches, similar to how we distributed data in MapReduce.

In its simplest version it fits in one line. You take an `MD5` of the key, and that hash, modulo 3 if we have three memcaches. That gives the index of the server—zero, one or two—where we store the value. The next time, the same calculation takes us to the same place.

With that the diagram reads differently: those memcaches lined up aren't replicas, they're shards.

Why shard a cache? Because each memcache is a machine with memory and a hash table inside. If we run out of memory, the only way out is to split that across several machines: use the memory of many and spread the requests among them.

There's a counterintuitive detail in the paper. To build a response, the frontend typically needs a huge number of keys: the user's information, the timeline, the text of each element of the timeline, and so on. The result is that, for each request, it ends up accessing all the memcaches. So while sharding serves to scale in memory, the frontend accesses all of them and loads all of them.

The `MD5` calculation with modulo is, for that matter, the textbook version. The technique actually used is consistent hashing, with some refinements: the ring with machines distributed over it, which we saw in Lecture 8 with Dynamo and which DynamoDB also uses.

There's one last piece, also from the paper. Within each region they set up many clusters. Each cluster is one of those blocks that appear one in front of the other in the diagram: a set of frontends and a set of memcache shards, and there are several copies of that piece. Requests arrive randomly at the different clusters, and that way they add capacity to the system.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/clusters-en-una-region.svg' | relative_url }}" alt="Two clusters of frontends and memcaches in a region">
  <figcaption>
    <span class="figura-label">Figure</span>
    the clusters within a region: each cluster has its frontends and its memcaches, there's a single database, and mcsqueal, which sees the update in the database, sends the delete to the memcaches of both clusters
    <span class="figura-ref">notes p. 7</span>
  </figcaption>
</figure>

## Cross-region invalidation with mcsqueal

With sharding settled, we go back to the open question: how does cross-region cache invalidation work? It's the most interesting mechanism in the paper, and not only for the problem it solves: it shows a technique that ends up being used in any system that has to keep two pieces synchronized.

Let's draw two very simplified regions, with a frontend, a memcache and a database in each. Sharding and clusters are still there, but for what comes next they don't add anything. The second database is the replica of the first, and the frontends are the Apaches of the top layer.

Let's go over the write again. First the write to the database—`k` becomes `V2`—and then the `delete(k)` to the cache. And here there's a detail we let slip by: that delete is only local to the region. No delete is done against the server on the other side of the world; it's done to the machine right next to us.

The consequence is the whole problem. In the other region's memcache, `k` is still stored with `V1`. The new value eventually gets replicated to that region's database; that's what replication is for. But as long as the key doesn't expire from the remote cache, the frontend in that region keeps querying its memcache and keeps getting `V1`. Nobody told it anything. We need some way to invalidate that memcache on the other side of the world, and those in all the data centers.

The solution they adopted is very interesting. The database—MySQL in this case, but it could be Postgres or any other—has inside it, like all of them, a log: the write-ahead log, the WAL. Facebook's engineers invented a separate system, mcsqueal, which connects to that log and watches the operations as they arrive.

The mechanism comes from there. When we send an update in the primary region—the write turns, inside the database, into an update—that update reaches the other region's log through replication. mcsqueal detects it, infers which key it has to invalidate and does the `delete` against that region's memcache. The invalidation rides on the replication that already existed.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/invalidacion-cross-region.svg' | relative_url }}" alt="Cross-region invalidation with mcsqueal">
  <figcaption>
    <span class="figura-label">Figure</span>
    cross-region invalidation, with the steps in the order they happen: the primary frontend writes V2 and deletes its local memcache; replication carries V2 to the secondary database, where mcsqueal sees the update and deletes the V1 left in the remote memcache
    <span class="figura-ref">notes p. 6 / whiteboard p. 5</span>
  </figcaption>
</figure>

The most delicate part is still missing: how the key is inferred from the update. The paper solves this without inferring anything: the SQL statements that modify data carry, appended, the memcache keys that have to be invalidated once the transaction commits. One way to do it is the following. The frontend sends any query, for example `UPDATE users SET name = 'foo' WHERE id = 123`. MySQL, like SQL in general, supports comments: with two dashes, whatever follows is ignored by the engine. The key to invalidate is appended at the end:

```sql
UPDATE users SET name = 'foo' WHERE id = 123 -- KEYS ['users:123']
```

{: .fs-2 .text-grey-dk-000 }
Query with the memcache key to invalidate in a comment.

That way the information that later reaches mcsqueal indirectly is embedded in the query itself. mcsqueal parses the query, extracts the comment and knows that—besides whatever the query does inside the database, which it isn't going to bother analyzing—it has to invalidate the key `users:123` in every cache it has.

This doesn't stay theoretical. mcsqueal belongs to Facebook and is very specific, but there are versions of the same idea that can be used. The technique of inspecting the log is called change data capture, CDC, as we saw in Lecture 3. The concrete tool you can download is Debezium, which is widely used: it's written in Java, you install it, give it the database details and it connects to the write-ahead log. Debezium can send the events to Kafka, and then you consume that queue and do whatever you want. With current open source tools this could be put together; it's a complicated architecture, but it could be done. Always keeping in mind that you have to do deletes: with updates race conditions can appear, and with deletes everything works out more easily.

mcsqueal is worth more than this case: it's an alternative way of updating caches in general. And maybe it's not even a cache that gets updated, but another subsystem that needs to respond to changes in the original. Composing a Debezium and using it to update, for example, a replica of the database is perfectly conceivable. But—and this follows directly from the example of why to use `delete` and not `update`—if it isn't thought through, it can produce very concrete race conditions. In distributed systems there are many hidden race conditions that aren't evident at first, and the reason for using `delete` is precisely one of those that aren't seen at first glance.

## Local and remote invalidation

Put that way, there's an objection still pending, the one anyone would raise: if the cache was there to make reads faster, what does mcsqueal contribute in that sense? Looked at that way, it doesn't seem to solve anything about the problem of the other region being on the other side of the world.

To answer it we have to go back to the scenario. We have the primary on one side and the secondary on the other. On the primary everything works out. The secondary works independently in everything to do with reads: when its frontend wants to read, it goes to its region's cache, doesn't find the data, accesses the local replica and with that updates memcache. The problem is that, if we update the primary, the primary region's frontend only invalidates the memcache of its own region.

It's worth stating the consequence clearly. On the secondary we can go on indefinitely—without expiration, truly indefinitely—with the cache holding an incorrect value. The primary frontend wrote `V2` to its database, and that reached the other database through replication. But the remote frontend keeps getting hits in its memcache, and on each one it receives the old value, indefinitely. That other cache has to be invalidated somehow, and that's what we're solving: it has nothing to do with speed.

The most obvious way—obvious to imagine, hard to set up—would be for the frontend, besides invalidating its local cache, to send a `delete` to the other region's cache. That would work. But they didn't take that route, because it required that frontend to know the entire structure of another data center. They did it indirectly: the frontend invalidates only the local copy, and for the other region the change travels through replication, mcsqueal picks it up, and eventually the delete arrives. Two paths to the same goal, and they chose the more decoupled one.

Behind the objection there's a bias we all have: we think caches always have an expiration time and that things go away on their own. It's easier to think about the problem the other way around: what would this system be like if nothing expired? In fact, in systems like Twitter or Facebook they try to make things never expire, because when they expire the load is so great that everyone accesses the database, and that can be problematic. There's a solution for that too, but in general the aim is that, as far as possible, it never expires.

The paper doesn't entrust consistency to expiration: invalidations are explicit, with `delete`. memcached supports a per-key expiration time, and the paper mentions it when talking about short-lived keys, but the design doesn't depend on it: a value nobody deletes can stay in the cache indefinitely, and that's why it has to be deleted.

The drawing hides a redundancy. mcsqueal isn't only in the remote region: the local region has it too, reading its own log and doing the same analysis. So the `delete` the frontend sent directly to its memcache eventually reaches it through mcsqueal as well. That saves us from a problematic case: if the frontend managed to write to the database but the `delete` request failed right then and was never sent, since there's another system reading the database, the delete ends up arriving from the other side. A second mechanism that does the same thing and makes the whole thing safer.

There's the symmetric question: if mcsqueal sends the delete anyway, why the first one, the one the frontend does against its local cache? It's a design decision. Facebook's engineers wanted that, when the frontend does a write, within the same request it can immediately read from the cache what it just wrote to the database. Presumably for the correctness of that request. That's why it forces the invalidation by calling the local `delete` directly. But it wouldn't be strictly necessary, because the other system sends it the deletes behind the scenes. It's an interesting subtlety: that first delete is there for the correctness of one request, not because the system wouldn't work without it.

## Lagging replica and remote marker

There's another hidden race condition, and it appears precisely because we added mcsqueal. It's a subtlety and it has to be walked through slowly: the important thing is to see how many ways there are to get things wrong.

Let's go back to the easy version of the drawing: the primary region with a frontend, a memcache and a database; the secondary with the same, except that we'll put two frontends instead of one. That's the whole difference, and it's enough to get us into trouble. That there are two matters: the one that writes and the one that reads aren't the same machine, and neither can find out what the other is doing.

A write request arrives at the secondary's first frontend. It can't handle it locally, because the database next to it is a read-only replica: it has to go to the primary region and write there. That's the cross-region write, step one. Step two is that it also deletes the key from its local cache. It's a detail we hadn't mentioned: even though we write somewhere else in the world, we know that what we have in the local cache is going to be invalid and that it's eventually going to be deleted, so it's best to invalidate it now to speed things up. So far, the same pair of steps as always, with the write aimed far away.

In step three the problem begins. A read arrives at the second frontend, right on the key we just updated. It does its `get(k)`, doesn't find it because we just deleted it, and does what the algorithm dictates: it goes to the local database and reads it from there.

That's where the race condition happens. The key is the delay: what we wrote in another region takes a while to reach the current one. The second frontend finds a replica that hasn't yet received the change, reads an outdated value and with it updates the local memcache. We're once again in an inconsistent state. And that frontend didn't do anything wrong: it followed the algorithm to the letter and went to the source it had available, except that source hadn't found out yet. If nothing is removed automatically, that key stays outdated in memcache forever.

In a timing diagram you can see where the gap is. Each machine has its dotted vertical line, grouped by region, and time runs downward; solid arrows are requests and dotted ones, responses. The write is in green and the read in blue, each with its numbered steps, and at the foot of each line is the value it ends up with. Replication reaches the replica before the `set`, but after the read, which has already taken `V1`.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/replica-atrasada.svg' | relative_url }}" alt="Race condition with the lagging replica, as a timing diagram">
  <figcaption>
    <span class="figura-label">Figure</span>
    the lagging-replica race condition: FE2 reads the replica before replication reaches it and reinstalls V1 in memcache, which is left with the old value while both databases already have V2; the write is in green and the read, in blue
    <span class="figura-ref">notes p. 7 / whiteboard p. 6</span>
  </figcaption>
</figure>

They solved it with a marker, a modification of both algorithms. The frontend that writes would normally do the `update_master`—the write against the other region's database—and then the local `delete(k)`: the path where the race condition can happen. Now it does one more step, before everything else: in the same local memcache it creates a special key, a marker, indicating that this key is being modified in the other region and is therefore not valid. It does a `set(RK)`. It's a separate key, which lives in the same cache alongside `k` and exists solely to leave a warning for whoever comes next. The R is for *remote*: the paper calls it the **remote marker**, and describes `rk` as a memcache record that holds extra information about key `k`.

The read also changes, with one more step. The `get(k)` misses, and normally we'd go to the database, which is exactly where we can break everything. Now, after the miss, it checks whether the key is marked as invalid, with a `get(RK)`. If it hits, there's some other frontend, somewhere, modifying that key in the master of the other region.

With that the frontend knows it can't take the local path. It has to do a strongly consistent read, and that means reading from the master. While the marker is active it can't read from the local replica, which is outdated. It goes to the master, reads from there, and only with that value can it update memcache without anything going wrong.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/algoritmo-con-marcador.svg' | relative_url }}" alt="Write and read with the remote marker">
  <figcaption>
    <span class="figura-label">Figure</span>
    the algorithm with remote marker: the writer marks the key with set(rk) before going to the master, and the reader, after a miss, checks rk; if it's there, it reads from the master, and if not, from the local replica; in green, what the marker adds
    <span class="figura-ref">notes p. 7 / whiteboard p. 6</span>
  </figcaption>
</figure>

Who deletes the marker? mcsqueal is in charge of it: besides invalidating the key, it checks whether there are marks set by the frontend and deletes them. The same system that handles invalidations lowers the flag when it's no longer needed.

It's an ingenious way of solving it, and it says something about the whole paper: it doesn't propose consensus algorithms like Raft, but practical solutions to concrete operational problems. The marker makes the key stay marked as invalid during the transition—while things travel from one region to the other and mcsqueal updates them. Which is, basically, locally disabling memcache for that key.

The paper is explicit on this point: if it finds `rk`, the frontend directs the query to the master region; if not, to the local replica.

---
