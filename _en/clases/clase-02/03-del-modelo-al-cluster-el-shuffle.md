---
title: "3. Execution on the cluster and the shuffle"
parent: "Lecture 2 — MapReduce"
nav_order: 3
traducido_de: 712e2ce
---

# 3. Execution on the cluster and the shuffle
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


So far everything has been conceptual: pairs, intermediate keys, a grouping that happens in some unspecified place. The next question is how it's implemented on real machines, and the answer involves correcting the picture we built for ourselves twice.

## Logical jobs and physical nodes

In real life we're going to have a cluster of many physical machines: the whole point of the system is to split the computation among different computers.

Let's start with a simplified picture, which we're going to correct right away. On one side, a group of mapper nodes: all the inputs are distributed among them and each one runs the map function. On the other side, another group, the reducers, which run the second part. Part of what the algorithm has to do is that distribution: sending the values from one side to the other.

The first thing that doesn't work that way is that separation: there isn't one set of mapper nodes and another of reducers, but the same cluster, which first acts as mapper and then as reducer.

The reason becomes obvious as soon as you think about timing. You can't run the reducers until all the mappers have finished: there are two clearly distinct phases. With two separate clusters, one would sit idle waiting for the other phase, and that's a waste of machines.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-02/nodos-y-jobs-logicos.svg' | relative_url }}" alt="Four nodes running eight maps and then three reduces">
  <figcaption>
    <span class="figura-label">Figure</span>
    logical jobs and physical nodes: the same four nodes first run the eight map jobs and then the three reduce jobs, so M and R don't depend on N
    <span class="figura-ref">notes p. 3, fig. 2 / whiteboard p. 6</span>
  </figcaption>
</figure>

The second correction has to do with counting. We have to run one mapper per input, and that input can take two forms: many different files, or a single large file divided into fragments, which are called *splits*. Both cases come to the same thing: a thousand files, or one large file divided into a thousand fragments, are a thousand mappers.

And that's where it gets interesting, because we can have many more logical mappers than available nodes. What's going to happen is that some maps end up waiting: there's a map ready but no free node to take it, so the computation takes a bit longer.

There are three quantities at play, all independent: M the number of mappers, R the number of reducers and N the number of physical nodes. Typically there's no fixed relationship among them, and it's very common for M to be quite a bit larger than N; the paper even recommends it. The reason is twofold: that way we keep all the nodes busy, with none of them waiting for work, and on top of that we're left with redundancy.

{: .nota }
> The recommendation is in §3.5, *Task Granularity*, with both reasons stated precisely: having each worker perform many different tasks improves **dynamic load balancing** and **speeds up recovery when a worker fails**, because the map tasks that worker had completed get spread out across all the other machines instead of falling on a single one. The paper also gives the practical bound: the master makes on the order of M+R scheduling decisions and keeps on the order of M×R state in memory, at **approximately one byte per map task/reduce task pair**. With a thousand mappers and a thousand reducers that's one megabyte: a negligible amount, which is why fine granularity turns out to be so cheap.
>
> The concrete numbers give the scale: the paper says they often run computations with **M = 200,000 and R = 5,000, using 2,000 worker machines**, that is, **a hundred map tasks per machine**. M is chosen so that each task is roughly 16 to 64 MB of input—the same range as the splits—because that's where the locality optimization of section 5 is most effective; and R, as a small multiple of the number of machines. R is also kept bounded because the output of each reduce ends up in a separate file, so R is the number of output files.

What we count with M and with R, then, are logical jobs: units of work that will eventually be run on one of those physical nodes. Who assigns them is something we'll answer later on, with the architecture.

A natural question comes up: if a node is slow, can another one take over its work? It can happen that the same job runs on several nodes at once, for redundancy. If the coordinator—and we'll see that there is one—notices that a node is too slow and isn't making progress, it can assign the same job to another one as a precaution. Whether one or the other finishes first, there's no problem: in the end we have two identical versions of the same work. Why that doesn't cause problems becomes clear when we get to fault tolerance, which is designed precisely for this.

