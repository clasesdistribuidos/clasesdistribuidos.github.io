---
title: "5. Cloud services"
parent: "Lecture 9 — Dynamo II and DynamoDB"
nav_order: 5
traducido_de: ea01b7c
---

# 5. Cloud services
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


If we go back to the table we started with, we've now seen everything: consistent hashing and vector clocks last lecture, and sloppy quorum, Merkle trees and gossip today. The catalog is complete, and that's what makes this paper valuable: it's a great catalog of the mechanisms you actually end up using when it's your turn to implement a distributed system.

There's still the other paper, the DynamoDB one. Its architecture is interesting, but the most interesting thing is something else: it's the first cloud service we're going to study.

Beyond the commercial use of the term, what does it mean for something to be a cloud service? It's understood by contrast. The previous papers were architectures invented by Google, Amazon, Facebook or whoever, and those same companies had to deploy them: set up the nodes, configure them and maintain them on their own infrastructure.

Dynamo illustrates the point well. Each Amazon team that wanted to use it asked the team that had invented it how it worked; they were handed the repository, or whatever it was, and that team deployed its own Dynamo. They were responsible for making it work, and if something broke they had to fix it themselves. For a long time, that's what distributed systems were.

That changed a lot, because now almost everything is delegated to cloud services. A cloud service is, basically, a distributed system that another organization operates: generally a cloud provider like Amazon, Microsoft or Google, the big three, and some smaller ones. That's the main difference.

There's another difference, a more philosophical one. Dynamo, the Google File System, MapReduce: none of them had value in itself; rather, each solved a problem. Amazon installed Dynamo to solve the shopping cart so that customers could make their purchases; that's where its revenue came from. Dynamo was just one component of the system. In a cloud service the relationship is the reverse: the service itself is what's being sold.

DynamoDB was born precisely with that goal: to take the idea of non-relational databases, which had been very well received, and sell it as a service managed by Amazon. We'll get there. But a cloud service has four properties that set it apart from everything we've seen before, and we need to look at them first.

---

## Fully managed

Behind each of these services there's a team that develops and maintains it, but from the outside you don't operate it. The DynamoDB paper has a name for that: the service is *fully managed*, completely operated by the company.

When it's your turn to use DynamoDB—and it's likely that at some point in your career you'll have to—the experience is this: you create a table, the table appears and you start using it. You don't have to worry about provisioning. The cloud is a very poetic term, but things aren't in any cloud: there are physical servers. When you create a table, someone on the other side has to pick a physical server, with its processor and its disk, and the table is created on that machine's disk. All of that is transparent: none of it is chosen or seen by whoever created the table.

Scaling is also handled by them. Software updates depend on the system, but in most of them you don't have to worry about updating the operating system of whatever runs your table. Then comes fault tolerance, and here there's something almost paradoxical: if Amazon handles it, it seems this course would have no point, because we've spent two months talking about fault tolerance and, if you use DynamoDB, you forget about the subject. There's a nuance, though: if you want to work at Amazon, you have to learn how it works and all the techniques that implement it, which are also used at small scale. The same goes for replication. And the list is longer: these are just a few examples of what a fully managed service solves for the customer.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/cliente-contra-la-api.svg' | relative_url }}" alt="The client against the DynamoDB API">
  <figcaption>
    <span class="figura-label">Figure</span>
    the client against the DynamoDB API: the client only sees the API, and the service takes care of provisioning, scaling, software updates, fault tolerance and replication
    <span class="figura-ref">notes p. 5</span>
  </figcaption>
</figure>

That's fully managed. All the problems we put so much thought into, Amazon charges to solve them: it has staff who, when something fails, get up in the middle of the night, connect over SSH and fix it. It's one of the most attractive properties for companies, because the hardest part of a distributed system is delegated to another company. And that made large-scale web development much easier: the internet grew explosively when there were big companies dedicated to solving the hard problems and very small companies that simply used those services.

## Multi-tenant

For that to make sense, the numbers first have to add up. It wouldn't be viable for someone to have to install a physical machine in the rack and get it running for every new Amazon customer.

Hence the second property: these systems are *multi-tenant*, and a *tenant* is someone who rents. On a single system—a single DynamoDB, for example—all the users live mixed together. Each one is isolated from the others, but they share the same infrastructure, and that makes it possible to apply economies of scale. It would be very costly for each customer to have its own DynamoDB. What's needed, then, are mechanisms so that a user who uses one part of the system heavily doesn't interfere with another; in the jargon, the *noisy neighbor*.

It wasn't always like this. Before Amazon, when this wasn't even called the cloud, there were providers that worked the other way around: for each new customer they created a new Postgres instance, and each one ended up with its own database running separately.

And the question didn't disappear with them. People who aren't familiar with modern systems often ask whether each customer of a company has its own database or whether it's all a single database. The answer is that they're all in a single database. The operational and economic cost of dedicated infrastructure per customer, when you want thousands or millions of customers, would be prohibitive.

