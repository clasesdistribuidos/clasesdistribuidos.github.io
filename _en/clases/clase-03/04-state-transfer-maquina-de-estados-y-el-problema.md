---
title: "4. State transfer, state machine and the order of operations"
parent: "Lecture 3 — Replication and sharding"
nav_order: 4
traducido_de: 0e7ae44
---

# 4. State transfer, state machine and the order of operations

There aren't that many of those mechanisms, and they're the ones we're later going to see show up, in one form or another, in the papers.

The first way to replicate, the most intuitive one, is what's usually called state transfer, also known as snapshot. Suppose two machines, node one and node two. State transfer consists of taking all of node one's memory—not in the sense of RAM, but the whole disk—and transferring it to the other: a remote cp, an scp, over to node two. That's obviously going to work, and you can also suspect it has problems.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/state-transfer.svg' | relative_url }}" alt="One node copying a snapshot of its disk to another">
  <figcaption>
    <span class="figura-label">Figure</span>
    state transfer: node 1 copies a snapshot of its disk to node 2, while two clients keep writing to node 1
    <span class="figura-ref">whiteboard p. 3 / notes p. 2</span>
  </figcaption>
</figure>

First issue: that storage can be several gigabytes, or terabytes. Let's take the terabyte from the previous example and a network of one gigabit per second, which we also share with normal traffic. Transferring that whole copy takes more than two hours: the first problem is that it's slow.

The second, also evident, is that while it copies we're going to have clients sending operations to node one, and many of them are going to be writes. How do we keep receiving writes and send the snapshot at the same time? The snapshot is going to end up partly correct and partly incorrect. Put that way, the question has no answer. One way to solve it is for node one to stop all activity: to stop serving clients for as long as the copy lasts. But let's remember how long it lasts: two hours without service.

The benefit, on the other hand, is that it's simple: often it boils down to copying the files and it just works.

Because of those two problems, mainly the second, it isn't usually used on its own: systems that replicate only by snapshot don't end up being very useful. What gets done is to combine it with the second way.

That second way is called the replicated state machine. It came up last lecture, because it's one of the innovations Lamport proposed—it's not clear whether he invented it or formalized it—and it rests on a very simple principle. Suppose that database is deterministic and we send it many operations in a row: o₁, o₂, o₃, o₄. If we send those same operations to another database, the state is going to be the same. So it's enough to take two databases—in the broad sense, two nodes—and send them the operations in the same order.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/maquina-de-estados-replicada.svg' | relative_url }}" alt="Two nodes receiving the same sequence of operations">
  <figcaption>
    <span class="figura-label">Figure</span>
    replicated state machine: node 1 and node 2 start from S₀ and apply the same sequence o₁ o₂ o₃ o₄, with the three requirements alongside: same order, strict determinism and same initial state
    <span class="figura-ref">whiteboard p. 3 / notes p. 2</span>
  </figcaption>
</figure>

Put that way, however, it's not enough: there are requirements. One is that the operations arrive in the same order. The other is that those machines have strict determinism, which in more formal terms means that if the machine is in a given state and we send it a known operation, there aren't several possible states it can reach, but only one, and a known one.

That's the complicated way of saying it. In practice, and especially in storage systems, we almost always have that property by default. The bank example serves to illustrate why it matters: if we add 2,000 to the balance, we don't want it to sometimes add 1,000, sometimes 200 and sometimes 500, but for the final balance to be what we had plus 2,000. These systems are already designed to be deterministic because we need them that way, and the same goes for a write in a file system: we don't want to sometimes read one thing and sometimes another.

And there's a third requirement, starting from the same initial state—let's call it S₀—which is going to come back later. If two machines start from the same initial state, receive all the operations in the same order and are deterministic in the strong sense, then they're always going to be in sync: if we read a piece of data from one and from the other, we read the same thing.

Obviously there are subtleties. What's the main one? How we get the operations to arrive in exactly the same order at both machines. Because the machine part is already solved: you install Postgres and you have a deterministic state machine. The question is how we guarantee the order.

That this order isn't automatic can be seen with a minimal case. We have two machines and one client: if that single client wants to send operations one and two, it sends operation one to both machines and then operation two to both. There's no problem there. But that's the version that never happens in practice: we never have just one client.

Let's add the second one, which comes in with operation two. Each client sends its own to both machines. Since there's a network in between and the two clients aren't synchronized with each other, it can happen that the first machine receives operation one first and the second receives operation two first. Then each gets the one it was missing, and they've ended up in different orders.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-03/clientes-sin-orden.svg' | relative_url }}" alt="Two clients writing to two machines, with the arrows crossed">
  <figcaption>
    <span class="figura-label">Figure</span>
    two clients with no order: C₁ sends o₁ and C₂ sends o₂ to S₁ and S₂, the arrows cross, and S₁ ends up with o₁ o₂ and S₂ with o₂ o₁
    <span class="figura-ref">whiteboard p. 4 / notes p. 2</span>
  </figcaption>
</figure>

So if we don't take precautions, by default the order is never respected, and replication doesn't work. In fact, all the effort of this lecture is going to be directed at getting those operations to arrive in order: basically everything Raft does—the one from the assignment—is achieve that. The only exception would be if all we ever did was add; as soon as we add non-commutative operations, the problem shows up.

The problem has a name. Guaranteeing order is a variation of what we're going to see as the consensus problem; in fact it's *the* big consensus problem: deciding which is the next operation, the hard part of all replication. If we replicate by state machine and not by snapshot—which is what most do—how do we decide the order? That's what makes replication hard, as opposed to sharding, where this problem doesn't exist: there, the difficulties appear when we want to do transactions that touch several shards at once.

The basic problem is which is the next operation. But the one that always shows up—and anyone who has read the article in the reading list will have already run into it—isn't so much deciding the next one, but deciding the order of all of them as they appear.

---
