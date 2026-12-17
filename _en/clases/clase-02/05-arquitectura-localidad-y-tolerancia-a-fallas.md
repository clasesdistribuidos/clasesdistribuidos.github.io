---
title: "5. Architecture, locality and fault tolerance"
parent: "Lecture 2 — MapReduce"
nav_order: 5
traducido_de: 712e2ce
---

# 5. Architecture, locality and fault tolerance
{: .no_toc }

<details open markdown="block">
  <summary>In this section</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


We already know what a mapper does inside and what a reducer does. What does the architecture of all that look like? Who hands out the work, how it finds out that a node has failed, and which way the data travels.

## Coordinator, workers and heartbeats

Figure 1 of the paper is the complete execution overview. It has details we don't need for the essentials—the fork of the user program, for example. What matters is that there's a **coordinator**, a process that coordinates everything; the paper calls it the *master*. To launch a job you have to talk to it, and it's the one that gives everyone work.

Now, the way of handing out the work that we're going to adopt is the reverse of what you'd expect. On the other side there are many generic workers, which somehow receive the map code and the reduce code. And those workers know the coordinator, not the coordinator the workers.

The reason is that it's easier that way. The alternative would be to give the coordinator a list of workers, and that list is dynamic: workers get added and taken down, so it would have to be kept up to date. Instead, the coordinator stays put and the job of finding it falls on the other side: when a worker starts, it's given the coordinator's address and the worker asks it "is there work for me?"

On the coordinator's side, the first thing it does when it receives a job is to put together a work plan with the parameters we already know: with three mappers and two reducers, a first phase with M1, M2 and M3—each with its input—and a second one with R1 and R2.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-02/figure-1-anotada.svg' | relative_url }}" alt="Figure 1 of the paper: the execution overview">
  <figcaption>
    <span class="figura-label">Figure</span>
    the MapReduce execution overview, figure 1 of the paper: the user program forks the master and the workers, the master assigns them maps and reduces, the mappers read their splits and write to the local disk, and the reducers read from there and write the output
    <span class="figura-ref">whiteboard p. 10</span>
  </figcaption>
</figure>

With that plan in front of us we can answer something still pending: why you can't start the reducers before all the mappers have finished. A reducer has to aggregate all the occurrences of the same key: all the K1s that all the mappers emitted. If we launch it before M3 finishes, it's going to consider only the keys of the first two and lose those of the third. It's a general problem of MapReduce: you have to finish all the mappers to know all the keys that appeared.

It does have an advantage, though, because it simplifies the coordinator: it has to do two phases and nothing more. In the first, hand out the work of M1, M2 and M3; in the second, once those have finished, that of R1 and R2.

The mechanics of task assignment are straightforward. A worker asks if there's work, and the coordinator answers "yes, you're going to be number one," and it has to remember that worker 1 is doing that work. Then it needs some mechanism to see that the worker is making progress: that every so often it sends a signal that everything is fine. Those signals are called **heartbeats**, and what the worker communicates with each one is that it's still making progress on its task and shouldn't be considered crashed.

That's where the first piece of fault tolerance comes from. If the worker we assigned M1 to stops sending heartbeats—it failed, it ran out of memory—the coordinator can assign that M1 to another one, and the work keeps moving forward.

{: .nota }
> The paper's system solves both points the opposite way, and the choice above is a legitimate but different design decision. In §3.1 it says that **the master picks idle workers and assigns each one a task**: the initiative is the master's, which therefore does know its workers. And in §3.3 it says that **the master pings every worker periodically**, and that if no response is received it marks the worker as failed; in other words, the heartbeat goes from the coordinator to the worker. Both variants solve the same thing, and the argument for the one we adopted holds up: if the workers look for the coordinator, the list doesn't have to be kept anywhere. It's the difference between *pull* and *push*.

## Data locality: co-location with GFS

The main problem of this whole system, according to the paper, was the network: moving data.

There are two different parts there. One is the shuffle, where there's no alternative: it's unavoidable that many machines send information to many others. The other is the one where the mappers receive their input and the reducers emit their output, and that one could be optimized, because it doesn't need to travel.

