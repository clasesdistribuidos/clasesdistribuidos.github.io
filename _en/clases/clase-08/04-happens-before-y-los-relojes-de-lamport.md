---
title: "4. Happens-before and Lamport clocks"
parent: "Lecture 8 — Dynamo and logical clocks"
nav_order: 4
traducido_de: ea01b7c
---

# 4. Happens-before and Lamport clocks
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## The happens-before relation

Lamport gave that condition—one thing happening before another—a name: he calls it *happens-before*. And the key to solving this whole problem lies precisely there, in defining exactly what that "before" means, in more mathematical terms than the ones we'd been using.

The definition rests on a diagram of three processes, which in the paper is Figure 1. Lamport calls them P, Q and R, and it's worth adopting those names; the only detail to keep in mind is that there time runs upward, the opposite of how we draw it. On each line there are marked events, and between the lines there are messages crossing them.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/happens-before-figura-1.svg' | relative_url }}" alt="Figure 1 of Lamport's paper">
  <figcaption>
    <span class="figura-label">Figure</span>
    the happens-before relation on Lamport's Figure 1: in green, a chain of events that precede one another, by the order within a process or by the messages between processes; two events that no chain connects are concurrent
    <span class="figura-ref">Figure 1 of Lamport's paper</span>
  </figcaption>
</figure>

On that drawing, the relation is defined by three conditions, and the symbol that denotes it is an arrow. The first is within a process: if two events happen on the same machine and one comes before the other, the first precedes the second. P1 happens before P2. That's not very debatable: with a single process, with no threads or anything interleaved inside—say two values are added and then two others are multiplied—it's obvious that one happened after the other, and the reason is that the machine is sequential.

What Lamport adds is the second condition, and it's the interesting one: if a message is sent from one machine and received by another, the event of sending precedes the event of receiving. If a machine received a message, it's because the original one necessarily must have sent it before; there's no other way. That's the key that connects before and after between two separate machines.

The third is transitivity, and it's also fairly obvious: if A happens before B and B before C, then A happens before C.

With those three rules we can build a graph, a path: this event happened before this other one, which in turn happened before that one. You follow the chain, jumping from one line to another every time there's a message, and chaining within each line when the events belong to the same process.

But then the question that opens up the central concept appears. What happens between two events of different processes between which no path can be built? There, Lamport says, no happens-before relation can be established. And those two events are said to be concurrent.

Here's the important point, because it's where the word is misleading. Concurrency, in the terms in which Lamport defines it for distributed systems, doesn't mean that the two things happen at the same time. It means that the path of causality from one to the other can't be built. Happens-before has nothing to do with real time.

What it does have is a causal reading, and that's what gives it all its meaning. If an event A happens before an event B, then B could have been influenced by A. That *could* has to be kept exactly as it is: it's not claimed that it was, but that there's a relation that makes it possible.

And the opposite case is the one we care about. Let's take an event of P and one of R that are concurrent. That event of R can't have had anything to do with the one of P: one happened in one place in the world and the other in another. It can't have been influenced or motivated by it, or have exchanged information with it, because there's no way to find a causality there.

When none of the possible paths can be built, there are two different situations. The first is the event that was left loose, isolated, unrelated to anything. The second is perhaps more interesting: an event of a process that did communicate with others, but whose message arrived only afterward. That communication existed, but it had nothing to do with the event we're comparing, because it arrived too late to influence it. And again: it has nothing to do with the physical time of the clocks; what matters is causality.

The approach has something philosophical about it. The important thing is going to be being able to define when one thing happens before another. But—and this is the turn we're going to need when we go back to Dynamo—almost more important than that definition is the opposite implication: when two things have no relation to each other. Because if they don't and we have to reconcile them, that's where we're going to have a problem.

## Logical clocks

None of the above is outlandish: it's merely a careful way of saying what it means for one thing to have happened before another when there's no common clock to lean on. The actual invention was finding a way to capture that whole relation in numbers. He called those numbers logical clocks, and they're also commonly called Lamport clocks.

A logical clock is, in spirit, a clock, but instead of counting seconds it counts events: it advances with every event that happens in the system. Each process has its own; if the processes are called P, Q and R, their clocks are C(P), C(Q) and C(R), and what each one holds is an integer that keeps growing as things happen in that process.

The mechanics rest on three rules, and it's worth having them stated before looking at any drawing. The first is the simplest: local events increment by one the clock of the process where they happen. The second starts to connect different processes: when a message is sent, the value of the sender's logical clock has to be attached to it. If the sender's clock was at one, two things travel over the wire, the message and that one.

