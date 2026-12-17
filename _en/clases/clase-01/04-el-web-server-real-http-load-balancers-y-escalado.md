---
title: "4. Web servers: HTTP, load balancers and scaling"
parent: "Lecture 1 — Introduction, TCP/IP and RPC"
nav_order: 4
traducido_de: e25319b
---

# 4. Web servers: HTTP, load balancers and scaling
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Case study: HTTP

The time server shows the complete mechanics, but it's an abstract example. So it's worth looking at a real one: HTTP.

Here the client is the browser each of you has in front of you: Chrome, Safari, Firefox. And the server can be Apache, or Nginx, or any of the other servers available. The interesting thing is that the two messages are called exactly what we've been calling them: the request is called request and the response is called response. Here there was no need to come up with different names for them, because the protocol already uses these.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/http-cliente-servidor.svg' | relative_url }}" alt="HTTP client and server joined by a request and a response">
  <figcaption>
    <span class="figura-label">Figure</span>
    the HTTP client and server: the request going out and the response coming back
    <span class="figura-ref">notes p. 5 / whiteboard p. 14</span>
  </figcaption>
</figure>

You don't have to imagine that request and that response: anyone who has worked on applications has surely seen them already, and anyone who hasn't can reproduce it on any page, including the course's. If you open the browser's developer tools—the DevTools—there's a tab called Network, and there you see live everything the network is doing: all the requests and all the responses. Those packets can be filtered by documents, and if you pick any one of them—the course calendar, for example—the tool shows what the request looked like and what the response looked like.

What you see when you open one is, mainly, some headers that are sent with the request and some headers that are received with the response, and then the content of what the server sent us. The tool presents it in a high-level, tidy way; but what's going on underneath is a client-server communication of the kind we've been describing.

In HTTP/1 the request is text: first a line with the request, then the headers and, after a blank line, the body, which can be text or binary—an image, for example. All of that is sent to the server, and the server replies in the same form. At least that's how HTTP/1 worked (the more modern versions send the same thing encoded in binary): you send a request and they reply, you send another one and they reply again. And that's the most typical example of client and server.

Everything the tool shows laid out, the headers, and the parameters of a form if the client had sent one, is the request message. They aren't loose pieces traveling separately: it's all sent together over the socket. And what the other side replies with, the entire content of the page and its headers, is the response message.

HTTP is one of the protocols most used to implement applications. Later on we're going to talk about REST, which is how to use HTTP to perform general-purpose operations on the destination server. But for now HTTP interests us only as a basic example of a client-server.

## Case study: web application

What we've been describing is the simplified version. Commercial sites are typically deployed in a distributed way, that is, made up not of a single PC but of a cluster of them. In other words, the HTTP service provided is a distributed system in itself. So let's look at how these things work in real life, with what follows being a preview of what will come later in the course.

What an architecture like this typically has is, instead of a single HTTP server, horizontal scaling: many of those servers, each one with a copy of the page. On the other side is the client, which is the one that wants to connect, and in between is the internet, with its networks, its TCP and everything else. The question naturally comes up of how you get to one of those machines in particular, now that there are several.

The usual answer is that there's a special device, which runs a different system from the others, and which is the one that receives the connection. It's worth being precise: the socket is actually between that special machine and the client. That machine, once it receives the connection, picks one of the machines behind it—at random, for example—and sends it the request. That's the typical example of what's called a **load balancer**.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/load-balancer.svg' | relative_url }}" alt="Client, load balancer, HTTP servers and database">
  <figcaption>
    <span class="figura-label">Figure</span>
    horizontal scaling of the web server: the user comes in over the internet to the load balancer, which distributes each connection among identical HTTP servers, and they all query the same database
    <span class="figura-ref">notes p. 5 / whiteboard p. 14</span>
  </figcaption>
</figure>

The name usually comes loaded with more than it deserves. Although load balancers are often devices sold by Cisco that you pay a lot of money for, from our point of view they're still just a special node within the distributed system, whose only function is to redirect traffic from one place to another.

That node generally handles a huge number of connections, and the reason is that it doesn't have to do much more than relay requests. The others, on the other hand, have to have a file system, read files from the file system, load the page, implement the HTTP protocol and send it to the client. Since the balancer does far less, and therefore does it much faster, it usually handles many more connections than any of the machines it has behind it. This is an example of horizontal scaling.

