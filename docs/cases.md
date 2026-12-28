---
title: The cases
nav_order: 3
permalink: /cases/
description: What the suite datalog-cases asks, where its answers come from, and how they are checked.
---

# The cases

The suite `datalog-cases` has 40 small cases with 124 checks. This is a first version, not a complete test of Datalog.

| Name starts with | Cases | What it asks |
| --- | --- | --- |
| `rule-` | 5 | Do atoms match and join as they should? |
| `recursion-` | 2 | Do rules run until nothing is new? |
| `negation-` | 6 | NOT, and the layers that it needs |
| `aggregate-` | 4 | Count, sum, least and greatest for each group |
| `built-in-` | 4 | Filters, whole numbers and texts |
| `graph-` | 3 | Named graphs |
| `n-ary-` | 3 | Facts with three terms, and the relation of all triples |
| `skolem-` | 3 | New nodes |
| `equality-` | 5 | `owl:sameAs`, with and without equality |
| `unsafe-` | 3 | Variables without a value |
| `text-` | 2 | Texts that are right or wrong |

## One case

A case is a few files:

```text
cases/recursion-path/data.nq
cases/recursion-path/rules-rdfox.dlog
cases/recursion-path/rules-classic.dl
cases/recursion-path/rules-sparql-rl.srl
cases/recursion-path/facts.nq
```

It has a check for each notation: `recursion-path/rdfox`, `recursion-path/classic` and `recursion-path/sparql-rl`. All three expect the facts of
`facts.nq`: exactly the new ones, and none that was in the data.

A notation is left out if it can't say this, or if its description leaves the answer open. `why` in the source of the case says so. One case has two right
answers: a rule that counts up to 4 from its own conclusions works in two notations. In SPARQL RL a rule with a calculation can't read
its own conclusion, so there it fails.

## Where the answers come from

The answer never comes from a product. Each case has a `why` in `sources/datalog-cases`: how the facts are found by hand. `follows` names the sections
that say so, for each notation.

Some ideas for cases come from the tests of two products, `inference-engine` and `datalog-structural-model`, which are ours. `origin` names the
test. The answers were worked out again.

## Are they right?

`scripts/check_cases.py` finds each answer a second time, with the small evaluator in `scripts/small_datalog`. It tries every fact for every
pattern until nothing is new. It is slow, and short enough to read. It shares no code with any product.

It answers each question twice: for the rules as they are, and for the rules after reading and writing them.

The tests also try the opposite. They leave out each expected fact, and add a wrong one: the evaluator then has to disagree. And they compare
how it finds layers with another definition, for all 19,683 programs that three predicates can make with rules that have NOT or not.

## What is not asked

- What the documentation of RDFox leaves open. Which value has a count without a key if nothing matches? What does a rule do if a calculation has
  no value? In which order are the columns of the relation for named graphs?
- Programs without an end, such as counting up forever. No time is long enough to be sure of the answer.
- The order in which facts are found, and how fast.
