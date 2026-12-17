---
title: "5. Integration with MapReduce"
parent: "Lecture 4 — Google File System"
nav_order: 5
traducido_de: fd0070d
---

# 5. Integration with MapReduce

These two systems were combined in a very clever way. The idea was hinted at in passing when we followed a read from end to end: the client picks the closest chunkserver, that chunkserver may even be running on the same machine, and they do that on purpose.

What they did back then, as described mainly in the MapReduce paper, was to put a MapReduce worker and a chunkserver on the same machine. Let's picture a physical host and, inside it, two programs that in principle have nothing to do with each other: a map worker and a chunkserver. That host has a disk, and on that disk are the chunks, governed by the chunkserver. Outside, on other machines, are the MapReduce master and the GFS coordinator.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-04/colocacion-worker-chunkserver.svg' | relative_url }}" alt="A MapReduce worker and a chunkserver on the same host">
  <figcaption>
    <span class="figura-label">Figure</span>
    colocating a worker and a chunkserver: the two live on the same physical host, with the chunks on its disk; the MapReduce master asks the coordinator where the chunks are and assigns the work to the worker, and the worker asks the coordinator for the chunks and reads them from the local chunkserver
    <span class="figura-ref">whiteboard p. 6 / notes p. 4</span>
  </figcaption>
</figure>

And the idea is the following: if the MapReduce master is smart, it can assign the mappers not at random but selectively, placing them where the chunk they're going to need already is. It's the difference between handing out work blindly and handing it out knowing in advance where the data is.

This point isn't fully documented; there isn't much said about how the input given to the mappers is partitioned. But somewhere it says that one way to partition that initial work is to use the slices directly—the term MapReduce used for each piece of the input—and to have each slice be exactly one chunk. If a big file lives in GFS and is split into chunks, each chunk maps directly onto a mapper: a file of 100 chunks, 100 mapper jobs.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-04/chunk-por-mapper.svg' | relative_url }}" alt="Each chunk of the file mapped to a mapper">
  <figcaption>
    <span class="figura-label">Figure</span>
    one mapper per chunk: each chunk of the file is the slice a mapper reads, so a file of n chunks gives n mappers
    <span class="figura-ref">whiteboard p. 6</span>
  </figcaption>
</figure>

So what the MapReduce master does when choosing what goes to whom is ask the GFS coordinator, for the file it has to partition and hand out, in which physical places the replicas of those chunks are. With that information it makes an affinity match of each worker with the chunks that are already there: it assigns it something it knows it has locally.

Then the worker, which is going to act as an ordinary GFS client, asks the coordinator for the chunks, and the coordinator answers the usual: the primary, a secondary, another secondary. But it may happen that one of them is right where the worker is running, and then it takes advantage of that: being local, it doesn't need to connect over the network.

This is best effort: the system tries to do it as well as it can; it doesn't guarantee it. But if it works, a good part of that initial traffic is avoided: that whole enormous flow that had to travel over the network is handled locally, with two layers of abstraction collaborating with each other. Whoever implemented the map and the reduce doesn't have to worry about any of this or about how the files are distributed. The two systems work in combination to minimize network traffic, which was exactly what the people at Google wanted to avoid.

The same thing happens on the other side: when a reduce task is assigned, it's done on purpose so that the reducer writes to a chunk that's local.

To what extent they did it exactly like this isn't documented, so this doesn't come from a written description. But it isn't an unfounded conjecture either: they do state that they placed the chunkservers and the workers together to take advantage of that locality. That fact is enough to reconstruct the rest, and once you understand it, it turns out to be simple and elegant.

---
