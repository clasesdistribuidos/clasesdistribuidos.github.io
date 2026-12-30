---
title: "4. Inside the mapper and the reducer"
parent: "Lecture 2 — MapReduce"
nav_order: 4
traducido_de: 7c40413
---

# 4. Inside the mapper and the reducer
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


We already know how the universe of keys is split among the reducers. What's left is to open up the nodes and look inside: what files a mapper writes, what files a reducer reads, and what each one does with them.

## Grouping by key: sort and merge

Let's look inside a mapper, with the distinction marked from the start: not the map function, but the node when it's working as a mapper. We stay with the example where R is 2.

What there is in there is a path. An input comes in, it's handed to the map function the programmer wrote, and that function emits a sequence of keys and values that goes through the hash and the modulo. From there two files are generated on the mapper's local disk.

Let's call this node mapper 1: we call the first of those files `M1_R1` and the second `M1_R2`. The naming explains itself: `M1_R1` is what mapper 1 prepares for R1, and `M1_R2` what it prepares for R2. Eventually each one will go to its destination.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-02/mapper-por-dentro.svg' | relative_url }}" alt="Inside mapper 1, from the input to the files M1_R1 and M1_R2">
  <figcaption>
    <span class="figura-label">Figure</span>
    inside the mapper: the input goes through the map function, the pairs through the hash and the modulo, and two files end up on the local disk, M1_R1 and M1_R2, one for each reducer
    <span class="figura-ref">notes p. 4, fig. 3 / whiteboard p. 8</span>
  </figcaption>
</figure>

Let's switch to reducer 1's perspective. How many files is it going to receive? As many as there are mappers: `M1_R1`, `M2_R1` and `M3_R1`. Everything that was meant for R1 gets sent to it that way.

What that reducer has to do with those three files is group all the keys, because the common case is that it has instances of the same key in all three. "Hello" is going to appear in documents that were sent to mapper 1, to 2 and to 3: all three emitted pairs with that key and put them in their file for R1.

If we want all the instances of the same key to end up together, we have to do a **sort**: a sort of all the files the reducer receives, together, as if they were a single one. And that sorted result is what gets handed to the reduce function, with some machinery in between, in such a way that reduce receives the key and a list with the values. And it isn't even a list: it's usually an iterator, for memory reasons. Reduce, in turn, produces an output.

{: .nota }
> The paper confirms this and adds two clarifications. About the iterator, it says it's what makes it possible to handle lists of values that are too large to fit in memory. About the sort, it gives the complementary reason: it's needed because typically **many different keys** map to the same reduce task, not just many occurrences of one; and if the intermediate data is too large to fit in memory, an **external sort** is used. The other thing is a valuable consequence of the sort, in §4.2: MapReduce **guarantees** that within a given partition the pairs are processed in increasing key order, which leaves each reducer's output file sorted. That matters when the output format needs to support efficient lookups by key.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-02/reducer-por-dentro.svg' | relative_url }}" alt="Inside reducer 1, from the sort to the output">
  <figcaption>
    <span class="figura-label">Figure</span>
    inside the reducer: the files the three mappers prepared for it are sorted together, or merged if they already come sorted, and go through the reduce function to the output
    <span class="figura-ref">notes p. 5, fig. 1 / whiteboard p. 8</span>
  </figcaption>
</figure>

The sort is there so that something very concrete happens. Suppose (a,1), (b,1), (a,1), (c,1) and (b,1) arrive, in that jumbled order. If we sort it by key we get (a,1), (a,1), (b,1), (b,1) and then (c,1): all grouped. And once they're grouped it's very easy to make it so that, instead of key a appearing many times with a one each time, it appears only once with all the ones together. That's the interface the programmer sees.

And here an optimization comes in, because all of this gets much simpler if the sort is already done. If each mapper sorted its partial result by key, the reducer's work turns into a **merge**: it takes those files, which already come sorted, and merges all the values to generate the output. It's a very desirable optimization, and these systems usually have it.

You can go one step further. The mapper isn't required to emit a single file per reducer: it can have a buffer in memory where it accumulates pairs, sort them when it fills up and emit a file with that, generating several. They all go to the reducer, which does the merge over more inputs: the same work.

## Abstract reducers and M×R files

Here an objection is in order, in all its force. If each mapper knows which reducer it's going to talk to, aren't we coupling them too much? Shouldn't the mapper be more agnostic—its data comes in, it writes its file, and that's the end of its job—and then another node take care of the grouping and the sort?

The answer starts by pinning down what the mapper knows. The number of mappers and the number of reducers are parameters of the execution: when a job is started, besides the map and reduce functions, you say how many mappers—how many inputs—and how many reducers.

What isn't said anywhere is the physical location of those reducers. That's what we'd been anticipating: they're abstract jobs. With five reducers, the only thing known is that there will be a 0, a 1, a 2, a 3 and a 4. That, and nothing else, is what the mappers know: when they divide their output, they divide it among those numbers.

The rest is done by the coordinator. When a mapper finishes, it lets the coordinator know. And when the coordinator sees that they've all finished, it picks any node and tells it that it's going to be, say, reducer 3, and which mappers it gets. That reducer goes to those mappers and fetches the data.

There's the answer to the objection. There's no direct coupling between mapper nodes and reducer nodes: the mapper is only told how many Rs there are, and with that it separates its outputs internally and leaves them ready for someone to come and fetch them. The one who maps those jobs onto physical nodes is the coordinator, which sits in the middle. And there's something underlying that now comes into sharp focus: the node isn't intrinsically a mapper or a reducer. The node is a node.

{: .nota }
> The paper says this very thing with a word worth remembering. In §3.2 it calls the master **the conduit** through which the location of intermediate file regions is propagated from map tasks to reduce tasks: for each completed map task it stores the locations and sizes of the R regions it produced. The detail the lecture doesn't give is that **this information is pushed incrementally** to workers that have in-progress reduce tasks, without waiting to be asked. And there's an elegant closing of the lecture's arc in how the reducer gets the data: according to §3.1, it uses **remote procedure calls** to read the files from the local disks of the map workers.

The complete dialogue, told as if the two of them were talking, goes like this. The node asks "is there work for me?", and the coordinator answers "yes: you're going to be a mapper, this is your input and you have to generate two outputs." That node runs the map function, generates its two files and leaves them where they are. Then it reports: "I'm done, I'm mapper 1." When the coordinator sees that they've all finished, it takes a node and tells it "now you're reducer 1, you have to go fetch all these files"—`M1_R1`, `M2_R1`, and so on. And even, if that reducer fails, it'll tell another one "now you're reducer 1."

There's one last consequence, the kind worth working out in your head. If M and R are system parameters, having M mappers and R reducers amounts to having **M×R** intermediate files. At least, because a mapper can produce more than one per reducer, as we saw with the buffer. The two quantities multiply, so with a thousand mappers and a thousand reducers that comes to **a million intermediate files** for a single job. And what MapReduce solves as a distributed system—its great contribution—is exactly that: the redistribution between those mappers and those reducers.

---
