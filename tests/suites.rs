//! The suite in the crate is whole, and each part has the right checks.

use {
    datalog_conformance::{
        DatalogSuite,
        Feature,
        Level,
        Notation,
        conformance_core::{
            Arguments,
            index::MediaType,
            judge::Answer,
            product::{FactSink, Product, ProductIdentity, Question, Reply},
            profile::ProfileToken,
            runner::Runner,
        },
    },
    std::{
        collections::{BTreeMap, BTreeSet},
        path::Path,
    },
};

type Numbers = BTreeMap<String, usize>;

/// Can do nothing, so every check is only counted.
struct Nothing;

#[expect(clippy::unused_async_trait_impl, reason = "the trait asks for it")]
impl Product for Nothing {
    fn identity(&self) -> Option<ProductIdentity> { None }

    fn reads(&self, _: &MediaType) -> bool { true }

    async fn answer(&self, _: &Question, _: &mut FactSink) -> Reply {
        Answer::Unsupported("it can do nothing".into()).into()
    }
}

/// The number of checks of each kind.
async fn has(part: impl Into<ProfileToken>, expected: &[(&str, usize)]) {
    let selection = DatalogSuite::datalog_cases().unwrap().checks(part);
    let name = selection.to_string();
    // The runner always says what it does; here nobody has to read it.
    let log = Path::new(env!("CARGO_TARGET_TMPDIR"))
        .join(name.replace("::", "-") + ".log");
    let arguments = Arguments {
        quiet: true,
        logfile: Some(log.to_string_lossy().into_owned()),
        ..Arguments::default()
    };
    let outcome = Runner::new(Nothing)
        .select(selection)
        .run(&arguments)
        .await
        .unwrap();
    let [result] = outcome.results() else {
        panic!("one selection has one result");
    };
    let mut numbers = Numbers::new();
    for record in &result.records {
        *numbers.entry(record.kind.to_string()).or_default() += 1;
    }
    let expected: Numbers = expected
        .iter()
        .map(|(kind, number)| ((*kind).to_owned(), *number))
        .collect();
    assert_eq!(numbers, expected, "{name}");
}

#[tokio::test(flavor = "multi_thread")]
async fn the_suite_is_whole() {
    let suite = DatalogSuite::datalog_cases().unwrap();
    suite.suite().verify().await.unwrap();
    let index = suite.suite().index();
    assert_eq!(index.cases.len(), 66);
    let path = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("suites/datalog-cases/index.json");
    let text = std::fs::read_to_string(path).unwrap();
    assert_eq!(index.to_json().unwrap(), text);
}

/// These names are proposals. When the list of profiles has them, this test
/// fails, and can go.
#[test]
fn five_profiles_are_not_in_the_list_yet() {
    let suite = DatalogSuite::datalog_cases().unwrap();
    let unlisted: BTreeSet<_> = suite
        .suite()
        .index()
        .unlisted_profiles()
        .iter()
        .map(|unlisted| unlisted.token.to_string())
        .collect();
    let expected = [
        "datalog-classic-syntax",
        "datalog-equality",
        "datalog-n-ary",
        "datalog-named-graphs",
        "datalog-skolem-terms",
    ];
    assert_eq!(unlisted, expected.map(str::to_owned).into());
}

#[tokio::test(flavor = "multi_thread")]
async fn each_notation_has_its_checks() {
    has(Notation::Rdfox, &[
        ("derive", 46),
        ("derive-fails", 9),
        ("read", 1),
        ("refuse", 1),
    ])
    .await;
    has(Notation::Classic, &[
        ("derive", 25),
        ("derive-fails", 6),
        ("read", 1),
        ("refuse", 1),
    ])
    .await;
    has(Notation::SparqlRl, &[
        ("derive", 44),
        ("derive-fails", 8),
        ("read", 1),
        ("refuse", 1),
    ])
    .await;
}

#[tokio::test(flavor = "multi_thread")]
async fn each_level_has_its_checks() {
    has(Level::Nonrecursive, &[
        ("derive", 20),
        ("derive-fails", 3),
        ("not-member", 3),
    ])
    .await;
    has(Level::Positive, &[
        ("derive", 26),
        ("derive-fails", 3),
        ("member", 3),
        ("not-member", 3),
    ])
    .await;
    has(Level::Stratified, &[
        ("derive", 43),
        ("derive-fails", 18),
        ("member", 6),
        ("not-member", 6),
    ])
    .await;
    has(Level::StratifiedAggregates, &[
        ("derive", 59),
        ("derive-fails", 22),
        ("not-member", 5),
    ])
    .await;
}

#[tokio::test(flavor = "multi_thread")]
async fn each_feature_has_its_checks() {
    has(Feature::BuiltIns, &[
        ("derive", 40),
        ("derive-fails", 1),
    ])
    .await;
    has(Feature::NamedGraphs, &[("derive", 6)]).await;
    has(Feature::NAry, &[("derive", 4)]).await;
    has(Feature::SkolemTerms, &[("derive", 6)]).await;
    has(Feature::Equality, &[
        ("derive-fails", 1),
        ("entails", 6),
        ("not-entails", 3),
    ])
    .await;
}

#[test]
fn every_part_has_its_own_name() {
    let names: BTreeSet<ProfileToken> = Notation::ALL
        .map(Into::into)
        .into_iter()
        .chain(Level::ALL.map(Into::into))
        .chain(Feature::ALL.map(Into::into))
        .collect();
    assert_eq!(names.len(), 3 + 4 + 5);
}
