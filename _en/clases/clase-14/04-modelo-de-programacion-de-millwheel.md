---
title: "4. MillWheel's programming model"
parent: "Lecture 14 — Stream processing"
nav_order: 4
traducido_de: 44dce1f
---

# 4. MillWheel's programming model
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## The analogy with MapReduce

So far we've seen the watermark in its graphical version, which doesn't always quite click. Seeing it in code is usually easier, because there you can see better how it's used to close the window. That's the plan: first the programming model, then how it's implemented. It's worth saying from the start: these concepts take effort, so if something isn't clear the first time, it's perfectly reasonable to go back over that part.

MillWheel's model is the equivalent of what we studied with MapReduce, when we learned to write mappers and reducers and asked ourselves how that was implemented underneath. The comparison isn't decorative: the idea is the same. MapReduce was invented because the hard part of these systems was distributing them. Faced with that, they abstracted two very reusable primitives, map and reduce, handed them to programmers to implement, and the MapReduce infrastructure took care of everything else.

Here they did exactly the same thing. MillWheel gives us a couple of functions we have to implement and a couple of other things, not a whole lot more. On one side it solves scaling for us, the retry of errors and the reassignment of work when a node crashes, which is half the promise; on the other it solves windows for us, notifying us of watermarks and of when to open and close windows, which is the other half, the one we'd been laboriously building.

## Computation graph

The first figure of the paper has the fundamental idea, and it's not as simple as a mapper and a reducer. What there is is a DAG, a directed acyclic graph, where the data flows through different computations. Each stage of the graph is what the paper calls a *computation*. In Zeitgeist, the stream of searches goes into a computation that counts searches per window, which feeds another one that calculates the model and another that detects spikes and dips, and the final output goes to the external system that notifies the anomalies.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-14/grafo-de-computos-zeitgeist.svg' | relative_url }}" alt="Zeitgeist's computation graph, figure 1 of the paper">
  <figcaption>
    <span class="figura-label">Figure</span>
    Zeitgeist's directed acyclic graph of computations: the stream of searches going into the Window Counter, which feeds the Model Calculator and the Spike/Dip Detector, and the output to the external anomaly notification system
    <span class="figura-ref">figure 1 of the MillWheel paper</span>
  </figcaption>
</figure>

Each arrow in the graph is conceptually a stream, not a Kafka: streams in the abstract sense. In fact, later on we're going to see that they're implemented with RPCs between the stages. And each computation is, in the abstract, a piece of code that gets partitioned and runs on many machines; that's why in the paper's drawing several overlapping boxes appear for each computation. The stream comes in through one stage, it can fork, it can join back together, it can emit in several places: it's super flexible, and we're going to come back to this figure several times.

## ProcessRecord and ProcessTimer

The API is in figure 7 of the paper, and it's the equivalent of the mapper and the reducer. Not all of its functions play the same role:

```cpp
class Computation {
  // Hooks called by the system.
  void ProcessRecord(Record data);
  void ProcessTimer(Timer timer);

  // Accessors for other abstractions.
  void SetTimer(string tag, int64 time);
  void ProduceRecord(Record data, string stream);
  StateType MutablePersistentState();
};
```

{: .fs-2 .text-grey-dk-000 }
MillWheel API, figure 7 of the paper: the hooks the system calls and the accessors for the other abstractions.

At first what matters are the first two, because they're the ones we implement. The resemblance to map and reduce ends at there being two of them. `ProcessRecord` is the main one: it runs once for every record—every event, which in this paper is called a record—that we receive. While processing it we can call another system, emit other records and set timers, which is what we're going to see in the example: while processing records we can decide to start a new window to accumulate in. `ProcessTimer` is the one the system calls to let us know that a window fired: what we drew earlier happened, the watermark crossed the timer we had scheduled, and we have to do something.

The paper has the example in C++; here it appears translated into Python. We'll look at it in two steps: first a version with global variables, which isn't in the paper and serves to show the shape, and then the paper's, which solves the problem the first one leaves open. Of the example we look at the first half, the one that counts searches and assigns them to windows.

```python
class Windower:
    def process_record(self, record):
        bucket = window_id(record.timestamp)
        tag = (record.key, bucket)
        window_counts[tag] = window_counts.get(tag, 0) + 1
        set_timer(tag, window_boundary(record.timestamp))

    def process_timer(self, timer):
        key, bucket = timer.tag
        count = window_counts.get(timer.tag, 0)
        record = Record(key, count, timer.timestamp)
        produce_record(record, "windows")
```

{: .fs-2 .text-grey-dk-000 }
`Windower` with global variables: it counts the searches in each window and schedules a timer to close it.

The argument of the first function is the record, which has several things inside. A key, which in this example is the search. Data, which here doesn't matter much; it could be anything else. And a timestamp. The key, the data and the timestamp always have to be there. The timestamp is generally the event time, and it's what we use to group.

From the timestamp we figure out which bucket to put the record in: that's what the first line does. If the timestamp were 8:03:01, the window ID could be the one for 8:00:00 sharp; if it were 8:06:01, the one for 8:05:00. It's nothing sophisticated: a kind of integer division of the timestamp. The idea is that we have many accumulators that open and close as things happen, and `window_id` decides which one the record belongs to. And `window_id` isn't the system's: it's a function of ours.

The next line makes up an identifier that the example calls a tag, combining the key with the bucket: for example, the pair Britney and 8:00:00. It's exactly what we want to identify: a given search within a given window.

