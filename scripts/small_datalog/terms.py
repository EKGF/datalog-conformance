"""Terms: IRIs, literals, blank nodes, new nodes and variables."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

RDF = 'http://www.w3.org/1999/02/22-rdf-syntax-ns#'
XSD = 'http://www.w3.org/2001/XMLSchema#'


@dataclass(frozen=True)
class Iri:
    value: str


@dataclass(frozen=True)
class Blank:
    """A blank node of the data."""
    label: str


@dataclass(frozen=True)
class New:
    """A blank node that rules made. The same parts give the same node."""
    parts: tuple


@dataclass(frozen=True)
class Literal:
    text: str
    datatype: str = XSD + 'string'
    language: str | None = None

    def value(self) -> int | Decimal | float | bool | str | datetime:
        """The value of the few datatypes that the cases calculate with."""
        match self.datatype.removeprefix(XSD):
            case 'integer':
                return int(self.text)
            case 'decimal':
                return Decimal(self.text)
            case 'double':
                return float(self.text)
            case 'dateTime' if self.text.endswith('Z') or self.text[-6:-5] in {'+', '-'}:
                return datetime.fromisoformat(self.text)
            case 'boolean' if self.text in ('true', 'false'):
                return self.text == 'true'
            case 'string':
                return self.text
        raise CannotCalculate(f'no value for {self}')

    @classmethod
    def of(cls, value: int | Decimal | bool | str) -> Literal:
        match value:
            case bool():
                return cls(str(value).lower(), XSD + 'boolean')
            case int():
                return cls(str(value), XSD + 'integer')
            case Decimal() if value != value.to_integral_value():
                # The two versions of XML Schema write whole decimals differently, so no case has one as a result.
                return cls(f'{value.normalize():f}', XSD + 'decimal')
            case str():
                return cls(value)
        raise CannotCalculate(f'no way to write {value!r}')


@dataclass(frozen=True)
class Variable:
    name: str


class NotDefined(Exception):
    """The notation does not say what this is. So no answer can be right, and the evaluator stops."""


class CannotCalculate(Exception):
    """An expression has no value."""


Term = Iri | Blank | New | Literal | Variable
Bindings = dict[Variable, Term]
TYPE = Iri(RDF + 'type')
SAME_AS = Iri('http://www.w3.org/2002/07/owl#sameAs')
