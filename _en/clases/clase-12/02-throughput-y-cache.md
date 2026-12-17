---
title: "2. Throughput and caching"
parent: "Lecture 12 — Cache consistency"
nav_order: 2
traducido_de: e7eb873
---

# 2. Throughput and caching
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Parallelism and query time

Let's go back to the web system from the beginning, the one with the load balancer and the stateless servers in front of the database. With Little's law we can look at it another way: just as we decomposed the hospital, here we can see it as three systems in series: the entry layer, the layer of stateless web servers and the database. And the same thing happens as in the hospital: if the whole is steady, the same λ goes through all three. It's not a condition you have to impose, it follows on its own from nothing piling up. With one clarification: a web request usually makes several queries, and if it makes `k`, the database sees `k·λ`; to simplify, we're going to assume one query per request.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/web-como-tres-sistemas.svg' | relative_url }}" alt="The web system as three systems in series">
  <figcaption>
    <span class="figura-label">Figure</span>
    the web system as three systems in series, S1, S2 and S3: the load balancer, the stateless servers and the database, with the same λ going through them
    <span class="figura-ref">notes p. 3 / whiteboard p. 4</span>
  </figcaption>
</figure>

Seen this way, it's clearer what we were doing when we added servers in parallel: we were increasing the capacity of the middle layer by raising the parallelism. That parallelism is the number of clients that can be served simultaneously, which is the ceiling on the law's `L`.

Something similar happens with the database, and you see it by zooming in. Inside there's usually a connection pool, a maximum number of connections; the parameter is typically called `max_connections`. That number is the database's parallelism.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/pool-de-conexiones.svg' | relative_url }}" alt="The database with its connection pool">
  <figcaption>
    <span class="figura-label">Figure</span>
    the database's connection pool: its size, max_connections, is the parallelism, the maximum L; the busy connections serve queries and the rest wait, free
    <span class="figura-ref">notes p. 4 / whiteboard p. 4</span>
  </figcaption>
</figure>

Looking at the law with this in mind, each quantity has its own name in the industry. The arrival rate, of the database and of the system in general, is called throughput, a standard term in monitoring: as long as the system isn't saturated, the requests per second that reach it are its throughput. `L` is the requests in flight, and its maximum is the parallelism: depending on what we're looking at, the number of threads or of simultaneous connections. And `W` is the average time per query.

Put that way, what we'd been looking for shows up. The parallelism is typically fixed, because it's a parameter: the maximum number of connections, or the size of the thread pool. The query time isn't fixed, nor do we fully control it, but it has an average, a typical duration. If we know the maximum parallelism and how long a query takes when it doesn't wait for anyone—the service time, `S`—we have a maximum throughput, `parallelism / S`: the number that tells us how much the system can handle. It's better to use `S` and not the `W` measured in production, because `W` includes the wait in the queue and grows precisely when the system approaches saturation.

And that's where the asymmetry we anticipated becomes important. λ is what we don't control: it's the demand, what we design the system for. If we want the system to handle a larger λ, the law leaves us exactly two paths: increase the maximum `L`, add more parallelism, or lower the time each request asks of the resource. That time is the demand, `D = V · S`: the service time of one visit times the number of visits `V` each request makes—the `k` from before. With one query per request, `D` is simply `S`. Solving, the maximum throughput is `L_max / D`, and the logic confirms it: more parallelism, more maximum throughput; less demand per request, too. Those are the only two knobs there are, and the second can be turned in two ways: speeding up the query, which is lowering `S`, or having fewer requests reach the resource, which is lowering `V`.

When problems come up in production and a spike of clients appears, what happened is that λ went up enormously. The usual reaction, often a hasty one, is to add more servers. In other words, we already knew the formula intuitively; what we're adding is the mathematical basis that explains why it works. More parallelism, better.

With the database it's harder, because it's not easy to add more databases. At most, more replicas; but if writes go up the situation gets complicated, because you can only read from the replica. The other option is to stop the database and raise its maximum number of connections, but in practice that doesn't work very well either: databases don't do well with a very large number of connections. Each connection consumes memory—in Postgres, an entire process—and past a certain point the connections compete for the same locks and the same CPU, and the throughput goes down instead of up.