That's what multi-tenant is: the customers share the system, abstracted so that none of them notices. In cloud systems it's practically a fundamental principle.

## API with an SLA

Then come finer details. The API has a strict SLA, and that's part of what they sell: a guarantee of availability and latency. How lax it is depends on the company. Amazon measures availability in number of nines: 99.99% of the year the system has to be up, and the remaining 0.01% is the tolerated downtime margin. The year has 525,600 minutes, so that margin is 53 minutes: if the service was down for less than that in the year, the contract was met. If they go over, they refund a percentage of the money according to the time exceeded. That's how strict they are about the SLA.

They don't just sell the service, but also, as part of the contract, the guarantee that it's going to work. All the big providers have guarantees of this kind.

## "Unlimited" scale, elasticity and serverless

The other very promising thing for companies, especially startups, is unlimited scale. It isn't really unlimited: it is in the sense that if the DynamoDB instance turns out to be insufficient, we can expand it, in principle without limit. It's also called elasticity. They're marketing terms and somewhat confusing. What matters is that all the provisioning is abstracted on the service's side: the customer no longer chooses how many nodes its DynamoDB has, it simply requests more capacity and the system adapts.

Off to the side there's a term you hear a lot and that at some point we'll see in more detail: *serverless*. It doesn't mean there's no server. It applies more to compute. When you buy compute—virtual machines, containers, dedicated servers—each product exposes different visibility into the physical machines. In Amazon's virtual machine product, you create a machine, you see it and you can access it. In another product, a serverless one, called Lambda, you send some code and that code runs somewhere. What you configure is how much memory the function has—the processor scales along with the memory—and how many copies can run at once; how many instances are needed at each moment Amazon decides on its own. Those requests also run on servers, but Amazon administers them and you don't see them: hence serverless. It's an administrative matter. Capacity is much more abstracted, and the unit stops being the machine: with virtual machines you count machines, with Lambda the concurrent executions allowed. It's another trendy term, tied directly to that supposedly unlimited scale.

---

## Billing model

The billing model is almost a break from the hard theory, and yet it's the part you're going to deal with the most: in professional practice you interact with cloud providers much more than you build services like these. When something fails or behaves anomalously, the theory helps you intuit what might be wrong—consistency problems, for example—but day to day what you worry about is how the services scale and how much they charge.

The main characteristic is again understood by contrast. Before, you bought a physical machine and installed it somewhere: an investment all up front, with the calculation of how long it takes to pay for itself, the amortization over the years, and the decision of how much extra capacity to buy so as not to fall short. In a cloud service that disappears: you're charged like electricity or gas, pay-as-you-go. It's a fundamental principle that in the broad sense never fails: if you use less, you pay less; if you use more, you pay more. The variations are in the details, and three examples show how different they turn out to be.

The first is virtual machines. In Google Cloud, for example, you're charged per hour of use: if you leave a machine running for three hours, the bill says three hours multiplied by the hourly price.

The second is a CDN, a *content delivery network*: a network of cache servers distributed around the world, which serve images and web pages from a place close to whoever requests them, which speeds up downloads a lot. If everything had to reach the central server, which may well be in the United States, it would be very slow. The caches connect on their own to the origin server, which sends them the content, and you access that nearby copy. The familiar example is Netflix: when we watch it, the traffic doesn't go all the way to the United States but to some nearby server, in the Buenos Aires area. A CDN charges by traffic. What's striking is that the model is completely different from the previous one: one charges by the hour, the other by traffic. And in neither is there an upfront payment before you can start using the service.

The third is DynamoDB, a database, which combines two dimensions: storage and requests per second. It charges more the more space is used and the more queries are made. The calculation is more complicated, but the idea is the same: the more it's used, the more it charges. And if it's barely used, there may be some fixed costs, but the bill doesn't go up.

This has an architectural consequence, and it's the most interesting part. The user connects in the abstract to the cloud service and uses it. But internally these companies had to invent other services to make usage-based billing possible. The cloud service sends data to a service usually called *metering*, the equivalent of a house's gas meter: it keeps sending it each user's usage metrics. In DynamoDB, where requests per second are charged, it reports every so often how many requests each user made. Metering aggregates all that data and passes it to the *billing* service, which combines it with the prices, does all the accounting complications, and the result goes back to the user: the bill, which then has to be paid.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/circuito-del-cobro.svg' | relative_url }}" alt="User, cloud service, metering and billing">
  <figcaption>
    <span class="figura-label">Figure</span>
    the billing loop: the user uses the cloud service, metering measures how much they used it and billing sends them the bill
    <span class="figura-ref">notes p. 6 / whiteboard p. 6</span>
  </figcaption>
</figure>

Cloud services had to solve a part you wouldn't imagine: if this is going to be sold, you have to be able to measure it and charge for it.

---
