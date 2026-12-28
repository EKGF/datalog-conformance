"""Calculates expressions, with the few functions that the cases need."""
from __future__ import annotations

import operator
from datetime import datetime
from decimal import Context, Decimal, DecimalException, DivisionByZero, Inexact, InvalidOperation

from .program import Call, Expression, Result, WholeNumbers
from .terms import XSD, Bindings, CannotCalculate, Iri, Literal, NotDefined, Term, Variable

OTHER_NUMBERS = {XSD + name for name in (
    'decimal', 'float', 'double', 'nonPositiveInteger', 'negativeInteger', 'long', 'int', 'short', 'byte', 'nonNegativeInteger',
    'positiveInteger', 'unsignedLong', 'unsignedInt', 'unsignedShort', 'unsignedByte')}
NUMBERS = {'+': operator.add, '-': operator.sub, '*': operator.mul}
# A division without an end is an error here, so no case can depend on the number of digits.
EXACT = Context(prec=30, traps=[Inexact, InvalidOperation, DivisionByZero])
ORDER = {'<': operator.lt, '<=': operator.le, '>': operator.gt, '>=': operator.ge}


def value_of(expression: Expression, bindings: Bindings) -> Term:
    match expression:
        case Variable():
            return bindings[expression]
        case Call('&&', arguments):
            return Literal.of(connected(arguments, bindings, decides=False))
        case Call('||', arguments):
            return Literal.of(connected(arguments, bindings, decides=True))
        case Call(name, arguments):
            terms = [value_of(argument, bindings) for argument in arguments]
            if isinstance(expression, WholeNumbers) and any(isinstance(term, Literal) and term.datatype in OTHER_NUMBERS for term in terms):
                raise NotDefined(f'{name} of {terms}')
            return apply(name, terms)
    return expression


def connected(arguments: tuple[Expression, ...], bindings: Bindings, *, decides: bool) -> bool:
    """`&&` and `||`: one false or one true decides, also if another argument has no value."""
    problem = None
    for argument in arguments:
        try:
            if is_true(argument, bindings) == decides:
                return decides
        except CannotCalculate as found:
            problem = found
    if problem:
        raise problem
    return not decides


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
    return isinstance(value, int | Decimal | float) and not isinstance(value, bool)


def is_equal(one: Term, other: Term) -> bool:
    if one == other:
        return True
    if isinstance(one, Literal) and isinstance(other, Literal):
        left, right = one.value(), other.value()
        # Python says that True == 1. Here they are two values.
        return left == right and isinstance(left, bool) == isinstance(right, bool)
    return False


def apply(name: str, terms: list[Term]) -> Term:
    match name, terms:
        case '=', (one, other):
            return Literal.of(is_equal(one, other))
        case '!=', (one, other):
            return Literal.of(not is_equal(one, other))
        case 'STR', (Iri(address),):
            return Literal(address)
        case 'LANG', (Literal(_, _, language),):
            return Literal(language or '')
        case 'STRLEN', (Literal(text, _, str()),):
            return Literal.of(len(text))
    values = [plain(term) for term in terms]
    numbers, texts = all(map(is_number, values)), all(isinstance(value, str) for value in values)
    moments = all(isinstance(value, datetime) for value in values)
    match name, values:
        case ('<' | '<=' | '>' | '>='), (one, other) if numbers or texts or moments:
            return Literal.of(ORDER[name](one, other))
        case ('+' | '-' | '*'), (int() as one, int() as other) if numbers:
            return Literal.of(NUMBERS[name](one, other))
        case ('+' | '-' | '*'), (one, other) if numbers and not isinstance(one, float) and not isinstance(other, float):
            return Literal.of(Decimal(NUMBERS[name](one, other)))
        case '/', (one, other) if numbers and not isinstance(one, float) and not isinstance(other, float):
            try:
                return Literal.of(EXACT.divide(Decimal(one), Decimal(other)))
            except DecimalException as problem:
                raise CannotCalculate(f'{one} / {other}') from problem
        case 'SUBSTR', (str() as text, int() as start, int() as length) if start > 0:
            return Literal.of(text[start - 1:start - 1 + length])
        case 'CONTAINS', (str() as text, str() as part):
            return Literal.of(part in text)
        case 'STRSTARTS', (str() as text, str() as part):
            return Literal.of(text.startswith(part))
        case 'langMatches', (str() as language, str() as wanted):
            return Literal.of(f'{language}-'.lower().startswith(f'{wanted}-'.lower()))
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
