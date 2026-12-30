---
title: "3. Anti-entropy and Merkle trees"
parent: "Lecture 9 — Dynamo II and DynamoDB"
nav_order: 3
traducido_de: ea01b7c
---

# 3. Anti-entropy and Merkle trees
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Comparing replicas

On top of hinted handoff there's another mechanism to keep the replicas synchronized, in case the quorum fails or anything else does. And calling it a "mechanism" is almost an exaggeration: it's not a separate system, just the replicas themselves communicating with each other periodically and realizing they need to update. Let's call it direct synchronization between two replicas.

First we need to make clear that the two replicas aren't going to be exactly the same, nor do they have to be: each one has keys that aren't replicated on the other side. Each machine knows perfectly well which keys belong to it. So when two replicas compare themselves, they do it intelligently: to find out whether the keys that should be there are there, and whether they're in the right version, so that the two converge to the same state.

So let's imagine Dynamo's table of keys and values, one for server one and another for server two, facing each other.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/sincronizacion-directa.svg' | relative_url }}" alt="The tables of S1 and S2 compared row by row">
  <figcaption>
    <span class="figura-label">Figure</span>
    direct synchronization, by brute force: S₁ and S₂ compare their tables by sending each other the values row by row, one round trip per key
    <span class="figura-ref">whiteboard p. 2</span>
  </figcaption>
</figure>

The obvious way to compare them is a very inefficient loop: one asks the other what a key's value is, the other sends back the value, and so they synchronize one value at a time. It's the brute-force version of comparing two potentially gigantic tables. And that's the problem: potentially gigantic. It means transferring the whole table from one side to the other and back: with a million rows, that's two million rows crossing the network to discover, with luck, that there was no difference at all.

Besides, most of the time that comparison is going to be unnecessary, because the system is going to be working fine. Only after a rare failure, or a combination of failures, do discrepancies appear. We'd be saturating the network and taking a long time to handle a special case, when the common case is that the tables are the same or differ in a couple of values.

## Checksums and Merkle trees

The algorithm that's used is interesting in its own right, because it shows up in other places: Merkle trees. Git is based on this, though not in the details—what Git builds isn't a binary tree of hashes like the one we're going to build, but a directed acyclic graph in which each object is identified by the hash of its content and each commit includes the hash of its parent—and Bitcoin and Ethereum use them too, the latter with a more complex variation. They serve to compare large data structures, even entire files; with a table the idea is easier to understand.

Let's imagine a table of seven rows. To compare a single row we already have the intuition: if we compute its MD5—or any other hash—and in the other table it gives the same value, the two rows are equal. It's the same as comparing checksums, like when we download a file and we're given its MD5: we can check whether that CD image, that installer or that tarball arrived corrupted without comparing the whole file.

The end of the reasoning is easier to see than the beginning. To know whether two entire tables are equal, the first intuition would be to compute the hash of each complete table and compare them. If they're equal, there's nothing to do. If they're different, you'd have to compare row by row. It's the same as asking the server for the hash of a file, computing ours and comparing them.

Merkle trees are smarter: they don't just say the tables differ, but exactly which rows are the different ones. For that they build a tree of hashes. They compute the hash of each row, and then join those hashes in pairs: the hash of the two hashes. If any of the ones below changes, the one above does too. And so on level by level, joining in pairs until a single hash is left at the top. If the number of rows is odd—and in our example it is—the last one is left without a pair and goes up alone.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/arbol-de-hashes.svg' | relative_url }}" alt="The table of S1, the MD5 of each row and the root hash">
  <figcaption>
    <span class="figura-label">Figure</span>
    the hash tree of a replica: the MD5 of each row of the table, combined in pairs level by level up to the root hash; the seventh row, without a pair, goes up alone
    <span class="figura-ref">notes p. 2</span>
  </figcaption>
</figure>

The hash at the top isn't the same as what computing the hash of the whole table at once would give, but it works just as well.

## Searching for differences in the tree

If the other table used the same procedure, the comparison becomes a descent. We start at the top: if the two hashes at the top are equal, the two entire tables are equal. If they differ, we look at the second level. If the first two nodes match, that whole half of the table is equal, and we discard half the problem. If the other two differ, we look at their children, and at the children of those, until we reach the ones that are different.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/descenso-por-los-arboles.svg' | relative_url }}" alt="The two hash trees, with the path down to the row that differs">
  <figcaption>
    <span class="figura-label">Figure</span>
    the descent through the two trees: the roots of S₁ and S₂ differ, so we go down only the branches that differ, in red, and discard the ones that match, in gray, until we reach the only different row, the sixth
    <span class="figura-ref">whiteboard p. 2</span>
  </figcaption>
</figure>

We work our way through the tree in logarithmic order, and at the end we see exactly which rows differ. That logarithmic order changes the scale of the problem. In the table with a million rows, brute force transferred two million rows; the descent goes down twenty levels—the base-two logarithm of a million is almost exactly twenty—and at each one compares a pair of hashes. Forty hashes of thirty-two characters are a little over a kilobyte of traffic, and they answer the same question that brute force answered by sending the whole table twice. After that you only have to transfer that row, see with the vector clocks which version is more up to date, and update. And this is done constantly.

It's not obvious that this is the mathematically optimal way to compare two tables, and it probably isn't. But it works. It's not as much of a "distributed system" topic as the rest, although it appeared in the paper's table and was worth studying.

---
