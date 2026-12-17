---
title: "5. RPC and delivery semantics"
parent: "Lecture 1 — Introduction, TCP/IP and RPC"
nav_order: 5
traducido_de: e25319b
---

# 5. RPC and delivery semantics
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Remote procedure call

The time server pseudocode left a loose end. In the client program the message is sent to one channel and the response is received from another: `NameForTimeService` on the way there and `NameForClient` on the way back. At first sight it ought to be the same name, and the asymmetry is puzzling. The explanation is that the example assumes the channel is not bidirectional, and that's why it opens two. In TCP, typically, channels are bidirectional, and the second name wouldn't be needed. It's a quirk of the example and we can set it aside.

What is not a quirk of the example, and what instead turns out to be practically unavoidable, is the trio of operations that shows up every time. Saying "always" would be too much, but very often communication channels are going to be used in a very particular way: we send a message, we receive a message, and we deserialize it to find out what it contains. That gets repeated countless times, every time we want one component to communicate with another.

And why are we going to be doing that over and over? Because that sequence looks a lot like the way we already have of calling a procedure. When you call a procedure, you call some functionality; that functionality does something and returns a value. It's the parameters you pass to it, plus the name of the procedure, plus the response: exactly the same three pieces.

That is so common that there is a general solution, built as a layer on top of sockets, that is going to be the main primitive we use throughout the course. We'll practically never write sockets directly: instead we'll use something called **remote procedure call**, or RPC. The request-response style is so common that it got a proper name of its own. Sometimes it isn't entirely explicit that something is RPC, but conceptually it almost always ends up being that.

RPC dates back to the eighties, and once again it answers to the ambition of adding transparency: they wanted a call to a local procedure to be replaceable by a call to a remote one, and for it to work just the same. It's exactly the same ambition that produced the Network File System. RPC is still used a great deal, but that transparency is no longer emphasized as much, because there are problems that emerge from it.

What changes with respect to what we had so far? We're still in the end-to-end layer, but within it we can in turn imagine two layers. On top is the application you write. Below it is the RPC layer, which hides all the interaction with the sockets from you. Further down still are the sockets, where the transport layer is also tucked in, and underneath, the network. So we introduce an intermediate layer, and that layer solves the communication problem.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/rpc-middleware-capas.svg' | relative_url }}" alt="The application and the RPC layer inside end to end, over the sockets and the network">
  <figcaption>
    <span class="figura-label">Figure</span>
    RPC as middleware: a layer between the application and the sockets, both inside the end-to-end layer, with the network underneath
    <span class="figura-ref">whiteboard p. 15</span>
  </figcaption>
</figure>

This is one of the many examples of what is usually called **middleware** in distributed systems, a concept that was very popular in the nineties and has fallen somewhat out of use. It's worth disambiguating, because people who write applications with Node and Express also have middlewares, and they're not the same thing. Here the middleware was more of an intermediate layer, because it deals exclusively with problems of communication and of access to a distributed system, and it's what provides transparency up to a point. The term, in any case, isn't fully convincing: it's so broad that it says nothing. It's better to say directly that we're going to use RPC as our main paradigm for communication between the components of our distributed system. We'll see that in the papers we study, the RPC-based interface is practically standard.

The trick of RPC was being able to produce that part in a reusable way, so that we don't have to program that sequence of three operations ourselves every time. We want what we see to have the interface of an ordinary procedure, even if something completely different is happening underneath.

The way this is typically done, from the eighties to the present day, is through automatic code generation, in what has come to be called a **stub**. A stub is a piece that represents the function, but where the function isn't actually there. From our application code we're going to see an ordinary function, with every appearance of an ordinary function: in the example it's called `GET_TIME`. But when we call it, given that the real implementation lives on the remote server, we won't be calling that implementation but the stub: a kind of proxy, a stand-in sitting there in the middle. What that stub does is the marshalling of the parameters: it takes the parameters and the name of the function, and sends them over the socket to another stub on the other side. That second stub takes them apart, extracts them, and it is the one that ends up calling the real implementation. The function does what it has to do and returns something; the server's stub captures that result and returns it to the caller. It is, in the end, a trick: it looks as though the function is implemented on this side, and in reality it's on the other.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/rpc-stubs.svg' | relative_url }}" alt="Client and service, each with its application and its stub">
  <figcaption>
    <span class="figura-label">Figure</span>
    a remote call through the stubs: the call goes down to the client stub, travels as a request, and the service stub hands it to the application; the time comes back along the reverse path, as a response
    <span class="figura-ref">notes p. 6 / whiteboard p. 16</span>
  </figcaption>
</figure>

