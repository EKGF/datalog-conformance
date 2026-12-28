//! What a product can have: ways of writing rules, a level, and extras.

use conformance_core::profile::ProfileToken;

/// A way of writing rules.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub enum Notation {
    /// As the public documentation of `RDFox` 7.7 describes it.
    Rdfox,
    /// Like Prolog, as the page "The classic notation" describes it.
    Classic,
    /// SPARQL 1.2 RL, a draft of the W3C.
    SparqlRl,
}

impl Notation {
    /// All of them.
    pub const ALL: [Self; 3] = [Self::Rdfox, Self::Classic, Self::SparqlRl];

    /// The media type of its documents.
    #[must_use]
    pub const fn media_type(self) -> &'static str {
        match self {
            Self::Rdfox => "application/x.datalog",
            Self::Classic => "application/x-datalog-classic",
            Self::SparqlRl => "application/sparql-rl",
        }
    }

    /// The name of its profile.
    #[must_use]
    pub const fn token(self) -> &'static str {
        match self {
            Self::Rdfox => "compat-rdfox-7.7-datalog",
            Self::Classic => "datalog-classic-syntax",
            Self::SparqlRl => "sparql12-rl",
        }
    }
}

/// How much a set of rules asks. Each level has all of the one before it.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash)]
#[non_exhaustive]
pub enum Level {
    /// No rule uses its own conclusion.
    Nonrecursive,
    /// Also recursion.
    Positive,
    /// Also `not`, in layers.
    Stratified,
    /// Also counting and adding up, in layers.
    StratifiedAggregates,
}

impl Level {
    /// All of them, from small to large.
    pub const ALL: [Self; 4] = [
        Self::Nonrecursive,
        Self::Positive,
        Self::Stratified,
        Self::StratifiedAggregates,
    ];

    /// The name of its profile.
    #[must_use]
    pub const fn token(self) -> &'static str {
        match self {
            Self::Nonrecursive => "datalog-nonrecursive",
            Self::Positive => "datalog-positive",
            Self::Stratified => "datalog-stratified",
            Self::StratifiedAggregates => "datalog-stratified-aggregates",
        }
    }
}

/// Something that a product can have beside its level.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub enum Feature {
    /// Filters and calculated values.
    BuiltIns,
    /// Atoms for named graphs.
    NamedGraphs,
    /// Predicates with any number of terms.
    NAry,
    /// New nodes, made from other terms.
    SkolemTerms,
    /// `owl:sameAs` is real equality.
    Equality,
}

impl Feature {
    /// All of them.
    pub const ALL: [Self; 5] = [
        Self::BuiltIns,
        Self::NamedGraphs,
        Self::NAry,
        Self::SkolemTerms,
        Self::Equality,
    ];

    /// The name of its profile.
    #[must_use]
    pub const fn token(self) -> &'static str {
        match self {
            Self::BuiltIns => "datalog-built-ins",
            Self::NamedGraphs => "datalog-named-graphs",
            Self::NAry => "datalog-n-ary",
            Self::SkolemTerms => "datalog-skolem-terms",
            Self::Equality => "datalog-equality",
        }
    }
}

macro_rules! into_token {
    ($($part:ty),+) => {$(
        impl From<$part> for ProfileToken {
            fn from(part: $part) -> Self {
                part.token().parse().expect("a test tries each name")
            }
        }
    )+};
}

into_token!(Notation, Level, Feature);
