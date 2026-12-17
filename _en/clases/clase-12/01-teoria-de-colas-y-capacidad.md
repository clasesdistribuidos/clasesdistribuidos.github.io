---
title: "1. Queueing theory and capacity"
parent: "Lecture 12 — Cache consistency"
nav_order: 1
traducido_de: e7eb873
---

# 1. Queueing theory and capacity
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## The bottleneck and the queueing model

There's a resource that shows up every time you want to scale a database, and that usually gets combined with everything we've been seeing: adding caches to it. We're first going to see why adding them is justified, and then the more interesting part, the one people tend to take lightly and almost never pay attention to: cache consistency.

Facebook was originally an old-school web application: inside it had an HTTP server—Apache; today it could be nginx, which hadn't come out yet when Facebook started—that the client connected to, and that server connected internally to a relational database, which back then could well have been MySQL; Postgres wasn't as widespread yet. It's the first iteration anyone would build: a single machine, with everything inside.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/servidor-una-maquina.svg' | relative_url }}" alt="A client against a single machine with the HTTP server and the database">
  <figcaption>
    <span class="figura-label">Figure</span>
    the first iteration: one machine with the HTTP server and the database inside, and the client talking to it over HTTP
    <span class="figura-ref">notes p. 1 / whiteboard p. 1</span>
  </figcaption>
</figure>

The first step in scaling this, which we saw in the early lectures, is to scale the web server. There's no longer a single client but many, and a load balancer goes in front of everything. For a long time load balancers were dedicated, expensive hardware appliances—F5 was the reference name—and today the usual thing is software, like HAProxy, nginx or Envoy, or the cloud provider's load balancer. Conceptually they're an ordinary network component: it could be a Linux machine with lots of network cards to connect the machines it balances toward; there's nothing more complex than that. It goes in front of several servers that, rather than replicas, are stateless servers: they have no state, and so, if one fails, it gets replaced by another without anyone noticing. All of them connect to the relational database.

We'd already said that this database, being relational, is harder to scale than the middle layer. You add machines to the middle layer and it works; not so with the relational one, because it has hard disks, and there you have to use the techniques from earlier lectures. The easy version is to stay with a single database; at most, with a replica, a primary and a secondary, where you can read from one or the other. But that's already beyond the basics, so let's stick with a single database.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/escalado-web.svg' | relative_url }}" alt="Load balancer, stateless HTTP servers and a relational database">
  <figcaption>
    <span class="figura-label">Figure</span>
    scaling the web layer: the load balancer spreads the clients across stateless HTTP servers, which can be multiplied, but they all end up at the same database
    <span class="figura-ref">notes p. 1 / whiteboard p. 1</span>
  </figcaption>
</figure>

Now the bottleneck has moved: however many HTTP servers we put in front, they all end up accessing the same database, which ends up being the bottleneck. That's where we're going to put caches. Not to speed up access, but to give the database more power, in quotes. The quotes are on purpose, and we'll see shortly what we mean.

Before that, it's worth looking at how the capacity of these components to receive requests is modeled mathematically. What follows is a brief introduction to queueing theory, simplified, with only what's needed for this lecture; anyone who takes the Simulation course will see it in much more depth. The idea is to come away with a couple of basic ideas that give us intuition about how servers get overloaded, because a server that receives requests is basically a queueing system.

What does that mean? Modeling a system that receives inputs—requests, to keep our language—and from which responses come out. The requests can be queries to the database and the responses the result of the query. We draw the system as an abstract circle on purpose, because inside there can be any component. It can be the whole setup we just drew: then the requests come from the clients and the responses go back to them. Or we can study just the database: then the requests are the ones that reach it and the responses the ones it returns. The same tool works for both readings, and that's the advantage of leaving the circle empty.

There are three parameters we're going to play with, and let's say up front where we want to get to: understanding what happens when we put a much faster cache in the system, and how it improves it. The first is λ(t), the input rate, in requests per second; if you like, the derivative of the requests. The second is δ(t), the output rate. And the third, the key to everything because it's the one that tells us how much capacity the system has left to keep serving people, is N(t): the number of clients inside the system.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/sistema-caja-negra.svg' | relative_url }}" alt="The system as a black box with λ(t), δ(t) and N(t)">
  <figcaption>
    <span class="figura-label">Figure</span>
    the system as a black box: requests come in at a rate λ(t), responses go out at a rate δ(t), and inside there are N(t), no matter how it's built
    <span class="figura-ref">notes p. 1 / whiteboard p. 1</span>
  </figcaption>
</figure>

