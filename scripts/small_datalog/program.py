"""Rules, without the notation that they were written in."""
from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field

from .terms import TYPE, Iri, Literal, Term, Variable

# The names of the two relations for facts of RDF. A graph is the fourth term.
TRIPLE, QUAD = 'triple', 'quad'


class CannotBeUsed(Exception):
    """The rules can be read, but have no result."""


class Unsafe(CannotBeUsed):
    """A variable has no value where one is needed."""


class NoLayers(CannotBeUsed):
    """A rule has to wait for its own conclusion."""


class EqualityConflict(CannotBeUsed):
    """NOT or an aggregate together with equality."""


@dataclass(frozen=True)
class Call:
    """An operator or function with its arguments."""
    name: str
    arguments: tuple[Expression, ...]


class WholeNumbers(Call):
    """An operator that is defined only for whole numbers, as in the classic notation."""


Expression = Call | Term


def variables(value) -> Iterator[Variable]:
    """The variables of a term, an expression, or a list of them."""
    match value:
        case Variable():
            yield value
        case Call():
            yield from variables(value.arguments)
        case tuple():
            for part in value:
                yield from variables(part)


@dataclass(frozen=True)
class Atom:
    """A relation with its terms: a fact, or a pattern for facts."""
    relation: str
    terms: tuple[Term, ...]

    @classmethod
    def of(cls, predicate: Iri, terms: tuple[Term, ...]) -> Atom:
        """p(a) is the triple `a rdf:type p`, and p(a, b) is the triple `a p b`. Anything else is a relation of its own."""
        match terms:
            case (one,):
                return cls(TRIPLE, (one, TYPE, predicate))
            case (first, second):
                return cls(TRIPLE, (first, predicate, second))
        return cls(predicate.value, terms)


@dataclass(frozen=True)
class Filter:
    condition: Expression


@dataclass(frozen=True)
class Bind:
    """Gives a variable a value. If it has one, `=` compares."""
    variable: Variable
    value: Expression


@dataclass(frozen=True)
class Skolem:
    """The last term is the new node that belongs to the others."""
    terms: tuple[Term, ...]


@dataclass(frozen=True)
class Fresh:
    """A new node for each solution of one rule."""
    variable: Variable
    rule: int


@dataclass(frozen=True)
class Not:
    """No solution for the items. The local variables stand for anything; the others need a value from outside."""
    items: tuple[Item, ...]
    local: frozenset[Variable] = frozenset()


@dataclass(frozen=True)
class Result:
    """A value that is calculated for a group. No argument is `*`."""
    function: str
    is_distinct: bool
    argument: Expression | None
    variable: Variable


@dataclass(frozen=True)
class Group:
    items: tuple[Item, ...]
    keys: tuple[Variable, ...]
    results: tuple[Result, ...]


Item = Atom | Filter | Bind | Skolem | Fresh | Not | Group


@dataclass(frozen=True)
class Rule:
    heads: tuple[Atom, ...]
    body: tuple[Item, ...] = ()
    # SPARQL RL: runs once, after everything that it reads.
    is_once: bool = False

    def reads(self) -> Iterator[tuple[Atom, bool]]:
        """Each pattern of the body, and whether the rule has to wait until its facts are complete."""
        for item in self.body:
            match item:
                case Atom():
                    yield item, self.is_once
                case Not() | Group():
                    yield from ((atom, True) for atom in item.items if isinstance(atom, Atom))


@dataclass(frozen=True)
class Program:
    rules: tuple[Rule, ...]
    # SPARQL RL: a variable has its value from something before it. Otherwise the order says nothing.
    is_ordered: bool = False
    # How the layers are found; see layers.py.
    layers: str = field(default='rules', compare=False)

    def has_negation_or_groups(self) -> bool:
        return any(isinstance(item, Not | Group) for rule in self.rules for item in rule.body)


TRUE = Literal.of(True)
