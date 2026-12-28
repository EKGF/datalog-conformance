"""Puts rules in layers, so that everything that a NOT or an aggregate reads is complete before it is read.

The ways of writing rules look at this with different eyes:

- `names`: a rule waits for every rule about the same predicate. That is the definition of the textbooks.
- `rules`: a rule waits for another one if a pattern in its body can match a head of the other. SPARQL 1.2 RL, 4.3 and 4.4.
- `patterns`: the same, but on a graph of patterns instead of rules, as the documentation of RDFox explains in "Restrictions on Rule
  Sets". Two patterns that can match the same fact are linked, whichever rule they are in. What a variable means that is twice in a
  pattern is open there. Here it is ANY twice, and no case depends on it.
"""
from __future__ import annotations

from itertools import count

from .program import TRIPLE, Atom, NoLayers, Program, variables
from .terms import TYPE, Term, Variable


def can_match(one: Atom, other: Atom) -> bool:
    """Whether some fact is an instance of both patterns. Their variables are never the same ones."""
    if (one.relation, len(one.terms)) != (other.relation, len(other.terms)):
        return False
    values: dict[tuple[int, Variable], object] = {}

    def end(side: int, term: Term):
        place = (side, term) if isinstance(term, Variable) else term
        while place in values:
            place = values[place]
        return place

    for left, right in zip(one.terms, other.terms):
        left, right = end(0, left), end(1, right)
        if left != right:
            if isinstance(left, tuple):
                values[left] = right
            elif isinstance(right, tuple):
                values[right] = left
            else:
                return False
    return True


def without_values(atom: Atom) -> Atom:
    """Only the predicate of a pattern, for the definition of the textbooks."""
    free = [Variable(str(place)) for place in range(len(atom.terms))]
    if atom.relation == TRIPLE:
        free[1] = atom.terms[1]
        if atom.terms[1] == TYPE:
            free[2] = atom.terms[2]
    return Atom(atom.relation, tuple(free))


def layers(program: Program) -> list[int]:
    """The layer of each rule, the lowest that is possible."""
    if program.layers == 'patterns':
        PatternGraph(program).check()
    view = without_values if program.layers == 'names' else lambda atom: atom
    edges = {(reader, writer, waits)
             for reader, rule in enumerate(program.rules) for pattern, waits in rule.reads()
             for writer, other in enumerate(program.rules) for head in other.heads if can_match(view(pattern), view(head))}
    found = [0] * len(program.rules)
    for _ in range(len(program.rules) + 1):
        before = list(found)
        for reader, writer, waits in edges:
            found[reader] = max(found[reader], found[writer] + waits)
        if found == before:
            return found
    raise NoLayers('a rule has to wait for its own conclusion')


class PatternGraph:
    """The patterns of all rules, with ANY for each variable, and what can lead to what."""

    def __init__(self, program: Program) -> None:
        self.plain: set[tuple[Atom, Atom]] = set()
        self.special: set[tuple[Atom, Atom]] = set()
        for rule in program.rules:
            for pattern, waits in rule.reads():
                for head in rule.heads:
                    (self.special if waits else self.plain).add((self.any(pattern), self.any(head)))
        self.patterns = {self.any(atom) for rule in program.rules for atom in (*rule.heads, *(read for read, _ in rule.reads()))}
        self.plain |= {(one, other) for one in self.patterns for other in self.patterns if can_match(one, other)}

    @staticmethod
    def any(atom: Atom) -> Atom:
        """Each variable becomes one of its own. So a variable that is there twice says nothing here."""
        numbers = count()
        return Atom(atom.relation, tuple(Variable(f'any-{next(numbers)}') if any(variables(term)) else term for term in atom.terms))

    def reached(self, start: Atom) -> set[Atom]:
        found, todo = {start}, [start]
        while todo:
            here = todo.pop()
            for one, other in self.plain | self.special:
                if one == here and other not in found:
                    found.add(other)
                    todo.append(other)
        return found

    def check(self) -> None:
        for pattern, head in self.special:
            if pattern in self.reached(head):
                raise NoLayers('a circle of patterns goes through a NOT or an aggregate')