And here comes the part we're going to have to change. This first example uses global variables to count, and that quickly stops working: in a distributed system, a global variable in my machine's memory doesn't exist in another one's. Each node would have its own dictionary with its partial count, without seeing what the others count. But it serves to show the idea. `window_counts` is a Python dictionary: each key is the tag—the pair of search and window—and each value is the counter. It's read with a `get` with a default, incremented by one and stored back. So far this is elementary Python.

The interesting part is the last line: we set a timer, and it doesn't matter if we set the same one several times, because the system supports it. What we're asking the system is to call us: that call is going to invoke `process_timer` when the `window_boundary` happens. We pass it the tag, so we know later which accumulator we're talking about, and the window boundary. With five-minute windows, for a record from 8:03 the boundary is 8:05. `window_boundary` is ours too: it says, for this tag, that we should be notified when the watermark passes 8:05, when the system guarantees that nothing older is going to come.

When that happens the second function is invoked with the timer's information, which carries the tag: Britney and 8:00. We take the counter, extract the key, and with the key, the count and the timer's timestamp we build a new record and produce it onward.

This second function is even easier to read than the first. In both there are two functions that aren't ours. The system gives us `set_timer`, which schedules us to be called, and `produce_record`, which sends a record to the next stage of the graph. How the stages are connected we don't see here—it's in the paper—but there's a configuration, and a `produce_record` can go to different places; if there are several outputs you specify the name of the destination stream, which in this example is `windows`.

## Persistent state

Of the functions the system gives us we've already seen `SetTimer` and `ProduceRecord`; there's one left, precisely the one that solves the problem we left open. Since this is distributed, we can't use global variables like `window_counts`. The system gives us a kind of global variable that isn't really one: `MutablePersistentState`.

`MutablePersistentState` is a byte array we can write and read back: it returns an object, and when we modify it it gets written automatically. What the paper proposes is to wrap those bytes in a class of our own. `WindowState`, for example, deserializes the bytes and lets us interpret them as an object instead of a raw array. `WindowState` is ours, not MillWheel's, and inside it has what's needed to update the buckets' count. The example ends up like this:

```python
class Windower:
    def process_record(self, record):
        state = WindowState(mutable_persistent_state())
        state.update_bucket_count(record.timestamp)
        window = window_id(record.timestamp)
        set_timer(window, window_boundary(record.timestamp))

    def process_timer(self, timer):
        state = WindowState(mutable_persistent_state())
        count = state.window_count(timer.tag)
        record = Record(key(), count, timer.timestamp)
        produce_record(record, "windows")
```

{: .fs-2 .text-grey-dk-000 }
The paper's `Windower`: the count lives in each key's persistent state.

{: .nota }
> Anyone who goes to the paper looking for the two versions is going to find only one. In figure 9—which is where this example comes from, and it's in C++—the `Windower` is already written with `WindowState state(MutablePersistentState())`; the version with the global dictionary isn't there, it's an intermediate step to show why persistent state is needed. As for how that state is written and read back, the paper gives the answer elsewhere: per-key serialization is handled by the framework, the user only provides the serialization and deserialization routines—with Protocol Buffers, for example—and all per-key modifications are wrapped in a single atomic operation that's materialized when the hook finishes. Akidau et al., VLDB 2013, §4.4, §5.1, §6.2 and figure 9.

Another figure of the paper shows how our code fits into the system. A binary was compiled that had all the computations inside it—and in a moment we're going to see that each node can perform any of them. We implemented the user code, which interacted with the system in two ways: the system called us through `ProcessRecord` and `ProcessTimer`, and there were APIs to store things in the persistent state. Later on we come back to what exactly that persistent state is; basically it uses Spanner, Bigtable or something like that underneath, but it's abstracted because it has its own particularities.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-14/arquitectura-de-millwheel.svg' | relative_url }}" alt="MillWheel's architecture, figure 8 of the paper">
  <figcaption>
    <span class="figura-label">Figure</span>
    the system's architecture: the MillWheel binary, the user code with ProcessRecord and ProcessTimer, the three APIs for state, timers and productions, and the persistent state underneath
    <span class="figura-ref">figure 8 of the MillWheel paper</span>
  </figcaption>
</figure>

MillWheel's interface is, then, two places from which the system calls us—callbacks, in more JavaScript-style language—and three APIs to interact with the system, the ones in the bottom half of figure 7: persisting state, creating timers and producing records. Interestingly, `produce_record` stores the record in the persistent state: it doesn't emit it directly by RPC to the next computation, but stores it there for a short while. Why, we'll see later.

The model fits in one sentence, and it's usually understood like this the first time: from `process_record`, which is called every time a record comes in, we do things and say "I have a timer for when the watermark passes"; and `process_timer` is what we do when we know the window closed and that event ended up inside the window delimited by the watermark. Exactly that. Two things can happen to us, and only two: in the counting example, every time a record arrives we count it, and every time a window closes we emit its result. The first function is triggered by a record arriving; the second, by a window having to be closed.

The concept of a window isn't in MillWheel, even though it's one of the things most easily attributed to it. The window abstraction came from the Dataflow paper, which was left out for lack of time and shows a great many kinds of windows: fixed, moving, overlapping, by user session. MillWheel gives us the assembly language for that, the low-level primitive: we set a timer and when the watermark arrives it notifies us, without knowing what we wanted it for. From here on the topic gets more complex, because the implementation details are coming.

---
