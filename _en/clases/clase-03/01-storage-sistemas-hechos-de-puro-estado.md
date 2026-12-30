---
title: "1. Storage systems"
parent: "Lecture 3 — Replication and sharding"
nav_order: 1
traducido_de: 0e7ae44
---

# 1. Storage systems

Storage is the broad term we're going to use for file systems and databases, and it's ground we're already familiar with even if we don't call it that: the Unix file system is storage, and so is Postgres. Unlike the topic of last lecture, which belongs to computation—running a big computation and splitting it up—storage systems are considerably more complex: you can devote a whole course to them and still leave topics untouched. We're going to devote several lectures to them.

The opening question is why we would want to build a distributed storage system. There are many possible goals, but two of them account for most of the motivation: scalability and fault tolerance. And they do because a local storage system is always going to be simpler; in general, any system on a single machine is. So every time we ask ourselves why we build something distributed, the answer is almost always going to fall into those two categories. Sometimes geographic distribution comes into it, but underneath it's wanting scalability—horizontal in particular: adding more machines and having the power grow—and fault tolerance.

That second motivation splits in two, because in storage there are two distinct dangers we want to tolerate. One, more than fault tolerance proper, is high availability: that the system is always available, that it isn't interrupted, or that if it is interrupted it restores itself automatically. The other is specific to storage and is perhaps the most important: that no data is lost. That's exactly what can happen with an individual machine whose disk breaks. A distributed system promises to be much more tolerant of data loss.

It's worth looking back, because we've already seen a system that pursued these same goals: MapReduce. It isn't storage—it's computation—but it was also after fault tolerance and, mainly, scalability. What was its strategy? To interpret the problem as something that can be partitioned into many small parts and to send each one to a different CPU. It's divide and conquer, but with a difference in purpose worth pointing out: in the first courses of the degree we divide to simplify the algorithm, as in quicksort. Here we divide explicitly so we can parallelize.

Let's think about the canonical example: indexing the web. We have a giant file system with an enormous number of pages and we have to index them all. We partition it, each machine gets a tenth of the problem, and we run the ten parts in parallel. That gives us horizontal scalability: if the input grows, we add more machines and it's solved. And a variation of that partitioning exists for storage systems too.

Fault tolerance in computation systems was also simple. What was the secret so that, if one of the parts fails, you wouldn't have to start everything over? The first half of the answer is that the failure is partial: what failed is only that part. The second half is simpler still: we retry. That alone got us fault tolerance, ignoring the fact that if the coordinator failed everything failed, and some mechanism had to be devised to cover that case.

But one detail is worth underlining: that wasn't automatic. Whoever submitted the job, when designing the map and the reduce, had to keep in mind that both the mappers and the reducers might end up running several times. Hence the requirement that those computations be deterministic, and to be deterministic they couldn't depend on any state: with only the input and the algorithm, the output always had to be the same. In other words, they had to be stateless. And that isn't automatic: if you don't pay attention, each computation might ask for the time and, depending on it, do one thing or another, and that's the end of determinism. Many of the systems we're going to see, when the problem is computing in parallel, are solved this way: by making each partition deterministic and retrying when something fails. It was an effective resource, and it was enough for us.

In a storage system we won't be able to turn to strategies of this kind. A storage system exists because it has state: in the same way that mappers and reducers are stateless, storage systems are pure state. In fact they embody, if we remember the first lecture, one of those basic abstractions: memory inside a distributed system. A file system is an abstraction of memory; so is a database. And all the problems that come from here on arise from that.

That's why every time a distributed system is built the same scene shows up again. The example from the first lecture was a web server that stores data in a database: if we wanted to scale it, we put in many servers, a load balancer in front, and the database on the other side.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/web-servers-y-base-de-datos.svg' | relative_url }}" alt="Web servers behind a load balancer and a database">
  <figcaption>
    <span class="figura-label">Figure</span>
    storage and compute: several web servers behind a load balancer, all connected to a single database
    <span class="figura-ref">whiteboard p. 1</span>
  </figcaption>
</figure>

That first part is very simple: the web servers solve the computation problem, serve the data and implement the connections with the client. But they all had to connect to a database, and there, splitting it into parts was anything but trivial. In fact, when we say "DB" today we rarely mean a PC-like machine with a database inside it: that's usually a system, in the precise sense of that abstraction we already defined, a box containing numerous mechanisms to be fault tolerant and scalable.

And in general that part gets delegated to Amazon or Google, precisely because it's the hard part. You write your server in Node or in Java, partition it, ask for five replicas, get overloaded and ask for ten; but the database is always a more hidden piece.

We're going to spend many lectures seeing how that gets solved, and it should be evident why it takes so much: because it isn't simply a matter of replicating it. If we sometimes store a piece of data in one database and sometimes in another, how do we later find out which one each thing is in?

There are two main techniques for achieving all this, both in databases and in file systems. One is partitioning, with some variation with respect to MapReduce, also called sharding; the other is replication. They're different things, but they usually appear combined. We're going to see three or four examples of how different systems partition data and replicate it to achieve scaling and fault tolerance.

---
