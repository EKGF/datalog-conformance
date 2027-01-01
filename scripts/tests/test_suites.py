"""The suite is whole. `cargo test` checks the format itself, with conformance-core."""
import hashlib
import json
import re
import sys
import tomllib
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))

import check_cases
from small_datalog import facts
from suite_files import SUITES

FOLDER = SUITES / 'datalog-cases'
ENDS = ['profiles', 'semantics', 'recognized_datatypes', 'errata', 'corrected']
GOAL = ['premise', 'premise_alternatives', 'goal', 'goal_alternatives']
FIELDS = {'derive': ['data', 'rules', 'facts'], 'derive-fails': ['data', 'rules'], 'entails': GOAL, 'not-entails': GOAL,
          'read': ['document'], 'refuse': ['document'], 'member': ['documents', 'profile'], 'not-member': ['documents', 'profile']}


class Suite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = json.loads((FOLDER / 'index.json').read_text(encoding='utf-8'))
        cls.sources = {case['id']: case for path in (ROOT / 'sources/datalog-cases').glob('*.toml')
                       for case in tomllib.loads(path.read_text(encoding='utf-8'))['case']}
        cls.checks = [check for case in cls.index['cases'] for check in case['checks']]

    def test_the_numbers(self):
        self.assertEqual((len(self.index['cases']), len(self.checks)), (67, 180))

    def test_every_file_is_named_and_has_its_checksum(self):
        named = {document['path']: document['sha256'] for case in self.index['cases'] for document in case['documents']}
        there = {path.relative_to(FOLDER).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                 for path in FOLDER.rglob('*') if path.is_file()}
        there.pop('index.json')
        self.assertEqual(there, named)

    def test_the_checks_have_their_fields(self):
        for check in self.checks:
            self.assertEqual(list(check), ['id', 'kind', *FIELDS[check['kind']], *ENDS])
            self.assertTrue(check['profiles'])

    def test_each_feature_is_asked_in_the_notation_of_rdfox_and_in_another_one(self):
        notations: dict[str, set[str]] = {}
        for check in self.checks:
            if check['kind'] in ('derive', 'entails'):
                for profile in check['profiles']:
                    notations.setdefault(profile, set()).add(check['id'].split('/')[1])
        for name in ('nonrecursive', 'positive', 'stratified', 'stratified-aggregates', 'built-ins', 'named-graphs', 'n-ary',
                     'skolem-terms', 'equality'):
            found = notations[f'datalog-{name}']
            self.assertTrue('rdfox' in found and len(found) > 1, name)

    def test_the_failures_of_sparql_rl_say_whose_choice_they_are(self):
        fails = [check['id'] for check in self.checks if check['kind'] == 'derive-fails' and 'sparql12-rl' in check['profiles']]
        marked = [check['id'] for check in self.checks if check['id'].endswith('/sparql-rl-suite-choice')]
        self.assertEqual((fails, len(marked)), (marked, 8))

    def test_an_extra_is_in_no_level(self):
        extras = {'datalog-built-ins', 'datalog-named-graphs', 'datalog-n-ary', 'datalog-skolem-terms', 'datalog-equality'}
        for check in self.checks:
            levels = {name for name in check['profiles'] if name in {
                'datalog-nonrecursive', 'datalog-positive', 'datalog-stratified', 'datalog-stratified-aggregates'}}
            self.assertFalse(levels and extras & set(check['profiles']), check['id'])

    def test_facts_are_written_once(self):
        for case in self.index['cases']:
            kinds = Counter(check['kind'] for check in case['checks'])
            answers = [document for document in case['documents'] if document['name'] == 'facts']
            self.assertEqual(len(answers), 1 if {'derive', 'entails', 'not-entails'} & kinds.keys() else 0, case['id'])

    def test_each_case_has_a_reason_and_names_its_sections(self):
        self.assertEqual({case['id'] for case in self.index['cases']}, self.sources.keys())
        for case in self.index['cases']:
            self.assertGreater(len(self.sources[case['id']]['why']), 25)
            for document in case['documents']:
                text = (FOLDER / document['path']).read_text(encoding='utf-8')
                if document['media_type'] in ('application/x-datalog-classic', 'application/sparql-rl'):
                    title, section = text.splitlines()[:2]
                    self.assertEqual(title[2:], f'{case["title"]}.')
                    self.assertRegex(section, r'^[#%] https://(www\.w3\.org/TR|ekgf\.org)/[\w./-]+#[\w.-]+$')

    def test_the_sections_of_our_own_pages_are_there(self):
        for page, section in re.findall(r'https://ekgf\.org/datalog-conformance/([a-z]+)/#([\w-]+)', ' '.join(
                path.read_text(encoding='utf-8') for path in FOLDER.rglob('rules-*'))):
            headings = re.findall(r'^#+ (.+)$', (ROOT / f'docs/{page}.md').read_text(encoding='utf-8'), re.MULTILINE)
            self.assertIn(section, [heading.lower().replace(' ', '-') for heading in headings])

    def test_the_scripts_name_no_place_on_a_computer(self):
        for path in (ROOT / 'scripts').rglob('*.py'):
            self.assertIsNone(re.search(r'/(?:Users|home)/\w', path.read_text(encoding='utf-8')), path)


class Answers(unittest.TestCase):
    def test_the_evaluator_agrees(self):
        self.assertEqual([question.check['id'] for question in check_cases.questions() if not question.is_right()], [])

    def test_a_wrong_answer_is_seen(self):
        """Leave out each expected fact, and add one: the evaluator has to say something else."""
        tried = 0
        for question in check_cases.questions():
            if question.check['kind'] != 'derive':
                continue
            lines = question.text('facts').splitlines()
            wrong = [lines[:place] + lines[place + 1:] for place in range(len(lines))] + [[*lines, '<urn:a> <urn:b> <urn:c> .']]
            for changed in wrong:
                self.assertFalse(Changed(question, '\n'.join(changed)).is_right(), question.check['id'])
                tried += 1
        self.assertGreater(tried, 200)

    def test_every_kind_can_be_wrong(self):
        """The opposite question about the same documents never has the same answer."""
        other = {'read': 'refuse', 'member': 'not-member', 'entails': 'not-entails'}
        other |= {value: key for key, value in other.items()}
        for question in check_cases.questions():
            if question.check['kind'] in other:
                turned = question.check | {'kind': other[question.check['kind']]}
                self.assertFalse(check_cases.Question(turned, question.documents).is_right(), question.check['id'])

    def test_blank_nodes_of_the_answer_are_compared(self):
        one = facts.read('_:a <urn:p> <urn:x> .\n_:b <urn:p> <urn:y> .\n')
        self.assertFalse(facts.is_same(one, facts.read('_:a <urn:p> <urn:x> .\n_:a <urn:p> <urn:y> .\n')))


class Changed(check_cases.Question):
    """The same question with other expected facts."""

    def __init__(self, question: check_cases.Question, expected: str) -> None:
        super().__init__(question.check, question.documents)
        self.expected = expected

    def text(self, field: str) -> str:
        return self.expected if field == 'facts' else super().text(field)


if __name__ == '__main__':
    unittest.main()
