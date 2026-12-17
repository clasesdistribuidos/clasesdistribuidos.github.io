---
title: "2. Distributed systems: definition and motivations"
parent: "Lecture 1 — Introduction, TCP/IP and RPC"
nav_order: 2
traducido_de: e25319b
---

# 2. Distributed systems: definition and motivations
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Multiprocessor versus distributed system

With all that preamble out of the way, we're now in a position to define what we mean by a distributed system. It's worth giving that definition backwards, starting with what it is *not*, because there are several possible configurations and not all of them count.

It's not a system where there's one memory—memory proper, RAM—and several CPUs connected to it. At a low level that's a perfectly fine place to be, but when we have several CPUs connected to the same memory, as happens in any multicore machine—which is what every machine is today—that's a multiprocessor and not a distributed system.

A distributed system is going to be something else: one memory and another memory, one CPU and another CPU, each CPU with its own. What changes is the connection between the two, which now becomes a link, a network. The drawing is schematic and someone from computer organization might not like it, because CPUs aren't literally connected that way; but that link is there to emphasize one thing, the important one: this CPU cannot directly access that memory.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/multiprocesador-vs-distribuido.svg' | relative_url }}" alt="A multiprocessor and a distributed system drawn side by side">
  <figcaption>
    <span class="figura-label">Figure</span>
    a multiprocessor and a distributed system: in the first, the two CPUs share the same memory; in the second, each one has its own and the only thing joining them is a network link, so neither can write to the other's memory
    <span class="figura-ref">notes p. 3 / whiteboard p. 5</span>
  </figcaption>
</figure>

And that complicates the picture for us. Many of the things we already know how to do stop working. When we program with processes, even though they're isolated from each other, we know we can turn to shared memory or other mechanisms so that two processes write to the same memory. When we program with threads, even more so. Here that's physically impossible: they're two separate machines and there's no way for one to write to the other's memory.

At most we can build a system that *simulates* a shared memory, and that's what it'll be, a simulation: the CPU will always have to go through the other CPU to be able to write to that memory. We don't have a PCI bus running across the data center connecting two memories to each other.

Those are the systems we're going to build. The separation can be an advantage on some occasions and a disadvantage on others, and what comes next is precisely to look at what the advantages are.

## Scalability and fault tolerance

Why would we want to complicate our lives like this? Let's start with the most common reasons.

The first one is *scalability*. What we want is a system that can be made bigger, and there are two ways to give it more power: more capacity to process data, more storage capacity, whatever is needed.

The most typical is vertical scaling, which consists of buying a bigger machine. If the processor turns out to be slow, we buy a bigger one; if we're running out of disk, we add a bigger one. It's putting a more powerful machine in place of the small one to do exactly the same thing.

The other one is called horizontal scaling, and it's where distributed systems really make sense: instead of a bigger machine, we put in more machines, which work in parallel.

There's a warning to be made right away. Taking a system that works on one machine and adding more machines to it, if we don't think it through, isn't going to work: the system has to be designed to be able to scale horizontally. How to build a system that can scale horizontally is, in essence, what this course is about.

The other reason is *fault tolerance*. When we have a single machine, even though failures can be isolated from each other to some extent, generally when a machine dies, it dies entirely. Operating systems try to isolate failures between processes, but there are always things that can affect the whole machine. When the machines are physically separate, on the other hand, they can fail independently. And if we use some redundancy techniques we can tolerate whole machines dying while the system, as a whole, keeps working. Nodes can die; the system goes on, in what is usually called a *partial failure*.

There are other, more specialized reasons that we'll work out as we go, and that are often a consequence of the first two. One is sharing resources: if the resource is physically somewhere else, we can use a distributed system to access it. Another is geographic distribution.

## Economies of scale and commodity hardware

Another of the reasons distributed systems get built is economic; in particular, economies of scale. These systems, when they scale horizontally, tend to come out cheaper than buying a bigger machine. The power you get is far greater, and above all the cost per unit of power is far better scaling horizontally than buying ever bigger machines.

Google took note of this, and was one of the first to popularize clusters of cheap computers: what is known as *commodity hardware*. Commodity refers to non-specialized hardware that is widely available on the market and therefore has low, more or less standardized prices. They didn't use special servers or out-of-the-ordinary equipment: they were machines they bought, bolted together, and with that they built a makeshift supercomputer.

