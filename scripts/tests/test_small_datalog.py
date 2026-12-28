"""Tests of the small evaluator, apart from the suite."""
import itertools
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from small_datalog import facts
from small_datalog.evaluate import run
from small_datalog.layers import can_match, layers
from small_datalog.notations import CLASSIC, NOTATIONS, RDFOX, SPARQL_RL
from small_datalog.program import TRIPLE, Atom, EqualityConflict, NoLayers, Not, Program, Rule, Unsafe
from small_datalog.terms import TYPE, Blank, Iri, Literal, NotDefined, Variable
from small_datalog.tokens import CannotRead

BASE = 'http://example.org/'
X, Y = Variable('x'), Variable('y')


def program(text: str, notation: str = CLASSIC) -> Program:
    return NOTATIONS[notation].read(text, BASE)


def new(text: str, data: str = '', notation: str = CLASSIC, has_equality: bool = False) -> set[Atom]:
    """What follows from rules, with the data as facts in the classic notation."""
    given = {rule.heads[0] for rule in program(data).rules}
    return set(run(program(text, notation), given, has_equality).facts)


def said(text: str) -> set[Atom]:
    return {rule.heads[0] for rule in program(text).rules}


class Results(unittest.TestCase):
    def test_a_join(self):
        self.assertEqual(new('r(X, Z) :- p(X, Y), q(Y, Z).', 'p(a, b). p(a, c). q(b, d). q(e, f).'), said('r(a, d).'))

    def test_the_shortest_paths_are_not_enough(self):
        chain = ' '.join(f'e(n{i}, n{i + 1}).' for i in range(12))
        self.assertEqual(len(new('p(X, Y) :- e(X, Y). p(X, Z) :- p(X, Y), e(Y, Z).', chain)), 12 * 13 // 2)

    def test_predicates_with_any_number_of_terms(self):
        self.assertEqual(new('seen :- t(A, B, C, 1). u(C, B, A) :- t(A, B, C, 1). no :- t(_, _, _, 2).', 't(a, b, c, 1).'),
                         said('seen. u(c, b, a).'))

    def test_not_is_looked_at_last(self):
        self.assertEqual(new('u(X) :- n(X), not r(X). r(Y) :- r(X), e(X, Y). r(X) :- s(X).', 'n(a). n(b). n(c). s(a). e(a, b).'),
                         said('r(a). r(b). u(c).'))

    def test_equals_gives_a_value_or_compares(self):
        self.assertEqual(new('q(X, M) :- p(X, N), M = N * 2 + 1. r(X) :- p(X, N), X = b, N = 1 + 1.', 'p(a, 2). p(b, 2).'),
                         said('q(a, 5). q(b, 5). r(b).'))

    def test_numbers_are_equal_by_value_and_terms_are_not(self):
        data = 'p(a, "1"^^<http://www.w3.org/2001/XMLSchema#decimal>). q(a, 1).'
        self.assertEqual(new('same(X) :- p(X, N), q(X, M), N = M. joined(X) :- p(X, N), q(X, N).', data), said('same(a).'))

    def test_an_error_leaves_out_the_solution(self):
        self.assertEqual(new('q(X) :- p(X, N), N < 5.', 'p(a, 1). p(b, "x").'), said('q(a).'))

    def calculated(self, *expressions: str) -> list[str | None]:
        """The text of each value in SPARQL RL, or nothing for an error."""
        found = []
        for expression in expressions:
            facts = new(f'RULE {{ <urn:a> <urn:v> ?v }} WHERE {{ SET(?v := {expression}) }}', notation=SPARQL_RL)
            found.append(next((f'{fact.terms[2].text} {fact.terms[2].datatype.split("#")[1]}' for fact in facts), None))
        return found

    def test_calculations(self):
        self.assertEqual(self.calculated('7 / 2', '1 / 8', '1 - 0.75', '1.5 * 3', '8 - 2 * 3', '1 / 0', '1 / 3', '"a" + 1'),
                         ['3.5 decimal', '0.125 decimal', '0.25 decimal', '4.5 decimal', '2 integer', None, None, None])

    def test_comparisons(self):
        xsd = '<http://www.w3.org/2001/XMLSchema#'
        self.assertEqual(self.calculated('1 = 1.0', f'2.5 < "3.0E0"^^{xsd}double>', '"1" = 1', 'true = 1', '"b" > "abc"', '1 < "a"',
                                         f'"2026-01-01T01:00:00+02:00"^^{xsd}dateTime> < "2026-01-01T00:00:00Z"^^{xsd}dateTime>'),
                         ['true boolean', 'true boolean', 'false boolean', 'false boolean', 'true boolean', None, 'true boolean'])

    def test_the_classic_notation_calculates_only_with_whole_numbers(self):
        integer = '<http://www.w3.org/2001/XMLSchema#integer>'
        self.assertEqual(new('q(M) :- p(N), M = N * 2 - 5.', f'p(1). p("04"^^{integer}).'), said(f'q("-3"^^{integer}). q(3).'))
        self.assertEqual(new('q(N) :- p(N), N < 2.', 'p(1.5). p(2.5).'), said('q(1.5).'))
        for text in ('q(M) :- p(N), M = N + 1.', 'q(N) :- p(N), 2 * N > 1.'):
            with self.subTest(text), self.assertRaises(NotDefined):
                new(text, 'p(1.5).')

    def test_one_side_can_decide(self):
        error = 'STRLEN(<urn:a>) > 1'
        self.assertEqual(self.calculated(f'{error} || true', f'true || {error}', f'{error} || false', f'{error} && false', f'{error} && true'),
                         ['true boolean', 'true boolean', None, 'false boolean', None])

    def test_texts(self):
        self.assertEqual(self.calculated('SUBSTR("café", 2, 9)', 'STRLEN("café")', 'CONTAINS("abc", "bc")', 'STRSTARTS("abc", "bc")',
                                         'langMatches("en-GB", "EN")', 'langMatches("eng", "en")', 'langMatches("", "en")', 'LANG("a")'),
                         ['afé string', '4 integer', 'true boolean', 'false boolean', 'true boolean', 'false boolean', 'false boolean', ' string'])

    def test_a_program_without_an_end_is_stopped(self):
        outcome = run(program('n(X, M) :- n(X, N), M = N + 1.'), said('n(a, 1).'))
        self.assertFalse(outcome.is_complete)

    def test_groups(self):
        text = '''RULE { ?x :n ?n ; :s ?s ; :d ?d } WHERE { GROUP BY ?x { ?x :p ?y . ?y :v ?v } [ ?n := COUNT(*), ?s := SUM(?v), ?d := COUNT(DISTINCT ?v) ] }
                  RULE { :all :n ?n } WHERE { GROUP { ?x :nothing ?y } [ ?n := COUNT(*) ] }'''
        data = 'p(a, b). p(a, c). p(a, d). p(e, b). v(b, 2). v(c, 2). v(d, 3).'
        self.assertEqual(new(f'PREFIX : <{BASE}>\n{text}', data, SPARQL_RL), said('n(a, 3). s(a, 7). d(a, 2). n(e, 1). s(e, 2). d(e, 1). n(all, 0).'))

    def test_a_group_with_an_error_is_left_out(self):
        text = f'PREFIX : <{BASE}>\nRULE {{ ?x :s ?s }} WHERE {{ GROUP BY ?x {{ ?x :p ?v }} [ ?s := SUM(?v) ] }}'
        self.assertEqual(new(text, 'p(a, 1). p(a, "x"). p(b, 1).', SPARQL_RL), said('s(b, 1).'))

    def test_equality_copies_every_place(self):
        found = new('', '<http://www.w3.org/2002/07/owl#sameAs>(a, b). p(a, c). q(c, a). a(c, c).', has_equality=True)
        self.assertLessEqual(said('p(b, c). q(c, b). b(c, c).'), found)
        self.assertNotIn(*said('p(c, a).'), found)
        with self.assertRaises(EqualityConflict):
            new('p(X) :- q(X), not r(X).', has_equality=True)

    def test_a_new_node_belongs_to_its_parts(self):
        text = '<urn:n>[?x, ?s] :- <urn:p>[?x, ?y], SKOLEM("a", ?y, ?s) . <urn:m>[?x, ?s] :- <urn:p>[?x, ?y], SKOLEM("b", ?y, ?s) .'
        found = run(program(text, RDFOX), said('<urn:p>(a, k). <urn:p>(b, k). <urn:p>(c, l).')).facts
        self.assertEqual((len(found), len({fact.terms[2] for fact in found})), (6, 4))


class Order(unittest.TestCase):
    def assert_unsafe(self, *texts: str, notation: str = CLASSIC):
        for text in texts:
            with self.subTest(text), self.assertRaises(Unsafe):
                run(program(text, notation), ())

    def test_every_variable_needs_a_value(self):
        self.assert_unsafe('p(X).', 'p(X, Y) :- q(X).', 'p(X) :- not q(X).', 'p(X) :- q(X), not r(Y).', 'p(X) :- q(X), Y > 1.',
                           'p(X, Y) :- q(X), Y = Z + 1.', 'p(A, B) :- A = B, B = A.')

    def test_local_variables_stay_inside(self):
        self.assert_unsafe('<p>[?x, ?y] :- <c>[?x], NOT EXISTS ?y IN <q>[?x, ?y] .', '<p>[?x] :- <c>[?x], NOT <q>[?x, ?y] .',
                           '<p>[?x] :- <c>[?x], NOT EXISTS ?y IN <c>[?x] .',
                           '<p>[?y] :- AGGREGATE(<q>[?x, ?y] ON ?x BIND COUNT(?y) AS ?n) .', notation=RDFOX)

    def test_sparql_rl_reads_from_left_to_right(self):
        self.assert_unsafe('RULE { ?x <q> ?y } WHERE { FILTER(?y > 1) ?x <p> ?y }', 'RULE { ?x <q> 1 } WHERE { NOT { ?x <r> ?y } ?x <p> ?y }',
                           'RULE { ?x <q> 1 } WHERE { ?x <p> ?y SET(?y := 1) }', notation=SPARQL_RL)
        run(program('<q>[?x, ?y] :- FILTER(?y > 1), <p>[?x, ?y] .', RDFOX), ())


class Layers(unittest.TestCase):
    def test_patterns_that_can_match(self):
        a, b = Iri('a'), Iri('b')
        for left, right, expected in (((X, a), (b, X), True), ((X, X), (a, b), False), ((X, X), (a, Y), True), ((a, X), (b, X), False),
                                      ((X, X), (Y, Y), True)):
            self.assertEqual(can_match(Atom('r', left), Atom('r', right)), expected, (left, right))
        self.assertFalse(can_match(Atom('r', (X,)), Atom('r', (X, Y))))

    def test_all_programs_with_three_predicates(self):
        """Between each two of three predicates: no rule, a rule, or a rule with NOT. That is 3 to the power 9 programs."""
        names, item = [Iri(name) for name in 'abc'], Atom('item', (X, X, X))

        def atom(name: Iri) -> Atom:
            return Atom(TRIPLE, (X, TYPE, name))
        pairs, good = list(itertools.product(range(3), repeat=2)), 0
        for signs in itertools.product((None, False, True), repeat=9):
            rules = tuple(Rule((atom(names[head]),), (item, Not((atom(names[body]),)) if sign else atom(names[body])))
                          for (head, body), sign in zip(pairs, signs) if sign is not None)
            # The other way: from a pair with NOT, no path leads back.
            path = {pair for pair, sign in zip(pairs, signs) if sign is not None} | {(place, place) for place in range(3)}
            for middle, start, end in itertools.product(range(3), repeat=3):
                if (start, middle) in path and (middle, end) in path:
                    path.add((start, end))
            expected = not any(sign and (body, head) in path for (head, body), sign in zip(pairs, signs))
            for way in ('names', 'rules', 'patterns'):
                try:
                    layers(Program(rules, layers=way))
                    found = True
                except NoLayers:
                    found = False
                self.assertEqual(found, expected, (signs, way))
            good += expected
        self.assertEqual((3 ** 9, 0 < good < 3 ** 9), (19_683, True))

    def test_the_names_for_all_triples_and_quads(self):
        type_ = f'<{TYPE.value}>'
        circles = {
            'triple(X, road, X) :- item(X), not road(X, X).': True, f'triple(X, {type_}, town) :- item(X), not town(X).': True,
            f'triple(X, {type_}, X) :- item(X), not town(X).': True, f'triple(X, {type_}, X) :- item(X, X), not road(X, X).': False,
            'triple(X, X, X) :- item(X, X, X), not road(X, X).': True, 'triple(X, X, X) :- item(X, X, X), not town(X).': True,
            'quad(X, p, X, a) :- item(X), not quad(X, q, X, b).': True, 'quad(X, p, X, a) :- item(X), not p(X, X).': False,
            'p(X, X) :- item(X), not p(X).': False}
        for text, is_circle in circles.items():
            with self.subTest(text):
                if is_circle:
                    self.assertRaises(NoLayers, layers, program(text))
                else:
                    layers(program(text))

    def test_the_ways_differ(self):
        """`state open` never matches `state shut`, but it is the same predicate."""
        rule = Rule((Atom(TRIPLE, (X, Iri('state'), Iri('open'))),),
                    (Atom(TRIPLE, (X, TYPE, Iri('door'))), Not((Atom(TRIPLE, (X, Iri('state'), Iri('shut'))),))))
        self.assertEqual([layers(Program((rule,), layers=way)) for way in ('rules', 'patterns')], [[0], [0]])
        with self.assertRaises(NoLayers):
            layers(Program((rule,), layers='names'))


    def test_two_conclusions_of_a_rule_can_be_in_two_layers(self):
        text = '<b>[?x], <c>[?x] :- <a>[?x] . <d>[?x] :- <a>[?x], NOT <c>[?x] . <b>[?x] :- <d>[?x] .'
        self.assertEqual(new(text, '<a>(k).', RDFOX), said('<b>(k). <c>(k).'))


class Texts(unittest.TestCase):
    def test_what_is_refused(self):
        wrong = {CLASSIC: ['p(a)', 'P(a).', 'p(a) :- .', 'p() .', 'p[a].', 'triple(a, b).', 'p(X) :- q(X), X.', 'not p(a).', '"a"(b).',
                           'p(M) :- q(N), M = N / 2.', 'p(X) :- q(X), STR(X) = "a".'],
                 RDFOX: ['<p>[?x] :- <q>[?x]', '<p>(?x) :- <q>[?x] .', '[<a>, <b>] .', '<p>[<a>, <b>, <c>] .', '<p>[?x] :- NOT NOT <q>[?x] .',
                         '<p>[?x] :- AGGREGATE(<q>[?x] ON ?y BIND COUNT(?x) AS ?n) .', '<p>[?x] :- FILTER ?x > 1 .'],
                 SPARQL_RL: ['RULE { ?x <p> } WHERE { }', 'RULE { ?x <p> ?y }', 'RULE { ?x x:p ?y } WHERE { ?x <p> ?y }', '?x <p> ?y .']}
        for notation, texts in wrong.items():
            for text in texts:
                with self.subTest(text), self.assertRaises(CannotRead):
                    program(text, notation)

    def test_remarks(self):
        self.assertEqual(new('p(a). % p(b).\n%p(c).'), said('p(a).'))


class Facts(unittest.TestCase):
    def test_terms_are_read_and_written(self):
        text = '<urn:a> <urn:p> "a \\"b\\"\\n\\\\n" .\n<urn:a> <urn:p> "x"@en <urn:g> .\n_:b <urn:p> "1"^^<urn:t> .\n'
        self.assertEqual(sorted(facts.write(facts.read(text)).splitlines()), sorted(text.splitlines()))

    def test_a_node_with_places_is_a_fact(self):
        fact = Atom('urn:r', (Iri('urn:a'), Literal('b'), Iri('urn:c')))
        self.assertEqual(facts.read(facts.write([fact]), has_relations=True), {fact})

    def test_blank_nodes_have_one_partner(self):
        def linked(*pairs: tuple[str, str]) -> set[Atom]:
            return {Atom(TRIPLE, (Blank(one), Iri('p'), Blank(other))) for one, other in pairs}
        self.assertTrue(facts.is_same(linked(('a', 'b'), ('b', 'a')), linked(('x', 'y'), ('y', 'x'))))
        self.assertFalse(facts.is_same(linked(('a', 'b'), ('b', 'a')), linked(('x', 'x'), ('y', 'y'))))
        self.assertFalse(facts.is_same(linked(('a', 'b')), linked(('x', 'x'))))
        self.assertFalse(facts.is_same(linked(('a', 'a')), linked(('x', 'y'))))


if __name__ == '__main__':
    unittest.main()