There's a subtlety. The system is abstract, and so is what it means to be inside it. They can be requests that are processed in parallel: they arrive, get processed and are returned. Or it can be something sequential, with a queue inside. Queueing theory doesn't necessarily say there has to be a FIFO queue; we can have a queue from which elements are taken and then processed in parallel. For our analysis, N(t) is the number of people who came in and are being processed, or waiting to be, and who will eventually leave. That it doesn't matter which of those forms it takes is what's elegant about the theory: we're looking for relationships among those three variables that don't depend on how the system is put together inside.

There's an intuitive observation that turns out to be very reasonable. If things come in faster than they go out, they're going to pile up inside. If the system were a queue, we'd see it fill up: each element that arrives stacks up behind all the ones already there. And that translates into something very concrete: those people are going to have to wait longer and longer.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/sistema-que-se-llena.svg' | relative_url }}" alt="A system with a queue that fills up">
  <figcaption>
    <span class="figura-label">Figure</span>
    the system that fills up: when more requests come in than go out, the ones arriving pile up in the queue
    <span class="figura-ref">notes p. 2 / whiteboard p. 2</span>
  </figcaption>
</figure>

Formally, the derivative of the number of people inside is the difference between the two rates: `dN(t)/dt = λ(t) − δ(t)`. To simplify, we're going to study the steady case, in which the same number of people come in as go out. If `λ = δ`, that derivative is zero and `N` is constant. It's a big simplification, but it's going to serve us for several things.

The important thing is this: if the system's capacity to let people out—ultimately, its capacity to dispatch requests—gets out of balance, things start to pile up, which is exactly what we don't want. And that capacity is what we want to calculate.

## Little's law

The big formula in this business, the one that's going to let us justify the cache, is called Little's law. It relates three quantities and it's very simple: obvious, even, if you stop to think about it. There are mathematical proofs, but we're not going to see them; it's enough for us to understand what it says and know how to use it.

The three quantities are long-run averages, though not all of the same kind. Requests don't come in at a constant rate, they fluctuate; but over time, the average number of clients inside the system is what we call `L`. The second is λ, the same as before: the arrival rate, also averaged over time. The third is `W`, which we hadn't named: the time each request spends inside the system, counting both what it waits and what it takes to be processed. This last one is an average per request, not over time, and the fact that the law brings together averages of two different kinds is what makes it less obvious than it looks. The law says they're related in the simplest way imaginable: `L = λW`.

An easy example shows that it works. Let's think of a café, a Starbucks, drawn as a house, and we want to calculate how many chairs to put inside. We have two pieces of data: the arrival rate, 45 people per hour; and the time spent there, 25 minutes per person, counting everything they do between arriving, waiting in line, ordering the coffee, sitting down and drinking it. What we don't know is how many people there are inside on average, which is exactly the `L`. That's the capacity the place needs to have.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/cafe-ley-de-little.svg' | relative_url }}" alt="Little's law applied to a café">
  <figcaption>
    <span class="figura-label">Figure</span>
    Little's law in a café: if 45 people come in per hour and each one stays 25 minutes, inside there are on average L = λW = 18.75 people
    <span class="figura-ref">notes p. 2 / whiteboard p. 2</span>
  </figcaption>
</figure>

The calculation comes straight from the formula, converting the minutes to hours so the units work out: `45 p/h × 25/60 h = 18.75 people`. That number is an average, and it also includes the people waiting in line, who don't take up a chair. To decide how many chairs to put in you have to think about the peaks, and for that you need to know how the arrivals are distributed, something the law doesn't say; with some 25 chairs we leave a margin by eye. That's where you see the power of the law: these relationships are hard to reason about at first, but analyzed with a bit of care they turn out to be very logical. What we did was relate the three quantities, and with that we're going to think through several more examples.

Each quantity has a direct counterpart in the system we're interested in. The number of clients in the system we typically relate to the maximum number of connections we can support: if we have a connection pool, those connections are the café's chairs. With one caveat: the pool is a maximum and `L` is an average, so the pool isn't `L` but its ceiling. The arrival rate is the same as before, and in the steady case it coincides with the throughput, the requests per second the system dispatches. Outside that case they come apart: if more arrive than the system can dispatch, the throughput stays at that capacity and the difference piles up inside. And the time to process each query, if we're looking at a database, or each request if we're looking at something else, is `W`. By combining them we can calculate, with a multiplication and solving for one variable, what the average query speed or the size of the thread pool has to be. And there's an important asymmetry: the arrival rate is the only parameter we don't control. If we know we're going to have so many requests per second, there's no choice but to touch the other two variables.

