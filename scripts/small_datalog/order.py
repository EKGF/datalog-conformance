"""In which order can the body of a rule be evaluated? If there is none, the rule is unsafe."""
from __future__ import annotations

from collections.abc import Iterable

from .program import Atom, Bind, Filter, Fresh, Group, Item, Not, Program, Rule, Skolem, Unsafe, variables
from .terms import Variable

Names = frozenset[Variable]


def is_ready(item: Item, has: Names) -> bool:
    """Whether everything that the item needs has a value."""
    match item:
        case Filter(condition):
            return has.issuperset(variables(condition))
        case Bind(_, value):
            return has.issuperset(variables(value))
        case Skolem(terms):
            return has.issuperset(variables(terms[:-1])) or has.issuperset(variables(terms[-1:]))
        case Not(items, local):
            return has.issuperset(names(items) - local)
    return True


def names(items: Iterable[Item]) -> Names:
    """All variables that are named in these items, also in a NOT or a group in them."""
    found: set[Variable] = set()
    for item in items:
        match item:
            case Atom(_, terms) | Skolem(terms):
                found.update(variables(terms))
            case Filter(condition):
                found.update(variables(condition))
            case Bind(variable, value):
                found.update((variable, *variables(value)))
            case Fresh(variable):
                found.add(variable)
            case Not(inner):
                found |= names(inner)
            case Group(inner, _, results):
                found |= names(inner) | {result.variable for result in results}
    return frozenset(found)


def gives(item: Item) -> Names:
    """The variables that have a value after the item."""
    match item:
        case Filter() | Not():
            return frozenset()
        case Bind(variable) | Fresh(variable):
            return frozenset({variable})
        case Group(_, keys, results):
            return frozenset(keys) | {result.variable for result in results}
    return names([item])


def ordered(items: Iterable[Item], has: Names, keeps_order: bool) -> list[Item]:
    """The items, each after what it needs. Items inside a NOT or a group are checked, and ordered later."""
    waiting, done = list(items), []
    while waiting:
        ready = [item for item in (waiting[:1] if keeps_order else waiting) if is_ready(item, has)]
        if not ready:
            raise Unsafe(f'no value for a variable of {waiting[0]}')
        item = ready[0]
        waiting.remove(item)
        match item:
            case Not(inner):
                ordered(inner, has, keeps_order)
                if not has.union(*map(gives, inner)) >= item.local:
                    raise Unsafe(f'a local variable has no value in {item}')
            case Group(inner, keys, results):
                visible = has & frozenset(keys)
                ordered(inner, visible, keeps_order)
                inside = visible.union(*map(gives, inner))
                used = {name for result in results for name in variables(result.argument)}
                if not inside >= {*keys, *used}:
                    raise Unsafe(f'a key or an argument has no value in {item}')
        done.append(item)
        has |= gives(item)
    return done


def check(program: Program) -> None:
    for rule in program.rules:
        check_rule(rule, program.is_ordered)


def check_rule(rule: Rule, keeps_order: bool) -> None:
    has = frozenset().union(*map(gives, ordered(rule.body, frozenset(), keeps_order)))
    needed = {name for atom in rule.heads for name in variables(atom.terms)}
    if lost := needed - has:
        raise Unsafe(f'no value for {", ".join(sorted(name.name for name in lost))} in the head')
