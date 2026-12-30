---
title: "3. Look-aside cache"
parent: "Lecture 12 — Cache consistency"
nav_order: 3
traducido_de: 44dce1f
---

# 3. Look-aside cache
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Types of cache and Facebook's architecture

There's a prior distinction that puts everything in order: there are two types of cache, and one is much more common in real systems.

The first is the one we've been using without naming it. It's called look-aside, looking off to the side, and the name describes the drawing: the application, memcache and the database, with the application connected separately to each of the other two. We already know the flow: first the cache, and if it's not there, the database, and the cache gets updated.

The second resembles the one in processors, and anyone who has seen CPU caches is going to recognize it. It's called look-through, looking through. The application connects only to the cache, and the cache to the database: the database is always accessed through the cache. That box in the middle can't be labeled memcached, because memcached doesn't work that way: what goes there is a generic cache, a piece you have to build for the case at hand.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/look-aside-y-look-through.svg' | relative_url }}" alt="Look-aside and look-through">
  <figcaption>
    <span class="figura-label">Figure</span>
    the two types of cache: in look-aside the app talks separately to the cache and to the database; in look-through it talks only to the cache, which is the one that goes to the database
    <span class="figura-ref">notes p. 5 / whiteboard p. 5</span>
  </figcaption>
</figure>

That second form requires a lot more thought, and you see it when you ask what the box in the middle has to know how to do. It has to have business logic, because it does a translation. The application sends it the typical operations of a cache, a `get` of a key and nothing more. If it doesn't have the key, the cache has to know how to build the query, go to the database, get the data, store it and return it to the client.

In the same timing diagram we used for look-aside, with one line per component and time running downward, the look-through miss changes owner: the app sends a single `get`, and it's the cache that goes out to fetch the value.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/look-through-miss.svg' | relative_url }}" alt="The look-through miss as a timing diagram">
  <figcaption>
    <span class="figura-label">Figure</span>
    the look-through miss: the app sends a single get, and it's the cache that builds the query, goes to the database and returns the value
    <span class="figura-ref">added to the notes; not on the whiteboard</span>
  </figcaption>
</figure>

In exchange there's a real advantage, which anticipates a good part of what follows: look-through keeps inside that layer the consistency problems we're going to stumble on. In look-aside there's data on one side and on the other, with the database as the source of truth, and those two sets are going to get out of sync: that's where the race conditions come from. Look-through hides that issue in the intermediate layer.

And yet that design is almost never implemented. It's much harder, because it requires building an entire cache system. It's easier to take Redis or memcached, already built, and set up look-aside around them. And look-aside is exactly what Facebook used in the paper that occupies us from here on: *Scaling Memcache at Facebook*, by Nishtala et al., NSDI 2013.

The complete system starts with a question of geography: Facebook was in many separate regions, in different places in the world or in the United States, with entire data centers that had replicas of everything.

That dispersion isn't exclusive to Facebook: any service at global scale spreads its data centers across regions. A request goes to the closest data center, and if one goes down the others keep working. The typical redundancy, so desirable.

Within each region there are three layers. At the top, the frontend servers, a stateless layer: the same Apache or nginx from the beginning. In the middle, a sharded memcache cluster: not everything is stored in every memcache; instead the information is distributed among them, similar to how data was distributed in MapReduce. At the bottom, the database, with two overlapping properties. It's partitioned: different users live in different databases, although the paper doesn't specify the criterion; it's reasonable to imagine it's by user. And those databases are replicated to the other region.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/arquitectura-de-facebook.svg' | relative_url }}" alt="Facebook's primary and secondary regions">
  <figcaption>
    <span class="figura-label">Figure</span>
    Facebook's architecture: two regions with stateless frontends, sharded memcaches and partitioned databases; a write that reaches the secondary travels to the primary's database, and replication brings it back to the secondary's database
    <span class="figura-ref">notes p. 5 / whiteboard p. 5 / figure 2 of the paper</span>
  </figcaption>
</figure>

Replication is primary/secondary: writes go to the master, and the secondaries serve only reads. That fits the load profile: Facebook, like almost all these social networks, has far more reads than writes. Everything is optimized for a lot of read throughput, not so much write throughput.

What happens when the write reaches the wrong region? According to the paper, if someone sends a write in a secondary region, it reaches the web server, and the web server sends it to the database in the other region: a cross-region write. Eventually, through replication, the data also reaches the local databases. What you can't do, because of how primary/secondary works, is go directly to the local replica, which is read-only.

That first issue is already enough to see that this isn't simple: between regions there are many pieces to synchronize. It's best to focus first on a single region, and leave for later how caches are synchronized across regions.

## Read, write and invalidation

