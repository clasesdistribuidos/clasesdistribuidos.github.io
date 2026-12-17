---
title: "1. Historical introduction: five eras of distributed systems"
parent: "Lecture 2 — MapReduce"
nav_order: 1
traducido_de: 712e2ce
---

# 1. Historical introduction: five eras of distributed systems
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


MapReduce is a name we've probably run into before. Several courses teach you to write mappers and reducers, and sometimes they're run on a single machine: the approach is that of a programming model. That's legitimate and useful, but it leaves out what we care about here, which is how the system works on the inside.

Even so, we're going to go over the programming model in general terms, so that nobody gets lost; but the goal is the machinery that makes it possible to run that model on a large set of machines.

Before that, it's worth taking one more step back and laying out a general chronology of distributed systems, which is what explains why MapReduce exists and when it came about. We're going to go through five eras, and MapReduce is going to show up in its proper place: as the answer to a question someone was asking at that moment and not before.

## Era 1: theoretical foundations (70s–80s)

This whole field, back when it wasn't yet called distributed systems, grew out of theoretical problems: not out of a product or a commercial need, but out of problems that the first scientists working with networks ran into, in the late 70s and through the 80s.

The central figure of that era is Leslie Lamport, and the easiest way to introduce him is through something more familiar than his contributions to distributed systems: he invented LaTeX, the tool scientists write their papers with. He also invented TLA+, a language for specifying systems, about which he wrote *Specifying Systems*, which is freely available on the internet; it is, at bottom, a mechanism for checking that a distributed system is functionally correct. It came close to making it into the syllabus and was left out because it would have taken us too far afield.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-02/leslie-lamport.jpg' | relative_url }}" alt="Leslie Lamport">
  <figcaption>
    <span class="figura-label">Figure</span>
    Leslie Lamport, the central figure of the era of theoretical foundations
    <span class="figura-ref">photo from his personal website, free to use, via <a href="https://commons.wikimedia.org/wiki/File:Leslie_Lamport.jpg">Wikimedia Commons</a></span>
  </figcaption>
</figure>

Lamport was a mathematician and he also knew physics and relativity. That's where one of his first observations came from, which he himself told in some interview: something that happens in relativity—the impossibility of synchronizing clocks—also happened in distributed systems.

{: .nota }
> Special relativity establishes that there is no invariant total order of events: two observers can disagree about which of two events happened first, and all that's left is a partial order in which one event precedes another if it can causally affect it. That's the structure Lamport carried over to distributed systems. Reference: Leslie Lamport, *Time, Clocks, and the Ordering of Events in a Distributed System*, CACM, vol. 21, no. 7, July 1978, pp. 558-565.

Two clocks want to set themselves to the same time and they can only communicate by sending each other messages. The first sends the second the time it has, and when that message arrives, the second doesn't know how long it took on the way: the time it received may already be old. They can exchange messages indefinitely: exact synchronization isn't going to be achievable.

The conclusion he drew from that guides the rest of the course: if absolute times are unattainable, they aren't what matters. We're going to see that very few distributed systems rely on real-time clocks. What matters much more is what happens first and what happens after.

The question of the era was posed mainly by mathematicians: there were no practical applications driving it yet. It's how to coordinate different processes when there are two resources that can't be shared: memory and the clock. Neither of the two is shared in a distributed system. We're not going to solve that once and for all: throughout the course we'll see many techniques that mitigate it.

Among the contributions of this period—not all by Lamport—there are three worth mentioning. The first is Lamport clocks, more or less halfway through the syllabus, and with them vector clocks. Here we have to avoid a confusion the name invites: we're not going to solve the problem of having a global clock. "Clock" refers to a mechanism for ensuring that a message that occurred on one node happened after another that occurred on a different node: a relative order, not an absolute one. And what that solves has a name: causality.

{: .nota }
> Vector clocks are not Lamport's. They were developed independently by Colin Fidge—*Timestamps in Message-Passing Systems That Preserve the Partial Ordering*, 1988—and Friedemann Mattern—*Virtual Time and Global States of Distributed Systems*, 1989. The technical difference is what motivates them: a Lamport clock captures a necessary condition of causality; a vector clock, the implication in both directions.

The second contribution—this one indeed formalized by Lamport—is the replicated state machine, which we'll see in detail next lecture. The idea is simple, and it's going to be important when we get to storage systems and how fault tolerance is achieved there. One way to have it is to have replicas: instead of one database, two identical databases.

And how do we get them to be identical? Let's consider a database to be a state machine, something like a finite automaton: given an event, you know which other state it's going to move to. If that's true and we send the events in the same order to two of those machines, we'll always end up with the same final state.

