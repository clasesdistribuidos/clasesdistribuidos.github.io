---
title: "1. Indirect communication"
parent: "Lecture 13 — Messaging systems"
nav_order: 1
traducido_de: cf4fa9e
---

# 1. Indirect communication

The topic of this lecture is messaging systems, which for many years were known as *message-oriented middleware*, or MOM. It's an old name—we'll see shortly why it fell out of use—but it's the one that shows up in the classic literature. We're going to call them messaging systems. The topic is also at a higher level than that of the previous lectures: instead of picking an algorithm apart, we're going to look first at how these systems are used and then, in broad strokes, at a couple of implementations.

A warning about the Kafka paper, which is the reading for this lecture. It doesn't go deep into the implementation details—replication, for example, isn't there but in another paper. Its value lies elsewhere: at the beginning it makes many references to similar systems, and that makes it a good map of the territory. It's also one of the most accessible papers in the course.

{: .nota }
> The paper is Jay Kreps, Neha Narkhede and Jun Rao, "Kafka: a Distributed Messaging System for Log Processing," NetDB'11—6th International Workshop on Networking Meets Databases—Athens, June 12, 2011. Several reference managers cite it with the wrong venue, attributing it to the DEBS conference; the "6th" belongs to the NetDB workshop. Replication, indeed, isn't there: it's described in Jun Rao, "Intra-cluster Replication in Apache Kafka," LinkedIn Engineering blog, February 3, 2013, which is the source of the fault tolerance figure in section 7.

Let's start with an example: a financial information system. An institution that buys and sells stocks—what in market jargon is called a *broker*—wants to access the NASDAQ's information: prices, transactions, the whole stream that moves while the market is open. We'll call it "the bank," because *broker* is going to appear in this lecture with another precise meaning and we don't want to overlap senses.

With what we know so far, the solution is clear. The NASDAQ exposes an endpoint, an RPC, and the bank calls it: how much is Google's stock worth right now? It gets the value and goes on with its business. But that value changes all the time, and the bank doesn't want a snapshot but the series, so it can build up the price chart. That's why in the drawing that call comes with a clock: the bank does polling, it asks again periodically about all the stocks. That works, and many systems work exactly like that.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/comunicacion-directa.svg' | relative_url }}" alt="The bank polls the NASDAQ">
  <figcaption>
    <span class="figura-label">Figure</span>
    direct communication by polling: the bank asks the NASDAQ every Δt, half of the responses say nothing changed, and a price that lasts less than Δt is seen by nobody
    <span class="figura-ref">notes p. 1 / whiteboard p. 1</span>
  </figcaption>
</figure>

Now the numbers, which show how far that design goes. Of what the market calls a *symbol*—the identifier of each instrument that is traded—the NASDAQ has about five thousand seven hundred: besides Google there are 5,699 more. And between sixty and seventy million transactions go through per day. If the bank wants information that's up to date to the second, it has to query the NASDAQ constantly, and not about one symbol but about all five thousand seven hundred.

{: .nota }
> Both numbers come from Nasdaq Trader's Daily Market Summary, which publishes them together: in recent trading sessions, between 66 and 77 million trades a day over some 5,700 **traded** securities. That's the symbol count comparable with the trade count; the securities **listed** on the Nasdaq Stock Market are about 5,565, and counting those that trade on NYSE and on the regional exchanges, more than 13,000 are traded.

That's where the polling dilemma appears, and it isn't solved by choosing the frequency well. If the bank asks very often, it loads the NASDAQ with an enormous traffic of queries whose answer is almost always that nothing changed. If it asks rarely, it misses updates: between two queries the price may have gone up and down several times. And that traffic is multiplied by every bank in the world that wants the same thing.

The order-of-magnitude calculation tells how far the waste goes. A bank that queries all five thousand seven hundred symbols once per second makes 5,700 requests per second; a hundred banks, 570,000. On the other side, seventy million transactions per day spread over 24 hours come to about eight hundred per second. Half a million requests per second to carry eight hundred updates: about seven hundred requests per real update. And per bank: of the five thousand seven hundred symbols it queries every second, at most eight hundred can have changed, so around 86% of the responses tell it that nothing changed.

The problem isn't new: it has existed since computers were connected to the financial system, so there are decades of attempts to solve it.

What people tried to do from the start is reverse the direction of the arrow: instead of the bank asking, the NASDAQ notifies every time a transaction occurs or a price changes. That is, at bottom, what messaging systems do. But doing it directly has an obvious obstacle: our bank's address can't be hardcoded in the NASDAQ's code. Banks are added and removed frequently, and it isn't reasonable to modify the server every time someone interested shows up.

Let's give the two schemes names. The one with the bank connecting to the NASDAQ we call direct communication. The one we're going to build now, indirect communication, and it's the term that organizes the whole lecture.

