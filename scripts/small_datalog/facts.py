"""Facts as N-Quads, and whether two sets of facts are the same apart from the labels of blank nodes.

A relation that is not a triple has a node of its own for each fact, as `docs/classic.md` says:

    _:f <urn:conformance:predicate> <http://example.org/route> ; rdf:_1 <first> ; rdf:_2 <second> ; rdf:_3 <third> .
"""
from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable

from .program import QUAD, TRIPLE, Atom
from .terms import RDF, XSD, Blank, Iri, Literal, New, Term

PREDICATE = Iri('urn:conformance:predicate')
TERM = re.compile(r'\s*(?:<([^>]*)>|_:([A-Za-z0-9]+)|"((?:[^"\\]|\\.)*)"(?:\^\^<([^>]*)>|@([A-Za-z0-9-]+))?)')
ESCAPES = {'"': '\\"', '\\': '\\\\', '\n': '\\n', '\r': '\\r', '\t': '\\t'}
UNESCAPED = {code: sign for sign, code in ESCAPES.items()}


def terms_of(line: str) -> tuple[Term, ...]:
    found, at = [], 0
    while match := TERM.match(line, at):
        address, label, text, datatype, language = match.groups()
        if address is not None:
            found.append(Iri(address))
        elif label is not None:
            found.append(Blank(label))
        else:
            text = re.sub(r'\\.', lambda code: UNESCAPED[code.group()], text)
            found.append(Literal(text, RDF + 'langString' if language else datatype or XSD + 'string', language))
        at = match.end()
    if line[at:].strip() != '.' or len(found) not in (3, 4):
        raise ValueError(f'not a fact: {line}')
    return tuple(found)


def read(text: str, has_relations: bool = False) -> frozenset[Atom]:
    """The facts of a file. With relations, a node for a fact becomes that fact."""
    lines = [line for line in text.split('\n') if line.strip() and not line.startswith('#')]
    facts = [Atom(TRIPLE if len(terms) == 3 else QUAD, terms) for terms in map(terms_of, lines)]
    nodes: dict[Term, dict[Term, Term]] = defaultdict(dict)
    if has_relations:
        named = {fact.terms[0] for fact in facts if fact.terms[1] == PREDICATE}
        for fact in facts:
            if fact.terms[0] in named:
                nodes[fact.terms[0]][fact.terms[1]] = fact.terms[2]
        facts = [fact for fact in facts if fact.terms[0] not in named]
    return frozenset([*facts, *map(relation, nodes.values())])


def relation(parts: dict[Term, Term]) -> Atom:
    places = [Iri(f'{RDF}_{number}') for number in range(1, len(parts))]
    if parts.keys() != {PREDICATE, *places}:
        raise ValueError(f'the places of a fact have to be 1, 2 and so on: {parts}')
    return Atom(parts[PREDICATE].value, tuple(parts[place] for place in places))


def text_of(term: Term) -> str:
    match term:
        case Iri(address):
            return f'<{address}>'
        case Blank(label):
            return f'_:{label}'
        case Literal(text, datatype, language):
            quoted = '"' + ''.join(ESCAPES.get(sign, sign) for sign in text) + '"'
            if language:
                return f'{quoted}@{language}'
            return quoted if datatype == XSD + 'string' else f'{quoted}^^<{datatype}>'
    raise TypeError(f'no text for {term}')


def write(facts: Iterable[Atom]) -> str:
    """N-Quads. New nodes get labels that the data does not have."""
    facts = list(facts)
    lines, labels = [], {}

    def named(term: Term) -> Term:
        return Blank(f'new{labels.setdefault(term, len(labels))}') if isinstance(term, New) else term
    for number, fact in enumerate(facts):
        statements = [fact.terms]
        if fact.relation not in (TRIPLE, QUAD):
            node = Blank(f'fact{number}')
            statements = [(node, PREDICATE, Iri(fact.relation)),
                          *((node, Iri(f'{RDF}_{place}'), term) for place, term in enumerate(fact.terms, 1))]
        lines += [' '.join(text_of(named(term)) for term in terms) + ' .' for terms in statements]
    return ''.join(sorted(line + '\n' for line in lines))


def is_same(one: Iterable[Atom], other: Iterable[Atom]) -> bool:
    """Whether one mapping of blank nodes makes the first set the second. It tries them all."""
    left, right = sorted(set(one), key=blanks), set(other)
    if len(left) != len(right):
        return False

    def fits(at: int, names: dict[Term, Term], free: set[Atom]) -> bool:
        if at == len(left):
            return True
        for fact in free:
            longer = paired(left[at], fact, names)
            if longer is not None and fits(at + 1, longer, free - {fact}):
                return True
        return False
    return fits(0, {}, right)


def blanks(fact: Atom) -> int:
    return sum(isinstance(term, Blank | New) for term in fact.terms)


def paired(one: Atom, other: Atom, names: dict[Term, Term]) -> dict[Term, Term] | None:
    if (one.relation, len(one.terms)) != (other.relation, len(other.terms)):
        return None
    longer = dict(names)
    for left, right in zip(one.terms, other.terms):
        if isinstance(left, Blank | New) and isinstance(right, Blank | New):
            if left not in longer and right in longer.values() or longer.setdefault(left, right) != right:
                return None
        elif left != right:
            return None
    return longer
