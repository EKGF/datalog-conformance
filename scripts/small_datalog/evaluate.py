"""Finds everything that follows, by trying every fact for every pattern again and again."""
from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from .layers import layers
from .order import check, ordered
from .program import QUAD, TRIPLE, Atom, Bind, EqualityConflict, Filter, Fresh, Group, Item, Not, Program, Rule, Skolem
from .terms import SAME_AS, Bindings, CannotCalculate, New, Term, Variable
from .values import is_equal, is_true, result_of, value_of

# No case needs more. A program without an end stops here.
MOST_FACTS = 400
A, B, C, D, P = map(Variable, ('=a', '=b', '=c', '=d', '=p'))


@dataclass(frozen=True)
class Outcome:
    """The new facts. If the program was stopped, more could follow."""
    facts: frozenset[Atom]
    is_complete: bool


def with_equality(program: Program) -> Program:
    """What owl:sameAs means, written as rules: turn it round, chain it, and copy each fact."""
    if program.has_negation_or_groups():
        raise EqualityConflict('NOT and aggregates do not go together with equality')
    same = Atom(TRIPLE, (A, SAME_AS, B))
    extra = [Rule((Atom(TRIPLE, (B, SAME_AS, A)),), (same,)),
             *(Rule((Atom(TRIPLE, copy),), (same, Atom(TRIPLE, given)))
               for given, copy in (((A, P, D), (B, P, D)), ((C, A, D), (C, B, D)), ((C, P, A), (C, P, B))))]
    return Program((*program.rules, *extra), program.is_ordered, program.layers)


class Evaluation:
    def __init__(self, program: Program, data: Iterable[Atom]) -> None:
        check(program)
        self.program, self.given = program, frozenset(data)
        self.facts = set(self.given)

    def run(self) -> Outcome:
        numbers = layers(self.program)
        for number in sorted(set(numbers)):
            here = [rule for rule, layer in zip(self.program.rules, numbers) if layer == number]
            for rule in here:
                if rule.is_once:
                    self.facts |= self.conclusions(rule)
            before = -1
            while before != len(self.facts):
                before = len(self.facts)
                for rule in here:
                    if not rule.is_once:
                        self.facts |= self.conclusions(rule)
                if len(self.facts) > MOST_FACTS:
                    return Outcome(frozenset(self.facts - self.given), False)
        return Outcome(frozenset(self.facts - self.given), True)

    def conclusions(self, rule: Rule) -> set[Atom]:
        return {Atom(head.relation, tuple(value_of(term, solution) for term in head.terms))
                for solution in self.solutions(rule.body, {}) for head in rule.heads}

    def solutions(self, items: Iterable[Item], start: Bindings) -> list[Bindings]:
        """Each different way to give the variables a value for which all items hold."""
        found = [start]
        for item in ordered(items, frozenset(start), self.program.is_ordered):
            found = [longer for solution in found for longer in self.extended(item, solution)]
        return [dict(items) for items in dict.fromkeys(tuple(sorted(solution.items(), key=lambda pair: pair[0].name)) for solution in found)]

    def extended(self, item: Item, solution: Bindings) -> Iterator[Bindings]:
        try:
            yield from self.steps(item, solution)
        except CannotCalculate:
            # Something without a value is not true.
            return

    def steps(self, item: Item, solution: Bindings) -> Iterator[Bindings]:
        match item:
            case Atom(relation, terms):
                for fact in self.facts:
                    if fact.relation == relation and (longer := matched(terms, fact.terms, solution)) is not None:
                        yield longer
            case Filter(condition):
                if is_true(condition, solution):
                    yield solution
            case Bind(variable, expression):
                value = value_of(expression, solution)
                if variable not in solution or is_equal(solution[variable], value):
                    yield {variable: value} | solution
            case Fresh(variable, rule):
                parts = tuple(solution[name] for name in sorted(solution, key=lambda name: name.name))
                yield solution | {variable: New((rule, variable.name, *parts))}
            case Skolem((*parts, node)):
                yield from self.nodes(tuple(parts), node, solution)
            case Not(inner, local):
                outside = {name: value for name, value in solution.items() if name not in local}
                if not self.solutions(inner, outside):
                    yield solution
            case Group():
                yield from self.groups(item, solution)

    def nodes(self, parts: tuple[Term, ...], node: Term, solution: Bindings) -> Iterator[Bindings]:
        """Makes the node of these parts, or finds the parts of a node that is known."""
        if all(not isinstance(part, Variable) or part in solution for part in parts):
            made = New(tuple(value_of(part, solution) for part in parts))
            found = matched((node,), (made,), solution)
        else:
            known = value_of(node, solution)
            found = matched(parts, known.parts, solution) if isinstance(known, New) else None
        if found is not None:
            yield found

    def groups(self, group: Group, solution: Bindings) -> Iterator[Bindings]:
        visible = {key: solution[key] for key in group.keys if key in solution}
        members: dict[tuple, list[Bindings]] = {} if group.keys else {(): []}
        for inner in self.solutions(group.items, visible):
            members.setdefault(tuple(inner[key] for key in group.keys), []).append(inner)
        for values, inner in members.items():
            try:
                results = {result.variable: result_of(result, inner) for result in group.results}
            except CannotCalculate:
                continue
            yield solution | dict(zip(group.keys, values)) | results


def matched(pattern: tuple[Term, ...], terms: tuple[Term, ...], solution: Bindings) -> Bindings | None:
    """The solution with the values that make the pattern these terms."""
    if len(pattern) != len(terms):
        return None
    longer = dict(solution)
    for wanted, term in zip(pattern, terms):
        if (longer.setdefault(wanted, term) if isinstance(wanted, Variable) else wanted) != term:
            return None
    return longer


def run(program: Program, data: Iterable[Atom], has_equality: bool = False) -> Outcome:
    """The facts that the program adds to the data."""
    return Evaluation(with_equality(program) if has_equality else program, data).run()


__all__ = ['QUAD', 'TRIPLE', 'Outcome', 'run']
