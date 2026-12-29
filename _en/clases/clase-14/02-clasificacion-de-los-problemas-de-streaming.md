---
title: "2. Classifying streaming problems"
parent: "Lecture 14 — Stream processing"
nav_order: 2
traducido_de: cef1b49
---

# 2. Classifying streaming problems
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


Before opening the box in the middle, it's worth classifying the kinds of problems these systems solve. The classification isn't in the paper: it's a way of laying out the terrain. On one side the easy problems, on the other the hard ones, and a single criterion separates them.

## Per-element processing and the stream-table join

The easy problems are the ones processed per element, without grouping anything. There are basically two categories.

The first is filters: from a stream of events we let some through and not others. It's easy to implement, and even to distribute. If the input Kafka has many partitions, each node can read one and decide, with a boolean function, whether to let the element through. It doesn't have to turn to any other place: with the element in hand it can already filter it.

The other is transformations—a *transform*, or mathematically a *map*. An element arrives, we transform it and emit one or more elements. The transformation can be more or less difficult, but the shape is always the same: a record arrives, we compute something on it, we emit another.

The only thing that makes these two easy is that we don't have to group different elements of the stream: we process element by element. Nothing decided about one element depends on another, and that's why the work splits up so comfortably across as many nodes as the input has partitions.

There's one case of transformation that's usually called enriching the stream: combining it with information that's in a database. A record reaches the system that might simply be a user ID, and what we want to emit on the output stream is that same user ID accompanied by the name, the address or any other piece of data. Those data are in a database, whatever the engine: Postgres, MySQL, whichever there is. The streaming system, for each record that arrives, accesses the database, reads and emits.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-14/enriquecer-un-stream.svg' | relative_url }}" alt="Stream of user IDs enriched with data from a database">
  <figcaption>
    <span class="figura-label">Figure</span>
    enriching a stream: the stream of user IDs entering the stage that queries the database, and the output stream with the name and address added
    <span class="figura-ref">notes p. 2 / whiteboard p. 3</span>
  </figcaption>
</figure>

That's easy too, with one nuance to keep in mind: all the difficulty is performance. To avoid saturating the database with queries, the system is going to have to group lots of queries and send them in a batch, instead of having them arrive one at a time from everywhere at once, or lean on lots and lots of caches. But it still operates record by record.

And it turns out to be very useful as a piece of a larger pipeline. If another stage needs that data from the database, we can insert a stage that enriches the stream and sends it to another stream so that some other kind of analysis can be done. The stage that queries the database is a single one, and the later analysis already finds the additional data inside the event itself.

Conceptually, what we did is a *stream + table* join, in a relaxed version of the concept, because the stream never ends and the table is more or less fixed. The analogy conveys the idea well, and the problem is still relatively easy.

## Temporal aggregates, event time and processing time

Now the problem gets harder: the hard problems are temporal aggregates. With a database mindset, the equivalent would be a *group by window*, where the window is a time window: we group things by the timestamp they carry with them.

Concrete examples are clicks per second, or the graph of how a word evolves in searches. We started the lecture with the hard problem because the previous ones can be solved without much help: a filter or a transform isn't that complicated, even in real time. This other one, on the other hand, required more careful thought.

The key is a distinction that already peeked out: there are two different times. Let's draw a horizontal axis with the time at which the events were processed, and a point for each event: that's the processing time. And each event, as we were saying at the beginning, carried the query and a time—eight o'clock sharp, for example. We call that time the event time.

The processing time is the clock time at which we receive the event and process it: the inevitable time, the one that moves forward on its own. The event time is the moment the event originated; it's more of a piece of metadata that comes with the message. It's usually defined by whoever generates the event: they stamp it with when it happened and send it down the stream.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-14/event-time-y-processing-time.svg' | relative_url }}" alt="Events on the processing time axis, one with its event time">
  <figcaption>
    <span class="figura-label">Figure</span>
    the events scattered along the processing time axis, with one of them labeled with its event time, 8:00:00, and its processing time, 8:00:07, marked on the axis
    <span class="figura-ref">notes p. 3 / whiteboard p. 3</span>
  </figcaption>
</figure>

Practically whenever we group by window we're going to be thinking, implicitly, of the event time. Grouping by processing time gives broken information, because it depends on how promptly the events reach us. What we want is to bring together everything that originated between eight and one minute past eight: we're still doing a group by window, but over the event time.

