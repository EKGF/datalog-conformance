"""Writes a program in each notation, always in the same plain way. So the worker can write rules again, and then run what it wrote."""
from __future__ import annotations

from .facts import text_of
from .program import QUAD, TRIPLE, Atom, Bind, Call, Filter, Fresh, Group, Item, Not, Program, Result, Rule, Skolem
from .terms import TYPE, Iri, Term, Variable

FUNCTIONS = {'CONCAT', 'STRLEN', 'UCASE', 'STR'}


class Writer:
    """What the notations share."""

    def term(self, term: Term) -> str:
        return f'?{term.name}' if isinstance(term, Variable) else text_of(term)

    def list(self, terms) -> str:
        return ', '.join(map(self.term, terms))

    def expression(self, value) -> str:
        match value:
            case Call(name, arguments) if name in FUNCTIONS:
                return f'{name}({", ".join(map(self.expression, arguments))})'
            case Call(name, (left, right)):
                return f'({self.expression(left)} {name} {self.expression(right)})'
        return self.term(value)

    def value(self, result: Result) -> str:
        argument = '*' if result.argument is None else self.expression(result.argument)
        return f'{result.function}({"DISTINCT " if result.is_distinct else ""}{argument})'

    def program(self, program: Program) -> str:
        return ''.join(self.rule(rule) + '\n' for rule in program.rules)

    def rule(self, rule: Rule) -> str:
        raise NotImplementedError


class Rdfox(Writer):
    def rule(self, rule: Rule) -> str:
        return f'{", ".join(map(self.item, rule.heads))} :- {", ".join(map(self.item, rule.body))} .'

    def item(self, item: Item) -> str:
        match item:
            case Atom('quad', (*triple, graph)):
                return f'[{self.list(triple)}] {self.term(graph)}'
            case Atom(_, terms):
                return f'[{self.list(terms)}]'
            case Filter(condition):
                return f'FILTER({self.expression(condition)})'
            case Bind(variable, value):
                return f'BIND({self.expression(value)} AS {self.term(variable)})'
            case Skolem(terms):
                return f'SKOLEM({self.list(terms)})'
            case Not(items, local):
                names = self.list(sorted(local, key=lambda name: name.name))
                return f'NOT {f"EXISTS {names} IN " if local else ""}({", ".join(map(self.item, items))})'
            case Group(items, keys, results):
                on = f' ON {" ".join(map(self.term, keys))}' if keys else ''
                binds = ''.join(f' BIND {self.value(result)} AS {self.term(result.variable)}' for result in results)
                return f'AGGREGATE({", ".join(map(self.item, items))}{on}{binds})'
        raise TypeError(f'not in this notation: {item}')


class Classic(Writer):
    def term(self, term: Term) -> str:
        return f'V{term.name}' if isinstance(term, Variable) else self.literal(term)

    @staticmethod
    def literal(term: Term) -> str:
        if isinstance(term, Iri):
            return text_of(term)
        text, _, datatype = text_of(term).partition('^^')
        return text.strip('"') if datatype.endswith('#integer>') else text_of(term)

    def rule(self, rule: Rule) -> str:
        head, = rule.heads
        return self.item(head) + (f' :- {", ".join(map(self.item, rule.body))}' if rule.body else '') + '.'

    def item(self, item: Item) -> str:
        match item:
            case Atom(relation, terms):
                name = relation if relation in (TRIPLE, QUAD) else f'<{relation}>'
                if relation == TRIPLE and isinstance(terms[1], Iri):
                    is_type = terms[1] == TYPE and isinstance(terms[2], Iri)
                    name, terms = (f'<{terms[2].value}>', terms[:1]) if is_type else (f'<{terms[1].value}>', (terms[0], terms[2]))
                return f'{name}({self.list(terms)})' if terms else name
            case Filter(Call(sign, (left, right))):
                return f'{self.expression(left)} {sign} {self.expression(right)}'
            case Bind(variable, value):
                return f'{self.term(variable)} = {self.expression(value)}'
            case Not((atom,)):
                return f'not {self.item(atom)}'
        raise TypeError(f'not in this notation: {item}')


class SparqlRl(Writer):
    def rule(self, rule: Rule) -> str:
        new = {item.variable: f'_:{item.variable.name}' for item in rule.body if isinstance(item, Fresh)}
        if not rule.body:
            return f'DATA {{ {self.triples(rule.heads)} }}'
        if len(new) > 1:
            raise TypeError('more than one new node')
        head = self.triples(rule.heads)
        if new:
            node, = new
            head = '[] ' + ' ; '.join(' '.join(map(self.term, atom.terms[1:])) for atom in rule.heads)
            if any(atom.terms[0] != node or node in atom.terms[1:] for atom in rule.heads):
                raise TypeError('a new node that is not the only subject')
        return f'RULE {{ {head} }} WHERE {{ {self.items(rule.body)} }}'

    def triples(self, atoms) -> str:
        return ' '.join(f'{" ".join(map(self.term, atom.terms))} .' for atom in atoms)

    def items(self, items) -> str:
        return ' '.join(self.item(item) for item in items if not isinstance(item, Fresh))

    def item(self, item: Item) -> str:
        match item:
            case Atom():
                return self.triples([item])
            case Filter(condition):
                return f'FILTER({self.expression(condition)})'
            case Bind(variable, value):
                return f'SET({self.term(variable)} := {self.expression(value)})'
            case Not(items):
                return f'NOT {{ {self.items(items)} }}'
            case Group(items, keys, results):
                by = f'BY {" ".join(map(self.term, keys))} ' if keys else ''
                values = ', '.join(f'{self.term(result.variable)} := {self.value(result)}' for result in results)
                return f'GROUP {by}{{ {self.items(items)} }} [ {values} ]'
        raise TypeError(f'not in this notation: {item}')
