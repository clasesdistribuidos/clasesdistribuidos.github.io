---
title: "4. Gossip and membership"
parent: "Lecture 9 — Dynamo II and DynamoDB"
nav_order: 4
traducido_de: 9fc3b23
---

# 4. Gossip and membership
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Ring membership

The last topic of the paper is one of the most interesting, even though it isn't used that much today: gossip. It solves something we'd been dodging. We always talked about the ring with its virtual nodes, and about how you walk it to find the replicas of a key; but so far we haven't explained how each node gets to know the others, or how it knows what position each one occupies on the ring.

And that's the crux, because the mechanism assumes exactly that: that every node knows the whole ring and where each one is. Based on that they send writes to their neighbors and know what the preference list of each key is. All of Dynamo rests on that assumption, which we never justified. The problem has a name of its own: *group membership*, finding out who the members of the group are.

## Alternative 1: configuration service

We've already seen the first alternative a couple of times in the course: apart from the ring, a configuration service, a *config service*. Everyone sends it their data and everyone queries it. Traffic goes in both directions, and that's why a single place is enough: each node publishes there what it knows about itself and reads what it needs about the others.

What could that config service be? ZooKeeper, which we already know. In some cases, a traditional database. Or even an ordinary host, a machine with a hard disk. The last two have problems. If that host breaks, the information about the thousands of nodes is lost, so it's not a good idea. The database improves things a bit, though not that much: if it were DynamoDB we'd have a chicken-and-egg problem, and if it were relational it would still be a point of failure.

ZooKeeper would be the best of the three. Or, if we were Google, Chubby, the other paper we didn't see, which solved similar things. The historical order is the reverse of what you'd guess from their fame: Chubby is from 2006 and ZooKeeper from 2008, so ZooKeeper is the open version of Chubby, and not the other way around. Neither of the two is meant to hold an entire database, but both handle this kind of configuration information perfectly well, with high availability. That way each node would find out its place on the ring and group membership would be solved.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/servicio-de-configuracion.svg' | relative_url }}" alt="Five nodes around the configuration service">
  <figcaption>
    <span class="figura-label">Figure</span>
    alternative 1, the configuration service: every node publishes its data there and queries it to find out who the others are; it can be ZooKeeper or Chubby, and, with more problems, a database or a host
    <span class="figura-ref">notes p. 3 / whiteboard p. 3</span>
  </figcaption>
</figure>

## Alternative 2: gossip

There's another way, more elegant and easy to understand: the fully distributed version, where the nodes communicate with each other without any intermediate service.

In its basic version, the servers report to all their peers. That requires knowing where the peers are, but let's set that aside for a second: the mechanism would be similar to a heartbeat. Once they all know each other, they report to each other and that's how failures are detected.

Starting from that you can do something more interesting. Instead of saying "I'm still alive, I'm here," say "I'm still alive, and this is my view of the whole world." They all collaboratively pass along, like a rumor, the global state of things. That's where the algorithm's name comes from.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/gossip-entre-pares.svg' | relative_url }}" alt="Three rounds of gossip among five nodes">
  <figcaption>
    <span class="figura-label">Figure</span>
    alternative 2, gossip: in each round the nodes exchange their state in pairs, not all with all, and the ones that already know, in green, go from two to four and to all of them in three rounds
    <span class="figura-ref">notes p. 3</span>
  </figcaption>
</figure>

What concretely would that global state be? For example, the host and its IP: one row per node with its name and its address. That table doesn't exist in any centralized database: each node has its own copy, as up to date as the last exchange allowed, and they all pass it along until everyone knows it.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/tabla-host-ip.svg' | relative_url }}" alt="The host and IP table that gets gossiped">
  <figcaption>
    <span class="figura-label">Figure</span>
    the state table that gets gossiped: the host and the IP of each node in the cluster, one row per node
    <span class="figura-ref">whiteboard p. 3</span>
  </figcaption>
</figure>

The algorithm has three steps and runs every T seconds. First, pick a random peer among the ones you know—and knowing just one, it eventually works. Second, exchange state with that peer. Third, and here's the crux: the peer doesn't send only its own state, but everything it knows about the cluster, and that has to be combined (merged) with your own: `merge(peer_state, own_state)`. The merge depends on what the state is; if it's a table, the values are simply concatenated. And that repeats constantly.

The important part is this last one: the information my peer sent me, when I send it to someone else, travels together with mine.