What they wanted to solve is what we're going to see next lecture. They wanted to index the entire web: scan it, go through it with a crawler, build an inverted index. It was a gigantic computational problem. That's why they invented MapReduce, which ran on a huge number of nodes. And what were those nodes? Modest, cheap machines, which broke often and whose failure wasn't much of a concern: the one that had broken was thrown away and another was put in its place. If they needed more power, they bought more machines and added them to the cluster, and the system was designed to scale without trouble.

Google is often pointed to as one of the pioneers in using commodity hardware to solve real problems, and indeed it all started as a research project at Stanford. What Google didn't invent is the term *cluster computing*: putting machines together so they work as one is an idea that predates the company by quite a bit. What it did do was take it to a scale nobody had attempted, and with the cheapest machines at hand.

{: .nota }
> The first commercial clustering product was Datapoint's Attached Resource Computer, from 1977, and the practice spread with the VAXcluster that Digital Equipment launched in 1984 for VMS. The closest precedent to Google's model is the Beowulf clusters, which Thomas Sterling and Donald Becker built at NASA in 1994 out of mass-market PCs. Google was founded in 1998.

There's a famous case of that same idea. In 2010, the United States Air Force bought some seventeen hundred PlayStation 3s to build a supercomputer, and there economies of scale show up with a clarity no abstract argument can achieve: the equivalent equipment in special-purpose machines cost about ten thousand dollars per unit, so the seventeen hundred would have come to seventeen million dollars. The console cluster cost two, and on top of that it used a tenth of the energy.

{: .nota }
> The Condor Cluster of the Air Force Research Laboratory, inaugurated on December 1, 2010, in Rome, New York, with 1,760 consoles.

Something similar happens today with GPUs. All neural network training is being done on clusters of machines that have lots of GPUs. And there a subtlety shows up that connects with the distinction from the beginning: the GPUs that train neural networks look more like the shared-memory model, because there are different kinds of memory but it's one machine where the GPU has direct access to memory. What companies do is combine those machines with each other so they can train across many of them and scale up the training. And there the two things end up being combined at once: the multiprocessor and the distributed system.

<figure class="figura figura-con-imagen">
  <div class="figura-fotos">
    <img src="{{ '/assets/clase-01/rack-google-1999.jpg' | relative_url }}" style="--ar: 0.604" alt="Google's first production server">
    <img src="{{ '/assets/clase-01/datacenter-bing-maps.jpg' | relative_url }}" style="--ar: 1.5" alt="The aisle of a Microsoft data center">
  </div>
  <figcaption>
    <span class="figura-label">Figure</span>
    two clusters: Google's first production server, from 1999, a rack of ordinary PCs with the boards exposed and the cables in a mess, and the aisle of a modern Microsoft data center, with racks on both sides
    <span class="figura-ref">photos by <a href="https://commons.wikimedia.org/wiki/File:Google%E2%80%99s_First_Production_Server.jpg">Steve Jurvetson</a> and <a href="https://commons.wikimedia.org/wiki/File:Microsoft_Bing_Maps%27_datacenter_-_Flickr_-_Robert_Scoble.jpg">Robert Scoble</a>, <a href="https://creativecommons.org/licenses/by/2.0/">CC BY 2.0</a></span>
  </figcaption>
</figure>

In fact, *cluster computing* in this sense—taking lots of ordinary machines and making giant data centers out of the same machine repeated over and over—is what made the Cloud possible. The story that usually gets told is that Amazon's problem was that it had built one of these data centers to have the capacity it needed at Christmas, and that afterwards it started renting out to people the computing capacity that sat idle the rest of the year. It's a story that, colorful as it is, has been denied by Amazon's own executives more than once. What actually happened is less cinematic and more interesting, because the service was designed from the start to be sold as a service to outside customers. What does still stand is the economic part of the argument: once you know how to build giant data centers out of the same cheap machine repeated over and over, renting out that capacity becomes a viable business.

{: .nota }
> The documented version is that in 2003 Benjamin Black and Chris Pinkham wrote a document inside Amazon proposing a completely standardized and automated infrastructure, built on web services, and suggesting in passing that access to those virtual servers could be sold; the work started in 2004 and S3 came out in 2006.

