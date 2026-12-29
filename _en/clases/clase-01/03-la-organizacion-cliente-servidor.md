---
title: "3. Client-server organization"
parent: "Lecture 1 — Introduction, TCP/IP and RPC"
nav_order: 3
traducido_de: 4785865
---

# 3. Client-server organization

We now change topics and move on to something much more concrete: the client-server organization. We'll often call it client-service, which is how Saltzer and Kaashoek's book names it, to set it apart a little from the notion of client and server at the socket level. 

The first thing is to stop thinking about TCP/IP: this is something different. The emphasis, in this organization, lies somewhere else: in the fact that there is an asymmetry between these two nodes. The client is still the one that starts the communication, that's true, but the definition we care about is more semantic, almost philosophical: it isn't the client because it opens the TCP connection, but because it's the one that *needs something* that the service on the other side can provide. And the server responds to it.

Those two messages have names of their own, and they are terms that will come back throughout the course: the message the client sends to the server is called a **request**; the message the server answers with is called a **response**. The definitions aren't that strict: there doesn't always have to be a response with content, and sometimes it's barely an "okay, got it."

The difference from the TCP client and server is subtle, and for that very reason it can be confusing. The TCP client is the same client we're talking about now, and the TCP server is the same server: we're not pointing at other machines or other roles. What gets added is the asymmetry.

The asymmetry is easier to see by contrast with peer-to-peer systems, where everyone is a peer of everyone else, everyone shares information, and at most someone temporarily takes on a role. The example is Raft, an essentially peer-to-peer protocol: every node can act as anything, and none has more privileged information. In client-server the situation is different: the server has one thing and the client has another.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/cliente-servicio-p2p.svg' | relative_url }}" alt="Client and service joined by request and response; next to them, three peer-to-peer nodes">
  <figcaption>
    <span class="figura-label">Figure</span>
    client–service versus peer to peer: on one side, a client that asks and a service that responds; on the other, three equal peers that talk to each other in every direction
    <span class="figura-ref">notes p. 4 / whiteboard p. 11</span>
  </figcaption>
</figure>

A small example is enough to see the whole mechanism, and along the way it introduces a drawing convention we're going to use several times: the timing diagram. Time runs from top to bottom, there is one line for the client machine and another for the server, and messages are drawn as arrows.

The service in the example is a time server: all it does is tell you what time it is. You might wonder why a client would ask another machine for that instead of looking at its own clock, and the answer is that it doesn't trust its clock and wants a global clock.

The client wants to compute how long a function takes to run. The sequence is this: it sends a `get time` and the server replies with the time; it runs the function; it sends a `get time` again and the server replies again; and it does the subtraction. That gives it the duration of the function, plus a small surplus that doesn't matter for the example.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/servidor-de-tiempo.svg' | relative_url }}" alt="Timing diagram of the time server, with its two get time messages">
  <figcaption>
    <span class="figura-label">Figure</span>
    measuring how long a function takes with a time server: the client asks for the time before and after running it, and the duration is the difference between the two responses
    <span class="figura-ref">notes p. 4 / whiteboard p. 13</span>
  </figcaption>
</figure>

Implementing it in the abstract doesn't take much: a piece of pseudocode that could later be written in any language is enough.

```text
 1  procedure MEASURE (func)
 2      SEND_MESSAGE (NameForTimeService,
                      {"Get time", CONVERT2EXTERNAL(SECONDS)})
 3      response ← RECEIVE_MESSAGE (NameForClient)
 4      start ← CONVERT2INTERNAL (response)
 5      func ()                          // invoke the function
 6      SEND_MESSAGE (NameForTimeService,
                      {"Get time", CONVERT2EXTERNAL(SECONDS)})
 7      response ← RECEIVE_MESSAGE (NameForClient)
 8      end ← CONVERT2INTERNAL (response)
 9      return end - start
```

{: .fs-2 .text-grey-dk-000 }
Client program: measures how long `func` takes by asking the time service for the time before and after calling it.

```text
10  procedure TIME_SERVICE ()
11      do forever
12          request ← RECEIVE_MESSAGE (NameForTimeService)
13          opcode ← GET_OPCODE (request)
14          unit ← CONVERT2INTERNAL (GET_ARGUMENT (request))
15          if opcode = "Get time" and
                    (unit = SECONDS or unit = MINUTES) then
16              time ← CONVERT_TO_UNITS (CLOCK, unit)
17              response ← {"OK", CONVERT2EXTERNAL (time)}
18          else
19              response ← {"Bad request"}
20          SEND_MESSAGE (NameForClient, response)
```

{: .fs-2 .text-grey-dk-000 }
Time service program: a loop that receives requests, validates the operation and the unit, and answers with the time or with `"Bad request"`.

On the client side, line 2 is the socket function: `SEND_MESSAGE` is the `send`, and it takes two things. The first is the name of the channel, which in practice would be a file descriptor. The second is the message, which carries inside it the name of the function we want to run on the other side, `"Get time"`. It comes with a parameter, the unit in which we're asking for the time, and the service validates it: line 15 requires the operation to be the one it expects and the unit to be seconds or minutes, and if any of that fails it answers `"Bad request"`. The example also uses two different channel names, one for each direction, a detail we're going to come back to later.

After sending, you have to sit and wait for the response, and that's line 3: `RECEIVE_MESSAGE`, which would be a `read` on the socket. And when it arrives there's still line 4: doing a conversion. Those bytes have to be turned into a time, into something the program can operate on, which here means being able to subtract it. All three are worth stressing, because they always repeat: 
1. A message had to be sent
1. We had to wait for the response
1. What arrived had to be converted.

That whole sequence has to be repeated, in full, for the second measurement. Lines 6, 7 and 8 are identical to 2, 3 and 4, and the only thing that changes is where the result is stored.

That conversion function, which shows up four times in such a short program, has a name of its own: in the jargon it's usually called *marshalling*, and also serializing. It consists of taking a higher-level object—a struct, an object, practically any structure in the language—and turning it into a stream of bytes. The reason is the one we already know: through sockets you send bytes, as if it were a file. On the other side you go the opposite way and rebuild something the program can use, which is what the calls to `CONVERT2INTERNAL` do.

---
