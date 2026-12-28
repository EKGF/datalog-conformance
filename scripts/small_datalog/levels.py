"""Which level of Datalog does a program need? The names are those of https://ekgf.org/conformance-profiles/."""
from __future__ import annotations

from enum import IntEnum

from .layers import can_match, layers, without_values
from .order import check
from .program import CannotBeUsed, Group, Not, Program


class Level(IntEnum):
    """From small to large."""
    NONRECURSIVE = 1
    POSITIVE = 2
    STRATIFIED = 3
    AGGREGATES = 4

    @classmethod
    def of(cls, profile: str) -> Level:
        return {'datalog-nonrecursive': cls.NONRECURSIVE, 'datalog-positive': cls.POSITIVE, 'datalog-stratified': cls.STRATIFIED,
                'datalog-stratified-aggregates': cls.AGGREGATES}[profile]


def level(program: Program) -> Level | None:
    """The smallest level with this program, or none if it is unsafe or has no layers."""
    try:
        check(program)
        layers(program)
    except CannotBeUsed:
        return None
    items = [item for rule in program.rules for item in rule.body]
    if any(isinstance(item, Group) for item in items):
        return Level.AGGREGATES
    if any(isinstance(item, Not) for item in items):
        return Level.STRATIFIED
    return Level.POSITIVE if is_recursive(program) else Level.NONRECURSIVE


def is_recursive(program: Program) -> bool:
    """Whether a rule can use its own conclusion, directly or through others."""
    view = without_values if program.layers == 'names' else lambda atom: atom
    after = {place: {other for other, writer in enumerate(program.rules)
                     if any(can_match(view(read), view(head)) for read, _ in rule.reads() for head in writer.heads)}
             for place, rule in enumerate(program.rules)}
    for start in after:
        found, todo = set(), list(after[start])
        while todo:
            place = todo.pop()
            if place == start:
                return True
            if place not in found:
                found.add(place)
                todo += after[place]
    return False
