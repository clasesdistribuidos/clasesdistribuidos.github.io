---
title: "1. Systems and abstractions"
parent: "Lecture 1 — Introduction, TCP/IP and RPC"
nav_order: 1
traducido_de: 3a59d85
---

# 1. Systems and abstractions
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Systems

Distributed Systems holds a particular place in the curriculum. On the one hand it brings new theory: a good part of the course consists of taking what we already know about concurrent programming and carrying it over to a setting where processes don't share memory, which forces us to rebuild from scratch several tools we used to take for granted. On the other hand it is a capstone course, one of the last in the degree, and it depends on almost everything that came before.

When you hear "distributed system", the first thing you think of is the network: cables, protocols, machines talking to each other. The network will be there, of course, but beyond it we are going to be talking above all about *systems*. That is why the first thing we need is a definition of system—something we can't be sure we have seen formally anywhere in the degree—and only from there will we be able to decide which systems interest us and how we are going to study them.

The version we are going to use is this one: a system is a set of interconnected components that interact with each other to produce an observable behavior at its interface with the environment. It's worth taking apart slowly. The first thing it says is that there are many components and that they are interconnected: all those pieces talk to one another. The second, and the truly important thing about any system, is the concept of abstraction. Even though each component does its own thing, you end up seeing them from the outside as one big unit. That unit is the interface the distributed system has, or any other system.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/sistema-interfaz-entorno.svg' | relative_url }}" alt="An oval with interconnected components, ports on the boundary and the environment around it">
  <figcaption>
    <span class="figura-label">Figure</span>
    the system and its environment: inside, the interconnected components we study; on the boundary, the interface through which it is accessed; and outside, a client that makes a request to it and another system it communicates with
    <span class="figura-ref">notes p. 1 / whiteboard p. 1</span>
  </figcaption>
</figure>

What we are drawing is a generic diagram about diagrams, and we have been seeing it since we started university. The box that represents the kernel contains the file system component and that of many other things: a system that contains other subsystems. It's something we are already used to. The key is to ask ourselves what we make these diagrams for, and the answer is that they serve to define the granularity at which we are going to study things—which will turn out to be important— and the level of abstraction at which we decide to stand.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/subsistema-ampliado.svg' | relative_url }}" alt="A component of a system, enlarged, that turns out to be another system">
  <figcaption>
    <span class="figura-label">Figure</span>
    one of the system's components, enlarged, turns out to be a system in turn, with its own components and its interface: the kernel and, inside, the file system
    <span class="figura-ref">added to the notes; not on the whiteboard</span>
  </figcaption>
</figure>

That interface surrounding the system goes by different names; in a distributed system it is usually called API endpoints, or simply the interface. And what that outline is telling us is where we drew the line: what's inside is what we are studying, what's outside is the environment, which doesn't interest us. They are different perspectives depending on where we place ourselves.

Each of those components can be, in turn, another subsystem. We will see that in a distributed system it is very common for there to be no direct mapping between these circles in the diagram and the computers that make it up: very often a system interacts internally with another whole system, which is already a complexity in itself.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/componentes-y-maquinas.svg' | relative_url }}" alt="A system with machine boxes that don't match its components">
  <figcaption>
    <span class="figura-label">Figure</span>
    the machine boxes don't match the system's components: one machine runs two components, and another component is in turn a system, with one part on each of two machines
    <span class="figura-ref">added to the notes; not on the whiteboard</span>
  </figcaption>
</figure>

## How the course studies systems

With that definition in hand we can pin down which systems interest us. We are going to study distributed systems: systems in the sense we just gave the word, but *large*. There's no need to stress so much that they are connected by a network—typically they will be—because the characteristic that truly defines them is their size. And that is a good part of why the course is so exciting: being large, they touch on problems we have already seen all over the degree: network communications, the algorithms each of them has inside and, above all, concurrency, a huge amount of concurrency, precisely because the parts are separate and communicate through the network. It's worth noting a warning right now: of everything we learned about concurrency, some things will be useful and others won't. There are tools we already know that simply can't be applied here, and that difference is going to be an important part of what lies ahead of us.