In the eighties there was great emphasis on the deception being total, just as with NFS: whoever called `GET_TIME` didn't know that the function lived somewhere else. The model is still used today, but the client (and in particular the programmer who developed the client) knows that it is calling something that lives somewhere else. More than a way of hiding the distribution, it's a way of accessing a remote server without having to program the socket and the marshalling yourself, which is the cumbersome, repetitive and error-prone part.

This is how the code ends up looking, on the same time server example, now written with stubs.

```text
 1  procedure MEASURE (func)
 2      start ← GET_TIME (SECONDS)
 3      func ()                          // invoke the function
 4      end ← GET_TIME (SECONDS)
 5      return end - start
 6
    // the client stub for GET_TIME
 7  procedure GET_TIME (unit)
 8      SEND_MESSAGE (NameForTimeService, {"Get time", unit})
 9      response ← RECEIVE_MESSAGE (NameForClient)
10      return CONVERT2INTERNAL (response)
```

{: .fs-2 .text-grey-dk-000 }
Client program with stubs: `MEASURE` calls `GET_TIME` as if it were a local function, and the client stub takes care of the messages.

```text
    // the service stub for GET_TIME
 1  procedure TIME_SERVICE ()
 2      do forever
 3          request ← RECEIVE_MESSAGE (NameForTimeService)
 4          opcode ← GET_OPCODE (request)
 5          unit ← GET_ARGUMENT (request)
 6          if opcode = "Get time" and
                    (unit = SECONDS or unit = MINUTES) then
 7              response ← {"ok", GET_TIME (unit)}
 8          else
 9              response ← {"Bad request"}
10          SEND_MESSAGE (NameForClient, response)
```

{: .fs-2 .text-grey-dk-000 }
Service program with stubs: the service stub receives the request, validates it and replies with the time or with `"Bad request"`.

Comparing the two versions, what used to be a function that had to send, wait and convert in the middle now looks as if it were a local call. Lines 1 to 5 of the client program are a plain ordinary function. Everything that used to be in plain sight—the send, the receive, the conversion—is now encapsulated in lines 7 to 10, which are the client stub. On the other side the symmetric thing happens: the service program is the service stub.

Somebody has to write those stubs, and if they had to be written by hand for each function, a good part of the gain would be lost. The key, and what makes RPC usable in practice, is that the stubs are generated automatically.

## Case study: gRPC

The concrete example is going to be the way Google implements it in the Go language, and it is also what we're going to use in the first assignment. The tool is called **gRPC**. You tend to read the G as the initial of Google, which is indeed who invented it, but the project itself takes care to deny it: the acronym reads as *gRPC Remote Procedure Calls*, in a recursive definition, and the G changes meaning with every version they release.

{: .nota }
> The project's repository keeps the file `doc/g_stands_for.md` with the complete list: in version 1.0 the G stood for *gRPC*, in 1.1 for *good*, in 1.2 for *green*, in 1.3 for *gentle*, and so on.

Both the client program and the server program have their particularities, but the most striking thing comes before either of them. The protocol specification doesn't live inside the code: it goes in a separate file, which in this example is called `time.proto`. Inside it you define a **service**—that's what it's called—with whatever name you like, and within that service the name of each function you want to be able to execute, together with the type of what it receives and the type of what it returns. In the time server, the request carries no parameter, because it's simply a get; and the response carries precisely the time. That file is what ties everything together.

<figure class="figura figura-codigo">
  <figcaption>
    <span class="figura-label">Code to come</span>
    the time.proto file with the service definition, and the client and server programs in Go that use the generated stubs
  </figcaption>
</figure>

So far there isn't a single line of Go code. The `.proto` is not a program, it's a specification, and a specification doesn't run. That's why, at some point, you have to call a special tool that takes that file and turns it into Go code proper; in the example that is triggered with a `make gen`. And there is an implementation of that tool for each language: from the same `time.proto` you can generate Go code, C code or Java code.

When you run that command a new file appears. The first thing it says, on its first line, is that it is code generated by gRPC and that it must not be modified, because any change is lost and can break the system. There isn't much point in reading its details—it isn't even comfortable to navigate—but it does matter to know what it is: that file is the stub, a library we generate ourselves and that implements the specification we defined in the `.proto`.

On the client side, then, what you have to do is import that generated code, open a connection to the server and, with that connection, create a client object. Then you call the method and that's enough: from that moment on you stop worrying about the rest, the object responds, connects internally to the remote end and takes care of everything else.

The server is a bit more complicated. There you have to implement those functions, the ones we declared in the `.proto`, and then hand them over somehow to the generated code. Since Go has no classes, the implementations are put in a **struct**, and that struct is passed to `RegisterTimeServiceServer`, which is also generated code. It's the operation symmetric to the client's: the things we implemented get plugged into the stub.

