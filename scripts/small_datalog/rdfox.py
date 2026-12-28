"""Reads rules as the public documentation of RDFox 7.7 describes them: "The Rule Language of RDFox".

Only the parts that the cases need. It is written from the documentation, and was never compared with the product.
"""
from __future__ import annotations

from .order import names as names_in
from .program import QUAD, TRIPLE, Atom, Bind, Call, Filter, Group, Item, Not, Program, Result, Rule, Skolem
from .terms import Variable
from .tokens import CannotRead, Tokens

AGGREGATES = ('COUNT', 'SUM', 'MIN', 'MAX')


class Reader(Tokens):
    def program(self) -> Program:
        rules = []
        while self.next().kind != 'end':
            # Each conclusion becomes a rule of its own, because each has a layer of its own. The meaning is the same.
            rule = self.rule()
            rules += [Rule((head,), rule.body) for head in rule.heads]
        return Program(tuple(rules), layers='patterns')

    def rule(self) -> Rule:
        self.scopes = 0
        heads = [self.fact_atom()]
        while self.has(','):
            heads.append(self.fact_atom())
        if len(heads) == 1 and self.has('.'):
            return Rule((heads[0],))
        self.need(':-')
        return Rule(tuple(heads), () if self.has('.') else tuple(self.many(self.formula, '.')))

    def fact_atom(self) -> Atom:
        """An atom for the default graph, or for the graph whose name follows."""
        if self.has('['):
            terms = tuple(self.many(self.term, ']'))
            if len(terms) != 3:
                raise CannotRead('a triple has three terms')
        else:
            predicate = self.iri()
            self.need('[')
            given = tuple(self.many(self.term, ']'))
            if len(given) > 2:
                raise CannotRead('only one or two terms go with a class or a property')
            terms = Atom.of(predicate, given).terms
        if self.next().kind in ('iri', 'prefixed', 'variable'):
            return Atom(QUAD, (*terms, self.term()))
        return Atom(TRIPLE, terms)

    def formula(self) -> Item:
        if self.has('NOT'):
            return self.negation()
        if self.has('AGGREGATE', '('):
            return self.aggregate()
        return self.atom()

    def atom(self) -> Item:
        if self.has('FILTER', '('):
            condition = self.expression()
            self.need(')')
            return Filter(condition)
        if self.has('BIND', '('):
            value = self.expression()
            self.need('AS')
            variable = self.variable()
            self.need(')')
            return Bind(variable, value)
        if self.has('SKOLEM', '('):
            return Skolem(tuple(self.many(self.term, ')')))
        if self.has('DefaultTriples', '('):
            return Atom(TRIPLE, tuple(self.many(self.term, ')')))
        return self.fact_atom()

    def atoms(self) -> tuple[Item, ...]:
        return tuple(self.many(self.atom, ')')) if self.has('(') else (self.atom(),)

    def negation(self) -> Not:
        local = []
        if self.has('EXISTS') or self.has('EXIST'):
            local = self.many(self.variable, 'IN')
        return Not(*self.apart(self.atoms(), local))

    def apart(self, items: tuple[Item, ...], local) -> tuple[tuple[Item, ...], frozenset[Variable]]:
        """Gives local variables a name of their own, because the same name outside is another variable."""
        self.scopes += 1
        names = {name: Variable(f'{name.name}_{self.scopes}') for name in local}
        return tuple(renamed(item, names) for item in items), frozenset(names.values())

    def aggregate(self) -> Group:
        items = [self.atom()]
        while self.has(','):
            items.append(self.atom())
        keys, results = [], []
        if self.has('ON'):
            keys.append(self.variable())
            while self.next().kind == 'variable':
                keys.append(self.variable())
        while self.has('BIND'):
            results.append(self.result())
        self.need(')')
        inside = names_in(items)
        if not inside >= set(keys):
            raise CannotRead('a group variable has to appear in the atoms')
        names = {name: Variable(f'{name.name}_{self.scopes + 1}') for name in inside - set(keys)}
        apart, _ = self.apart(tuple(items), names)
        return Group(apart, tuple(keys), tuple(
            Result(one.function, one.is_distinct, replaced(one.argument, names), one.variable) for one in results))

    def result(self) -> Result:
        function = self.take().text
        if function not in AGGREGATES:
            raise CannotRead(f'no aggregate: {function}')
        self.need('(')
        is_distinct = self.has('DISTINCT')
        argument = None if function == 'COUNT' and self.has('*') else self.expression()
        self.need(')', 'AS')
        return Result(function, is_distinct, argument, self.variable())


def replaced(value, names: dict[Variable, Variable]):
    """A term, an expression or a list of them with other variables."""
    match value:
        case Variable():
            return names.get(value, value)
        case Call(name, arguments):
            return Call(name, replaced(arguments, names))
        case tuple():
            return tuple(replaced(part, names) for part in value)
    return value


def renamed(item: Item, names: dict[Variable, Variable]) -> Item:
    """An atom, a filter or a calculation with other variables."""
    match item:
        case Atom(relation, terms):
            return Atom(relation, replaced(terms, names))
        case Filter(condition):
            return Filter(replaced(condition, names))
        case Bind(variable, value):
            return Bind(replaced(variable, names), replaced(value, names))
        case Skolem(terms):
            return Skolem(replaced(terms, names))
    raise TypeError(f'not inside a NOT or an aggregate: {item}')


def read(text: str) -> Program:
    return Reader(text).program()