Faced with a spike, the usual response will still be to increase the parallelism. But when you design the system from the start—and that's exactly the problem Facebook had—the way out is different. What they tried to do wasn't to have an enormous amount of parallelism, although the system ends up having it, but to take work away from the database, turning the second knob on the `V` side: so that most requests don't even reach it. It may seem surprising, but that's what brings us to the topic of this lecture: caches. A cache serves, ultimately, to keep a repeated query from going back to the database, more than to increase speed.

## The effect of the cache on throughput

The tool is the cache. The idea shouldn't be new: in the processor courses a cache came up with the same idea of keeping close by what gets used often, although ours works differently, as we'll see right away.

We set up a separate system. The classic is memcached, an old system; today the most-mentioned alternative is Redis. The way memcached works is simple: in essence, an in-memory hashmap. In its favor, it's very fast; against it, it's not very versatile. The operations we care about are three: a `get` of a key, a `set`—or `store`—of a key and a value, and a `delete` of a key, which in the next section is going to be the central piece of invalidation. memcached has a few more, like `add`, `cas` or `incr`, but not much more than that; Redis, on the other hand, goes well beyond a hashmap: it has lists, sets, sorted sets, pub/sub and optional persistence.

With a model this simple, times stay on the order of a millisecond at most, counting the network, because memcache typically goes on another machine: there's a separate cluster dedicated to the memcaches. You can also put it on the same machines that serve the requests, but that doesn't make as much sense compared to what we're going to see Facebook did.

The cache doesn't displace anyone: the source of truth is still the database. The typical technique for combining the two pieces is called look-aside cache, and it has four steps. The request reaches the app, which first checks whether what it needs is in memcache. If it is, it returns it from there: a hit. If not, it goes to the database, runs the plain ordinary query, stores the result in the cache and only then returns. The next time the same request comes along, it'll find it in the cache. It resembles processor caches, but only in the idea: the processor's is managed by the hardware, which fills it on its own on a miss and keeps it coherent across cores; the look-aside one is managed by the application by hand, and nobody guarantees that what's in the cache matches the database. That's precisely the problem for the rest of the lecture.

The two cases are easier to see in a timing diagram, a convention we're going to use several times in this lecture. Each participant—the app, memcache, the database—has its vertical dashed line, and time runs downward. Messages are arrows that slope down a bit, because they take time to arrive: solid if they're a request, dashed if they're a response. On a hit, the database doesn't even find out:

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/look-aside-hit.svg' | relative_url }}" alt="The look-aside hit as a timing diagram">
  <figcaption>
    <span class="figura-label">Figure</span>
    the look-aside hit: the app finds the value in memcache and the database doesn't even find out
    <span class="figura-ref">notes p. 4 / whiteboard p. 4</span>
  </figcaption>
</figure>

On a miss, on the other hand, the app takes the long way, and the last step is the one that leaves the value for next time:

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/look-aside-miss.svg' | relative_url }}" alt="The look-aside miss as a timing diagram">
  <figcaption>
    <span class="figura-label">Figure</span>
    the look-aside miss: memcache doesn't have the key, the app runs the query against the database and stores the value with set(k, v) for next time
    <span class="figura-ref">notes p. 4 / whiteboard p. 4</span>
  </figcaption>
</figure>

Now the calculation, which gives meaning to the whole detour through queueing theory. Let's assume a hit ratio of 98%. It seems like a lot, but in well-designed systems, with temporal locality of the keys, it's not unusual: it's the number you aim for. Let's assume Redis responds in 1 millisecond and Postgres in 10, to make up a number; sometimes it takes longer. And let's assume the database has `max_connections = 100`.

Without a cache, the database handles at most `100 / 10 ms = 10,000` queries per second, and with one query per request that's the ceiling for the whole system: however many web servers we put in front, it won't go past that. The cache doesn't change that database ceiling, because its 100 connections still take 10 milliseconds per query. What changes is how many requests make it to it. With a hit ratio of 98%, only 2% go through the database—`V` drops from 1 to 0.02—so those same 10,000 queries per second are enough for `10,000 / 0.02 = 500,000` requests per second: 50× more capacity. In general, if `h` is the hit ratio, the database handles `1/(1 − h)` times more traffic. The speed of the cache doesn't appear in the calculation; what matters is how much it filters. With 90% we gain 10×, with 98% we gain 50× and with 99% we gain 100×: going from 98 to 99 doubles the capacity, and that's why every point of hit ratio is fought over.