An example makes it easier, because a huge number of systems have this property. Think of our bank account: if we start from the balance of a month ago and apply all the transactions in the same order in which they happened, we arrive at exactly the current balance. Why does it work? Because we apply the same operations in the same order, and because each operation is deterministic. When a deposit of 200 is credited, no random number is generated: the sum always gives the same result.

Let's put it with two machines, A and B, and a sequence of operations a, b, c and d. If we apply the same operations to both in the same order, the final result is going to be the same. There, in the word "order," is where the concept of logical clocks comes in.

And with that, apparently, we've solved replication. But in reality we've handed the problem off to the order: now the question is how we get the same order to reach both machines.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-02/maquina-de-estados-orden.svg' | relative_url }}" alt="Two machines receiving the same string of operations">
  <figcaption>
    <span class="figura-label">Figure</span>
    replication as a state machine: two machines that apply the same operations, a, b, c and d, in the same order, reach the same state
    <span class="figura-ref">whiteboard p. 1, fig. 1</span>
  </figcaption>
</figure>

An immediate answer: have a single machine define the order, with a log of operations that it sends to the two replicas. It works, but we've moved the replication problem onto that single machine: if that machine fails, everything fails.

We need something different: a small algorithm so that the two machines agree on which operation is next. That's the consensus problem, the third contribution of this era.

Quite a bit later, toward the late 80s, Lamport proposed an algorithm that solves consensus: Paxos. It's notoriously hard to understand, and there's a whole story around that. And yet the problem it solves is central.

{: .nota }
> The date is worth clarifying, because the reference usually cited is from almost ten years later. Lamport published the algorithm as a technical report of the DEC Systems Research Center—*The Part-Time Parliament*, SRC Research Report 49—and submitted it to Transactions on Computer Systems in 1989. The paper presented it as an allegory about the legislators of the ancient island of Paxos, and the reviews were hostile—one, according to Lamport, was a diatribe against the use of humor in a scientific paper. He resubmitted it in 1995 and it finally came out in 1998, in ACM TOCS, vol. 16, no. 2, pp. 133-169.

Anyone who works long enough with distributed systems ends up finding that, somewhere, you have to get several machines to agree on some value.

We could then implement Paxos, but it has two problems. The first is that consensus is reached one value at a time: we'd have to run one Paxos for the first operation, another for the second, and so on; there are ways to solve that, but they're not practical. The second is that it's extremely hard to implement: the failure-free case is simple, and the complicated ones show up when something fails at the least convenient moment.

That's why what we're going to study in depth is another, more modern algorithm: Raft, from around 2014. It was invented precisely so that consensus would be easier to understand than in Paxos, and even so it's going to be the hardest paper of the course: it takes about a week of reading, a little each day. Like all these algorithms, Raft is made up of many independent pieces that interact so that the whole works. The way to read it reveals itself: you think of an edge case, go back to the paper, and there the answer appears, explaining why the algorithm doesn't fail in that situation.

This whole first era is the most mathematical part of the course and, though it demands effort, it's stimulating. A warning: the eras aren't independent and don't have clean edges; they overlap. Paxos is from the late 80s and Raft from 2014, so the answers to this era's questions kept arriving when the other eras had already gone by.

## Era 2: attempts at transparency (80s–90s)

Already in the 80s there was a shift toward more practical matters, toward systems that someone actually wanted to build and put into operation. We're going to call that stage the era of attempts at transparency, and it runs from the 80s to the 90s.

The strategy of the period can be summed up in one line: we have a network, we're going to build a distributed system, and building a distributed system means hiding the network.

The first example we saw, last lecture, is the network file system: when it worked well, it worked well; when it didn't, it was a considerable source of problems.

The other mechanism of this period, the one we ended last lecture with, is remote procedure calls, RPC. What was wanted initially was for the network to be completely transparent: for the caller to think it was making a local call. Today the situation is different, and better: we benefit from calling an RPC being easy, but the caller knows perfectly well that it's an API that goes to another system. That's why RPC is what best survived from that period: it kept the convenience and dropped the deception.

There's another interesting line of work that today is a practically extinct discipline: distributed operating systems. There were several famous examples in their day.

One was Amoeba, from Tanenbaum's team: the one from the operating systems book, author of MINIX and protagonist of a famous debate with Linus Torvalds. That team was trying to build an operating system that looked like it was all on your own machine but was spread across many parts. It was abandoned for the same problems as NFS: when it failed, it did so in ways that were hard to diagnose.

There is, even so, a curious point. Today there are systems that resemble a distributed operating system and at the same time have nothing to do with one: you could think that a data center orchestrator—Kubernetes—performs some operating system functions, and at the same time the objection is immediate. Both readings can be defended.

