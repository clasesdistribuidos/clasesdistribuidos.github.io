---
title: "5. Thundering herd and leases"
parent: "Lecture 12 — Cache consistency"
nav_order: 5
traducido_de: cf4fa9e
---

# 5. Thundering herd and leases
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Hot keys and stampede

The problem that comes next has a very vivid name: *thundering herd*, in other words a stampede. It shows up mainly in very large systems, and the typical case is Twitter, in particular the accounts of very famous people. A very famous tweet is in everyone's timeline, and everyone is reading it constantly. A key like that, read very heavily, is called a *hot key*.

A hot key looks, at first, like the easy case. It's looked up in the cache like any other key, and the hit ratio is very high, because everyone accesses the same tweet. A very popular tweet is always hitting and the database almost never ends up being accessed. From the point of view of capacity, it's exactly the scenario we wanted.

Now let's imagine that tweet gets updated, for example because it's edited. When it's edited you have to modify the database and then do a `delete` to remove the old version from the cache, whether it's memcache, Redis or whatever there is.

At first glance it doesn't seem serious: after the delete, the first frontend to access it doesn't find it, goes to the database and leaves it updated in the cache. That's the obvious thing, and it's what happens most of the time.

But when it's a tweet—or a Facebook post—that's accessed literally thousands of times per second, something else happens. That miss doesn't happen to one frontend: it happens to thousands of servers at once. They all hit the miss, they all go to the database at the same time and they all try to update memcache at the same time.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/thundering-herd.svg' | relative_url }}" alt="Many frontends against one memcache when the key is deleted">
  <figcaption>
    <span class="figura-label">Figure</span>
    the stampede: when a hot key is deleted, the thousand frontends that were reading it miss at once and all go together against the database
    <span class="figura-ref">notes p. 8 / whiteboard p. 7</span>
  </figcaption>
</figure>

Of those two effects, the second is the lesser one: everyone updating memcache at once isn't so terrible. The problem is the database. It was well protected behind memcache, and suddenly, just from deleting one element from the cache, thousands of requests per second land on it all together. It gets saturated, and can even go down. And there's second-order damage: since the database is saturated, the rest of the requests—the ones that have nothing to do with this key—also start to see delays, waiting behind a database that can no longer keep up.

This isn't intuitive. What's surprising is the disproportion: we delete a single key, one of the most harmless operations there is, and the result is a database that's down. In systems that aren't at large scale it doesn't usually happen so easily; in large systems it does.

The phenomenon is more general than memcache and than Facebook. The thundering herd isn't something people talk about often when thinking about caches: you imagine everything works fine, but you don't think about what happens when a value is invalidated. And even if everything works as it should, a stampede can hit the database. Whenever many systems are unblocked at once and all try to access the same resource, a problem appears that can be complicated and not at all evident at design time.

A hypothetical example shows just how non-evident it is. Suppose a configuration of the cache has to be changed, and for that all its keys have to be invalidated. It's done with all due care, precisely so as not to overload the database: very gradually, invalidating, say, one percent of the keys per hour. What isn't taken into account is that some of those keys are hot keys. When their turn comes, even if they're just three or four—far fewer than that very prudent one percent—each one produces a stampede against the database: it gets saturated, and with it the rest of the system degrades. The system fails during the very operation designed so that it wouldn't break.

That's the moral: what determines whether there's a stampede isn't the volume of what gets invalidated, but which key is touched.

## Leases

What we want in the face of the stampede has a familiar shape. If a thousand frontends access memcache at once and we delete the key, we'd like to hold a small leader election among those thousand, and have only one reach the database and update memcache. The other nine hundred ninety-nine have to stay where they are.

The one that elects the leader is memcache itself. Facebook's engineers downloaded the memcached code, modified it and added this mechanism, which they called *leases*. Electing a leader here is simple for one reason: memcache is a single machine, centralized, and it can use its own concurrency primitives to decide who got there first. No need for Raft, or terms, or majorities. The hard problem appears when the one doing the electing is distributed; here it isn't.

The algorithm is ingenious. Client 1 tries to get the key. Normally it would get a miss and go to the database; now it gets two things: the miss, the signal that the key isn't there, and also a lease, a 64-bit random number, nothing more than that.

To understand what memcache does with that number you have to look at its internal table: keys, values and now one more field, the lease. On a miss—and this is one of the central innovations of the paper—the modified version loads the key into the table anyway, together with the lease it handed out, but with no value, because we don't have it yet. What's left is a half-filled row that's no use for answering reads and whose only purpose is to record that someone has already gone out to fetch that value.

That allows the following. If another client does a `get` of the same key, memcache sees in the table that someone already asked for it. The value still isn't there, so the response is still a miss; but instead of giving it a lease, since it already handed one out, it responds `retry`. The paper frames it from the server side and with a concrete number: memcache hands out a lease for a given key **only once every ten seconds**, and any client that asks for that key within that window has to wait instead of going out to fetch the value.

That signal means the client has to wait a few milliseconds, because everything happens very fast: it exists only to avoid the spike, and in a few milliseconds it's resolved. It waits a hundred milliseconds, for example, and retries. The critical part—and that's why it has to be well implemented—is that in the meantime it doesn't try to access the database or update anything: it waits for client 1 to leave memcache updated.

Client 1, meanwhile, goes to the database, reads the value and sends a `set` as before: the key, the value, and now also the lease it had been given. That third argument is what's new. Memcache goes back to the table, checks whether the key is there and whether the lease matches the one it handed out. If it doesn't match, it has no reason to believe it: that client isn't the one that went out to fetch the value. With the correct lease, only then does memcache put the value. Afterward it can keep the lease or delete it; it probably doesn't matter much.

