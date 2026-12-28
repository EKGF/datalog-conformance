"""Reads rules in SPARQL 1.2 RL, from the draft of 22 December 2026. Only the parts that the cases need."""
from __future__ import annotations

import re
from dataclasses import replace

from .order import gives, names
from .program import TRIPLE, Atom, Bind, Filter, Fresh, Group, Item, Not, Program, Result, Rule, Unsafe, variables
from .terms import TYPE, Term, Variable
from .tokens import CannotRead, Tokens

AGGREGATES = ('COUNT', 'SUM', 'MIN', 'MAX')
Names = frozenset[Variable]
NONE: Names = frozenset()


class Reader(Tokens):
    remarks = re.compile(r'#[^\n]*')

    def program(self) -> Program:
        rules, self.fresh = [], []
        while self.has('PREFIX'):
            prefix, address = self.take(), self.take()
            if prefix.kind != 'prefixed' or not prefix.text.endswith(':') or address.kind != 'iri':
                raise CannotRead('expected a prefix and its IRI')
            self.prefixes[prefix.text[:-1]] = address.text[1:-1]
        while self.next().kind != 'end':
            if self.has('DATA'):
                rules += [Rule((fact,)) for fact in self.triples()]
            else:
                rules.append(self.rule(len(rules)))
        return Program(tuple(rules), is_ordered=True)

    def rule(self, number: int) -> Rule:
        self.need('RULE')
        self.fresh = []
        heads = tuple(self.triples())
        new = [Fresh(variable, number) for variable in self.fresh]
        self.need('WHERE')
        body = scoped(self.elements())
        is_once = bool(new) or any(isinstance(item, Bind | Group) for item in body)
        return Rule(heads, (*body, *new), is_once)

    def triples(self) -> list[Atom]:
        self.need('{')
        found = []
        while not self.has('}'):
            found += self.block()
            if not self.has('.') and self.next().text != '}':
                raise CannotRead(f'expected a dot, but found {self.next().text}')
        return found

    def block(self) -> list[Atom]:
        """One subject with everything that is said about it."""
        found, subject = [], self.node()
        while True:
            predicate = TYPE if self.has('a') else self.term()
            found.append(Atom(TRIPLE, (subject, predicate, self.node())))
            while self.has(','):
                found.append(Atom(TRIPLE, (subject, predicate, self.node())))
            if not self.has(';'):
                return found

    def node(self) -> Term:
        if self.has('[', ']'):
            self.fresh.append(Variable(f'new{len(self.fresh)}'))
            return self.fresh[-1]
        return self.term()

    def elements(self) -> list[Item]:
        self.need('{')
        found: list[Item] = []
        while not self.has('}'):
            if self.has('.'):
                continue
            found += self.element()
        return found

    def element(self) -> list[Item]:
        if self.has('FILTER', '('):
            condition = self.expression()
            self.need(')')
            return [Filter(condition)]
        if self.has('SET', '('):
            variable = self.variable()
            self.need(':=')
            value = self.expression()
            self.need(')')
            return [Bind(variable, value)]
        if self.has('NOT'):
            return [Not(tuple(self.elements()))]
        if self.has('GROUP'):
            keys = []
            if self.has('BY'):
                keys.append(self.variable())
                while self.next().kind == 'variable':
                    keys.append(self.variable())
            items = tuple(self.elements())
            self.need('[')
            return [Group(items, tuple(keys), tuple(self.many(self.result, ']')))]
        return self.block()

    def result(self) -> Result:
        variable = self.variable()
        self.need(':=')
        function = self.take().text
        if function not in AGGREGATES:
            raise CannotRead(f'no aggregate: {function}')
        self.need('(')
        is_distinct = self.has('DISTINCT')
        argument = None if function == 'COUNT' and self.has('*') else self.expression()
        self.need(')')
        return Result(function, is_distinct, argument, variable)


def scoped(items: list[Item], has: Names = NONE, used: Names = NONE) -> list[Item]:
    """Section 4.2: a NOT and a group have variables of their own, whose names can't be used again.

    `has` are the variables with a value, and `used` those that were named without one.
    """
    found = []
    for item in items:
        match item:
            case Atom(_, terms) if used & set(variables(terms)):
                raise Unsafe('a variable of an earlier NOT or group is used again')
            case Bind(variable) if variable in has | used:
                raise Unsafe(f'?{variable.name} has a value or was used already')
            case Not(inner):
                inner = tuple(scoped(list(inner), has, used))
                item = Not(inner, names(inner) - has)
            case Group(inner, keys, results):
                visible = has & frozenset(keys)
                item = replace(item, items=tuple(scoped(list(inner), visible, used | has - set(keys))))
                if (has | used | names(inner)) & {result.variable for result in results}:
                    raise Unsafe('the result of a group needs a new name')
        found.append(item)
        has |= gives(item)
        used = (used | names([item])) - has
    return found


def read(text: str) -> Program:
    return Reader(text).program()