What you have to write yourself are three pieces: the `time.proto`, which defines the interface; the main code of the client; and the main code of the server. All the tedious part—using the socket, serializing and deserializing—is handled automatically by gRPC, and that division of labor is the whole point.

## Digression: REST

Why would we use RPC, with all this machinery on top, and not REST, beyond the difference in speed? The first thing is to take the premise apart, because speed isn't the problem here: REST could be used perfectly well.

The real difference is a different one. REST is much more rigid, in the sense that it doesn't let you define your own methods. In REST there are basically four or five methods (`GET`, `POST`, `PUT`, `DELETE`, etc.), and on top of that you have to build some paths that represent the operations you can perform. That works well when what we have is implemented on an HTTP server that we can't modify much. But when we have control over all the nodes of the system it's much clearer, semantically and conceptually, to do it with an RPC framework directly, and not build an RPC mechanism on top of REST.

Suppose we want to start a machine. In REST that is typically solved with a `POST` and a path, with the method on one side and the path on the other; with RPC you simply design it as if it were a normal function, and on top of that you can document it as such.

There is also a minor technical advantage that, depending on the case, will carry more or less weight: since gRPC is binary, it has the benefit of being more compact and therefore faster. But we wouldn't say that speed is the argument: unless large volumes of data have to be sent over the network, you don't notice it. What matters is at the programmer's level. There's no need to think about how to adapt each operation to what a REST interface would be: you just write the service, you write the interface the way you want to write it. And those are procedures, which are much more flexible than the methods REST offers.

Beyond these issues, we'll find that with REST you can usually do the same thing, but by forcing the semantics a bit: for example, if the operation is a verb (one that isn't among those that come in the REST specification) we'll have to build it out of one of the existing verbs. The verb "start virtual machine," for example, is going to be translated into some variation of `POST`, even though nothing is being posted.

And yet, since in practice there is room for flexibility, REST is often used anyway, because it's more convenient: because we already have an HTTP server and don't want to install a gRPC one on top of it. In particular it's used a lot when the communication goes over the internet. In a Chrome browser we can't install a stub we generated pointing at a remote server; REST is easier, because the browser already implements that protocol directly. There, put the other way around, lies the difficulty of gRPC: the client has to generate the library, insert it with the mechanisms of the language and compile it.

## Limits of transparency in RPC

Although in the eighties the aim was for a remote call to be completely transparent, it can't be, and there are two reasons. It's the same failed ambition as the Network File System.

The first is short and almost obvious: there is more latency. Calling a local procedure is not the same as calling one that is on another machine, and these are the same problems we already listed.

The second is the important one. New forms of failure appear: things can fail in a different way. Normally, when you call a procedure, if something fails, it fails in the procedure. Here, instead, it can fail in a very annoying way.

Normally one side makes the request and the other responds. But several things can happen. One is that the request never arrives at the destination server. The other is that it arrives, but the response never arrives back. One breaks while we're sending; the other breaks while the other side is responding.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/fallas-rpc-no-response.svg' | relative_url }}" alt="Timing diagram of the two failures: the request that never arrives and the response that never comes back">
  <figcaption>
    <span class="figura-label">Figure</span>
    the two ways a remote call fails: the request never reaches the server, or it arrives, is executed, and the response is lost; from the client both look the same, a wait with no response until the timeout
    <span class="figura-ref">notes p. 6 / whiteboard p. 17</span>
  </figcaption>
</figure>