At the end of the course we're going to see that Google published a monograph called *The Datacenter as a Computer*, where they consider the entire data center to work as a kind of giant computer. From there came the orchestrator for running things inside that data center, which Google called Borg and from which, years later, Kubernetes came: not Borg released, but a new open-source project that takes up its ideas.

{: .nota }
> *The Datacenter as a Computer: An Introduction to the Design of Warehouse-Scale Machines*, by Luiz André Barroso and Urs Hölzle (2009). Borg dates from around 2003-2004 and is still internal to Google; Kubernetes was released in 2014.

## Enforced modularity: isolating failures and teams

Let's now introduce the concept of *enforced modularity*. Modularizing is something we've known how to do since we started the degree. Functions are a way of creating modules—a unit of code that gets reused and that abstracts something—; classes are modules too; and modern languages usually also have modules proper. Modularizing in those cases depends on the will, the knowledge and the skill you have to design well, so that a module doesn't stick its nose where it shouldn't and break the abstraction. And why did we want to modularize in the first place? Fundamentally, to get simplicity in our designs. We're the ones who need modules: a language model probably doesn't need modules, because it processes information in a different way, but we, with our cognitive limitations, have to think in abstractions, in modules that do one thing only. The problem is that sometimes those modules leak, and sometimes you can get in and break those abstractions that had been drawn so carefully.

Now, if instead of all that we use systems that are physically separate, the story changes. If we say that this is the database module and it's on this machine, and that this other one is the web server module and it's on that other machine, there's no longer any way in other than the interface that was designed for those two modules. It's not that going in some other way is frowned upon: it's that it can't be done. That's what we can define as enforced modularity, the kind we achieve by breaking things apart by force, physically. Sometimes those two machines are actually virtual machines, but it's worth sticking with the example of them being physically separate: two modules connected by a cable, and a well-defined interface has to go over that cable. By enforcing that modularity, what you achieve is to compartmentalize failures: a failure that appears in one module doesn't spread to the other. If the database fails badly and stops responding, maybe the web server has some alternative way to keep going: maybe it saved something in a cache, maybe it can work more or less until the database is back. If instead the database was together with the web server on the same machine and that machine has a serious problem, then a failure that originated in the hardware spread to the rest of the system. And it's from that compartmentalization of failures that the property of fault tolerance emerges. Things are fault tolerant in a distributed system because they *fail partially*.

Let's illustrate it with an example. In naval engineering a technique is used to keep a collision with a floating object (an iceberg, for example) from striking and breaking the ship's hull and making it sink: the lower part is divided into many compartments, so that if one of those sections breaks it floods on its own and that isn't enough to sink the ship. The idea we're after is exactly the same: if one part of the system fails, only one node fails, and then the rest can be restored. We're going to see that systems generally have ways to replace that node and bring up a new one in its place, and that this is usually automatic. The paradox is that the ship in the figure is none other than the Titanic, so the strategy didn't work for them. The problem was that the iceberg hit from the side and broke several consecutive compartments: the ship was designed to float with the first four flooded, the iceberg opened five, and that one extra was enough to sink it entirely. And it was enough for a reason worth understanding, because it's the same one we're about to see in a real system: the bulkheads separating the compartments didn't go all the way up, so with five compartments full the bow sank far enough for the water to spill over the top of the bulkhead into the sixth, and from there into the seventh. The failure didn't stay put where it started: it kept spreading. It's even argued that the mistake was trying to dodge it: with a head-on impact, the Titanic might have been saved. That's exactly what we want to avoid when we design a system well.

{: .nota }
> The Titanic had fifteen watertight bulkheads and could stay afloat with any two of its compartments flooded, or with the first four; the collision opened seams and plates along some ninety meters and left the first five open to the sea.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/titanic-plano-lateral.png' | relative_url }}" alt="Side plan of the Titanic with its watertight bulkheads">
  <figcaption>
    <span class="figura-label">Figure</span>
    the side plan of the Titanic with its fifteen watertight bulkheads, from A at the bow to P at the stern, and the compartments they separate: holds, boiler rooms, engine rooms and shaft tunnels
    <span class="figura-ref"><em>Engineering</em> magazine, vol. 91 (1911); public domain, via <a href="https://commons.wikimedia.org/wiki/File:Titanic_side_plan_annotated_English.png">Wikimedia Commons</a></span>
  </figcaption>
</figure>

