---
title: "4. Consistency guarantees"
parent: "Lecture 4 — Google File System"
nav_order: 4
traducido_de: fd0070d
---

# 4. Consistency guarantees
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Non-atomic writes and append

That error deserves a closer look, because this is where GFS shows its most delicate side: the consistency requirements are extremely relaxed. Relaxed means, first and foremost, that the system doesn't implement what would be an atomic write: precisely the property you'd expect from a storage system.

And why doesn't it offer one? Because of what we already saw about the write flow. The primary applies the mutation locally first and only afterward sends it to the other replicas. It can perfectly well happen that it gets applied on the primary and on one of the replicas, and never reaches the third because it failed, because the network is down, or for any other reason. Two replicas end up with one content and the third with another. And for GFS that's admissible: it's an acceptable state, not an anomaly that needs repairing.

Here we collect on the advance we left when we opened up writes: the replicas of a chunk aren't necessarily identical, and that assumption of three identical copies was a temporary simplification. It's an uncomfortable requirement for whoever builds applications on top of the system, because it forces them to apply their own techniques to handle those cases.

What's supposed to happen when an error occurs and we're left inconsistent? The client retries. But the retry isn't free either.

What the paper explains is that the primary, if it sends the mutation to a secondary and that fails, will retry a couple of times—the secondary may have been temporarily out of service and come back an instant later—but eventually it gives up and returns an error to the client. That's a partial error: part of the work got done and part didn't, and it's not clear how explicit the message even gets.

The system has two kinds of write, and the interesting one is the second. One is the ordinary write, which the paper barely talks about: it receives the file, the data, and the offset where they have to be written. The other is append, the important one and the one MapReduce uses a great deal: it receives the file and the data, and nothing else, because it adds to the end of the file. And this one does return something: the offset where it finished writing.

The implementation is reasonable. The important difference between the ordinary write and append—besides append being more atomic, for reasons the paper never quite clarifies—is who decides the offset. In append the primary decides it; the client doesn't send it: when it writes, besides assigning the operation a sequence number, it assigns the offset where it will end up being written.

Let's look at it with an example. We have a file and its three replicas on three servers: the one in the middle is the primary, the ones on the sides are the secondaries. Let's start with the happy case. Client 1 does `append(A)`, where A is a record of any kind: it's applied first on the primary, and then the primary tells the other two replicas to apply A, sending them the offset as well. One applies it and so does the other.

Then client 1, or 2, or any other, does a new append of a different record, B. As always, it comes in through the primary, which sends it to one secondary and that works, and to the other and that doesn't. It retries, it insists, but eventually it fails completely and informs the client that the operation didn't complete. At this point two replicas have B and the third doesn't.

And this is where the situation gets interesting, because concurrently there's another client that wants to write record C. That append also comes in through the primary, which chooses to place it at the end of the file—right after B—and sends the two side replicas the order to write C at that offset. The third one, the one that missed B, writes C at exactly that offset: C lines up with the other two copies, and where B should have been there's a gap. That gap is usually called padding: it can be zeros or any other character. It's an empty space in the file, and that region is what the paper calls inconsistent: it means precisely this, that the three replicas may hold different information.

That happens when the system returns an error to us: there may be others, but this one in particular tells us the region was left inconsistent and that the only thing left for the client is a retry.

Client 1, finally, retries its append of B. And here another of the consistency relaxations shows up, just as important as the previous one: it doesn't matter that B was already written before, because the system has no record deduplication whatsoever. It's going to write it again on all three. Besides, while the retry was going on other writes may have been interleaved, as just happened with C. Let's suppose that this time it works.

The result is uncomfortable. The first two replicas ended up equal to each other, with A, B, C, and B: record B duplicated. The third ended up with A, a padding gap, C, and B. None of the three is a faithful copy of the other two.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-04/region-inconsistente.svg' | relative_url }}" alt="Three replicas with an inconsistent region">
  <figcaption>
    <span class="figura-label">Figure</span>
    the inconsistent region: the sequence of appends and the three replicas that result; the append of B doesn't reach one of them, which is left with a padding gap where the other two have B, and that row, different in all three, is the inconsistent region
    <span class="figura-ref">whiteboard p. 4 / notes p. 4</span>
  </figcaption>
</figure>

## Handling inconsistencies in the client

The question left open is what to do in a case like this, and above all who solves the problem. The answer is another important and far from obvious design decision: the client solves it. Whoever uses the system is the one who has to take care of the duplicates and the gaps. The problem is pushed up to the layer above.

There are two interesting techniques it can tackle it with. The first one handles the duplicates the retry produced, those two Bs left one on top of the other, and they have to be handled on read: whoever consumes these files needs some way to avoid processing the same thing twice. The standard way is with unique identifiers: you keep in memory a structure with the records already processed—a set, a hash set—and if a repeated one arrives, you ignore it.

The second one handles the regions with padding. You need to detect that what's there isn't a valid record, and for that you can use a checksum: a check digit—add everything up and require it to come out to a certain value, or any equivalent variant—that lets you verify whether what we're reading is invalid data or a legitimate record. Detecting padding is simple even without that, because it simply doesn't match the format; but the paper's recommendation is that records carry a verifiable checksum, the same idea you apply when validating a download.

Neither of the two techniques is specific to distributed systems—they're tools already familiar from other courses—but here they have to be applied: the system doesn't have atomic commits and the consistency it offers is fairly poor.

With an atomic write none of this would have happened. When the write of B failed on one replica, everything should have been undone: B shouldn't have stayed written either on the primary or on the replica where it had arrived. When something fails, no trace should be left. That immediately takes care of the duplicates and the padding, because the failed attempt wouldn't leave any mark.

Put that way it looks impossible, but it's exactly what we're going to see Raft solve: it has atomic writes and attacks precisely this kind of problem.

---
