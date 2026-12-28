# /// script
# requires-python = ">=3.11"
# dependencies = ["pyoxigraph==0.5.14"]
# ///
"""Write the suite datalog-cases from the files in sources/datalog-cases.

    uv run scripts/write_cases.py           write suites/datalog-cases
    uv run scripts/write_cases.py --check   only compare, and fail if something differs

The sources have the expected facts once for each case, worked out by hand, with the reason in `why`. The rules are there once for each notation.
`scripts/check_cases.py` finds the answers again in another way.
"""
from __future__ import annotations

import re
import sys
import tomllib
from dataclasses import dataclass

import pyoxigraph as ox

import suite_files
from small_datalog.notations import CLASSIC, RDFOX, SPARQL_RL

SOURCE = suite_files.ROOT / 'sources/datalog-cases'
BASE = 'http://example.org/'
PREFIXES = {'ex': BASE, 'rdf': 'http://www.w3.org/1999/02/22-rdf-syntax-ns#', 'owl': 'http://www.w3.org/2002/07/owl#',
            'xsd': 'http://www.w3.org/2001/XMLSchema#', 'conf': 'urn:conformance:'}
SHORT = re.compile(r'(?<![\w<?:"])(' + '|'.join(PREFIXES) + r'):([A-Za-z0-9_][A-Za-z0-9_-]*)')
DATA, FACTS = 'data', 'facts'
# The short names in `follows`: whose answer it is, and the page.
OWN = 'https://ekgf.org/datalog-conformance/'
PAGES = {
    'rdfox': (['rdfox'], 'https://docs.oxfordsemantic.tech/7.7/reasoning.html'),
    'rdfox-stores': (['rdfox'], 'https://docs.oxfordsemantic.tech/7.7/data-stores.html'),
    'rdfox-tables': (['rdfox'], 'https://docs.oxfordsemantic.tech/7.7/tuple-tables.html'),
    'classic': (['classic'], OWN + 'classic/'),
    'sparql-rl': (['sparql-rl'], 'https://www.w3.org/TR/2026/WD-sparql12-rl-20261222/'),
    'sparql': (['sparql-rl'], 'https://www.w3.org/TR/2026/WD-sparql12-query-20261222/'),
    'rdfox-queries': (['rdfox'], 'https://docs.oxfordsemantic.tech/7.7/querying.html'),
    'features': (['classic', 'sparql-rl'], OWN + 'features/'),
}
# From small to large. Rules of one level are in all that come after it.
LEVELS = ('nonrecursive', 'positive', 'stratified', 'stratified-aggregates')
EXTRAS = ('built-ins', 'named-graphs', 'n-ary', 'skolem-terms', 'equality')
SUITE = {
    'id': 'datalog-cases', 'title': 'Small cases for Datalog: which facts follow, in several ways of writing rules',
    'source': 'https://ekgf.org/datalog-conformance/cases/', 'retrieved': None,
    'licence': 'https://spdx.org/licenses/MIT', 'archive': None,
}


@dataclass(frozen=True)
class Notation:
    """One way of writing rules, with its profile."""
    name: str
    media_type: str
    ending: str
    profile: str
    # How a remark starts, if the notation has them.
    remark: str | None

    def document(self, title: str, sections: list[str], text: str) -> bytes:
        """The rules with full addresses, or with prefixes where the notation has them. Remarks say where the answer comes from."""
        head = ''.join(f'{self.remark} {line}\n' for line in (f'{title}.', *sections)) if self.remark else ''
        if self.media_type == SPARQL_RL:
            used = {found[1] for found in SHORT.finditer(text)}
            head += ''.join(f'PREFIX {prefix}: <{PREFIXES[prefix]}>\n' for prefix in PREFIXES if prefix in used)
        else:
            text = SHORT.sub(lambda found: f'<{PREFIXES[found[1]]}{found[2]}>', text)
        return f'{head}{text}'.encode()


NOTATIONS = [Notation('rdfox', RDFOX, 'dlog', 'compat-rdfox-7.7-datalog', None),
             Notation('classic', CLASSIC, 'dl', 'datalog-classic-syntax', '%'),
             Notation('sparql-rl', SPARQL_RL, 'srl', 'sparql12-rl', '#')]


def canonical(text: str) -> bytes:
    """Turtle or TriG as sorted N-Quads, with labels for blank nodes that depend only on the facts."""
    head = ''.join(f'@prefix {prefix}: <{address}> .\n' for prefix, address in PREFIXES.items())
    found = ox.Dataset(ox.parse((head + text).encode(), format=ox.RdfFormat.TRIG))
    found.canonicalize(ox.CanonicalizationAlgorithm.UNSTABLE)
    return ''.join(sorted(f'{quad} .\n' for quad in found)).encode()


