---
title: Datalog conformance
nav_order: 1
permalink: /
description: A conformance suite for products that read Datalog rules over RDF, asked in several ways of writing rules.
---

# Datalog conformance

"If there is a road from a to b, and b reaches c, then a reaches c." Datalog is the usual name for rules of that sort. There is no standard for it.
Each system has its own way of writing rules, and small differences in what they mean.

This suite asks two things about a product:

- **Language**: does it accept a text that is right, and refuse one that is wrong?
- **Logic**: which new facts follow from the rules and the data?

One case has its data and its expected facts once. The rules are there in up to three notations. So products that write rules in another way are
judged by the same answer.

| Notation | Example |
| --- | --- |
| That of RDFox 7.7, as its public documentation describes it | `ex:reaches[?x, ?z] :- ex:reaches[?x, ?y], ex:road[?y, ?z] .` |
| [The classic notation](classic.md), like Prolog | `reaches(X, Z) :- reaches(X, Y), road(Y, Z).` |
| SPARQL 1.2 RL, a draft of the W3C | `RULE { ?x ex:reaches ?z } WHERE { ?x ex:reaches ?y . ?y ex:road ?z }` |

- [What a product can have](features.md): levels, extras, and how you say what your product has.
- [The cases](cases.md): what they ask, and where the answers come from.
- [The classic notation](classic.md): all of it on one page.

The runner and the judge are [conformance-core](https://ekgf.org/conformance-core/). A product in Rust implements one trait. A product in any other language
is a process that answers questions; `scripts/small_worker.py` is an example.

RDFox is a product of Oxford Semantic Technologies. This suite is not made, checked or approved by them. The checks in its notation were written from
the documentation, and were not compared with the product.
