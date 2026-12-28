"""The small evaluator as a product, so that conformance-core asks it all questions and judges its answers.

    conformance run --suite suites/datalog-cases --profile datalog-classic-syntax -- python3 -B scripts/small_worker.py

It is also an example of a worker: a process that answers questions, one line of JSON for each. The page "The protocol for products in
other languages" of conformance-core has the rules. Standard library only.

With `--again` it reads the rules, writes them, and answers for what it wrote. Do that with your product too, if it writes rules: then
each question about facts also asks whether the written rules mean the same.
"""
from __future__ import annotations

import json
import os
import sys

from small_datalog import facts
from small_datalog.evaluate import run
from small_datalog.levels import Level, level
from small_datalog.notations import NOTATIONS, Notation
from small_datalog.program import CannotBeUsed, Program
from small_datalog.tokens import CannotRead

HELLO = {
    'protocol': 1, 'product': 'small-datalog', 'version': '1.0.0', 'tasks': ['derivation', 'entailment', 'reading', 'membership'],
    'semantics': [], 'media_types': ['application/n-quads', 'application/n-triples', *NOTATIONS],
}


def text_of(document: dict) -> str:
    with open(document['path'], encoding='utf-8') as file:
        return file.read()


def rules_of(document: dict) -> tuple[Notation, Program]:
    notation = NOTATIONS[document['media_type']]
    read = notation.again if '--again' in sys.argv[1:] else notation.read
    return notation, read(text_of(document), document['base'])


def result(question: dict, program: Program, given: frozenset) -> dict:
    """Runs the rules, and writes the new facts. With an entailment, the given ones too: there they are in the rules."""
    try:
        found = run(program, given, has_equality=question['profile'] == 'datalog-equality')
    except CannotBeUsed as problem:
        return {'answer': 'failure', 'reason': str(problem)}
    if not found.is_complete:
        return {'answer': 'error', 'error': 'limit', 'reason': 'too many facts'}
    with open(question['facts'], 'w', encoding='utf-8', newline='\n') as file:
        file.write(facts.write(found.facts))
    return {'answer': 'facts', 'contradiction': False}


def answer(question: dict) -> dict:
    match question['task']:
        case 'derivation':
            notation, program = rules_of(question['rules'])
            return result(question, program, facts.read(text_of(question['data']), notation.has_relations))
        case 'entailment':
            return result(question, rules_of(question['premise'])[1], frozenset())
        case 'reading':
            document, = question['documents']
            try:
                rules_of(document)
            except CannotRead:
                return {'answer': 'refused'}
            return {'answer': 'accepted'}
        case 'membership':
            wanted = Level.of(question['member_of'])
            found = [level(rules_of(document)[1]) for document in question['documents']]
            is_member = all(one is not None and one <= wanted for one in found)
            return {'answer': 'member' if is_member else 'not-member'}
    return {'answer': 'unsupported', 'reason': 'it only knows rules'}


def main() -> None:
    channel = os.fdopen(os.dup(1), 'w', encoding='utf-8', newline='\n')
    os.dup2(2, 1)
    print(json.dumps(HELLO), file=channel, flush=True)
    for line in sys.stdin:
        question = json.loads(line)
        try:
            reply = answer(question)
        except Exception as problem:  # Only the exceptions above mean that rules can't be used.
            reply = {'answer': 'error', 'error': 'internal', 'reason': repr(problem)}
        print(json.dumps({'id': question['id'], **reply}), file=channel, flush=True)


if __name__ == '__main__':
    main()
