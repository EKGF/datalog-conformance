"""Calculates expressions, with the few functions that the cases need."""
from __future__ import annotations

import operator
from decimal import Decimal

from .program import Call, Expression, Result
from .terms import Bindings, CannotCalculate, Iri, Literal, Term, Variable

NUMBERS = {'+': operator.add, '-': operator.sub, '*': operator.mul}
ORDER = {'<': operator.lt, '<=': operator.le, '>': operator.gt, '>=': operator.ge}


def value_of(expression: Expression, bindings: Bindings) -> Term:
    match expression:
        case Variable():
            return bindings[expression]
        case Call('&&', arguments):
            return Literal.of(all(is_true(argument, bindings) for argument in arguments))
        case Call('||', arguments):
            return Literal.of(any(is_true(argument, bindings) for argument in arguments))
        case Call(name, arguments):
            return apply(name, [value_of(argument, bindings) for argument in arguments])
    return expression


def is_true(expression: Expression, bindings: Bindings) -> bool:
    found = value_of(expression, bindings)
    if isinstance(found, Literal) and isinstance(found.value(), bool):
        return found.value()
    raise CannotCalculate(f'{found} is not true and not false')


def plain(term: Term):
    if isinstance(term, Literal):
        return term.value()
    raise CannotCalculate(f'{term} has no value to calculate with')


def is_number(value) -> bool:
    return isinstance(value, int | Decimal) and not isinstance(value, bool)


def is_equal(one: Term, other: Term) -> bool:
    if one == other:
        return True
    if isinstance(one, Literal) and isinstance(other, Literal):
        left, right = one.value(), other.value()
        if is_number(left) and is_number(right) or type(left) is type(right):
            return left == right
        raise CannotCalculate(f'{one} and {other} have different types')
    return False


def apply(name: str, terms: list[Term]) -> Term:
    match name, terms:
        case '=', (one, other):
            return Literal.of(is_equal(one, other))
        case '!=', (one, other):
            return Literal.of(not is_equal(one, other))
        case 'STR', (Iri(address),):
            return Literal(address)
    values = [plain(term) for term in terms]
    numbers, texts = all(map(is_number, values)), all(isinstance(value, str) for value in values)
    match name, values:
        case ('<' | '<=' | '>' | '>='), (one, other) if numbers or texts:
            return Literal.of(ORDER[name](one, other))
        case ('+' | '-' | '*'), (int() as one, int() as other) if numbers:
            return Literal.of(NUMBERS[name](one, other))
        case 'CONCAT', _ if texts:
            return Literal.of(''.join(values))
        case 'STRLEN', (str() as text,):
            return Literal.of(len(text))
        case 'UCASE', (str() as text,):
            return Literal.of(text.upper())
    raise CannotCalculate(f'{name} of {terms}')


def result_of(result: Result, group: list[Bindings]) -> Term:
    """The value for a group. Each different solution counts, also if the argument has the same value."""
    if result.argument is None:
        return Literal.of(len(group))
    terms = [value_of(result.argument, solution) for solution in group]
    if result.is_distinct:
        terms = list(dict.fromkeys(terms))
    match result.function:
        case 'COUNT':
            return Literal.of(len(terms))
        case 'SUM':
            found = Literal.of(0)
            for term in terms:
                found = apply('+', [found, term])
            return found
        case 'MIN' | 'MAX' if terms and all(is_number(plain(term)) for term in terms):
            return (min if result.function == 'MIN' else max)(terms, key=plain)
    raise CannotCalculate(f'{result.function} of {terms}')