What they did forces us to get ahead of ourselves with something from the Google File System, which we're going to study later on. MapReduce ran on nodes that had a worker but also a **chunk server**, which is a GFS concept: the servers of the two systems lived side by side on the same nodes. A chunk server uses the machine's local disks to store pieces of giant files, 64 MB each; GFS takes care of making all those pieces spread over many machines look like a single gigantic file. That number explains the thousand-mapper example in hindsight: a thousand 64 MB chunks make a 64 GB file, so the number of mappers isn't a number picked by hand but a consequence of how many pieces the input was split into.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-02/colocacion-worker-chunkserver.svg' | relative_url }}" alt="Two nodes with a worker and a chunk server, and the coordinator assigning them maps">
  <figcaption>
    <span class="figura-label">Figure</span>
    locality: each node has a MapReduce worker and a GFS chunk server, and the coordinator assigns each one the map whose chunk is already on its disk
    <span class="figura-ref">notes p. 5, fig. 2 / whiteboard p. 9</span>
  </figcaption>
</figure>

What they did was ingenious: have those chunks work directly as the mappers' inputs. When the coordinator has to assign work to a machine, instead of giving it any map it looks at which of the chunks the machine already has on its local disk some mapper needs, takes one of those and assigns it. That way, instead of going over the network to fetch it, reading the input is a local disk read.

This is *best effort*: the idea is to reduce as much as possible the need to go to another machine to fetch a chunk, not to guarantee that it's never needed.

{: .nota }
> §3.4, *Locality*, adds two clarifications that explain why this best effort hits the mark so often. The first: GFS stores **several copies of each block, typically three**, on different machines, so the coordinator doesn't have a single candidate where the chunk is local, it has three. The second: the best effort has **two levels**: if it can't schedule the task on a machine that holds a replica, it tries to schedule it *near* one—for example, on a machine on the same network switch. The result the paper reports is compelling: when running large operations on a significant fraction of the cluster, most input data is read locally and consumes no network bandwidth.

On the reducer's side the same thing is done: instead of writing the output to a remote chunk server, the local one is chosen, and that keeps the output from being scattered across the network. That's why the paper says it takes the inputs and outputs from the Google File System.

The shuffle, on the other hand, was left out of this optimization and is done with direct communication between nodes: GFS doesn't appear there, one worker talks to another and they exchange the files. The reason is that the benefit of storing those intermediate files in GFS was small, because they had to be sent over the network anyway.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-02/chunk-local-y-shuffle.svg' | relative_url }}" alt="The node with its 64 MB chunk and the shuffle arrow">
  <figcaption>
    <span class="figura-label">Figure</span>
    the shuffle outside GFS: the 64 MB chunk goes from the local disk to the worker as input, and the shuffle goes straight from one worker to the other
    <span class="figura-ref">whiteboard p. 9</span>
  </figcaption>
</figure>

This last optimization is one of the most interesting combinations we're going to see, and it's worth coming back to when we study the Google File System. What they did was combine the first two systems of the course—the compute one and the storage one—in such a way that each one solved the other's most expensive problem.

## Retries and determinism

And now, fault tolerance. MapReduce's is the simplest of all the ones we're going to see, and that's no accident but the consequence of a design decision that runs through the entire system.

The decision is this: everything is designed so that each unit of work—mappers and reducers—can be run more than once without compromising the result and without duplicates showing up. Let's look at the case of the mapper, which writes its files to its own disk: if that worker fails and another one takes that same map, it ends up writing the same thing. No anomalous residue is left behind: the same files are left, on another machine.

So what's the basic strategy? Retry the jobs that failed. That's the whole strategy, and therein lies its simplicity.

There is, mind you, an important requirement, and it shows up with a concrete scenario. A mapper generates a file and fails, another one retries that same job, and a reducer receives half of its files from one execution and the other half from the other. Those files have to be identical. How is that guaranteed? It isn't: whoever writes the program has to guarantee it. You have to be sure the mappers are deterministic: if a mapper is given an input and generates N intermediate files, those files always have to be the same.

It's a condition of the system, not a recommendation. Three concrete prohibitions follow from it: map and reduce can't generate random numbers, can't do input and output, and in general can't have state. If we run the mapper again, the result can't be different. It's very similar to idempotency.

The prohibition that's most uncomfortable is the one on input and output. Why can't the mapper do it? Its input is the input file, and there's no problem with that; what it can't do is ask a person for something at the console, or connect to the network to get the time. It can access external resources as long as that doesn't change the final result: if it accesses a file that can be modified, or a server that returns the time, the design is very likely wrong. Doing input and output isn't strictly prohibited: what's prohibited is doing it in a way that changes the result.