The third is the interesting one, the one that makes everything work. The receiver also has its own clock, and on receiving it has to update it in such a way that it ends up ahead of the two things that already happened. The calculation is a maximum between two candidates: its own counter plus one, which is the value that receive event would have gotten if it hadn't received anything; and the clock that came attached to the message, also plus one. You take the larger. The reason for taking the maximum, and not some other combination, is that the clock can never go backward.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/relojes-logicos-figura-1.svg' | relative_url }}" alt="Lamport's Figure 1 with the logical clocks marked">
  <figcaption>
    <span class="figura-label">Figure</span>
    the logical clocks on Lamport's Figure 1: each event increments its process's counter, and on receiving a message you take the maximum between the counter and what the message carries; where the counter would give 3 but the message carries 4, the event ends up at 5
    <span class="figura-ref">Figure 1 of Lamport's paper, with the professor's annotations (notes p. 6)</span>
  </figcaption>
</figure>

With the three rules in place, we need to find a spot in the diagram where the effect shows, because for most events the third rule doesn't change anything. Let's take a process whose clock starts at zero. An event happens and it goes to one. Another happens and it goes to two. Now we have to assign a value to the next event, which is a receive: if it weren't receiving anything, it would get three.

But we have to walk the other process's path before deciding. Over there there was a one; then the clock was updated to two, then to three, then to four. And from that point, with the clock at four, the message we're receiving is sent, so it arrives with the value four attached. If we went only by the local counter we'd give it three, and three can't be given: it ends up smaller than the clock that's reaching us. We have to give it a value larger than both candidates, and that value is five.

There's the key, because it's exactly what lets us obtain the precedence. That event, being worth five, respects one of the precedences because five is greater than two, the value of the event that precedes it within its own process; and it respects the other because five is greater than four, the value of the event that sent it the message. It works in both directions at once. The counterfactual finishes proving it: if we used the local counter and incremented it to three, we'd have an event with clock four that sent something to another one that ended up with three, breaking precisely what we're trying to achieve.

The trick, in one line: you attach to the message the value you have, and the receiver updates itself in such a way that the two clocks stay consistent with each other.

What we want to achieve has a name. Lamport calls it the Clock Condition: if A happens before B, then A's clock has to be less than B's. Strictly less. If the two clocks are equal, the condition isn't saying anything.

And that's what ended up happening in the example. Since the event of the other process happened before the receive event, that three had to be a five, and so four is less than five and the condition holds; and five is greater than two, so it also holds on the other side. The same happens at every other event in the diagram: the condition is respected everywhere and it works automatically. The only thing to keep in mind is to apply the formula every time a message arrives.

At another point in the diagram things come the other way around. A process has its local counter at four; an event happens and it goes up to five, another happens and it goes up to six, and at that moment a message arrives that comes from a clock that was at two. What value does that receive event end up with? Seven: the maximum between six plus one and two plus one. Here the local counter wins, the opposite of before. The formula is the same; what changes is which of the two candidates turns out larger.

It's that simple. But it has a subtlety.

## The scope of the Clock Condition

The subtlety has a precise reason: the Clock Condition is much less useful than you'd think, because it's an implication and not an if and only if. The whole thing would be far more useful if it held in both directions. It doesn't.

The concrete setup is this. Suppose someone tells us that the clock of event one is less than that of event two. What can we conclude? There are two different things that could be going on. One is the happy case: E1 really did happen before E2, and that's why the Clock Condition is respected. But the other could just as well be going on: E1 and E2 were concurrent, they happened in parallel, and the numbers ended up ordered that way anyway.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/bifurcacion-clock-condition.svg' | relative_url }}" alt="The fork of the Clock Condition">
  <figcaption>
    <span class="figura-label">Figure</span>
    the Clock Condition read backward: C(a) being less than C(b) isn't enough to say that a happened before b, because they may also be concurrent
    <span class="figura-ref">notes p. 6, fig. 1 / whiteboard p. 6, fig. 1</span>
  </figcaption>
</figure>

You can see this by looking for a while at any of the logical clock diagrams: the numbers repeat and often say nothing. In the same drawing there can be one event with clock three and another with clock one. Three being larger might make us think it happened later; yet between those two events there's no causal relation at all. They're concurrent, and in that case the mechanism simply isn't saying anything.