It looks like a subtlety, but it isn't, because from our point of view—we're the client—there is no easy way to tell one from the other. In both cases we observe exactly the same thing: we sent a request and nothing came back. It may be that it never reached the server; or that it did arrive, that it was executed there (correctly or not, we don't know that either) and that what failed was the response.

Regardless of whether the operation worked or failed on the other side, these are problems of the link, of the communication layer. And choosing the transport layer well isn't enough. Even with TCP, which guarantees delivery, the connection can fail, the socket can break on us and disconnect. And then we don't know whether what we wanted to do arrived and ended up being executed, or whether it never arrived.

By now you're probably already thinking of ways to solve it. That's what comes next.

## Delivery semantics

That impossibility of telling a lost request apart from a lost response is what gives rise to what we're going to call **delivery semantics**. There are three, basically, and what sets them apart is what we can claim when the call finishes.

{: .nota }
> The classification comes from the foundational RPC literature. The first systematic taxonomy is in Bruce Jay Nelson's doctoral thesis, *Remote Procedure Call* (Carnegie Mellon, 1981; also published as a Xerox PARC report, CSL-81-9), whose section 2.2.2 is titled precisely "Call Semantics" and lists quite a few more than three cases: *exactly-once*, *last-one*, *last-of-many*, *at-least-once*, *crash semantics*. A parallel work by Alfred Spector, *Performing remote operations efficiently on a local computer network* (CACM 25(4), 1982), arrived at similar distinctions on the message side. The reduction to the three names we use here is the one Saltzer and Kaashoek make in chapter 4 of the book we follow. It's worth noting that Nelson pursued *exactly-once* out of the same ambition of transparency that produced the Network File System, and that the actual implementation he later built with Andrew Birrell at Xerox—*Implementing Remote Procedure Calls*, ACM TOCS 2(1), 1984—ended up offering weaker guarantees.

The first is called **at-least-once**. The scenario is the same as in the previous diagram: on the client side, the application on top and the stub below; on the server side, the stub below and the application on top. One way to recover from that kind of problem—always from the perspective of the client, which sent something and isn't getting a response—is to **retry**. And the stub does it automatically: the gRPC layer sends a request, gets no response, sends it again, and keeps insisting like that until the other side responds.

To follow what happens it's worth switching drawings and moving to a timing diagram. Each box is a machine, the client on the left and the server on the right, and inside each one are the same two levels as before, the application and the stub, now as dotted vertical lines. Time runs downward, so a slanted arrow is a message that takes time to arrive: solid if it's a request, dashed if it's a response, and the cross marks the message that got lost on the way. The dot on the server's application is the moment the operation is actually executed. In this diagram and in the two that follow, the client's application makes the same request, `add(200)`, which adds 200 to an account; what changes from one semantics to the next is how many times it ends up being executed.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/at-least-once.svg' | relative_url }}" alt="Timing diagram of at-least-once: three retries and three executions on the server">
  <figcaption>
    <span class="figura-label">Figure</span>
    at-least-once: the responses are lost and the stub retries after each timeout; all three requests arrive, and the server's application adds three times
    <span class="figura-ref">notes p. 7 / whiteboard p. 17</span>
  </figcaption>
</figure>

All of this happens at the level of the gRPC layer. When you compile the library you have to know what behavior it's going to have, whether it's going to retry or not, because by dint of insisting the request eventually gets through. Maybe some time goes by and, after a timeout, the stub gives up and reports that it couldn't deliver the request. But in principle, one way to recover is that: to insist.

What is the problem that retry introduces? That the server has to be prepared for a message meant to make a request to reach it multiple times. And there is a fine point here: although TCP is a reliable channel, when we retry, the duplication is being introduced by us, from the client side. It isn't the network that is duplicating.

The reasoning has to be followed all the way up, to the application, because that's where the bill gets paid. If we send it many requests and they get lost on the way, they don't arrive. But if what was failing was the responses, then all those retries did reach the server, and that translates into the stub handing the same message several times to the application above it. That application has to be able to cope with a message reaching it many times and keep working correctly.

That means the operation has to be **idempotent**. An idempotent operation is, basically, one that gives the same result whether it's executed once, or twice, or a thousand times.

The typical example is deleting a file, although looked at carefully it needs some refining. If you delete a file that doesn't exist and that returns an error, technically it isn't idempotent: the first time it works and the second time it returns an error. It doesn't break anything, but it isn't exactly the same. Now, if the delete doesn't fail when it can't find the file, and bearing in mind that its goal is ultimately for that file to no longer exist, then we do have a truly idempotent operation: a client can send delete fourteen times and nothing happens.

The counterexample is a bank transaction. Suppose someone transfers us two hundred thousand dollars and the system malfunctions and retries the operation. Then, instead of crediting us two hundred thousand dollars, it creates money out of thin air and ends up crediting us a million. That million, moreover, tells us exactly how many times the operation was executed: five. The stub retried four times on a request that had already arrived, and each retry added two hundred thousand dollars that nobody transferred. Adding to an account is obviously not an idempotent operation. The important thing is that we're looking at a property of the gRPC layer, and you have to know which one it is in order to correctly design what goes on top.

The second way of solving the problem is called **at-most-once**, and it's much simpler than its name. The scheme is the same: the request is sent, it fails for whatever reason, no response comes back, and there is no retry. It's simply saying "no retry."

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/at-most-once.svg' | relative_url }}" alt="Timing diagram of at-most-once: a single send and an error for the client">
  <figcaption>
    <span class="figura-label">Figure</span>
    at-most-once: the request goes out only once, is executed, and the response is lost; the stub doesn't retry and returns an error to the application, which doesn't know whether the operation was done or not
    <span class="figura-ref">notes p. 7 / whiteboard p. 17</span>
  </figcaption>