A second example, closer to what we do: a doctor's office, with six patients inside on average and ten per hour arriving. Those six are the ones waiting and the ones being seen, combined in a single number; in a moment we'll see why. And since we're in equilibrium, if ten per hour arrive, ten per hour leave. Now the question goes the other way: we're given the number of people inside and we don't know how long each one takes. It's what anyone asks themselves when they go to the doctor: how long am I going to be here. We solve for it: `W = L/λ`, and the calculation is `6/10 = 0.6 hours`, about 36 minutes. What matters is the relationship between the variables and how they determine one another.

Now the really interesting part, which we already anticipated: the internal structure of the doctor's office doesn't matter—how many doctors there are, whether there's a queue or not, how many patients are seen in parallel. To see it, it's enough to try different architectures with the same numbers. One possible form is a queue of five people and then an office with a single doctor. With ten patients per hour and six people inside in total, five waiting and one being seen, the calculation gives 36 minutes for each one.

But it could be a completely different system: six offices in parallel, each with its own doctor, and no queue. Patients arrive and are seen right away. With ten patients per hour and six people in the system, now in parallel, Little's law gives exactly the same thing: 36 minutes. What changes completely is the interpretation. Here each doctor spends 36 minutes with their patient: a very unhurried visit. In the previous system the doctor saw patients quite a bit faster, because those 36 minutes were split between the waiting line and the consultation proper.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/variantes-del-consultorio.svg' | relative_url }}" alt="Doctor's office with a queue and one doctor, and six offices in parallel">
  <figcaption>
    <span class="figura-label">Figure</span>
    two hospitals with the same input, 10 patients per hour: a queue of five and a single doctor's office, or six offices in parallel with no queue; from the outside they give the same L and the same W
    <span class="figura-ref">notes p. 3 / whiteboard p. 3</span>
  </figcaption>
</figure>

What we're after is the intuition, not the mathematical theory. To pin it down we need a third version, closer to how systems actually work: two doctor's offices and a line of four people in front. The global parameters are still the same, on purpose, so it's clear that the result doesn't depend on how the system is arranged inside. Now there's a combination of two systems: the queue and the doctors, connected to each other, with the particularity that the λ coming out of one is the one going into the other. That λ is a parameter common to both.

If at some point the doctors slow down, the λ coming out of them is smaller than the one going in, and the queue grows. If they speed up, the queue shrinks. Our case is a morning when a huge number of patients came in, that happened, and afterward everything settled into a steady state, but with a fixed queue in front.

With that decomposition we can calculate several things. The full `L` is six. Of those six, two are in the offices, because there are two of them: `Lm = 2`. That leaves `Lc = 4` in the queue. And λ is ten all the way through: ten per hour come in, ten leave the queue, ten go in to the doctors and ten leave the hospital. Applying the law to each subsystem: `Wc = 4/10 = 0.4 hours` waiting in the queue and `Wm = 2/10 = 0.2 hours` being seen.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-12/subsistemas-en-serie.svg' | relative_url }}" alt="Queue and doctor's offices as two subsystems in series">
  <figcaption>
    <span class="figura-label">Figure</span>
    the queue and the doctor's offices as two subsystems in series: the same λ goes through both, and Little's law holds for each one separately, with Lc and Wc for the queue and Lm and Wm for the doctors
    <span class="figura-ref">notes p. 3 / whiteboard p. 3</span>
  </figcaption>
</figure>

{: .nota }
> All three doctor's offices are at 100% utilization: a doctor who sees ten patients per hour nonstop spends exactly 6 minutes on each one, six doctors at 36 minutes give exactly ten per hour, and two at 12 minutes do too. With exact numbers that works out, and the morning queue can stay fixed. In a real system arrivals and service times vary, and two things happen that the example doesn't show: with utilization at 100% the queue doesn't stay still but grows without bound, and even below that a queue forms, because sometimes several arrive together. The wait grows faster and faster as the utilization `ρ = λ/μ`, with μ the rate at which the system can dispatch, approaches 1. In the simplest model, M/M/1—Poisson arrivals, exponential service times and a single server—the time in the system is `W = 1/(μ − λ)`: going from 50% to 90% utilization multiplies it by five, and going to 99%, by fifty. Little's law holds just the same in every case; what it doesn't say is what `W` will be, and that curve is the one worth keeping in mind when talking about capacity.

The details of this calculation don't matter that much. The idea to come away with is that the internal structure of the system doesn't matter, because the law lets us look at it from the outside. Back to our problem, that means we're not going to need to know how the database works inside. We only need to know how long a request takes; and that if we speed it up, the maximum throughput the system can sustain goes up. With the same demand, a faster request doesn't make more come in: it makes fewer be inside at the same time, and that's what leaves room for more to come in when demand grows.

---
