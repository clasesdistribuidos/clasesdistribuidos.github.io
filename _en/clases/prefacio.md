---
title: "Preface"
nav_order: 0
apertura: true
traducido_de: 6753c54
---

# Preface

This book brings together the lectures of TA050 Distributed Systems I that I gave at the School of Engineering of the University of Buenos Aires during 2026. It started out as a set of notes so that students could follow the course syllabus. Each chapter corresponds to one lecture and is, in essence, its transcript, heavily edited. I drew most of the illustrations by hand during the lectures; for this book they were redone and, in some cases, expanded to make the explanations clearer.

Although these notes serve as the course's own reading material, they are a secondary source. Almost all of the lectures consisted of studying a paper, often a classic of distributed systems. Those papers, chosen among other reasons for the clarity with which they present their concepts, are the primary reading of the course. The book is meant to accompany readers who are not yet used to reading this kind of academic text.

It's fair to ask why I chose this methodology. It is a form of case-based teaching: instead of starting from abstract theory, a valid option that other courses and textbooks take, we start from concrete problems that were solved in an exemplary way by teams of experts in the field. It's a perfectly normal technique in degrees such as medicine or law, but not such a common one at our school.

Almost all of the lectures revolve, then, around a paper that serves as an excuse to introduce some of the fundamental topics of the syllabus in a real context. Most of them are industrial, that is, they describe systems that different companies developed and whose results they later shared with the scientific community. A degree like engineering needs this practical approach, especially for advanced students who are about to graduate. The course sits at the end of the curriculum and should be a unifying and applied one.

I could have opted for a course centered on one large project, but I believe that at that point students haven't yet had enough exposure to complex systems. It is by studying concrete examples that they will develop their own judgment for solving the problems they run into in their professional lives.

To put the syllabus together I took as a reference the leading distributed systems courses in the world. The greatest debt is to MIT's 6.5840, which was an invaluable resource for drawing up the list of topics and selecting the papers. Some of the examples also come from its lectures, such as the four on linearizability in Lecture 7 and the first one on Raft logs in Lecture 5. The course website, [pdos.csail.mit.edu/6.824](https://pdos.csail.mit.edu/6.824/), is published under a [Creative Commons Attribution 3.0](https://creativecommons.org/licenses/by/3.0/us/) license. The reader will notice a strong parallel between many of its lectures and ours. Dynamo, logical clocks, messaging and stream processing, on the other hand, are additions of this course.

The field of distributed systems is very broad, and it had to be narrowed down for teaching purposes. In line with the MIT course, distributed storage systems have a prominent place here. There are two reasons for this: on the one hand, they are hard to understand and deserve an in-depth treatment; on the other, they serve as a gateway to one of the fundamental problems of the discipline, that of consensus. To Raft, a very important consensus algorithm and one of the hardest topics in the book, we devote two full lectures, in which we go through the paper in detail. It is the fundamental piece that will allow us to build more advanced storage systems.

The lectures are meant to be studied consecutively. Each system changes what it guarantees and what it gives up with respect to the previous ones: Dynamo, for example, gives up the consistency that Raft had given us in order to stay always available. Toward the end we make a stop at messaging systems, among which the persistent ones are one more instance of a storage system.

The last chapter is about streaming systems. In these times, when data is generated continuously, building a scalable system capable of processing large volumes in real time is not trivial. It is interesting that these systems, besides bringing new particularities of their own, also rely on techniques that we will have already seen in the previous chapters.

I will assume that the reader already has the knowledge of a course on concurrent programming, one on networks and one on operating systems. Ideally, you should read the paper before the chapter that deals with it. To anyone who has never read one, I recommend starting with [*How to Read a Paper*](https://web.stanford.edu/class/ee384m/Handouts/HowtoReadPaper.pdf), by Srinivasan Keshav, as a practical introduction to reading academic papers. Any errors that have survived are mine, and I would be grateful if you reported them in the site's repository, at [github.com/clasesdistribuidos](https://github.com/clasesdistribuidos/clasesdistribuidos.github.io).

The times ahead will be marked by a strong integration between systems that process enormous amounts of data, among which those for machine learning training and inference stand out. This gives the discipline a central relevance today. I hope this volume lays the groundwork for students to acquire the fundamentals that will allow them to keep honing their skills in this fascinating area of study.

As in any other intellectual discipline, acquiring this knowledge requires, above all, seeing how others solved these problems before us. Borges begins his poem "A Reader" (*In Praise of Darkness*, translated by Norman Thomas di Giovanni, E. P. Dutton, 1974) with these lines: "Let others boast of pages they have written, / I take pride in those I've read."

Emmanuel Espina<br>
Buenos Aires, December 2026
