---
title: "1. Motivation for a distributed file system"
parent: "Lecture 4 — Google File System"
nav_order: 1
traducido_de: 10b4ea9
---

# 1. Motivation for a distributed file system

The Google File System comes right after MapReduce because the two are intimately related. The papers came out a little over a year apart—GFS's in October 2003, MapReduce's in December 2004. In what order they were built internally is another matter, one Google was never very explicit about. The relationship is one of direct dependency: MapReduce uses GFS as its fundamental infrastructure for sharing files.

There's something that becomes obvious as soon as you start implementing it. Every mapper and every reducer produces files, and the question immediately comes up of how they share them. During the shuffle they transfer them directly, from mapper to reducer. But at the two ends of the process the story is different: when the mappers read the input and when the reducers write the output, they're reading and writing on a distributed file system. That file system is the topic of this lecture.

A distributed file system is, broadly speaking, what you'd imagine: the abstraction it offers closely imitates Unix's, a tree of names and files that are long strips of bytes without much structure, exactly what the file system on any machine has. It's not a database: a file isn't going to have records, or indexes, or a declared schema; the internal structure, if one is needed, is built by whoever uses it.

That's precisely what Google ended up doing. On top of this file system it built a database system that consequently also turned out to be distributed, Bigtable, which still exists today, both for internal use and offered publicly in its cloud. We don't know how much it has changed inside, but at the time it was what added on top the structures needed to access records directly. It was one of the first of the systems we now call NoSQL, and we're not going to study it in this lecture.

We are going to study GFS. It's not the easiest of the storage systems, but it's a good example, and in it we're going to run into everything we saw last lecture: sharding or partitioning, replication, an enormous chapter on consistency—GFS's is perhaps too relaxed—and something that, more than fault tolerance, is automatic recovery. Last lecture we treated all of that at the theoretical level; now we're going to see concrete examples of each of those pieces.

Now, why not use an ordinary file system instead of building a distributed one? The answer lies in the requirements Google's engineers had.

One of the most basic was a global file system, in the sense of reachable from any machine and in the sense of convenient to use: being able to share files without having to specify the machine, without worrying about which machine something was on. Inside, it's going to matter where each fragment of data is, but they wanted to abstract that away.

One characteristic of those files—the ones they were going to produce with MapReduce and some other tool they had—is that they were going to be very large. The paper talks about several gigabytes. Today that may seem like little, but in the early 2000s files of that order were enormous. Since it had to support that size, the file system necessarily had to be scalable, and if possible horizontally: throw more machines at the problem and have the problem solved.

Then, since it was going to be large and spread over many places, with many machines running jobs that can spend a long time running, it needed its own fault tolerance in addition to the one MapReduce already has. And there are two senses there that are worth separating. One is availability. The other, just as important, is that data isn't lost: once we've stored a piece of data and the system replies that the operation succeeded, we want to know it's reasonably safe. The rule—configurable, but it's the one that's used—is that each piece of data is stored on three different machines, three hard disks. That costs three times the disk, a 200% overhead on the useful data, and it's the price they're willing to pay so as not to lose it. It's the main kind of fault tolerance we're going to find in all the lectures on storage systems.

The next requirement we already touched on in one of the first lectures: they wanted to build it themselves, not buy a very expensive, sophisticated system from one of the big vendors. They wanted commodity hardware, machines you can buy online—seventy disks of the same model and a motherboard—connect them all and set up the system on top. Today that's widely used, and it's practically what the cloud providers have internally; at the time it was an innovation, surely because of the scale they knew the system was going to reach: hundreds or thousands of machines.

There's one more requirement, and it's going to weigh on the whole design: the system is batch-oriented. A batch process is the typical big job that runs—not necessarily at night, although you always picture it that way—takes many records, processes them and generates the output as it goes. It's the opposite of interactive, real-time or streaming: the canonical example is the process banks run at night to consolidate data.

And those processes share one characteristic, with few exceptions: they read what we might call tables or lists of data, which are in the files, and generate other lists of data. MapReduce is exactly that, and they realized it. They wanted to take advantage of it by building a file system very much oriented to that operation, the one they called append: adding things to the end of files. That's what this system has to have optimized.

And there's one last reason, the one that justifies studying it so much: it worked. It wasn't a theoretical system, but what made Google work for years, with commodity hardware and at enormous scales, and it let them build other systems on top, Bigtable among them. Later they evolved it into Colossus, about which a few scattered articles circulate, but about which they were much more closed than with the GFS paper. Later on we're also going to talk about what they could have improved in the original design.

---