The weighted average of the times also says something, but about another resource. In look-aside a miss costs the cache plus the database, 11 milliseconds, so a request takes on average, seen from the app, `0.98 × 1 ms + 0.02 × 11 ms = 1.2 ms`. If what's limiting is the web layer, because each thread stays blocked waiting for the response, Little's law with the same `L` of threads gives about 8× more capacity for that layer. But that's the layer that scales easily, by adding servers; the one that motivated the cache is the database, and there the gain is 50×.

Once the database stops being the limit, someone else sets the ceiling: the cache itself, or the web layer. The difference is that the cache does scale easily, because the keys are spread across many servers; we'll come back to that later.

{: .nota }
> The per-resource calculation is what the performance literature calls the bottleneck law: for each resource, the system's throughput is bounded by `N/D`, with `N` its parallelism and `D = V · S` the demand each request places on it; the resource with the smallest ratio is the bottleneck (Harchol-Balter, *Performance Modeling and Design of Computer Systems*, 2013; Lazowska et al., *Quantitative System Performance*, 1984). With the cache, the database's `V` is `1 − h`, and that's where the `1/(1 − h)` comes from. A weighted average of the times doesn't work for this calculation, because it puts two different resources into a single `L`, when a hit doesn't take up any database connection.

That result is almost always misread. We don't add the cache so the query is faster: we add it because we got fifty times more capacity with the same database. Why do we add caches? It's not the answer you'd give at first: it's not to improve the user experience.

The justification comes from a field outside the course. In UX there are some classic thresholds: below about 100 milliseconds the response is perceived as instantaneous, up to a second the delay is noticeable but doesn't break the thread of what you're doing, and past ten seconds attention is lost (Nielsen, *Usability Engineering*, 1993). There's another number that gets cited a lot, the Doherty threshold (Doherty and Thadani, *The Economic Value of Rapid Response Time*, IBM, 1982): when the system responds in under about 400 milliseconds, user productivity goes up markedly. By that yardstick, bringing a query down from 100 milliseconds to 10 wouldn't be justified by the user, who doesn't notice the difference. What we're really doing is establishing the conditions that make it possible to handle much more traffic with the same database.

With one nuance: a page doesn't make one query but many—in the Facebook paper, loading a popular page fetches on average 521 items from memcache—partly one after another, so the milliseconds saved per read add up, and the page's delay is dominated by the slowest read. The user experience isn't the main reason, but it's not irrelevant either.

This whole journey can be summed up in one line. Caches: goal, to increase the system's capacity, understood as the maximum throughput. Put another way, how many requests per second we can handle.

And the calculation shows that protecting the database, which is sometimes given as a second reason, is really the same one. A hit ratio of 98% doesn't just mean that this 98% of requests is faster, but that it's 98% that avoided going to the database, and that's where the whole capacity gain comes from: we can have a smaller database that doesn't get saturated. And there's one more effect. An unloaded database works far from saturation, where the wait in the queue shoots up, so the misses also get answered faster.

None of this is as obvious as it seems once it's been said. The idea doesn't come up intuitively: the usual tendency, when traffic goes up, is to add parallelism; if there are ten machines, go to twenty. Thinking about what can be cached so that most requests don't reach the database takes a back seat. Partly that's because it's harder: it's a design issue. Adding machines is almost automatic: you just change a parameter in the cloud provider. Caches have to be thought through: what the key is, adding a new component to the system. That's why it gets put off, and yet it's fundamental for scaling throughput.

With that we've reached where we needed to get in this first half. Caches aren't for making things run faster, they're for giving the system more capacity, and that's what Facebook wanted. That it's perceived as faster is a desirable side effect, but a side one. Working in a few milliseconds, with the internet in the middle slowing everything down, you'd think a cache isn't justified; it is justified, and the justification comes from queueing theory and from that formula with exactly two knobs, of which the cache turns the second without touching the database: it doesn't make its queries faster, it makes far fewer of them reach it. What follows are the subtleties that complicate the matter, which are quite a few and take up the rest of the lecture.

---