And what is going to be our method of study? It is going to be papers about real systems from real companies. The class is going to work like a technical reading club: we are going to read these papers and discuss them together, and the topics of distributed systems are going to emerge from those real use cases, instead of coming down from a prior theory. The first one we are going to read is MapReduce, a classic Google paper that we are expected to read and understand before discussing it in class. The word "paper" can be misleading: these are not strict academic papers, in the sense of a piece of research in the abstract. They are real engineering problems these companies had to solve, and then told about. You will also notice that there were three leaders of this new era—Google, Amazon and Facebook are the ones that innovated the most—and we are going to draw on them for most of the course. The topics, on the other hand, are going to be general: the syllabus lists some cross-cutting issues that we are going to see again and again, no matter which system we are talking about.

We are going to organize all of that along several thematic areas of application. The first is compute: when a single machine can't handle the work, how do we partition a gigantic computation across many machines? The typical example is MapReduce. The second is storage, and we are going to devote a large part of the course to it, with lots of papers, because it is one of the hardest things to do; we'll gradually see why. That's where different variations of the same problem show up: distributed file systems, relational databases, non-relational databases. The third area we want to go deep into is stream processing, which is not about multimedia streams but about data streams, processed in real time or near real time, along with everything related to messaging.

Regardless of whether at some point in our careers we find ourselves implementing one of these systems, the usefulness of the course lies in knowing how they work internally. With this knowledge you can, even before consulting any tool, sense what the problems might be and where the system might fail, and when we use it from the outside we will be able to understand much better the guarantees it offers us. A concrete example: if we write something to DynamoDB and read it immediately afterwards, it may return a value different from the one we just wrote. That kind of behavior is mysterious to most of the people who suffer it, and we are going to understand why DynamoDB has eventual consistency. After doing the work on Raft it will be obvious why it comes up: it will turn into an unavoidable problem you have to live with.

{: .nota }
> The paper that founded the system is *Dynamo: Amazon's Highly Available Key-value Store*, by DeCandia et al., presented at SOSP 2007; it received the ACM SIGOPS Hall of Fame Award in 2017. **Dynamo** is the internal system that paper describes, and **DynamoDB** the public service Amazon built later.

There are also other reasons to read papers, and they have less to do with distributed systems than with the craft of engineering. The first is that you have to know how to read, and that is not obvious: the ability to understand texts is being greatly underestimated, right now of all times. And yet it is going to be important to be able to understand the things artificial intelligences are doing, interpret them well and also feed them, give them content so that they do things. The second is knowing how to interpret diagrams, and here we connect with what came before, because diagrams are always variations on systems. If we open the Google File System paper, which we are going to see next time, and think of that drawing as a system, what we have is the boundary of a system called master; those others next to it are subsystems, the chunkservers; and the whole thing is the Google File System. That kind of reading, and understanding how those parts communicate with each other, is what you have to be able to get out of a diagram. These things are learned by practicing them, reading and trying to understand a primary source: the paper itself, not a book that explains it.

The last reason is patterns. After reading that many papers we are going to see that, although they are different systems, there are many patterns that always come up. For example, in the first papers there is always a sort of central master, coordinator or primary, that coordinates things. That is going to emerge naturally from looking at several papers, and it will become clear that it is a common pattern, one of many of that kind. What matters is discovering it on your own by comparing one paper with another, not having it listed for us beforehand. As a complement we are also going to recommend some books. The one for this first lecture is not a paper but a book, written by two MIT professors, Jerome Saltzer and Frans Kaashoek: it is much more basic than what we want to see, the kind of thing for a first course on systems in general, but it has a couple of things that work well for an introductory lecture like this one.

{: .nota }
> *Principles of Computer System Design: An Introduction*, Jerome H. Saltzer and M. Frans Kaashoek, Morgan Kaufmann, 2009. The framework of the three abstractions in the next subsection comes from there, as do several of the figures shown throughout the lecture.

## Fundamental abstractions

Saltzer and Kaashoek start by proposing that there are three fundamental abstractions in our field. The underlying observation is that the components that make up the various systems always end up falling into, and sometimes overlapping across, just three basic functions. And this is what will later let us arrive at a definition of the distributed systems we are going to study.

The first is *memory*, the second is *interpreters* and the third is *communication links*. In our discipline we are always dealing with variations on those three.

