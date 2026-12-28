//! The suite in this crate.

use {
    crate::embedded,
    conformance_core::{
        profile::ProfileToken,
        runner::Selection,
        suite::{Suite, SuiteError},
    },
};

/// A suite with questions about rules.
#[derive(Debug, Clone)]
pub struct DatalogSuite(Suite);

impl DatalogSuite {
    /// Small cases of our own, each in several ways of writing rules.
    ///
    /// # Errors
    /// When its index is wrong, which the tests of this crate exclude.
    pub fn datalog_cases() -> Result<Self, SuiteError> {
        Suite::open_embedded(embedded::datalog_cases).map(Self)
    }

    /// The suite, for a selection of your own.
    #[must_use]
    pub const fn suite(&self) -> &Suite { &self.0 }

    /// The checks for a [`Notation`](crate::Notation), a
    /// [`Level`](crate::Level) or a [`Feature`](crate::Feature). Each
    /// selection gets its own table and report.
    #[must_use]
    pub fn checks(&self, part: impl Into<ProfileToken>) -> Selection {
        Selection::new(&self.0, part.into())
    }
}