## Partitioning policy

Between those two phases there's an intermediate one with a name of its own: the *shuffle*. The plain-language gloss worth keeping at hand is "the redistribution," because that's literally what it does.

Let's go to an example with three mappers and two reducers. We can picture the three map jobs drawn side by side, as if they had run at the same time, even though they ran at different moments: what matters is that all three finish. On the other side, R1 and R2.

The keys that mapper 1 generates will each have to be sent either to R1 or to R2. And what always happens—except with an input that's too small—is that keys for both reducers come out of every mapper: M1 sends to both, M2 does too, and so does M3. That set of crossing arrows is the shuffle.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-02/shuffle-mappers-reducers.svg' | relative_url }}" alt="Three mappers, each one sending to both reducers">
  <figcaption>
    <span class="figura-label">Figure</span>
    the shuffle: each mapper sends pairs to both reducers
    <span class="figura-ref">notes p. 4, fig. 1 / whiteboard p. 7</span>
  </figcaption>
</figure>

What that phase does is easier to see another way. Suppose the entire universe of intermediate keys is K1 to K6. What are those keys in the word count example? Each one is a word, and the universe is that of the words that appear across all the documents. Each one appears many times.

Only one thing matters: that every time K1 appears it goes to the same reducer, so that it can count them all. So we want to split that universe into two sets: one with K1, K5 and K6, which goes to R1, and another with K2, K3 and K4, which goes to R2.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-02/particion-de-claves.svg' | relative_url }}" alt="The universe of intermediate keys split into two buckets">
  <figcaption>
    <span class="figura-label">Figure</span>
    the shuffle function: the hash and the modulo split the universe of intermediate keys into two buckets, K1, K5 and K6 for R1, and K2, K3 and K4 for R2
    <span class="figura-ref">notes p. 4, fig. 2 / whiteboard p. 7</span>
  </figcaption>
</figure>

Up to here it's obvious. What's not so obvious is who decides. The mappers decide, and they all have to make the same decision, always. If K1 appears in M1, M2 and M3, all three have to send it to R1; and if "world" goes to the bottom set, all three have to decide the same thing. Because if they get mixed up, the grouping loses all meaning.

And by what criterion? In the implementations you can choose the function, but there aren't that many alternatives and you always end up doing more or less the same thing, similar to how a hash table works. What we need is a **deterministic** shuffle function, and that's the crux of the matter.

The function is the following. We take the intermediate key and pass it through a hash function: MD5, SHA. It takes any input and returns a very large number that looks random, but isn't: given the same input it always returns the same number. The property it has to have is that without knowing what it was given you can't anticipate what's going to come out, and that what comes out is uniformly distributed.

To that number we apply modulo R, the number of reducers. With two reducers, that gives zero or one. So there's a numbering adjustment worth making explicit, because it's a real source of confusion: we've been calling the reducers R1 and R2, but the modulo returns values from 0 to R−1, so you have to read 0 as R1 and 1 as R2.

With that, all the mappers can decide where to send each key, and when the algorithm starts they all have to agree to do exactly this same thing.

Is the shuffle simply a hash function, or is there something more? There's nothing more: hash and modulo. It's exactly what a hash table uses to decide which bucket each key goes to, and those two sets we split the universe into are the buckets.

{: .nota }
> The paper agrees on both halves. In §3.1 it says that reduce invocations are distributed by partitioning the intermediate key space into R pieces using a partitioning function, and gives `hash(key) mod R` as an example, pointing out that both R and the function are specified by the user. In §4.1 it confirms that this is the default function and that it tends to produce fairly well-balanced partitions. But right there it also gives the counterexample to "you always do the same thing": when the output keys are URLs and you want all entries for a single host to end up in the same file, you use `hash(Hostname(urlkey)) mod R`—what gets hashed is not the whole key but the part you want to group by. The freedom to choose the function is there precisely for that.

---
