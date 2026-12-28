"""The notations that the evaluator reads and writes, by their media type."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from . import classic, rdfox, sparql_rl
from .program import Program
from .write import Classic, Rdfox, SparqlRl, Writer

CLASSIC = 'application/x-datalog-classic'
RDFOX = 'application/x.datalog'
SPARQL_RL = 'application/sparql-rl'


@dataclass(frozen=True)
class Notation:
    read: Callable[[str, str], Program]
    writer: Writer
    # Predicates with any number of terms.
    has_relations: bool = False

    def again(self, text: str, base: str) -> Program:
        """Read, write, and read what was written."""
        return self.read(self.writer.program(self.read(text, base)), base)


NOTATIONS = {
    CLASSIC: Notation(classic.read, Classic(), has_relations=True),
    RDFOX: Notation(lambda text, base: rdfox.read(text), Rdfox()),
    SPARQL_RL: Notation(lambda text, base: sparql_rl.read(text), SparqlRl()),
}