</figure>

Why it's called that deserves a bit of care, because the name describes what we can claim and not what we do. If the stub responds OK, we can be sure that the server executed it once, and no more than once. If the stub responds with a communication error, on the other hand, we can't guarantee anything: it may have been executed once, or zero times. The error tells us nothing; the OK does. Hence the "at most": never more than once, perhaps not at all.

So what do you do when a communication error arrives? You can retry, but at the application level: the application passes it to the stub again, and the two applications agree between themselves that this is a retry and handle it accordingly. The stub layer, for its part, assumes nothing.

All of this is generally not that hard, but it isn't as automatic as it seems either, and there is a subtlety here. If the communication underneath were UDP, the network itself could duplicate messages, and the same message could arrive several times and be executed several times, without anyone on the client side having retried anything. That's why at-most-once can't be implemented with UDP: here you have to use TCP. It's exactly the decision we were making at the beginning, when we set up the socket in C and chose `SOCK_STREAM` and not `SOCK_DGRAM`. There it looked like just another flag; here we see what it was for. It's the example we had promised of why the designer of a distributed system has to know the transport layer, and decide on it.

As for the gRPC we're going to use in the assignment, everything indicates that this is the semantics it comes with by default: it tries to send the request once and, unless you configure it, it doesn't retry automatically. Retries have to be done in a controlled way. At-least-once, on the other hand, is something you turn on.

{: .nota }
> Indeed, in gRPC retries come disabled and are enabled by declaring a `retryPolicy` in the service configuration, which sets the maximum number of attempts, the wait times between one attempt and the next, and the status codes that warrant a retry.

That leaves the third, **exactly-once**, which is the simplest to state and doesn't even need a drawing. If the stub responds OK, it was executed once and no more than once. If the stub responds with an error, we can be sure it wasn't executed at all.

Exactly-once: it's the ideal case, and therefore it's impossible. Impossible in the strict sense. We can get quite close, and in fact that's what is generally done, using the two previous semantics and a few tricks. But we'll never be able to guarantee it in a strict sense. The reason is the physical separation of the machines: you send a request to the other machine and, at that very instant, the data center suffers a catastrophic failure. The operation was executed, but we're never going to get the response, so we can't guarantee anything. If the other side doesn't respond, no exactly-once is possible.

{: .nota }
> That's why Martin Kleppmann, in chapter 11 of *Designing Data-Intensive Applications*, writes that this principle "is known as exactly-once semantics, although **effectively-once** would be a more descriptive term." The argument is the same one we're about to make: retrying means a request can arrive and be processed many times, and the only thing you can get to happen just once is the observable effect. The phrase was coined by Viktor Klang in 2016, and his formulation is almost a recipe: *effectively-once* is what you get by combining at-least-once with idempotent operations. It's literally what we do next with the idempotency id.

Now, those cases are rare, so in general you can achieve something close enough. One way is to rely on at-least-once and, if the server's function isn't idempotent by nature—a transaction, for example—to introduce the idempotency into it ourselves.

The concrete example of how that's done (which is one of the many ways there are) is the following. At the application level, and over a lower layer that is at-least-once, we send the request with the operation (say, add money) and with the amount, and we add a third field to it: a generated number called an **idempotency id**.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/idempotencia.svg' | relative_url }}" alt="Timing diagram with idempotency id: three requests with the same id and a single execution">
  <figcaption>
    <span class="figura-label">Figure</span>
    idempotency over at-least-once: the retries carry the same idempotency id, and the server's application executes the first one, stores the id and discards the copies that arrive later
    <span class="figura-ref">whiteboard p. 18</span>
  </figcaption>
</figure>

The mechanics are these. The application sends the request to the layer below, and that layer sends it to the other side as many times as it likes; it does a great many retries. The server may receive the same message many times, just as before. But the server's application keeps a **persistent storage** of those idempotency ids. So, if it receives a message with the same idempotency id several times—and it's always going to be the same one, because whoever is doing the retries is the layer below, on the same original request—it executes one and ignores all the others.

Those retries, moreover, we can do ourselves, sending the same message several times with the same idempotency id. The layer below doesn't need to be at-least-once: it can be the other semantics, and the retries are done by the application directly.

Eventually the request gets through. And when it does, we know that, despite having sent many requests and having gotten no response, if they all arrived and were all processed, the operation was executed only once, because the application took care not to execute the same thing several times. It's one of the techniques used to make idempotent an operation that isn't, by means of persistent storage. And this kind of technique is what we're going to see throughout the rest of the course.