The first thing worth clearing up is the idea that we are necessarily talking about hardware. If you think of memory devices, the obvious examples are hardware: flash memory, which is called memory and evidently is. But there are much higher-level things that represent exactly the same abstraction. RAID, for example, that software layer that puts several disks together and makes them look like a single one. The file system is a memory abstraction, and database systems are, for us, another memory abstraction.

If all those pieces are the same abstraction, there has to be a shared essence, and that essence is the interface. Memory can be seen as characterized by an interface of this form: an operation `write(name, value)`, which is passed a name and a value, and another one that we write as `value ← read(name)`. This is very abstract: that name can be a binary address in physical memory, but it can also be the name of a variable. What matters, the essence of the memory abstraction, is that what you put there the system remembers, and when you later do `read` it gives you back the same value you put in.

```
write(address, buffer)
read(address, buffer)
```

{: .fs-2 .text-grey-dk-000 }
Memory interface: `write` and `read` on an address.

| Hardware memory devices | Higher-level memory systems |
|:--|:--|
| RAM chip | RAID |
| flash memory | file system |
| magnetic tape | database management system |
| magnetic disk | |
| CD-R and DVD-R | |

In our study, the closest thing to this abstraction will be storage systems: systems into which we want to write bytes and we want the system to give them back to us in the same order in which we stored them.

The second abstraction is the interpreter. The first thing you think of when you hear the word is, again, a processor, a piece of hardware. But an interpreter can be anything that executes code: from physical processors to the Java virtual machine or Node.js. Even the Turing machine could be considered an abstraction of an interpreter, although it also has a memory and a few other things.

And what does an interpreter do? It has an environment in which it runs, it has a place where the instructions are, it takes an instruction, interprets it and stores the result in memory. In our case it is going to be the element that does things.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/interprete-estructura.svg' | relative_url }}" alt="The interpreter's cycle, with memory beside it">
  <figcaption>
    <span class="figura-label">Figure</span>
    the interpreter's cycle, which fetches the next instruction, interprets it and starts over, with memory beside it, where the instructions come from and where the data are read and written
    <span class="figura-ref">notes p. 2 / whiteboard p. 3</span>
  </figcaption>
</figure>

These first two abstractions have been with us for a long time: throughout the degree we saw different variations of interpreters and memories without calling them that. Learning to program, for example, is learning to use an interpreter; the language itself could be considered an interpreter that uses a memory to store things as it goes.

The third is communication links or channels, and with them the story changes. They are, in principle, what you can rightly interpret as a network. If memory had a fundamental interface that was `write` and `read`, links are going to have one that is `send` and `receive`. The `send` takes a name and a buffer with what you want to send; the `receive` takes a name and a buffer where you want to receive it.

```
send(channel, buffer)
receive(channel, buffer)
```

{: .fs-2 .text-grey-dk-000 }
Communication link interface: `send` and `receive` on a channel.

At first it would seem to be exactly the same as a memory. But here we already have to go beyond the interface—which is indeed similar— and get to reality, because what links usually have underneath has very different semantics. To begin with, they are sequential. In memory each "name" was a variable or an address; in a link that name is usually the name of the channel, and through that same name things are sent one after the other, and they arrive sometimes in order and sometimes out of order.

Communication links serve, among other things, to connect two computers through a cable (or abstractions of that cable). And when you connect two components through a physical link, problems appear that don't appear with memory. Those links are usually unreliable: they can break, packets can be lost, they can be slow, and the order in which things are sent is not guaranteed. With memory you don't have the problem of writing one value and then another and having them arrive out of order. With links we are going to see that there are ways to solve it, but from the start nobody guarantees us anything. The extreme case is even worse: what was sent can be lost completely. You can do a `send` and whoever does `receive` on the other side gets nothing, and here too you have to resort to certain mechanisms so that this doesn't happen.

Why would we want, then, such a deficient abstraction? Because it's unavoidable: computers have to be connected to each other, and the cable used for that has those problems. We are going to see right away that if we go too far with abstractions and forget how they are implemented, problems sometimes arise, because they don't work the way we would want in our ideal imagination.

## Communication abstractions

