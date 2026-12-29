---
title: The cases
nav_order: 3
permalink: /cases/
description: What the suite datalog-cases asks, where its answers come from, and how they are checked.
---

# The cases

The suite `datalog-cases` has 66 small cases with 178 checks. This is a first version, not a complete test of Datalog.

| Name starts with | Cases | What it asks |
| --- | --- | --- |
| `rule-` | 5 | Do atoms match and join as they should? |
| `recursion-` | 2 | Do rules run until nothing is new? |
| `negation-` | 12 | NOT, and the layers that it needs |
| `aggregate-` | 10 | Count, sum, least and greatest for each group, and groups with an error or without a key |
| `built-in-` | 17 | Filters, numbers, moments, texts and languages, and calculations without a value |
| `graph-` | 3 | Named graphs |
| `n-ary-` | 3 | Facts with three terms, and the relation of all triples |
| `skolem-` | 3 | New nodes |
| `equality-` | 5 | `owl:sameAs`, with and without equality |
| `unsafe-` | 4 | Variables without a value |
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
its own conclusion, so there it fails. `negation-undeclared-variable` has two answers too, because the descriptions
say it differently. Its `why` says how.

The name of a check can end in `sparql-rl-suite-choice`. Then the draft of SPARQL RL doesn't ask for a failure, but this suite does.
[Rules that can't be used](../features/#rules-that-cant-be-used) says why.

## Where the answers come from

The answer never comes from a product. Each case has a `why` in `sources/datalog-cases`: how the facts are found by hand. `follows` names the sections
that say so, for each notation.

Some ideas for cases come from the tests of two products, `inference-engine` and `datalog-structural-model`, which are ours. `origin` names the
test. The answers were worked out again.

The choice of the cases never comes from a product either: **the text decides whether there is a case, never what a product can do.** If the
text settles an answer, a case belongs here, also if no product that we know passes it. A product that fails it can say so in its list of
known failures, with the reason. If the text leaves the answer open, there is no case, also if all products agree.

## Are they right?

`scripts/check_cases.py` finds each answer a second time, with the small evaluator in `scripts/small_datalog`. It tries every fact for every
pattern until nothing is new. It is slow, and short enough to read. It shares no code with any product.

It answers each question twice: for the rules as they are, and for the rules after reading and writing them.

The tests also try the opposite. They leave out each expected fact, and add a wrong one: the evaluator then has to disagree. And they compare
how it finds layers with another definition, for all 19,683 programs that three predicates can make with rules that have NOT or not.

## What is not asked

- What the documentation of RDFox leaves open. Which value has a count without a key if nothing matches? What does a rule do if BIND has
  no value? The documentation says it for queries only. In which order are the columns of the relation for named graphs?
- Whether a rule waits for itself if a variable is twice in a pattern, in RDFox's notation and the classic one. Can `NOT ex:link[?x, ?x]` be about
  the fact `a link b`? The documentation of RDFox can be read both ways: it writes the same mark for each variable, and it also compares patterns as
  logic does, where one variable has one value. SPARQL RL says that it is one value, so `negation-same-variable-twice` is asked there only.
- What two versions of XML Schema write differently. Is the text of a whole decimal `3` or `3.0`?
- Whether a text and a number are equal in SPARQL RL. SPARQL lets a product decide more there.
- Programs without an end, such as counting up forever. No time is long enough to be sure of the answer.
- The order in which facts are found, and how fast.
