---
title: "2. Abstraction and architecture"
parent: "Lecture 4 — Google File System"
nav_order: 2
traducido_de: fd0070d
---

# 2. Abstraction and architecture
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Fundamental abstractions

The fundamental abstraction of the system is the file: it has a name and an enormous amount of data, and it sits inside a directory system that serves to name objects, something like `/dir/file.txt`. No surprises so far. The peculiarity, besides being very large, is that it's divided into fragments.

Those fragments are called, quite literally, pieces: in English, chunks. They have a fixed size, which Google chose after evaluating what would be reasonable: 64 megabytes. By today's standards that's small, but in the early 2000s it was a large file.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-04/archivo-en-chunks.svg' | relative_url }}" alt="A file split into 64 MB chunks, spread across four chunkservers">
  <figcaption>
    <span class="figura-label">Figure</span>
    the file split into chunks: /dir/file.txt divided into 64 MB chunks, numbered from 0, and each chunk copied onto three of the four chunkservers; chunk 2 is highlighted in its three copies
    <span class="figura-ref">notes p. 1 / whiteboard p. 2</span>
  </figcaption>
</figure>

And those chunks are going to be copied in several places. A chunk is, in the end, a concrete implementation of sharding, or partitioning. That name deserves attention, because we're going to insist on giving a general term to certain patterns that repeat: each system puts a different label on them, and none works exactly the way we explained it in theory, but the idea is to identify them when they show up in disguise. That's the exercise with every new system: recognizing, behind the proper name its authors gave it, the general pattern it applies underneath. And splitting a file into fragments is done, at bottom, so that it can be spread across many machines.

Inside those machines each chunk ends up being an ordinary Linux file. All of this runs on plain ordinary Linux and on top takes a layer of abstraction—a middleware, if you like, although the term is confusing—that makes all those scattered pieces a single logical file. These are the files that are going to serve as MapReduce's input and output, which works with them as if they were files and nothing more; but in the long run each chunk ends up being a Linux file on some disk of some machine in the system.

On to the architecture. GFS has three kinds of components, and together they look like the structure we already know from MapReduce.

The first is the Google File System master, which we're also going to call the coordinator. It's a single machine—later on we'll see how they keep its failure from dragging down the whole system—and it's the one that has the structure of the file system, the tree of names, and the one that says where everything is. When we follow how a read is executed it'll become clearer what it has inside.

The second, and they're the important ones, are the chunkservers: each one an ordinary machine, with Linux and hard disks, that runs a server process to interact both with the master and with the applications. That's where the real data is, and that's what we're going to read from and write to.

The third is the client. The idea was that each application would have what's usually called a client, although this one looks more like a middleware.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-04/arquitectura-gfs.svg' | relative_url }}" alt="The GFS architecture, figure 1 of the paper">
  <figcaption>
    <span class="figura-label">Figure</span>
    the GFS architecture, figure 1 of the paper: the application with its client, the master with the file namespace, and two chunkservers on top of the Linux file system; the thin arrows are control messages and the thick ones, data messages
    <span class="figura-ref">whiteboard p. 3 / notes p. 2</span>
  </figcaption>
</figure>

It's not as small as the library you use to do RPC: it's not a gRPC, it has logic in a strong sense, it's not just a pass-through for the application. It had to make decisions and do calculations.

The first of those calculations shows up right away. When we want to read or write on a file split into many chunks, the first thing the client has to calculate is which of those chunks the requested position belongs to. The application passes it the file name and the offset; but when the client talks to the master, it sends it the file name and directly the chunk index. The translation is a simple division: the offset is a measure in bytes, and divided by the chunk size, those 64 megabytes, it gives the index—0, 1, 2, 3, whichever it is. There's already logic hidden inside the client there.

Having a client carry that kind of logic is not an innocent decision, and it worked because it was Google: internally it was taken for granted that its developers knew how to use these tools well, and that's why they could afford to hand them a complex client. More than a client, it was a library for accessing all these systems.

## Read flow

Let's follow a read from end to end, which is the simplest way to understand it. The client calls `read` with the file name, the offset and maybe a buffer, depending on how the library is implemented; with that it calculates the chunk index. And the first thing it does is ask the coordinator where the concrete servers that have that chunk are. In the drawing there are two chunkservers, but the real scale is hundreds or thousands of machines, each one with many chunks from many different files.

The client asks for the file name and the chunk index; the master returns two things, a chunk handle and the chunk locations. The chunk handle is a number that universally identifies the chunk: the paper specifies a 64-bit integer, an int64, and that global uniqueness simplifies the design, because it keeps two chunks from overlapping.

The other thing it returns is the location of all the servers that have a copy. In the drawing there are two; the paper says they typically used three. There's no restriction: it could be two, three or four, and the number doesn't have to be even or odd. Three was reasonable, because that way, if one machine failed, they weren't left on the verge of having a single replica.

The client caches that data in memory for two reasons: so as not to be interacting with the master constantly, and to take load off it, because it's a single machine that all the clients are asking for locations all the time. Every cached location is a question the master doesn't receive.

Knowing where the replicas are, the client goes straight to the chunkserver the paper calls the closest. How that closeness is calculated is more rudimentary than you'd expect: the network topology is simple enough to estimate distances accurately from the IP addresses. The closest one may be in the same data center, in the same rack, or even run on the same machine, because they ran several different services on the same host: there could be a MapReduce mapper and a chunkserver living side by side, and it could happen that that chunkserver had precisely the files we need. In that case the call is local and much faster; we'll see later on that they do this on purpose. Once the replica is chosen, the client sends it the byte range it wants to read and the chunkserver returns the data.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-04/flujo-de-lectura.svg' | relative_url }}" alt="The two steps of a read">
  <figcaption>
    <span class="figura-label">Figure</span>
    the two steps of a read: the client sends (file name, chunk index) to the coordinator and keeps in its cache the chunk handle and the locations it gets back; then it asks the closest chunkserver among the three replicas for the byte range, and the bytes come back without going through the coordinator
    <span class="figura-ref">whiteboard p. 3</span>
  </figcaption>
</figure>

Two things are interesting. The coordinator only has metadata. And the data doesn't go through it: it's not a centralized point all the data passes through. The client makes two calls to two different systems, unless it already has the location cached, and that's to relieve the master, so that it isn't the central router of all the data.

---
