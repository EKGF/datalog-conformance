---
title: The classic notation
nav_order: 4
permalink: /classic/
description: The Prolog-like way of writing Datalog in this suite, and what each text means in RDF.
---

# The classic notation

Textbooks write Datalog like Prolog. Many systems do too, each a little differently, and there is no standard. So this page says which form the
suite uses. It is small on purpose: a worker can translate it to the form of its own product.

```prolog
% Everybody who can be reached by road.
reaches(X, Y) :- road(X, Y).
reaches(X, Z) :- reaches(X, Y), road(Y, Z).
cut_off(X) :- town(X), not reaches(depot, X).
```

The media type is `application/x-datalog-classic`. It is not registered. The text is UTF-8.

## Terms

| Text | Meaning |
| --- | --- |
| `X`, `Name`, `_x` | A name with a capital or `_` at the start is a variable |
| `_` | A variable that is nowhere else. Each `_` is another one |
| `anna`, `cut_off` | Any other name is an IRI: the `base` of the document followed by the name |
| `<http://example.org/anna>` | An IRI |
| `12`, `1.5` | An `xsd:integer` and an `xsd:decimal` |
| `"text"` | A text. `\"`, `\\`, `\n`, `\r` and `\t` are possible in it |
| `"2026-12-28"^^<http://www.w3.org/2001/XMLSchema#date>` | A literal with a datatype |
| `true`, `false` | An `xsd:boolean` |

Names have only the letters `A` to `Z` and `a` to `z`, digits and `_`. `not` is no name.

## Rules

A rule is `conclusion :- part, part, part.` and a fact is `conclusion.` Each ends with a dot. There is one conclusion. A part is an atom, `not`
with an atom, or a [calculation](#calculations). A remark starts with `%` and goes to the end of the line.

## Facts

An atom is a predicate with its terms: `road(a, b)`. The predicate is a name or an IRI. Without terms there are no brackets: `alarm`.

The data and the expected facts of the suite are RDF. This is how atoms and RDF belong together:

| Atom | In RDF |
| --- | --- |
| `town(a)` | `a rdf:type town` |
| `road(a, b)` | `a road b` |
| `triple(S, P, O)` | Any triple of the default graph. So the predicate can be a variable |
| `quad(S, P, O, G)` | Any triple of the named graph `G` |
| `alarm`, `trip(a, b, bus)` | A blank node for the fact, with its predicate and its numbered places |

The last row in full, for `trip(a, b, bus)`:

```turtle
[] <urn:conformance:predicate> ex:trip ; rdf:_1 ex:a ; rdf:_2 ex:b ; rdf:_3 ex:bus .
```

`triple` always has three terms and `quad` four. They have no address of their own. A predicate with one or two terms and an entry in the table
above is the same thing: `road(a, b)` is `triple(a, road, b)`. An atom without a graph reads and writes only the default graph.

## Meaning

The new facts are those that follow by using the rules until nothing is new, and that are not in the data. Two terms are the same if they are
the same RDF term. So `1` and `1.0` are not the same in an atom.

## Not

`not p(X)` holds if `p(X)` is not a fact and does not follow. Each variable in it needs a value from another part.

## Layers

A rule with `not p(X)` waits until all facts of `p` are found. If a predicate waits for itself, directly or through others, there are no layers and the
program can't be used. That is the definition of the textbooks, which looks only at the names of predicates. The number of terms belongs to the
name: `p(X)` and `p(X, Y)` are two predicates.

The names for all triples and quads need a rule of their own:

| Atom | Counts as |
| --- | --- |
| `triple(S, road, O)` | `road` with two terms |
| `triple(S, rdf:type, town)` | `town` with one term |
| `triple(S, rdf:type, C)`, with a variable `C` | every predicate with one term |
| `triple(S, P, O)`, with a variable `P` | every predicate with one or two terms |
| `quad(S, P, O, G)` | the one predicate `quad`, whatever its terms are. It is apart from all others |

So a rule that concludes `quad(S, P, O, g1)` and has `not quad(S, P, O, g2)` waits for itself.

Some products accept more programs than this. The suite has no question about a program for which these definitions of layers disagree.

## Calculations

| Text | Meaning |
| --- | --- |
| `X = expression` | Gives `X` the value. If `X` has a value already, it compares |
| `=`, `!=` | Compares any two terms. Numbers are compared by value: here `1` and `1.0` are equal. A text, a number and an IRI are never equal |
| `<`, `<=`, `>`, `>=` | Compares two numbers |
| `+`, `-`, `*`, `( )` | Calculates with whole numbers, `*` before `+` and `-` |

A whole number is an `xsd:integer`. The result of `+`, `-` and `*` is one too, in its usual form: `3` or `-3`, and never `03` or `+3`. So a
calculated `3` is the same term as a `3` in the data. `X = Y` calculates nothing, and gives `X` the same term as `Y`.

`+`, `-` and `*` are not defined for numbers of other types, such as `1.5`. Products give them different types and forms. The suite never asks
it, and its small evaluator stops with an error. Comparing such numbers is defined, by value.

If a calculation or a comparison has no value, such as `"a" + 1` or `"a" < 5`, the rule gives nothing for that solution.

## Safe

Each variable of the conclusion, of a `not` and of a comparison needs a value from an atom, or from `X = expression`. The order of the parts says
nothing. If a variable has no value, the program can't be used.

## Equality

`owl:sameAs` is a predicate like any other, except in the questions for the profile `datalog-equality`. [Equality](../features/#equality) says what it means there.

## What is not there

Aggregates such as counting, because the systems that write Datalog this way do not agree on one form. Functions for texts, for the same reason.