The main problem, without which none of this would be so terrible, is out-of-order: events arriving out of order. There are two levels. Plain disorder: the events don't arrive in a monotonically increasing sequence, and how out of order they get depends on the source and on the speed at which we process them. The truly difficult subcategory is when they arrive late: ten minutes later an event reaches us late. And that becomes a real problem when it falls into a window that we've conceptually already closed.

There we can do two things, and only two: ignore them, or correct the window by emitting a value for it again. The choice depends on the implementation; the paper is flexible enough to allow either one. They're somewhat redundant alternatives, because they apply to any problem in general: you either ignore it or correct it. The interesting thing is that the framework doesn't force us into either. What all of MillWheel does do is minimize as much as possible the number of events that arrive so late that they fall into an already closed window, and that's going to be the central point. It's best effort: we're practically never going to get it perfect. And we're going to see that the framework also solves many other problems that aren't that easy either.

{: .nota }
> It's worth being precise about the sense in which the system minimizes disorder, because the paper is explicit. MillWheel doesn't try to reduce how many events arrive out of order—on the contrary, it says out-of-order streams are the norm and that its mechanism obviates any requirement of strict monotonicity in the inputs. What it keeps small is the proportion of events that arrive *behind* the cutoff point, and for those the paper confirms the lecture's two ways out with its own cases: Zeitgeist drops them, and other pipelines retroactively correct their aggregates. How much is lost by dropping is measured: about 0.001% of the records. Akidau et al., VLDB 2013, §2, §4.5 and §5.2.

What would out-of-order look like if we processed in batches? In that case, disorder presents no difficulty at all. Let's go back to Britney. If we do a per-minute aggregate processing the whole day, from midnight to 23:59, we aren't forced to close any window until the batch is done. We generate one window per minute and put each data point in its bucket. It's a typical exercise from an introductory algorithms course: a file with lots of data points, a hashmap, and counting how many things happened in minute one, in minute two, and so on. If everything is processed at once, there's no problem.

In stream processing, by contrast, the problem is precisely making the decision. If we set up a window from eight to 8:01 and an element just arrived, we have to be able to decide whether it was the last one for that window: to state that this is the cutoff point, that from here on nothing more is ever going to reach us for that window. Only then do we have the almost absolute certainty that we can close it. That's the problem to solve, and it's hard.

## Stream-stream join

There's one more kind of join left, the hard one: stream-stream. Before it was a stream with a table; now it's a stream with another stream. Conceptually it isn't very different. We have one stream with lots of data points and another, of another color, with other data points; each one is a Kafka, a data channel. Our stream processing consumes from both, sets up time windows and then performs the join. Only when it can close a window—when it's certain that no older event is going to come—does it close the one for one stream, close the one for the other, do an in-memory join and emit a data point.

The classic example is Kleppmann's: computing a search engine's click-through rate, the proportion of searches that end in a click on some result. One of the streams records each search, with the session ID, the query and the results that were shown; the other records each click, with the session ID and the clicked URL. We join them by session, if they happened less than an hour apart, and emit the session ID, the query and the clicked URL.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-14/join-busquedas-clics.svg' | relative_url }}" alt="Join between the stream of searches and the stream of clicks, by session">
  <figcaption>
    <span class="figura-label">Figure</span>
    the stream-stream join: the stream of searches and the stream of clicks entering the same stage, which joins them by session within a one-hour window and emits the correlated record to another stream, or "not clicked" if the hour passes with no click. Example from Kleppmann, <em>Designing Data-Intensive Applications</em>, ch. 11
    <span class="figura-ref">added to the notes; not on the whiteboard</span>
  </figcaption>
</figure>

Why isn't it enough to put the search data inside the click? Because the click may never arrive—the user abandons—it may take days or it may arrive before the search because of network delays. And if we only looked at the clicks we'd lose the searches that didn't end in any, which also count: without them there's no click-through rate. That's why, when a search completes its hour without the click showing up, the join still emits an event saying it wasn't clicked.

Let's also notice what role each thing plays. The key is the session, and time doesn't replace it: it bounds it. The operator keeps the last hour's events from each stream, indexed by session, and when one arrives it looks for its match in the other's index; thanks to the window, that state doesn't grow without limit. Another example with the same shape is correlating the push notifications we send—those messages along the lines of "someone is following you on LinkedIn"—with accesses to the app, joined by user ID: the access doesn't carry the identifier of the notification that originated it, so we also have to correlate by time.

And that's not easy at all. In batches it's manageable; in real time, each window can be closed only when no older events are going to arrive, and for that we need a new mechanism.

---