A practical consequence follows from that limitation: the algorithms built with Lamport clocks tend to be hard to understand. The paper itself gives an example and presents it as easy; those are Lamport's words. In practice it ends up being harder to understand than anything else, so the example we're going to see won't be that one, but a much more accessible one.

The next step in the modernization of clocks is vector clocks, and those do allow the if and only if. They're the ones Dynamo uses, and they're a bit more complicated than these, but not by much.

## Total order from a partial order

There's something else Lamport defines in the paper, and that strictly speaking comes before all of the above: the difference between a total order and a partial order. They're mathematical definitions, and anyone who has taken discrete mathematics has probably come across them.

A total order is the most natural one for us, who are people and not mathematicians. The natural numbers form a total order: any two can be compared and you can say which one is larger, or whether they're equal. There are the two pieces: a set and a relational operation to compare its elements. What makes the order total is that this operation applies to any ordered pair of elements: everything is compared with everything. Not every set of numbers satisfies that; the complex numbers, for instance, don't.

A partial order, on the other hand, is odd, because it's not that common to see one in everyday life. It's a set where some pairs can be compared with each other and for others the operation simply isn't defined. It would be hard to find an example if we didn't have one right above: happens-before is exactly a partial order on the events of the system. Some events are clearly comparable, and others aren't because they happen in isolation.

And that's where the important reasoning comes from. Given the clocks, which are simply integers, and even though happens-before is a partial order in which there are events unrelated to each other, a total order can be built with those clocks. A synthetic total order: many of the relations that come out of those numbers aren't going to make sense, but the total order as such is.

It's built like this: you take all the events of the system, number them and order them by logical clock. With one caveat that matters: when two numbers tie, they have to be broken somehow, which can be perfectly arbitrary. Lamport proposes, for example, using the process ID of the sending process. With that criterion, a total order is already built.

What's interesting is the property it has. Suppose we take all the events, put them in an array and sort it by logical clock, and that between two of them, A and B, there was a real relation of A having happened before B. When we sort them, A is going to appear before B.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/orden-total.svg' | relative_url }}" alt="The total order that contains the partial one">
  <figcaption>
    <span class="figura-label">Figure</span>
    the total order that contains the partial one: when all events are sorted by logical clock, if a happened before b, a ends up before b in the row
    <span class="figura-ref">notes p. 7, fig. 1 / whiteboard p. 6, fig. 2</span>
  </figcaption>
</figure>

That's the point. Even though we're going to have a total order in which we could compare everything with everything, and many of those comparisons aren't going to mean anything, that total order contains the things that do have a partial order and leaves them in the right position: what happened before appears first, and what happened after, after.

Stated like that it's hard to see, and that's why we need an example.

## Example: distributed chat

The example isn't going to be the paper's, which isn't the friendliest one to start with, but a much easier one: a distributed chat room. Something in the style of the old IRC channels, although IRC had a server in the middle; better yet, let's imagine a kind of WhatsApp with no central server, where each participant has to send their messages to everyone. The trivial implementation is the one that occurs to anyone first: show the messages on screen as they arrive, one below the other. With that implementation, the following can happen.

Suppose three people, A, B and C. A writes "Who's coming to dinner?", which we call M1. B replies "I am," which is M2. And C, unrelated to the above, writes "It's so hot," which is M3. Between the first two there's an evident logical relation: B is replying to A, so A's message happens before B's in the precise sense of the precedence relation. C's, on the other hand, is concurrent with the other two: it says something that has nothing to do with the conversation. It's the one who wasn't paying attention to the chat.

What each participant sends along with the text is their Lamport clock concatenated with the process identifier. We write that pair as (1, A), which means clock one of process A. The second key is there for the reason we already know: the clocks are going to tie, and when they tie some criterion is needed to break the tie.

The messages can arrive in very different ways. A sends its question to B and also to C, but the network behaves irregularly and it reaches C with a long delay. C sends its message, B sends its own, and each message takes its own path, so the set reaches each recipient in a different order. A received M1, M2 and M3, in that order, which respects the only precedence there was. B received M1, M3 and M2, and that's still fine, because the question reached it before the answer; although in its case that was obvious from the start, because if B is answering it's because it read the message before replying. Where the situation really gets inverted is at C: there the two messages that were related ended up backward.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-08/chat-room.svg' | relative_url }}" alt="The distributed chat room">
  <figcaption>
    <span class="figura-label">Figure</span>
    the chat room with a total order: each message carries its (clock, process) pair; the messages reach A, B and C in different orders, but sorted by that pair they all show the same sequence
    <span class="figura-ref">notes p. 7, fig. 2</span>
  </figcaption>