In the middle we put a box, an intermediate system. The NASDAQ no longer sends anything to any bank: it sends everything to that box. And the banks—however many there are—register with the intermediary through an operation that is usually called *subscribe*: telling it that they want to start listening to updates of a certain type. From then on, the intermediary keeps sending them messages. And "message" doesn't have quite the meaning we gave it when talking about protocols in earlier lectures: these are asynchronous messages, which nobody asked for at that instant.

The subscription carries a name that follows some convention. If the bank is interested in all the NASDAQ's stocks, the call can be `subscribe("stocks.NASDAQ.*")`, from the bank to the box. On the other side, the arrow from the NASDAQ to the box is the complementary operation, *push*, through which the messages come in. Each message also carries a name, a specific one: when Google's stock comes to be worth a hundred, the NASDAQ does `push("stocks.NASDAQ.GOOGL", 100)`.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-13/comunicacion-indirecta.svg' | relative_url }}" alt="The NASDAQ publishes to the MOM and the banks receive">
  <figcaption>
    <span class="figura-label">Figure</span>
    indirect communication: the NASDAQ publishes the changes to the MOM, and the three banks, which subscribed, receive them, with the operations numbered in the order in which they happen
    <span class="figura-ref">notes p. 1 / whiteboard p. 1</span>
  </figcaption>
</figure>

Now the box does have a name: it's a MOM, *message-oriented middleware*. If the system is literally in the middle, the word *middleware* suggests itself. Its reason for being fits in one line: a MOM is a kind of message distributor. The name is very much out of use, but it's the one that historically identifies this family of systems.

The example looks quite a lot like a real system: TIBCO, a middleware born at the end of the eighties that was the de facto standard of financial messaging during the nineties. It used a naming convention for the channels—that's where the `stocks.NASDAQ.*` comes from—and allowed wildcards to listen at once to all the channels that matched a pattern. Underneath, originally, it didn't use TCP but UDP: uncommon today, but reasonable in a system whose job was to send the same piece of data to many people at once.

{: .nota }
> The product is TIBCO Rendezvous, a descendant of the TIB—The Information Bus—developed by Teknekron Software Systems starting in 1986; the first TIB in production was Fidelity's in 1987, precisely to distribute market data. The company TIBCO Software Inc. ("The Information Bus Company") was founded in 1997. The naming mechanism is just as described here: in Rendezvous the channels are called subjects, their elements are separated by dots forming a hierarchy, and there are two wildcards—`*` matches one element and `>` matches one or more trailing elements. As for the transport, the evolution is more precise than "it used UDP": it started with UDP broadcast and later migrated to IP multicast, always with a proprietary reliability layer on top.

This course was oriented toward this kind of system for a long time: there was a period when taking it was basically studying MOMs, and the official syllabus still has many references to them. The terminology is hardly used today; the concept is still used, just under another name.

The structure we've just drawn—a service that sends everything to a central entity that distributes it to many interested parties—is called *publisher-subscriber*, and what characterizes it is precisely distributing to many. Later on we're going to classify it better and see that it isn't always what we want. But here it's just what we were looking for: for the NASDAQ to distribute its information to anyone interested in it.

The example is typical of the nineties, when MOMs were widely used to integrate different systems, and financial information is the classic case. Let's recap the history. In the eighties distributed systems were dominated by RPCs. In the nineties MOMs appeared, and with them the word *middleware* became fashionable—coined in 1968, but in the nineties it turned into a commercial term: everything was sold as middleware of something.

{: .nota }
> The 1968 checks out in the primary source. The word appears in Peter Naur and Brian Randell (eds.), "Software Engineering: Report on a Conference sponsored by the NATO Science Committee," Garmisch, October 1968, p. 23, in a contribution by Alex d'Agapeyeff, labeling one layer of his "inverted pyramid": control programs, service routines, middleware, application programs. His middleware isn't ours: d'Agapeyeff used the name for the layer that had to be rewritten by hand because the manufacturer's software "is just not suitable; it's either inefficient or inappropriate." The word is from 1968; the concept of distributed middleware is not.

In the two thousands that terminology disappeared; *application servers* and SOA, *service-oriented architecture*, became fashionable. And in the twenty-tens a more familiar term appeared: microservice.

Of that list, the only thing we treat seriously in the course is RPC, because it's a technique that is used a great deal. The rest are marketing terms without much technical interest. Even microservice, which you have to know how to use to communicate with other professionals: whether a service is micro or macro is ambiguous, there's no way to say where it stops being micro. What matters to us are the techniques underneath, not the labels.

With that disclaimer made, the other thing has to be said: the idea of the MOM is still used a great deal and is extremely useful. Today's messaging systems are, together with the database, the first resource of anyone who starts putting together a distributed system. It's unlikely that any of us will have to implement something like DynamoDB; it's much more likely that we'll use what we're going to see today to solve concrete problems. And the rest of the lecture is built around that: practical examples of how these systems are used to build more sophisticated things.

---