Another well-known one from the period is Plan 9, which really did want to be a distributed operating system and some of whose ideas stuck around. The full name was Plan 9 from Bell Labs, a nod to *Plan 9 from Outer Space*, the Ed Wood movie. It can still be installed and explored, although today it has very little activity; even so, it hasn't been forgotten.

{: .nota }
> It's worth saying what those ideas are, because we use one every day and we're going to use another in this assignment. **UTF-8** came from there: Ken Thompson and Rob Pike designed it in 1992 while converting Plan 9 to support Unicode, implemented it in a weekend, and brought it to the meeting at which X/Open chose it as Unicode's byte format; today it's the dominant encoding on the web. **9P**, Plan 9's protocol for accessing hierarchical file systems, is implemented in Linux and in WSL. The `rfork` call, the basis of lightweight threads, was adopted in the BSD derivatives and reappeared in Linux as `clone`. And **Go**, the language of this course, was designed by Griesemer, Pike and Thompson: the three came from Plan 9, and a good part of the language's simplicity comes from that experience.

And this whole series of attempts to hide the network was refuted by a foundational paper we talked about last lecture: *A Note on Distributed Computing*, by Waldo et al., 1994. The argument is direct: it's not a good idea to ignore that there's a network underneath, because then all the problems show up.

{: .nota }
> *A Note on Distributed Computing*, by Jim Waldo, Geoff Wyant, Ann Wollrath and Sam Kendall, Sun Microsystems Laboratories, technical report SMLI TR-94-29, November 1994. The four characteristics of the network that the paper lists as impossible to hide—latency, memory access, concurrency and partial failure—are the ones we saw in detail last lecture.

## Era 3: middleware (90s)

On to the 90s, and the problems are now of another kind. It's the era of corporate computing: many companies whose operations relied heavily on having systems, and on the other side others—Microsoft, IBM—that sold those systems to them. The main problem wasn't data volume: big data doesn't show up here; the term didn't even exist. What needed solving was how one system communicates with another in a distributed way. The middleware era is a hinge, because it's where a conceptual decision is made that was never undone.

The decision is this: the idea of a system where the network and communication are completely hidden is discarded. Instead of hiding them, they're acknowledged and given a place of their own in the drawing. The application on top, the network at the bottom, and in the middle a layer in charge of those communications: the middleware. That's what the word meant, literally: the software that sat in the middle between our application and the network.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-02/capas-y-middleware.svg' | relative_url }}" alt="Application, middleware and network, with the middleware's responsibilities">
  <figcaption>
    <span class="figura-label">Figure</span>
    middleware: the layer between the application and the network, which takes charge of communication, discovery, data transmission and error handling
    <span class="figura-ref">notes p. 2, fig. 1 / whiteboard p. 2</span>
  </figcaption>
</figure>

What did middleware solve? Communication, to begin with. Then discovery: our system wants to connect to another one and you have to find out which one it is and what it's called, and the application doesn't want to deal with that. Then data transmission. And finally error handling, which, where communication goes over a network, is an enormous responsibility and not a detail.

There were several kinds of middleware, and some classics that were taught at university until they became anachronistic. One was a large framework for communication between applications, a sort of complicated RPC—the simplification is considerable and a specialist would object: CORBA, Common Object Request Broker Architecture, a standard from one of those committees. What it proposed was distributed objects: calling remote methods. Today it's hard to find it implemented; there's surely some bank still using it, but it's not something that shows up in current practice.

{: .nota }
> The committee is the **Object Management Group** (OMG), founded in 1989 to standardize interoperability between object systems. CORBA 1.0 came out in October 1991 with the object model, the IDL—the interface definition language—and the APIs for dynamic invocation, with a single language mapping, to C. The first widely adopted version was CORBA 1.1, from February 1992. Source: the OMG itself.

And Java RMI, where does it fit in? The question is natural, because it also consists of calling remote methods. The answer is that it's much closer to RPC than to CORBA. CORBA was a large, complicated standard: you had to install servers in the middle, a whole infrastructure. RMI is the way Java does RPC, which is the more general concept. And that concept is quite broad: even REST, in some cases, could be considered a kind of RPC, because at bottom it's about calling remote functions. It's better to hold on to RPC as a concept than to any of its implementations.

The other classic of the era didn't disappear: it mutated and came back. It's called MOM, message oriented middleware. It's not as central today as in the 90s, but this kind of system is still in use, and that's what you need to remember.

The idea is the following. RPC is synchronous: you call the remote server and the caller stays blocked until it receives the response; it's the blocking version of a call, but in a distributed system. The correct definition of synchronous is a different one—that there's a bounded time to respond—although in practice that's what you see: you call, it blocks, it responds. The alternative is asynchronous communication: you send a message without waiting for the response, and the recipient receives it later.