{: .nota }
> The paper is precise about this "not strictly prohibited." When map and reduce are deterministic, the distributed implementation produces **the same output as would have been produced by a non-faulting sequential execution** of the entire program: that's the strong guarantee, and it's the one that's lost when determinism is broken. When the operators are non-deterministic it provides **weaker but still reasonable** semantics: the output of one reduce task is equivalent to that of *some* sequential execution of the program, but the output of another task may correspond to a **different** execution. Each partition is individually coherent, and the whole may not correspond to any single run.

{: .nota }
> §3.3 adds an asymmetry worth making explicit. When a worker crashes, **the map tasks it had already completed are re-executed**, because their output was left on the local disk of the crashed machine; but **completed reduce tasks do not need to be re-executed**, because their output is stored in the global file system. The distinction between local disk and GFS that motivated co-location reappears here, determining what's lost and what isn't. The paper also gives the mechanism behind the coordinator using a single version of each mapper: when a task is executed first by worker A and then by B because A failed, **all workers executing reduce tasks are notified**, and any reduce that hasn't already read the data from A will read it from B. As a sign that the mechanism works in practice: network maintenance was making groups of 80 machines at a time unreachable for several minutes, and the master re-executed their work and kept making progress.

## Speculative execution and atomic renames

If whoever writes the program meets that condition, MapReduce will retry the jobs when they fail. And on top of that, what we'd been anticipating: retry them even when they don't fail.

The mechanics are the ones that came up with the heartbeats. If the coordinator sees that a map is slow and that everyone is waiting for it, then—even though nothing has failed—it can start the same job on another node and let them compete. The first one to finish, finishes; the second one's work is discarded, with no consequences.

What that waste buys becomes clear when you put numbers on the slow node. A disk degraded from 30 MB/s to 1 MB/s—one of the paper's two cases—multiplies by thirty how long a task takes: the one that takes a minute on a healthy machine takes half an hour there. And the phase doesn't end until the last task does, so that single degraded node holds up the entire job.

What keeps that from tainting the result is that the coordinator takes a single version of each mapper: it doesn't send a reducer the same file twice, one from each execution. The reducers end up working with the same files, whether they came from the first execution or from a retry.

On the reducer's side the mechanism is a different one. The output goes to the Google File System, which has a way of doing atomic writes: the reducer generates a temporary file there and, at the end, renames it. That's the final output.

If there are two replicas of reducer 1 working on the same thing, both write to GFS, but to different temporary files. One finishes and renames its own, which becomes the final output; the other will probably finish too and its file is going to overwrite the first one. But since reduce is deterministic, the content is the same as what was already there: the final result is exactly the same.

{: .nota }
> The paper calls this **backup tasks** (§3.6), with a somewhat different trigger from the one the lecture describes. It's not that the coordinator watches each task and reacts when it sees it's slow: it waits until the operation is **close to completion** and then schedules backup executions of all the in-progress tasks, marking each one as completed as soon as either the primary or the backup execution finishes. It's tuned so that the cost is no more than a few percent of resources, and what it buys is a lot: the sort it uses as a benchmark takes **44% longer** when the mechanism is disabled. The two straggler examples it gives are good ones: a bad disk whose frequent correctable errors slowed its read performance **from 30 MB/s to 1 MB/s**, and a bug in initialization code that caused processor caches to be disabled and made those machines **slower by over a factor of one hundred**.

## Coordinator failures

That leaves the case the scheme doesn't cover: what happens if the coordinator fails? Then everything fails and the MapReduce has to be started again. That was one of its weak points.

It can be mitigated, though not solved. The coordinator could save its state to disk instead of keeping it all in memory, because we were implicitly assuming the work plan and that administrative information were in memory: an array with all the jobs and who took each one. If that keeps getting persisted to a file, maybe something can be saved: if the coordinator fails, it's started again and perhaps it can pick up the work. But in general the system isn't very resilient to the master failing: by default you have to retry everything.

{: .nota }
> The paper describes the mitigation in the same terms and gives the reason they didn't implement it. It says it's easy to make the master write **periodic checkpoints** of its data structures, and that if it dies a new copy can be started from the last one. But it adds: given that there is only a **single** master, its failure is unlikely, and that's why the implementation at the time aborts the entire computation, leaving clients to check for that condition and retry if they want. In other words, the weak point is a conscious decision about an infrequent event, not an oversight.

And that's all. The system is relatively simple and doesn't include much more than this.