The outcome is the expected one. The next time client 2 does a `get`, it finds a real value, neither a miss nor a retry. The thundering herd was solved: only client 1 came, didn't find the key, went to the database and left it updated. Clients 2 through N stayed at memcache, never accessed the database, and the stampede was avoided.

The whole mechanism fits in a timing diagram, with a dotted vertical line for each client, for memcache and for the database, and time running downward. Solid arrows are requests and dotted ones, responses; every time memcache's table changes, it appears drawn over its line, just as it stands at that moment.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/mecanismo-de-leases.svg' | relative_url }}" alt="Leases: miss with lease, retry and the memcache table">
  <figcaption>
    <span class="figura-label">Figure</span>
    the lease mechanism: memcache gives lease L1 only to the first one that misses and asks the rest to retry; when C1 comes back with the value and L1 the row is completed, and C2's next get finds it
    <span class="figura-ref">notes p. 8 / whiteboard p. 7</span>
  </figcaption>
</figure>

## Leases and optimistic locking

There's a third race condition left—the last of the three that kept appearing throughout the lecture—with the particularity that it's solved with the mechanism we just built, with no new pieces.

Let's start with the trace. Client 1 tries to get a key and gets a miss. It goes to the database, does its read and reads, say, `V1`. With that it goes back to memcache and does its `set(k, V1)`. Nothing unusual: an ordinary read.

The point is in the gap between the read to the database and the set to the cache. In the drawing you can barely see it, but it's real, and that's where we're going to get into trouble. A read on its own never breaks; but it can combine with a write, and that's where it gets complicated.

Suppose client 2 shows up right in that gap. It does a write: it puts `k = V2` in the database and then the `delete(k)` that accompanies every write. All correct. But client 1 got slow for some reason, and its `set` with `V1` lands after the delete and ends up prevailing.

What should have happened is easy to lose sight of. After that delete you'd expect client 1 to do its `get`, miss, read the updated value and only then do the `set`. That's the sound order. But any delay at all is enough for an old set to arrive late.

And the result is the worst of all: `V2` in the database and `V1` in the cache. If the key has no TTL, `V1` stays forever, and no hit on it is ever going to read the updated value.

This isn't peculiar to this design: it can happen with any cache, or in any situation with the same data stored in two places. Other caches offer tools for this case. Redis, for example, implements optimistic locking with `WATCH`: if the watched key changes before the `EXEC`, the transaction is aborted.

What we do know is what Facebook did, and here's the twist: it ends up being a kind of optimistic locking, and nothing had to be built, because the mechanism was already there. The miss returns a lease, as we just saw; it was designed for the thundering herd, but the fact is that it returns one.

The missing piece is in the delete. In the internal table—key, value, lease—with client 1's miss the key and the lease were loaded, with the value empty. When client 2's delete arrives, memcache—and this is the fundamental part—deletes the entire entry: key, value and lease, all together, same as before.

The consequence is direct. Client 1's `set` fails, because it sends `V1` with a lease that no longer exists in the table. And preventing that set is enough: later another client will come along, read from the database, get a new lease and leave the correct value.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/lease-como-optimistic-locking.svg' | relative_url }}" alt="The set with a lease that a delete already removed">
  <figcaption>
    <span class="figura-label">Figure</span>
    the lease as optimistic locking: C2's delete removes the row with the lease included, so when C1's set arrives, with the old V1 and L1, memcache rejects it
    <span class="figura-ref">notes p. 8 / whiteboard p. 8</span>
  </figcaption>
</figure>

Checking that lease is practically the same thing we saw with ZooKeeper in Lecture 7. We try to set a value and check, along the way, that nothing has changed in the meantime; the lease plays the role of the version in optimistic locking. When it doesn't find it, the operation throws a concurrency error, which is exactly what we wanted: the threads interleaved badly, and the system notices.

memcached offers operations of this kind, called CAS, for *check-and-set*: `gets` returns the value along with a version identifier, and `cas` only writes if that identifier hasn't changed; if it has, it gives an error. Facebook's lease plays the same role as that identifier.

This race condition is rarely seen, and the TTL explains why. It's a variation of a problem that can occur with any cache, and it normally goes unnoticed: the cache usually has a TTL, and it isn't usually critical for the value to be updated instantly. The TTL deletes the entry and the problem fixes itself. But if you're not careful, it can happen anyway.

There's one point left, and that's where the mechanism is finally understood. If the set against an absent key gives an error, shouldn't the happy path give an error too? After all, the client that did the get didn't find the key either. The answer is that, since it isn't there, the get initializes it: it leaves the key and the lease in place. Let's imagine the concurrent write doesn't exist. The happy path is: the client goes to the database, reads the value and sends key, value and lease; and that lease matches the one memcache returned to it. The check is twofold: is the key there? Yes, it was initialized with the miss. Is the lease there and is it the same? Yes. Both things match, and only then does it put the value. The problem appeared when the entry wasn't there because a delete had been done before.

The lease expires too. When the key is added it's given a short TTL, a few seconds, so the key doesn't stay blocked indefinitely. If the client gets the lease and fails, after those seconds it expires and memcache accepts another client.

And there's another case that's solved the same way. If a client gets a lease, gets stuck, another one meanwhile gets a new lease, and then the first tries to update with the old lease, memcache sees it doesn't match and rejects it. Optimistic locking again, the same check doing the same job.

Seen from a distance, all this reveals the underlying problem. What Facebook had on its hands was scaling memcache, and the paper tells it in considerably more detail than we gave it here. But the shape of the problem is already complete in what we went through: as they scaled the cache, the pieces kept getting out of sync on them, and each additional system they built—mcsqueal connected to the log, the marker that blocks the local read, the lease that arbitrates among a thousand frontends—is nothing more than another way of getting them back in sync.
