"""Cuts a text into tokens, and reads terms and expressions, which look the same in most notations."""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from .program import Call, Expression
from .terms import XSD, Iri, Literal, Term, Variable

TOKENS = re.compile(r'''
    (?P<iri> <[^<>"{}|^`\\\s]*> )
  | (?P<string> "(?:[^"\\\n]|\\["\\nrt])*" )
  | (?P<number> [0-9]+(?:\.[0-9]+)? )
  | (?P<variable> [?][A-Za-z_][A-Za-z0-9_]* )
  | (?P<prefixed> [A-Za-z][A-Za-z0-9]*:[A-Za-z0-9_][A-Za-z0-9_-]* | :[A-Za-z0-9_][A-Za-z0-9_-]* | [A-Za-z]*:(?=\s*<) )
  | (?P<name> [A-Za-z_][A-Za-z0-9_]* )
  | (?P<sign> :- | := | \^\^ | && | \|\| | != | <= | >= | [][(){}.,;*+/<>=!-] )
  | (?P<space> \s+ )
''', re.VERBOSE)
ESCAPES = {'\\"': '"', '\\\\': '\\', '\\n': '\n', '\\r': '\r', '\\t': '\t'}
# From weak to strong.
OPERATORS = (('||',), ('&&',), ('=', '!=', '<', '<=', '>', '>='), ('+', '-'), ('*', '/'))
FUNCTIONS = {'CONCAT', 'STRLEN', 'UCASE', 'STR', 'SUBSTR', 'CONTAINS', 'STRSTARTS', 'LANG', 'langMatches'}


class CannotRead(Exception):
    """The text does not follow the notation."""


@dataclass(frozen=True)
class Token:
    kind: str
    text: str


class Tokens:
    """The tokens of a text, from left to right."""

    # Text to leave out before cutting, such as remarks.
    remarks: re.Pattern[str] | None = None
    operators, functions = OPERATORS, FUNCTIONS
    calculation: type[Call] = Call

    def __init__(self, text: str) -> None:
        self.prefixes: dict[str, str] = {}
        self.tokens: list[Token] = []
        at = 0
        while at < len(text):
            found = TOKENS.match(text, at) or (self.remarks and self.remarks.match(text, at))
            if not found:
                raise CannotRead(f'unexpected text: {text[at:at + 20]!r}')
            at = found.end()
            if found.lastgroup not in ('space', None):
                self.tokens.append(Token(found.lastgroup, found.group()))
        self.at = 0

    def next(self) -> Token:
        return self.tokens[self.at] if self.at < len(self.tokens) else Token('end', 'the end')

    def take(self) -> Token:
        token = self.next()
        self.at += 1
        return token

    def has(self, *texts: str) -> bool:
        """Takes these tokens if they come next."""
        ahead = self.tokens[self.at:self.at + len(texts)]
        is_there = tuple(token.text for token in ahead) == texts and all(token.kind != 'string' for token in ahead)
        self.at += len(texts) if is_there else 0
        return is_there

    def need(self, *texts: str) -> None:
        if not self.has(*texts):
            raise CannotRead(f'expected {" ".join(texts)}, but found {self.next().text}')

    def many(self, read: Callable, end: str, between: str = ',') -> list:
        """One or more, with something between them, up to the end."""
        found = [read()]
        while self.has(between):
            found.append(read())
        self.need(end)
        return found

    def iri(self) -> Iri:
        token = self.take()
        match token.kind:
            case 'iri':
                return Iri(token.text[1:-1])
            case 'prefixed':
                prefix, name = token.text.split(':')
                if prefix in self.prefixes:
                    return Iri(self.prefixes[prefix] + name)
        raise CannotRead(f'expected an IRI, but found {token.text}')

    def variable(self) -> Variable:
        token = self.take()
        if token.kind != 'variable':
            raise CannotRead(f'expected a variable, but found {token.text}')
        return Variable(token.text[1:])

    def term(self) -> Term:
        match self.next().kind:
            case 'variable':
                return self.variable()
            case 'string':
                text = re.sub(r'\\.', lambda found: ESCAPES[found.group()], self.take().text[1:-1])
                return Literal(text, self.iri().value) if self.has('^^') else Literal(text)
            case 'number':
                text = self.take().text
                return Literal(text, XSD + ('decimal' if '.' in text else 'integer'))
        for word in ('true', 'false'):
            if self.has(word):
                return Literal(word, XSD + 'boolean')
        return self.iri()

    def expression(self, level: int = 0) -> Expression:
        if level == len(self.operators):
            return self.operand()
        left = self.expression(level + 1)
        while self.next().kind == 'sign' and self.next().text in self.operators[level]:
            left = self.calculation(self.take().text, (left, self.expression(level + 1)))
        return left

    def operand(self) -> Expression:
        if self.has('('):
            inside = self.expression()
            self.need(')')
            return inside
        if self.next().kind == 'name' and self.next().text in self.functions:
            name = self.take().text
            self.need('(')
            return Call(name, tuple(self.many(self.expression, ')')))
        return self.term()

