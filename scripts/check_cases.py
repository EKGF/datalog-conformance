"""Are the answers in the suite datalog-cases right? Find each one again with the small evaluator in small_datalog. Standard library only.

    python3 -B scripts/check_cases.py

Each question is answered twice: with the rules as they are, and with the rules after reading them and writing them again.
"""
from __future__ import annotations

import json
import sys

from small_datalog import facts
from small_datalog.evaluate import Outcome, run
from small_datalog.levels import Level, level
from small_datalog.notations import NOTATIONS, Notation
from small_datalog.program import CannotBeUsed, Program
from small_datalog.tokens import CannotRead
from suite_files import SUITES

FOLDER = SUITES / 'datalog-cases'
EQUALITY = 'datalog-equality'


class Question:
    """One check, with its documents."""

    def __init__(self, check: dict, documents: dict[str, dict]) -> None:
        self.check, self.documents = check, documents
        self.has_equality = EQUALITY in check['profiles']

    def text(self, field: str) -> str:
        return (FOLDER / self.documents[self.check[field]]['path']).read_text(encoding='utf-8')

    def rules(self, name: str) -> tuple[Notation, str, str]:
        document = self.documents[name]
        return NOTATIONS[document['media_type']], (FOLDER / document['path']).read_text(encoding='utf-8'), document['base']

    def outcome(self, program: Program, data: str, notation: Notation) -> Outcome | None:
        try:
            return run(program, facts.read(data, notation.has_relations), self.has_equality)
        except CannotBeUsed:
            return None

    def is_right(self) -> bool:
        kind = self.check['kind']
        document, = self.check.get('documents', [self.check.get('rules') or self.check.get('premise') or self.check.get('document')])
        notation, text, base = self.rules(document)
        try:
            first = notation.read(text, base)
        except CannotRead:
            return kind == 'refuse'
        return kind != 'refuse' and all(self.holds(program, notation) for program in (first, notation.again(text, base)))

    def holds(self, program: Program, notation: Notation) -> bool:
        kind = self.check['kind']
        match kind:
            case 'read':
                return True
            case 'member' | 'not-member':
                found = level(program)
                return (found is not None and found <= Level.of(self.check['profile'])) == (kind == 'member')
            case 'derive-fails':
                return self.outcome(program, self.text('data'), notation) is None
            case 'derive':
                found = self.outcome(program, self.text('data'), notation)
                return found is not None and found.is_complete and facts.is_same(
                    facts.read(facts.write(found.facts)), facts.read(self.text('facts')))
            case 'entails' | 'not-entails':
                found = self.outcome(program, '', notation)
                return found is not None and found.is_complete and (facts.read(self.text('goal')) <= found.facts) == (kind == 'entails')
        raise ValueError(f'no such question: {kind}')


def questions() -> list[Question]:
    cases = json.loads((FOLDER / 'index.json').read_text(encoding='utf-8'))['cases']
    return [Question(check, {document['name']: document for document in case['documents']}) for case in cases for check in case['checks']]


def main() -> int:
    found = questions()
    wrong = [question.check['id'] for question in found if not question.is_right()]
    print('\n'.join(f'another answer: {check}' for check in wrong) or f'{len(found)} checks: the same answers')
    return 1 if wrong or not found else 0


if __name__ == '__main__':
    sys.exit(main())