class Case:
    def __init__(self, entry: dict) -> None:
        self.entry = entry
        self.id, self.title, self.why = entry.pop('id'), entry.pop('title'), entry.pop('why')
        self.kind = entry.pop('kind', 'derive')
        self.level = LEVELS.index(entry.pop('level')) if self.kind == 'derive' or 'level' in entry else None
        self.needs, self.needs_of = entry.pop('needs', []), entry.pop('needs-of', {})
        self.fails = entry.pop('fails', [])
        self.origin = entry.pop('origin', None)
        self.labels = {'member': entry.pop('member', []), 'not-member': entry.pop('not-member', [])}
        self.follows = entry.pop('follows')
        self.data, self.facts = entry.pop('data', None), entry.pop('facts', None)
        self.rules = [(notation, entry.pop(notation.name)) for notation in NOTATIONS if notation.name in entry]
        if entry:
            raise ValueError(f'{self.id}: unknown fields: {", ".join(entry)}')
        if len(self.rules) != len(self.fails) and self.kind == 'derive' and self.facts is None:
            raise ValueError(f'{self.id}: no expected facts')

    def sections(self, notation: Notation) -> list[str]:
        """Where each notation says that this is the answer."""
        named = [name.split(':') for name in self.follows]
        found = [f'{PAGES[page][1]}#{section}' for page, section in named if notation.name in PAGES[page][0]]
        if not found:
            raise ValueError(f'{self.id}: `follows` names nothing for {notation.name}')
        return found

    def profiles(self, notation: Notation) -> list[str]:
        """What a product needs for this check. An extra is no part of a level, so then no level is named."""
        if self.kind in ('entails', 'not-entails'):
            return ['datalog-equality']
        extras = self.needs_of.get(notation.name, self.needs)
        if not set(extras) <= set(EXTRAS):
            raise ValueError(f'{self.id}: unknown extra')
        if 'equality' in extras:
            return ['datalog-equality']
        levels = [] if extras or self.level is None else LEVELS[self.level:]
        return [notation.profile, *(f'datalog-{name}' for name in (*levels, *extras))]

    def checks(self, notation: Notation, rules: str) -> list[dict]:
        def check(name: str, kind: str, fields: dict, profiles: list[str]) -> dict:
            return suite_files.check(self.id, name, kind, fields, profiles)
        match self.kind:
            case 'read' | 'refuse':
                return [check(notation.name, self.kind, {'document': rules}, self.profiles(notation))]
            case 'entails' | 'not-entails':
                fields = {'premise': rules, 'premise_alternatives': [], 'goal': FACTS, 'goal_alternatives': []}
                return [check(notation.name, self.kind, fields, self.profiles(notation))]
        fails = notation.name in self.fails
        # The draft of SPARQL RL gives such rules no meaning, but does not ask for a failure. The name of the check says so in every report.
        name = f'{notation.name}-suite-choice' if fails and notation.media_type == SPARQL_RL else notation.name
        fields = {'data': DATA, 'rules': rules} | ({} if fails else {'facts': FACTS})
        return [check(name, 'derive-fails' if fails else 'derive', fields, self.profiles(notation)),
                *(check(f'{notation.name}-{kind}-{level}', kind, {'documents': [rules], 'profile': f'datalog-{level}'}, [f'datalog-{level}'])
                  for kind, levels in self.labels.items() for level in levels)]

    def written(self, files: suite_files.Files) -> dict:
        def document(name: str, ending: str, media_type: str, base: str | None, content: bytes) -> dict:
            return files.document(name, f'cases/{self.id}/{name}.{ending}', media_type, base, content)
        documents = []
        if self.data is not None:
            documents.append(document(DATA, 'nq', suite_files.NQUADS, None, canonical(self.data)))
        for notation, text in self.rules:
            content = notation.document(self.title, self.sections(notation), text)
            documents.append(document(f'rules-{notation.name}', notation.ending, notation.media_type, BASE, content))
        if self.facts is not None:
            is_goal = self.kind in ('entails', 'not-entails')
            ending, media_type = ('nt', 'application/n-triples') if is_goal else ('nq', suite_files.NQUADS)
            documents.append(document(FACTS, ending, media_type, None, canonical(self.facts)))
        return {'id': self.id, 'name': self.id, 'iri': None, 'title': self.title, 'origin': 'own', 'documents': documents, 'imports': [],
                'checks': [check for notation, _ in self.rules for check in self.checks(notation, f'rules-{notation.name}')]}


def cases() -> list[Case]:
    return [Case(entry) for path in sorted(SOURCE.glob('*.toml')) for entry in tomllib.loads(path.read_text(encoding='utf-8'))['case']]


def main() -> int:
    files = suite_files.Files()
    records = [case.written(files) for case in cases()]
    return suite_files.write(SUITE, records, files.contents, '--check' in sys.argv[1:])


if __name__ == '__main__':
    sys.exit(main())