A closer-to-home version of this kind of failure happened on February 28, 2017. S3 is a system you can think of as a distributed file system, but a gigantic one: practically all of Amazon's other systems depend on it, and a huge number of other internet applications do too. It's probably the largest file storage there is in the world; they're called objects, but they end up being files. Naturally it was designed with a lot of redundancy, with nodes distributed all over the place, so that if one broke it was restored automatically. What happened was that someone ran a command meant to remove a small number of servers they wanted to replace; a human error led to the wrong number being entered, and that command ended up taking a large number of servers out of the cluster. And here's the resemblance to the Titanic: the ones that were left got saturated and stopped answering requests, because they couldn't handle the rest of the traffic. S3 had many systems that depended on that subsystem and that were trying to respond; so those other systems started to fail, and since they couldn't respond, people kept asking them for things and they kept getting more and more saturated. What they had to do was restart the whole system, literally thousands of nodes. And they had an additional problem: they had never restarted S3, so they weren't very sure how to bring it up from scratch. The problem was so big it made the newspapers: it's the day the internet broke. Anyone who looks up that date will see that about half of the internet went down, an enormous proportion. It originated in a human problem, and in many more of those compartments going down than were supposed to be able to go down. The interesting thing is that Amazon, when it makes a mistake of this magnitude, publishes an explanation for its customers telling what they did, and what they were going to do to keep the problem from happening again.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/aws-s3-comunicado.jpg' | relative_url }}" alt="AWS's statement on the S3 disruption in US-EAST-1">
  <figcaption>
    <span class="figura-label">Figure</span>
    AWS's statement on the S3 service disruption in the Northern Virginia region, with the paragraph about the mistyped command highlighted
    <span class="figura-ref">whiteboard p. 9</span>
  </figcaption>
</figure>

There's one last advantage: separating administrative responsibilities. It's an argument used a lot in favor of microservices, although microservices don't quite convince us—the concept of services, not so micro, is preferable—and that discussion is left for later. The important thing is this: if a company is big and has many teams, and the system is a single monolith coupled to everything, managing that turns out to be very complex from an organizational point of view. It ends up being much easier if things are designed as a distributed system where the interfaces are modularized by force: the different subsystems are separated by force, they communicate through clear interfaces that the owners of each one commit to respecting, each one can deploy independently, and if something breaks you know which team to go to. That distribution, note, is no longer so much of nodes as of subsystems within the big system, where the big system could well be the entire company.

## The limits of transparency

There's one more property to add to the list, and it's of a different character from the previous ones: it's desirable, yes, but only sort of. It's distribution transparency, a controversial point from the outset, and what follows is a position taken, backed by a few papers. Distributed systems often start from the definition that a distributed system is one made up of many components, but where that fact is hidden: the system looks like a single one, and the internal components can't be seen from outside. It's almost the definition of a system we started this lecture with, applied to systems in general and not to distributed ones in particular.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/transparencia-usuario.svg' | relative_url }}" alt="What the user sees, a single system, and what's inside, many networked nodes">
  <figcaption>
    <span class="figura-label">Figure</span>
    distribution transparency: the user sees a single system, which they access through its interface, but inside there are many components joined by a network
    <span class="figura-ref">notes p. 3 / whiteboard p. 8</span>
  </figcaption>
</figure>

Something important follows from that: if we overdo that transparency and ignore the problems the network has, everything gets complicated for us. And there's a historical case that shows it.

NFS, the Network File System, was one of those attempts at complete distribution transparency. It was for sharing files: you had a server where the files lived, for example to share documents within a company.

But the essential part of the design, at least in the first versions, was that the Network File System was mounted as if it were just another file system within the file system. That is, you mounted NFS just as you would mount ext4, or NTFS, or FAT.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/nfs-arquitectura.svg' | relative_url }}" alt="The architecture of NFS, from client to server">
  <figcaption>
    <span class="figura-label">Figure</span>
    the architecture of NFS: the client's processes use the virtual file system, which sends each request to the local file system or, through the NFS client and the network, to the NFS server and its own disk
    <span class="figura-ref">whiteboard p. 10</span>
  </figcaption>
</figure>

And what ended up happening was that when everything worked fine, it worked fine. But here's the point: that link joining the client to the server is precisely one of the links we'd been talking about, one of the three abstractions. It's a network. And sometimes the network broke, got disconnected, or whatever. The overdone transparency of this design did the rest: a normal application, designed for the local file system, if you put underneath it one that every now and then failed, lost messages or stalled without warning, behaved badly.