If the university's page had a form that has to be filled out and saved, what's usually done is to put the database separately. All those web servers have the page's static information, and each one, when it needs to access the information, connects to the database and sends it a query in SQL; the database processes it and replies. That database is, in itself, another node within the system.

If we want to be more precise, we see right away that something was left half done. We scaled the web server part horizontally, yes, but we have a single database: if that breaks, it's a single point of failure. And in this example a balancer in front of the database wouldn't make sense, because there's only one (we'll devote a large part of our course to showing that simply adding more nodes to the database isn't as trivial as it seems).

One of the possible ways to scale the database is with a primary-replica structure. Replicas are added to the original database: the original is usually called the primary, and the others, replicas or readers. The rule is easy to state: whenever you want to write you have to write to the primary, and whenever you want to read you can read from the primary or from any of the replicas. And to read from the others you can put in a second load balancer, which receives the queries from the cluster of web servers and distributes them among the available replicas.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/replicacion-lecturas.svg' | relative_url }}" alt="Writes to the primary, replication to three replicas and reads through a load balancer">
  <figcaption>
    <span class="figura-label">Figure</span>
    the replicated database: the servers write to the primary, which copies each write to its replicas, and read from the replicas through a second load balancer; the replicas are also called readers or backups
    <span class="figura-ref">notes p. 5 / whiteboard p. 14</span>
  </figcaption>
</figure>

That's not the only way to balance the load when you have several replicated nodes. Another is for some machine to inject into each client the complete list of the replicas that exist, so that each one chooses which one it wants to go to without going through any balancer. These are just examples: there are many ways to do all this.

A natural question comes up here, one that points to how almost all of today's applications are put together. If instead of a page with a single service we had several microservices—one for forms, another for the assignments—is a single load balancer that distributes the traffic among all of them enough, or does each microservice need its own? Before answering, a clarification about the name: the database in the drawing isn't *micro* in any sense, because a database is a big piece, and the prefix doesn't tell us much. What matters is that they're separate services, which we can scale independently of one another.

With that said, the strategy is similar to the one we've been describing. Each service typically exposes a way to access it, and that way is usually a load balancer; and from the load balancer inward it's a black box, which internally can have many components connected in all sorts of different ways. It's a tree that keeps growing. But there's a clarification that matters more than the answer itself: when we say a service "has to have a load balancer", the load balancer is just one example of how to implement the interface. What we saw at the very beginning is that a system has to have an interface through which it's accessed, and that you don't access the nodes directly but through it; that interface could be APIs.

In fact, you don't even have to assume that the balancing lives on a dedicated machine. Sometimes the balancer is in the client itself: each client carries built into it a sort of local balancer that knows everybody and distributes the traffic to them directly. Sometimes they're very basic clients, whose only job is to send a request and let someone else distribute it; sometimes they're clients with big libraries, which make decisions about how to route the traffic. That balancer can be a library you compile together with the program, or—if you work with containers—a sidecar. There are many ways, and they're all in use; that's why there's no single answer.

About the machines behind the balancer there's a reasonable question: are those instances all the same? That's exactly what they are, and they have to be, because the load balancer doesn't make complex decisions: it picks one at random, sends it the request, and that one replies. A static page like the course's works perfectly well with that scheme.

And with that we get to the point to remember: the essence lies in whether the load balancing is done over something that has state or over something that doesn't. If the nodes in the middle have no state (**stateless** is what that kind of node is usually called), it's very simple to put a load balancer in front of them and pick any one at random. Databases are far more complicated, because a database is the antithesis of a stateless node: it exists precisely because it has state. There we can't simply put more databases next to the first one, because if we store a piece of data in one and then read it from another, obviously that data won't exist there. That's why something in between has to be done, like always writing to the same one—the primary—and having that one then send it along to the others. If it has no state it's very simple; if it has state it's practically 50% of the course, because *storage systems* are interesting precisely for that reason: for how we scale systems that have a lot of state inside. How to deploy a web server we're practically not going to talk about, because that's already been learned.

---
