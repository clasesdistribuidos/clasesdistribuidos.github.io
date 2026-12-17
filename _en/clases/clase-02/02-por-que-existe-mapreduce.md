---
title: "2. Origin and programming model of MapReduce"
parent: "Lecture 2 — MapReduce"
nav_order: 2
traducido_de: 10b4ea9
---

# 2. Origin and programming model of MapReduce
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


With the chronology in hand we can ask: what did MapReduce solve? Several papers from that era solve the problem of storing data; this one solves the problem of computation. Put directly: splitting a computation across many CPUs.

## Origin: transformation and aggregation

The origin explains the shape MapReduce ended up having. One of its two creators is Jeff Dean, today a very visible figure and practically an eminence in artificial intelligence, but who was already important back then.

Dean recently published, in February, a post in which he told the origin of MapReduce: why it was invented, and it matches what was already known from other sources. What they had to do, he recounts, was rebuild the pipeline that indexed the web. The context gives the problem its weight: the early 2000s, no high-powered machines, and they wanted to index the entire web with the machines they had.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-02/tweet-jeff-dean.jpg' | relative_url }}" alt="Jeff Dean's tweet about the origin of MapReduce">
  <figcaption>
    <span class="figura-label">Figure</span>
    Jeff Dean's post about the origin of MapReduce
    <span class="figura-ref">whiteboard p. 3</span>
  </figcaption>
</figure>

And here comes the brilliant part, the one we take for granted today: the separation between transforming and aggregating seems natural to us because we learned it ready-made, but someone had to come up with it. They realized that many of those algorithms had the same shape: mathematically, always a transformation and an aggregation. And the more complicated ones could often be composed as a chain of those same operations: one MapReduce could be the input of another, and with that chain numerous algorithms were built. They called the transformations mappers, and the aggregations, reducers.

{: .nota }
> The paper is explicit about this origin and provides the numbers that confirm that chaining. Its §6.1 tells how the indexing system for Google's production web search was completely rewritten to use MapReduce, and that it consists of a sequence of **between 5 and 10 MapReduce operations** chained together. And that the code got much simpler: one phase that took some **3,800 lines of C++** dropped to some **700** when written with MapReduce. The case that motivated the design isn't just an example from a talk: it's the system's first user.

The hard part was something else: how it got distributed. Recognizing that an algorithm has the shape of a transformation followed by an aggregation says nothing about how to divide that work among many machines. And here is the central idea: if programmers did the easy part—in quotes—identifying that structure within their problems, the hard part could be done by a system that distributed it automatically. Because that part needed distributed systems experts, and they didn't have that many. MapReduce was a way of connecting the two groups: some write the mapper and the reducer, and the system, which the experts built just once, takes care of the rest.

That distribution is transparent, but not entirely. It's practically hidden, yes, but it's not that you take any algorithm, carry it over to MapReduce, and it works: anyone who has used it had to think in terms of mappers and reducers, adapt to what the system can absorb. That's why the transparency is partial.

The paper was written by that same Jeff Dean and Sanjay Ghemawat. They're a well-known pair, and there's a New Yorker article about the two of them, "The Friendship That Made Google Huge," illustrated with a caricature of both; it's behind a paywall, although an archived version circulates. It has nothing to do with the course, but it's interesting as a portrait of two engineers working in the early eras of distributed systems, in a very different mode from today's.

{: .nota }
> The article is *The Friendship That Made Google Huge*, by James Somers, published in The New Yorker on December 10, 2018. The lecture's paper is Jeffrey Dean and Sanjay Ghemawat, *MapReduce: Simplified Data Processing on Large Clusters*, OSDI 2004.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-02/dean-y-ghemawat.jpg' | relative_url }}" alt="Sanjay Ghemawat and Jeff Dean">
  <figcaption>
    <span class="figura-label">Figure</span>
    Sanjay Ghemawat and Jeff Dean, the two authors of the paper
    <span class="figura-ref">photo from ACM, 2016</span>
  </figcaption>