{: .nota }
> "synchronous" is used in two senses that are easy to confuse. One is the colloquial programming one: the call blocks. The other is the one from distributed systems theory: a **synchronous system** is one in which there's a known upper bound on message delay and on the processing speed of the nodes. An **asynchronous system** has no bound at all: a message can take arbitrarily long, and the only thing guaranteed is that it eventually arrives. It's not a terminological subtlety: almost all the impossibility results in the course depend on which of the two models we're in.

Synchronous semantics is often easier to reason about, because we generally send a request and wait for a response. But other times we don't need to wait for it: all that matters is sending the message and having someone in the middle guarantee that it will eventually be delivered to the right party. The imprecise definition of this, which is also the most quoted, is "fire and forget."

Message oriented middleware had several characteristics, and the most important was that it was persistent. If we wanted to send a message to a server that was down, the middleware stored it and kept trying to deliver it until it worked. The message survived the recipient not being there, and whoever sent it didn't have to bother retrying anything. It also solved discovery, because you sent the message to the channel without knowing who was going to receive it.

We're going to study all this later in a more current context: that of message queues and streaming systems. Hardly anyone says MOM anymore, but it's the same kind of system, and the conclusion that matters is twofold: it's still in use, and moreover it's important.

Can gRPC work asynchronously without breaking with the concept? Only partially. It has a streams mode: instead of one call and one response, you can send many requests and receive many responses. That mitigates blocking while waiting for a response. But the limit is the same problem: if the recipient is down, we can't connect and we can't send it anything.

There are several current examples: SQS, Amazon's service; RabbitMQ; Kafka, a bit different but in the same category; and Pub/Sub, Google's. All of them are still in use. gRPC has some of this asynchronous semantics, but we're going to use the other one more, that of calling a function and receiving its response, because streams aren't part of RPC in general: they're something particular to gRPC.

## Era 4: web (2000s)

We arrive at the era that matters most to us, the web era, around the year 2000. What appears here is broadband, and with it the possibility of many users generating large volumes of information very quickly. The internet appears, and gigantic databases appear.

With that data come the companies that work with it, and what we'll see most in the course are systems from this period. It's worth naming the papers, because placing them in time explains why they exist: Google File System came out in 2003 and MapReduce in 2004, both from Google, like BigTable, from 2006, which we don't cover and is left as reading. And Dynamo, from 2007, from Amazon, which we are going to study.

All these companies were the first to run into the problem. Today many of those problems are largely solved, and that's precisely why we care about how they did it the first time. It fell to them because they were the first that had to handle gigantic amounts of data, and the tools of the time couldn't handle such volume: the distributed systems of that moment were focused on communication between different systems, on synchronous versus asynchronous messaging, on all the problems we've just gone through. They weren't designed to scale.

And this period is still the current one: what distributed systems solve today are problems of scale: large volumes of data and how to manage them.

## Era 5: cloud computing (2006–today)

From there, almost without a break, this evolves into cloud computing. The idea is simple: take all those techniques that companies developed for their own problems and start selling them as a service, just like electricity or gas.

The concrete example is storage: today you can rent capacity on the web instead of buying the hardware. These last two eras, the web and the cloud, are the slice the course studies.

Of the earlier ones we'll see some, though not everything. Of CORBA, nothing. Of MOM, yes: in particular Kafka, streaming systems and some SQS; perhaps not so much how they work on the inside, but what the idea behind each one is.

What remains is the most interesting part of the chronology, the part that closes it. When the teams at these companies took on the problems of scale, they had to turn to the theory that the researchers of the first era had developed. A large part of that theory had lain dormant and was taken up again when replication of enormous databases, or consensus, actually had to be solved. One sign is Raft's date: not until 2014, some fifteen years before a useful, practical consensus algorithm came along again, driven by this need.

There's one nuance missing that explains why the papers' dates are misleading: internally, these companies had arrived at equivalent solutions earlier, but they didn't publish them. Amazon had an internal version of something very similar to Raft.

{: .nota }
> There's no public documentation of Amazon's internal systems from before 2014, but the claim is backed by two published cases. Google used Paxos in **Chubby**, its lock service, and told what it was like to implement it in *Paxos Made Live* (Chandra, Griesemer and Redstone, 2007); and **ZAB**, ZooKeeper's atomic broadcast protocol, is from 2008: both predate Raft and were in production. There's also a precedent that corrects the idea of the fifteen-year gap: **Viewstamped Replication**, from Brian Oki's thesis supervised by Barbara Liskov (MIT, 1988), is a leader-based protocol that predates Paxos and is structurally more similar to Raft—the Raft paper itself acknowledges it as its closest relative. What was missing for fifteen years wasn't a consensus algorithm that worked, but one designed from the start to be understandable.

---
