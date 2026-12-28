"""Reads the classic notation, which looks like Prolog. `docs/classic.md` defines it for these suites."""
from __future__ import annotations

import re

from .program import QUAD, TRIPLE, Atom, Bind, Call, Filter, Item, Not, Program, Rule, WholeNumbers
from .terms import Iri, Term, Variable
from .tokens import OPERATORS, CannotRead, Tokens

# The names of the two relations for facts of RDF, with their number of terms.
RELATIONS = {TRIPLE: 3, QUAD: 4}
COMPARISONS = ('=', '!=', '<', '<=', '>', '>=')


class Reader(Tokens):
    remarks = re.compile(r'%[^\n]*')
    operators, functions = (*OPERATORS[:-1], ('*',)), frozenset()
    calculation = WholeNumbers

    def __init__(self, text: str, base: str) -> None:
        super().__init__(text)
        self.base, self.unnamed = base, 0

    def program(self) -> Program:
        rules = []
        while self.next().kind != 'end':
            head = self.atom()
            if self.has('.'):
                rules.append(Rule((head,)))
            else:
                self.need(':-')
                rules.append(Rule((head,), tuple(self.many(self.literal, '.'))))
        return Program(tuple(rules), layers='names')

    def is_variable(self) -> bool:
        token = self.next()
        return token.kind == 'name' and (token.text[0].isupper() or token.text[0] == '_')

    def variable(self) -> Variable:
        name = self.take().text
        if name != '_':
            return Variable(name)
        self.unnamed += 1
        return Variable(f'_{self.unnamed}')

    def iri(self) -> Iri:
        """A name belongs to the address of the program."""
        if self.next().kind == 'name' and not self.is_variable() and self.next().text != 'not':
            return Iri(self.base + self.take().text)
        return super().iri()

    def term(self) -> Term:
        return self.variable() if self.is_variable() else super().term()

    def atom(self) -> Atom:
        name = self.next().text
        predicate = self.iri()
        terms = tuple(self.many(self.term, ')')) if self.has('(') else ()
        if name not in RELATIONS:
            return Atom.of(predicate, terms)
        if len(terms) != RELATIONS[name]:
            raise CannotRead(f'{name} has {RELATIONS[name]} terms')
        return Atom(name, terms)

    def literal(self) -> Item:
        if self.has('not'):
            return Not((self.atom(),))
        start = self.at
        if self.next().kind in ('name', 'iri') and not self.is_variable():
            atom = self.atom()
            if self.next().text in (',', '.'):
                return atom
            self.at = start
        left = self.expression(3)
        sign = self.take()
        if sign.kind != 'sign' or sign.text not in COMPARISONS:
            raise CannotRead(f'expected a comparison, but found {sign.text}')
        right = self.expression(3)
        if sign.text == '=' and isinstance(left, Variable):
            return Bind(left, right)
        return Filter(Call(sign.text, (left, right)))


def read(text: str, base: str) -> Program:
    return Reader(text, base).program()
