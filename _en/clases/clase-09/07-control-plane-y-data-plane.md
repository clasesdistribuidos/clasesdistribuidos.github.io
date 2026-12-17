---
title: "7. Control plane and data plane"
parent: "Lecture 9 — Dynamo II and DynamoDB"
nav_order: 7
traducido_de: ea01b7c
---

# 7. Control plane and data plane
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Auto-admin and control plane

There's one component left that wasn't in the drawing, and it's one of the few parts of the paper you have to read carefully: the **auto-admin**, which implements a **control plane** for DynamoDB.

The intuition is this. A system with millions of users, besides supporting put, get and update on the data, has to support many requests of another kind: creating, deleting and monitoring tables. With millions of users, creating a table stops being something exceptional and starts arriving all the time, just like puts. There can't be people creating them by hand, running commands one by one: at that scale, everything has to be automated.

That leads to a design criterion widely applied in services for many customers, and in particular in multi-tenant ones: the separation between **control plane** and **data plane**.

## Control operations and data operations

The operations on each side already give an idea. In the data plane are put item, get item, update and delete: putting, reading, modifying and deleting an item. On the other side there are operations of a different nature, which don't touch any item: create table, create index, update table. And in both cases there are many more.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/operaciones-de-cada-plano.svg' | relative_url }}" alt="Control plane operations versus data plane operations">
  <figcaption>
    <span class="figura-label">Figure</span>
    the operations of each plane: the control plane creates and modifies tables and indexes, and the data plane reads, writes and deletes items
    <span class="figura-ref">whiteboard p. 8</span>
  </figcaption>
</figure>

The first intuition is that, even though the service has an availability and latency SLA, the two categories don't need the same availability. If users can't write or read items they're going to be unhappy, and rightly so: that half needs high availability. But if the part that creates tables and updates them goes down for five minutes, or even an hour, it isn't so terrible.

That is, the two parts have **different requirements**: they're two subsystems with different functional and non-functional requirements. Functional, obviously, because they serve different operations. But the interesting thing is that availability, a non-functional requirement, isn't uniform across the whole system.

With that we can define the terms. The **data plane** is the real-time requests on the data. When a customer signs up with a cloud provider, what they're buying is basically the data plane: the SLA and the guarantees are about it, and it's what they pay for and care about. The **control plane** manages the system itself: creating, administering and monitoring tables. At cloud scale none of those tasks can be left in human hands, so a dedicated subsystem is needed.

Put another way: we want the control plane to be able to go down and the data plane not to. For that there's a fairly physical separation between the two: two subsystems that communicate in a very strategic way, without a strong dependency between them. The data plane, in general, doesn't need the control plane in order to work.

## Example: create table

Following a create table from the moment it comes in shows what this separation is for. The request reaches the auto-admin. On the other side is the cluster of data nodes: thousands of them, spread across different locations. Faced with a create table, some of them have to be chosen, the table's partitions and replicas created there, and the replication groups configured.

The auto-admin does it in two moves. First it registers the chosen storage nodes in the partition metadata, so that where each range lives is on record before anyone needs it. Then it sends the chosen ones the initial configuration to initialize the table in those three places.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/create-table.svg' | relative_url }}" alt="The auto-admin's create table toward the partition metadata and the storage nodes">
  <figcaption>
    <span class="figura-label">Figure</span>
    the create table crossing the boundary between the planes: the auto-admin registers the three chosen storage nodes in the partition metadata and then sends them the initial configuration; the partition metadata sits on the boundary, because the control plane writes it and the data plane reads it
    <span class="figura-ref">whiteboard p. 8 / notes p. 8</span>
  </figcaption>
</figure>

Over that path the division is drawn: a curve that splits the drawing in two, with the control plane and the auto-admin on one side, and the data plane with the data nodes on the other. Where do we see the advantage? If the auto-admin goes down for whatever reason, the customer can keep using the whole data plane, which has more redundancy, is more powerful and is more synchronous: every request returns right away. The auto-admin can stay down for a while without it being noticed on the other side. It can even receive a table request, crash halfway through, be restored and finish it later. But the two are well separated.

## Tasks of the control plane

What's left is to see what DynamoDB uses the auto-admin for, which also sums up what control planes are typically used for. There are four things.

The first is the **table lifecycle**, and it rests on a general property of the control plane: its requests are typically asynchronous. Creating a table is a relatively slow operation that involves coordinating with many places. You send the request, the system confirms it's going to process it, the table shows up in the "creating" state, and meanwhile the control plane runs a **workflow** that queries the partition metadata service, contacts the various nodes, and so on until it's done. It's rare for the control plane to do complex things synchronously, because it could end up blocked for quite a while; that's why it uses workflows.

The second, just as important, is **fleet monitoring**. *Fleet* is usually used for a cluster, for all of its machines. The auto-admin actively monitors all the storage nodes: DynamoDB's failure detector is part of it, and when it detects a failure it replaces nodes and restores them.

The third comes out of that same monitoring, but it targets something else. The auto-admin also detects very *hot* partitions: those that receive a very high volume of accesses. DynamoDB's basic strategy is to split that partition into two halves, expecting the traffic to divide in equal parts. Sometimes that doesn't happen, and the typical case is *hot keys*, which we'll run into again with Memcache, and which this strategy doesn't solve. But in general, if there's a lot of uniform traffic toward a partition, the auto-admin detects it and splits it. For that it has to do many things at once: record it in the partition metadata service, create the new node, transfer half of the keys to it. It manages all of that with another workflow, and that's **scaling and rebalancing**.

The fourth and last—it surely does more, but this is the last interesting category—is that it **takes and manages the backups**: it makes sure the data is saved to another storage, S3, and monitors that the backup actually happens every so often.

None of these four things is essential to real-time operation. The user doesn't directly care that they run: they care that they exist, that the system monitors and restores itself. That's why they go to a system separate from the one that serves their requests.

And there's an organizational corollary. Typically this system is run by a separate team within the DynamoDB organization: one operates the control plane, another the data plane, another the partition metadata. It's a very large system, with many people, and splitting it into subsystems also makes it easier to organize the teams.

---