## Epidemic propagation

There are two ways to see why it works. One is the rumor that spreads by word of mouth, which is where the name comes from (*gossip* is chitchat about other people). The other, more precise, is that the algorithm is inspired by how epidemics spread, and that's the one that's going to give us the number.

I have a piece of data and I send it to someone at random. That one sends it to another, and that one to yet another. Then everyone sends it to everyone, and it reaches some of them from two different places. In very little time, everyone has found out. It's the same behavior as an epidemic, but with information instead of a virus. I send it to one, then the two of us send it to four, and so it grows exponentially.

During the COVID pandemic there was a lot of talk in the media about "exponential" growth; for anyone who studied calculus, the concept is familiar. It's exactly the same idea, used to spread information over networks. Internet routers also pass information along this way: BGP, the routing protocol between the autonomous systems of the internet, works as a kind of distributed gossip. Each autonomous system announces to its neighbors the routes it knows, they re-announce them to theirs, and a new route ends up spreading across the entire internet without anyone having the complete table beforehand. The difference with Dynamo is that BGP sessions aren't chosen at random: each one always talks to the neighbors it has configured. We're not going to develop it because it's beyond the scope of the lecture, but that's the underlying idea.

{: .nota }
> The protocol is BGP, Border Gateway Protocol, specified in RFC 4271.

What's missing is the quantitative part, which is the one that's convincing. The original paper—from 1987—proved that convergence is of logarithmic order in n, the number of nodes. The logarithm is base two, though the base doesn't matter much. That order measures the number of exchange rounds: one sends to one, and that's a round; those two send to two others, and that's another. With 1024 nodes, only 10 rounds are enough for the system to stabilize and for everyone to know everything. The 10 isn't an estimate: it's exactly the base-two logarithm of 1024, because 2¹⁰ is 1024. And if T is one second—the Dynamo paper uses one second—1024 nodes know the state of the entire cluster in 10 seconds. The powerful thing is the shape of the curve: doubling the cluster doesn't double the time, it adds one round. With 2048 nodes it's 11 seconds, and to get to 20 seconds you'd need a million nodes.

## Push, pull and push-pull

The step of exchanging state with the peer admits variants. With a node A and its peer, one way is *push*: A sends its data to the other without it having asked for it. Another is *pull*: A sends the peer a request and the peer sends it its state. And the typical one is to exchange: A sends its state and the peer replies with its own. It's faster, because in a single round trip both have already exchanged all their information.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/push-pull.svg' | relative_url }}" alt="Push, pull and push-pull between A and a peer">
  <figcaption>
    <span class="figura-label">Figure</span>
    the three exchange styles: in push, A sends its state to the peer; in pull, A sends a request and the peer replies with its own; in push-pull, A sends its own and the peer replies with its own, and in a single round trip both end up with everything
    <span class="figura-ref">notes p. 4 / whiteboard p. 4</span>
  </figcaption>
</figure>

Gossip is an interesting and easy-to-understand algorithm, and we're not going to go any deeper.

## Gossip in Dynamo and adding nodes

In Dynamo, specifically, what gets gossiped is the members of the cluster and the tokens of each one on the ring; the paper sometimes calls them tokens and sometimes virtual nodes, but they're the same thing. It's information that changes little: nodes aren't added and removed thousands of times per second; rather, the set stays stable for long periods and every now and then one fails.

There's an interesting detail that crowns everything we saw today. If a new node appears, there will be a transition period in which some nodes already know it and others don't yet. Does the system break if, within the same preference list, some nodes think that node has to be there and others don't know about it?

No, and that's exactly where everything before comes into play. The propagation time is absorbed by the mechanisms we just saw: a partially known new node is like a temporary failure, of the kind we already know how to handle. Once gossip finishes propagating, hinted handoff and Merkle trees make everything get restored and the system return to a consistent state.

## Dynamo today

What's left of all this are concrete systems you can go and look at, because several major companies took the 2007 Dynamo paper and implemented it: LinkedIn, Facebook and others. Facebook's is almost certainly the most famous: Cassandra. It took the ring and consistent hashing model from Dynamo and combined it with the data model of another Google paper, BigTable. Riak was another, even more faithful to Dynamo than Cassandra.

All of this is still in use. Cassandra, as far as anyone knows, still uses gossip for the nodes to communicate with each other.

---