Within a region, the question is how a read works. Let's write the look-aside algorithm just as it is, because all the problems in the rest of the lecture come out of those few lines. We want to do a `read` of key `k`. The key can represent any data: what gets stored under it is defined by Facebook's logic—a user, the address of the profile picture, whatever. All that matters is that there's a key and a value. First we try to get the value from the cache with a `get(k)` to memcache. If it comes back null, we go to the database: a fetch that in practice will be a `select`, or whatever is appropriate. With the value in hand we store it in the cache with a `set(k, v)`, and only then do we return it. It's the same thing we described in words, an algorithm you'll have seen in several courses.

```
read(k):
    v = get(k)              # memcache
    if v is null:
        v = fetch_db(k)     # database
        set(k, v)           # memcache
    return v

write(k, v):
    write_db(k, v)          # database
    delete(k)               # memcache: invalidation
```

{: .fs-2 .text-grey-dk-000 }
Look-aside cache: the read fills the cache when the key isn't there, and the write goes to the database and invalidates the key.

Each line talks to a different component, and that's where the substance is: the `get` and the `set` go to memcache; the fetch in the middle goes to the database. Those are the two components that are going to interact, and they're going to cause problems very soon, because they get out of sync as soon as there are several users doing the same thing at the same time.

The write is still missing. A `write` of `k` and `v` has two steps, in this order: first it writes the value to the database, and then it does a `delete(k)` on the cache. That second line literally deletes the value, but conceptually it's an invalidation: we're not throwing away a piece of data, we're declaring that what's stored is no longer valid.

There's a shortcut that's always taken with these caches, and it's worth getting it out of the way. Memcache, Redis and the like usually have a *time to live*: after 60 seconds, or half an hour, depending on the configuration, the cache deletes the value for being old. We're hardly going to talk about that mechanism, because you can assume it can always happen. If the value deletes itself, the next read doesn't find it and goes the long way.

The interesting part is how to make an invalidation happen quickly. For that you have to do what the algorithm says: after writing to the database, the source of truth, delete the value from the cache, so the next one to look for it goes the full way and right away the value is back, updated.

Even so, it's eventual consistency. Between writing to the database and deleting from the cache, someone can read the old value. And that's fine: look-aside caches inevitably put us in eventual consistency. What we don't want is a half-hour eventual consistency.

It's a distinction that gets overlooked remarkably often. A common mistake is to add a cache without thinking about how it gets invalidated, trusting the TTL to delete it on its own after half an hour. During that half hour the system can return incorrect data. Lowering the TTL to one second doesn't solve it either: at one second it stops being useful as a cache; the hit ratio collapses and all requests go back to hitting the database. The best thing is to have a TTL, just in case, because it usually restores the system when some strange bug causes something not to get deleted. But invalidations have to be thought through, and they're the hard part, because that's where race conditions begin.

Why did we put a `delete` in the write and not the new value directly? If we write `V2` to the database and the cache had `V1`, we could do a `set(k, V2)` and leave the cache up to date, without forcing the next reader to go to the database. That brings problems, and it's the first concurrency issue we run into: the first race condition of the lecture.

Two clients and the badly programmed version of the frontend, the one that does `set` instead of `delete`, are enough. Client 1 writes `X = 1` to the database. Client 2, with the same algorithm, writes `X = 2` to the database and does its `set(X, 2)` on the cache. And then client 1 arrives, late with its second step, and overwrites it with `set(X, 1)`. In the end, in the database `X` is 2, which was written second, and in memcache it's 1. A significant inconsistency: with a TTL, memcache eventually cleans itself up, but it can take half an hour to clean up that `X = 1`.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/race-condition-set.svg' | relative_url }}" alt="Race condition between two sets to the cache">
  <figcaption>
    <span class="figura-label">Figure</span>
    the first race condition, with set instead of delete: C1's set(x, 1) arrives after C2's, and memcache is left with 1 while the database has 2
    <span class="figura-ref">notes p. 6 / whiteboard p. 9</span>
  </figcaption>
</figure>

If instead we put `delete(X)` and `delete(X)`, nothing happens. As the paper says, `delete` is idempotent: the order doesn't matter. It gets deleted twice, and the second time there's probably nothing left to delete. Afterward, the first one to read finds the cache empty, goes to the database, reads the updated value—the 2—and only then sets it. Later we're going to see that reads can also produce a race condition, but at least here the values don't end up backwards.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/race-condition-delete.svg' | relative_url }}" alt="The same trace with delete instead of set">
  <figcaption>
    <span class="figura-label">Figure</span>
    the same trace with delete: deleting is idempotent, so the order in which the deletes arrive doesn't matter, and the next one to read brings the 2 from the database
    <span class="figura-ref">notes p. 6 / whiteboard p. 9</span>
  </figcaption>
</figure>

The root of all evil is that this ends up being a small distributed transaction: writing something to one database and then to another, which is memcache, which, even though it's in memory and not persistent, is still a data store. And things can fail in the middle. It can get written to the database and memcache can fail and then come back: the data stayed in the database but not in the cache. That's not so terrible, because the next read isn't going to find it in memcache, it'll go to the database and update it. The other way around there can be problems: if memcache is updated first and then the database, and it doesn't stick in the database, the problem is much more serious.

---