There were two ways this could cope with failures. One was to fail outright and start throwing errors at the process. And it's worth seeing why that's serious: normally, when you write to a file system and get a write error, it means something went very wrong—the disk burned out, it broke—or at best you ran out of space. You have to handle the error code from `write` because it's the right thing to do; in practice, if `write` returns an unexpected code, the problem is serious. With the Network File System those codes became almost the norm, because what was underneath was a network that sometimes answered slowly and sometimes timed out. The other way to avoid those errors was even worse: having NFS block until it could send the message. There the idea was fine, except for one detail: if the server shut down and never came back, the program was stuck forever.

What was the problem with all this? Not an implementation detail, but that they overdid the transparency. They took an interface, the virtual file system, that assumed certain things about what was underneath it, and they put a distributed system under it. That's why it wasn't very successful. We're going to see that modern ways of building distributed systems somehow know they're communicating with something remote, and explicitly handle the errors that can come up.

There's a paper, written by Jim Waldo and his colleagues at Sun's labs, that says basically why you can't overdo transparency to the level of NFS—in fact, the NFS example comes from that paper—. The heart of the argument is that there are physical limitations the network imposes, and that they can't be fully hidden behind an interface. These links have four undesirable characteristics that we can't ignore, and they're exactly the four the paper lists.

{: .nota }
> *A Note on Distributed Computing*, by Jim Waldo, Geoff Wyant, Ann Wollrath and Sam Kendall, Sun Microsystems Laboratories, technical report SMLI TR-94-29, November 1994. The four it lists are latency, memory access, concurrency and partial failure.

The first is latency. In general networks are slower than writing directly to disk, but what matters most isn't so much that they're slow as that they have a lot of variance. The links inside a data center are very fast, it's just that they're not as steady as writing to a disk. It depends on whether a router broke, on whether something weird happened, or on whether the host we want to connect to is near or far—and in general we don't even know where it physically is—and has to make many hops. And that's why, for a designer, it's much harder to assume guarantees about what an appropriate timeout is. If we set a 10-millisecond timeout we're cutting it very close: the network will often take longer for perfectly normal reasons, and we'll get an error that doesn't correspond to any failure. How close we're cutting it becomes clear when we put numbers on it. Light travels through optical fiber at about two hundred thousand kilometers per second, and from Buenos Aires to Virginia it's about eight thousand kilometers; the round trip, then, can't go below eighty milliseconds, and that's assuming the cable runs straight and no equipment along the way takes a moment to think. With a ten-millisecond timeout, no call to another continent would ever arrive in time: we'd be declaring dead a server that's working perfectly, for asking it for something physics doesn't allow. If instead we set it too long, the price is the opposite: when something actually fails, many applications are going to become slow.

The second is memory access, and it's just as key. Any attempt to ignore the problem and assume we can share memory between two systems that aren't physically on the same machine is going to lead us astray. If it's not the same memory, when we try to share it it's going to turn out slow and concurrency errors are going to appear.

The third is partial failures, and they weigh especially heavily in large systems: things fail constantly, the network fails, routers fail, disks fail. In a physical machine that's all in one piece the probability of things failing is relatively low; a computer can go years without failing, precisely because it's a single piece. But if we had a thousand computers, just by probability some of them would be failing all the time. And it's worth doing the math, because the result isn't intuitive: if each machine lasts three years without breaking—which is a reasonable and even modest lifetime—a thousand machines add up to three hundred thirty-three breakdowns a year, that is, almost one a day. The same piece of hardware that individually seems indestructible becomes, multiplied by a thousand, a daily failure.

The fourth is concurrency. Necessarily everything is going to run concurrently: each of these nodes has its own processor and is always doing things. And concurrency, combined with memory access, takes away something that used to serve us very well: locks based on shared memory. Mutexes, semaphores, all those tools, if you go and look at how they're built, rely on being able to share memory: they end up resting on some atomic processor operation, of the kind usually called CAS, for compare-and-swap—check a memory value and set it—designed so that if there are several processors only one can execute it atomically. Since the processors are now separate, we're going to have to turn to other mechanisms to implement the functionality locks used to give us. A database transaction is no longer going to be so easy, and that's why we're going to devote an entire lecture to seeing how transactions work.

---
