---
title: What a product can have
nav_order: 2
permalink: /features/
description: The levels and extras of the suite, how a product says which it has, and what happens with rules that can't be used.
---

# What a product can have

Each check names the profiles that it belongs to. You select the profiles that your product claims, and see a table for each.

## Notations

| Profile | Media type |
| --- | --- |
| `compat-rdfox-7.7-datalog` | `application/x.datalog` |
| `datalog-classic-syntax` | `application/x-datalog-classic` |
| `sparql12-rl` | `application/sparql-rl` |

A product also says which media types it reads. If you select a level, you get its checks in all notations. Those that your product doesn't read
are counted as *unsupported*, not as failed.

## Levels

Each level has everything of the one before it.

| Profile | What it adds |
| --- | --- |
| `datalog-nonrecursive` | Rules without a circle |
| `datalog-positive` | Recursion |
| `datalog-stratified` | NOT, in layers |
| `datalog-stratified-aggregates` | Counting and adding up, in layers |

A check is in the lowest level that has its rules, and in all levels after that.

## Extras

An extra goes with any level. A check that needs one is in no level: a product without calculations can still have all of positive Datalog.

| Profile | What it is |
| --- | --- |
| `datalog-built-ins` | Filters and calculated values |
| `datalog-named-graphs` | Atoms that read or write a named graph |
| `datalog-n-ary` | Predicates with any number of terms |
| `datalog-skolem-terms` | New nodes, made from other terms |
| `datalog-equality` | `owl:sameAs` is real equality |

The names come from the [list of profiles](https://ekgf.org/conformance-profiles/), which says more about each of them.

## Equality

Without this extra, `owl:sameAs` is a predicate like any other. The case `equality-is-off` asks that.

With it, `a owl:sameAs b` means that a and b are one thing. So it holds in both directions, it can be chained, and each fact about a is also a fact
about b, in every place of the triple. This is part of what [OWL 2 RL](https://www.w3.org/TR/owl2-profiles/#Reasoning_in_OWL_2_RL_and_RDF_Graphs_using_Rules)
says in its table about equality.

A product usually has an option for it, and the question has to say that it is on. So these checks are only in the profile `datalog-equality`, and in
no other one: when the profile of a question is `datalog-equality`, turn it on. SPARQL RL and the classic notation don't define equality themselves.
The suite adds it, with the meaning above.

These questions ask whether some facts follow, and not for all new facts. Products write equal terms in different ways: some give
every fact for each name, and some only for one of them. Is `a owl:sameAs a` a fact? That is not asked either.

## Rules that can't be used

| What is wrong | The question | The right answer |
| --- | --- | --- |
| The text is not in the notation | `refuse` | refused |
| A variable has no value where one is needed. This is called *unsafe* | `derive-fails` | failure |
| A rule waits for its own conclusion, so there are no layers | `derive-fails`, and `not-member` of the level | failure, and not a member |

Say *failure* only if your product decided that these rules can't be used. A crash, an endless loop or an internal error never passes.

Some products find an unsafe rule while they read the text, and refuse it there. The worker must still answer `failure`: only that passes `derive-fails`.
`refused` is an answer to the question whether a text is in the notation, and here it is. An `error` with `syntax` says that your product can't read
a text that is right. If your product has one exception for both, look at its message or its code. If that says nothing either, answer `unsupported`: a
worker that calls every syntax error a failure would also pass when the product can't read the notation at all.

### SPARQL RL: our own choice

The draft of SPARQL RL says that rules must be *well-formed* and have layers, and it defines results only for such rules. It does not say that
a product must report an error. This suite does ask for a clear *failure*. That is our choice, and not a rule of the draft. The reason: if a product says nothing, its answer
looks like a right one, and nobody sees that the facts have no meaning.

The names of these eight checks end in `sparql-rl-suite-choice`, so a report shows them. A product that fails them can still do all that the draft
asks for.

### Which rules have layers?

In which layer a rule belongs is not the same question everywhere. A door without `state shut` gets `state open`: does that rule wait for itself? The
textbooks look at the predicate `state` and say yes. RDFox and SPARQL RL look at the whole pattern and say no. So the case
`negation-by-value` is asked in those two notations, and not in the classic one.

There are other definitions, which give an answer even without layers. The names for them are *well-founded* and *stable models*. This
suite asks nothing about them. A product that has one of these can leave out the checks for `datalog-stratified` that fail on purpose.

## Does a written rule mean the same?

If your product can write rules, run the suite twice. In the second run your worker reads the rules, writes them, and answers for the text that
it wrote. Each question about facts then also asks whether nothing was lost. `scripts/small_worker.py --again` does that.