Of the three abstractions, the last one deserves a closer look, because links are a central element of this course. In the abstract, a communication link is this: a node, another node, and the line that joins them. The link is that line, and nothing more.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/enlace-dos-nodos.svg' | relative_url }}" alt="Two nodes joined by a communication link">
  <figcaption>
    <span class="figura-label">Figure</span>
    two nodes joined by a communication link
    <span class="figura-ref">notes p. 2 / whiteboard p. 4</span>
  </figcaption>
</figure>

Put that way, the drawing doesn't say much. What we need to know is how those links manifest themselves, and in our course they manifest themselves as networks. Networks are going to be the main kind of link we are going to use, and the way these three abstractions connect is going to be what defines a distributed system as we understand it.

Before that we need a brief review of network models, with a question on top: what is the level of abstraction we live at, how far down they interest us when thinking as a system.

Every networking class starts with the OSI model, the standard published by ISO. It begins with the physical layer, and on top come the data link layer, the network layer, the transport layer, the session layer, the presentation layer and the application layer. We rarely need that much detail.

{: .nota }
> The model is published as ISO/IEC 7498-1, *Information technology — Open Systems Interconnection — Basic Reference Model*.

There is one place where the model gets awkward, and it's at the very top: the presentation, session and application layers tend to show up mixed together. Some say HTTPS is the session layer and that what sits above it is the application layer, and the discussion turns out to be frankly confusing. From the high-level point of view we live at, that subdivision ends up being somewhat redundant.

The internet model, also known as the TCP/IP model, improves the picture quite a bit, and it does so by unifying. The first thing it unifies is the two bottom layers, physical and data link, which come to be called the network access layer. Then the network layer survives with the same function as always, on top of it is the transport layer, and at the very top comes the great unification, which is the application layer: if we look for an equivalent in OSI, it corresponds to those top three taken together.

The focus of this division shows as soon as you look at where each protocol falls. In the network layer is IP, and in the transport layer are TCP and UDP, which are the two main ones. There are others, of course: the network layer is also home to ICMP, the protocol `ping` relies on to find out whether a machine responds.

We are going to simplify it even further, because for practical purposes there are mainly three layers. At the very bottom the link layer survives: how one machine is physically connected to another. Everything physical gets mixed in there, and mainly the Ethernet, Wi-Fi and Bluetooth protocols.

On top comes the network layer, the one that makes things get from one place to another by going through several of those links. That definition, fortunately, is consistent across the three models: it is about hopping from one network to another so that things get routed. The main problem it solves is routing packets across a heterogeneous network: some stretches are Ethernet, others are Wi-Fi, and the packets still get from one place to another.

And at the very top, what interests us as programmers is the three upper layers taken together, which we could call end to end, because that is typically the problem we are going to solve. At this level we don't care so much what Ethernet frames look like or how routing works. What we care about is that a machine, which can be anywhere in the world, can send a message to another machine that is somewhere else in the world. Our communication channels live there: that is the course.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/capas-osi-tcpip-materia.svg' | relative_url }}" alt="The layer stacks of OSI, TCP/IP and the three-layer model of TA050">
  <figcaption>
    <span class="figura-label">Figure</span>
    three ways of splitting the network into layers: OSI, with its seven; TCP/IP, which merges the top ones into application and the bottom ones into network access; and that of TA050, which keeps three, end to end, network and link
    <span class="figura-ref">notes p. 2 / whiteboard p. 4</span>
  </figcaption>
</figure>

The question naturally comes up of what this last model is called. It has no official name; we introduce it ourselves precisely to illustrate the level at which we are going to be moving in this course. We are going to see that we will probably never talk about the IP protocol again, and that we are going to simply assume that things arrive somehow. But the difference between TCP and UDP is going to be interesting, because when you are developing an application you need to know whether you have the guarantee that things arrive in order, or whether instead they can be lost or arrive in any order. That is not going to be completely transparent: at the end of the lecture we are going to see an example where we have to use TCP to get certain guarantees.

These nodes send messages to each other. A *message* is, conceptually, something abstract: a high-level packet of information that one node sends to another. They can be of fixed or variable size, very large or very small, and there can be different types.

There are distributed system designs that put a lot of emphasis on messages and others that hide them a bit more. At the end of this same lecture we are going to see one that hides the message and makes everything look like a procedure call. And there are others, like message oriented middleware, where those messages are explicit.