</figure>

## Programming model and intermediate key

The paper explains the model in detail, so a few basic ideas are enough. The goal is for the programmer to focus on thinking up a map function and a reduce function, and for MapReduce to handle the distribution automatically.

The paper's example is the "hello world" of MapReduce: counting words in a corpus of large documents.

The map function takes each document and, for each occurrence of each word, emits a pair: the word and a one. Then the reducer aggregates all the occurrences of that word and adds up those ones. Written as in the paper:

```
map(String key, String value):
  // key: document name
  // value: document contents
  for each word w in value:
    EmitIntermediate(w, "1");

reduce(String key, Iterator values):
  // key: a word
  // values: a list of counts
  int result = 0;
  for each v in values:
    result += ParseInt(v);
  Emit(AsString(result));
```

{: .fs-2 .text-grey-dk-000 }
Word count with MapReduce, as in the paper: map emits a 1 for each word and reduce adds them up.

Map receives a key and a value—the document's name and its contents—goes through the words, and for each one calls `EmitIntermediate` with the word and the one as text. Reduce receives a key, which is a word, and an iterator over the list of counts; it initializes an accumulator to zero, converts each value to an integer, adds it, and emits the total. Neither of the two talks about machines or networks.

And there lies the most important concept: that first value of the pair the mapper emits. That's the **intermediate key**, and it's what MapReduce is going to use to group the pairs together.

In this example the input is already files, and each one feeds a mapper: input 1, input 2 and input 3. Each one, conceptually (later we'll see how it is in reality), goes into a mapper and emits a string of pairs.

Let's do it with letters, which is shorter. The first input emits (a,1) and (b,1); in a real case there would be thousands of pairs. In the second there was only the b, so it emits (b,1) once. And in the third the a appears again, the b doesn't, and the c appears: it emits (a,1) and (c,1).

What the system has to do—and this is the most interesting part—is gather all the a's from all the mappers and send them to one reduce function; group all the b's and send them to another; and the c's to a third, even though the c appears only once. Results: a is 2, b is 2 and c is 1.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-02/flujo-map-reduce.svg' | relative_url }}" alt="Three inputs, three maps, the grouping by key and the reduces">
  <figcaption>
    <span class="figura-label">Figure</span>
    the MapReduce model: each input goes through a map that emits intermediate pairs, the pairs are grouped by their key, and each group goes to a reduce, which gives (a,2), (b,2) and (c,1)
    <span class="figura-ref">notes p. 3, fig. 1 / whiteboard p. 6</span>
  </figcaption>
</figure>

That grouping is done by the intermediate key, which is always the first value of the ordered pair that gets emitted.

From that we can infer something about the other key, the input key, which the implementations we've used have probably simplified: the mapper receives a key and a value, but that input key isn't used for much. In word count it's the document's name, and the computation never looks at it.

The paper also gives the types, where each letter stands for a type:

```
map    (k1, v1)        → list(k2, v2)
reduce (k2, list(v2))  → list(v2)
```

{: .fs-2 .text-grey-dk-000 }
Types of map and reduce.

Those two lines say that map receives a key and a value of types k1 and v1, and emits a list of keys and values of types k2 and v2. And that those k2 and v2 are the types the reducer receives: the same key and an already grouped list of the values. The output of reduce is in turn a list of values of that same type v2.

{: .nota }
> The paper adds in §2.2 why the signature of reduce ends in `list(v2)` and not in a third pair of types: the input keys and values are drawn from a different domain than the output ones, but the **intermediate** keys and values are from the same domain as the output ones. That's also where the answer comes from to something that jars when reading the code: `EmitIntermediate(w, "1")` emits the one **as a string**, and that's why reduce does `ParseInt(v)` and `AsString(result)`. It's not an oversight: the C++ implementation passes strings to and from the user-defined functions, and leaves type conversion to that side.

---