</figure>

What C sees, if its program does the trivial thing, is incoherent: on its screen "it's so hot" appears first, then "I am," and only at the end "who's coming to dinner?" The answer before the question, a dialogue that makes no sense at all.

The trick is to use the clocks to place each incoming message in the position it belongs to within the history, instead of always appending it at the end. If we take the three messages and sort them by that pair, the result is going to be the same for all three participants, because they're the same three messages; the only thing that changed was the order of arrival, and the order of arrival no longer matters. We get (1, A), (1, C) and (4, B), which is M1, M3 and M2, and with that everyone sees the same history.

Looking at the numbers, a concrete doubt comes up: if all the messages went out with clock one, how do you know who sent first? The point is that those numbers aren't a fixed value each message carries stuck to it from the start, but clocks that keep getting updated. One went out with one and on arrival it was given two; another also went out with one and on arrival it had to be given three; then came a four and then a five. Clocks don't increase on their own: the fact that that precedence among the numbers shows up at the end is the result of having applied the rule at every send and every receive.

Why does it work? Because we invented a total order. There was no total order on those three messages and we imposed one on them; that's why everyone ends up seeing the same thing. But on top of that, since we built it with Lamport clocks and not with any arbitrary criterion, within that total order the true relation is respected: A necessarily appears first and B after, even if C got in between.

The most important part is still missing, which is how that last thing is guaranteed. Between the question and the answer there is a precedence relation, and that relation rests on a chain of messages that were actually sent. The third one, the one that says "it's so hot," has nothing to do with that chain, and that's why the final result could have been ABC, which is the one we got, but it could just as well have been CAB or ACB. All three are valid orders, because C happened concurrently with the other two: it arrives with whatever number it gets without altering the result. What matters is that the chain is completed, that the question reaches the other one and that when the other one answers its number is larger. Link by link, each number has to be smaller than the one that follows it.

If we preserve those numbers, C can go anywhere without breaking anything. What matters is that the things correlated with each other arrive in order, and they're correlated because there was an exchange of information between them: A sent information to B, B saw it and replied, and that's what gets carried over into the precedence of the numbers. Whatever didn't exchange information with anyone can have arrived in any order without consequences.

So the messages can reach C in any order without that affecting it. If we sort them deterministically, first by the number and then by the letter, all three are going to see the same chat, and within that chat C can appear anywhere. The only thing that matters is that A appears before B. It's worth thinking about calmly, because this is an easy example, and it's easy precisely because it's hard to find easy examples with Lamport clocks.

The one Lamport gives in the paper is proof of that: it consists of building a distributed lock using these clocks, and, honestly, you can spend a good while on that example and not understand it. Hence the preference for the chat. And while we're at it, a passing comment: Lamport is also the author of Paxos, an algorithm famous for being incomprehensible, even though he insists it's easy. Actually it can be understood; the thing is that it's hard and it's underspecified: lots of things are left in doubt that you have to resolve on your own when it comes to implementing it. Paxos, incidentally, doesn't use these clocks.

{: .nota }
> The paper's example is the mutual exclusion problem—several processes sharing a single resource that only one can use at a time—and Lamport solves it with an algorithm of five rules and a queue of requests in each process. The complaint that he presents it as easy has textual support: the introduction announces "a simple method for solving synchronization problems," and when he gets to the algorithm he writes that, given the total ordering, "finding a solution becomes a straightforward exercise"; a few lines earlier, however, he had warned that "it is important to realize that this is a nontrivial problem." The tie-breaking by process identifier used in the previous subsection is also from the paper: to break ties, he says, we use "any arbitrary total ordering of the processes."

At this point a reasonable objection comes up: that the example seems purely didactic. The suspicion would be that the system can't find out on its own who sent each message first, and that this would have to be reported through code or some other way. But the information is there, and it travels precisely inside each message. If each one attaches its own logical clock to what it sends, and on the other side the messages are sorted by that clock instead of by order of reception, the scheme works.

What does have to be conceded is that an example like this is rare in practice. In general there's a centralized server that takes care of ordering the messages and sending them to everyone already ordered: chat servers tend to work with a centralized sequencer rather than with Lamport clocks. But if what you want is a fully distributed chat, this is a good way to get everyone to see the messages in the same order and for no one to see a different version of the channel.

---