## Sockets in C

All of this materializes in a very concrete way as soon as you sit down to write code, and it's worth seeing at least once: a server and a client communicating through sockets. Anyone who has ever programmed sockets has probably done it in Python; the version we are going to look at is the C one, the low-level one. These are the system calls sockets are programmed with.

```c
// server.c
#include <stdio.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>

int main(void) {
    // TCP; for UDP, SOCK_DGRAM
    int s = socket(AF_INET, SOCK_STREAM, 0);
    struct sockaddr_in addr = {
        .sin_family = AF_INET,
        .sin_port = htons(8080),
        .sin_addr.s_addr = htonl(INADDR_ANY),
    };
    // the socket, to an address
    bind(s, (struct sockaddr *) &addr, sizeof addr);
    listen(s, 5);

    for (;;) {
        // a new socket for each client
        int c = accept(s, NULL, NULL);
        char buf[256];
        ssize_t n = read(c, buf, sizeof buf);
        if (n > 0) printf("received: %.*s\n", (int) n, buf);
        write(c, "ok", 2);
        close(c);
    }
}
```

{: .fs-2 .text-grey-dk-000 }
Minimal TCP server in C: it sets up the socket, binds it to an address and serves one client at a time.

```c
// client.c
#include <stdio.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>

int main(void) {
    int s = socket(AF_INET, SOCK_STREAM, 0);
    struct sockaddr_in addr = {
        .sin_family = AF_INET,
        .sin_port = htons(8080),
    };
    inet_pton(AF_INET, "127.0.0.1", &addr.sin_addr);
    if (connect(s, (struct sockaddr *) &addr, sizeof addr) < 0) {
        perror("connect");
        return 1;
    }

    write(s, "hello", 5);
    char buf[256];
    ssize_t n = read(s, buf, sizeof buf);
    if (n > 0) printf("response: %.*s\n", (int) n, buf);
    close(s);
}
```

{: .fs-2 .text-grey-dk-000 }
Client in C: it connects to the server, sends it a message and reads the response.

The natural question is how you build a server. On the server side the answer is a sequence of system calls that is cumbersome by today's standards, although it's worth remembering that this is a very old technology and that a good part of its shape is explained by its age. The first thing is to call `socket()`. Then you have to do `bind()`, which associates that socket with an address. Then `listen()`. Then `accept()`, to accept a connection. Then `read()`. And eventually you close it with `close()`.

What's interesting about that sequence is something else: that division into layers we had just unified reappears unified in the code as well. When you set up the socket you have to pass it `SOCK_STREAM`, and that is telling it we want a TCP-type socket; if we wanted a UDP-type one we would give it another flag, `SOCK_DGRAM`. Even while standing at the application layer, then, we are making a decision about the transport layer. It is exactly what we anticipated: as designers the decision reaches down to the transport layer, and that choice is ours to make.

In this example we are using a stream because practically all applications today use TCP. And they use TCP because its guarantees make our lives enormously easier: that things arrive in order, and that if something arrives it is guaranteed that nothing will be missing in between. That lets us take a whole lot of code out of our application and hand it over to TCP, which solves it automatically.

The client is not as interesting: it also sets up a socket, and you also have to tell it what type you want. From there on it's easier, because it simply connects, then starts reading (or writing) and eventually closes.

Here, for the first time, another of the terms that will come back with different interpretations shows up: client and server. At the level of sockets, at the level of TCP, the difference is clear: the client is the one that initiates the communication; the server is the one that is there listening and receives the communication. Later on we are going to make a higher-level interpretation that we can anticipate now: the client is going to be the one that asks, the one that needs something, and the server the one that has what is needed and gives it. There is an asymmetry in the functionality these two components provide that goes beyond the initial connection protocol.

Client and server are also said to distinguish them from peer to peer, where we have two machines that are equal: they have the same code, they have different information, but they are two peers equal to each other. What's interesting is what happens when those two machines start talking: most likely they will connect over some TCP/IP network and through sockets, so one of the two peers, seen from the point of view of sockets, is going to act as client and the other as server, simply because one machine wants to connect to the other. The two levels of reading coexist on the same pair of machines, and that is why all of this ends up more confusing for the student.

---
