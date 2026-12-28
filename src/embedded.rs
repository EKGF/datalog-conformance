//! The files of the suites. `build.rs` makes the tables.

use std::borrow::Cow;

include!(concat!(env!("OUT_DIR"), "/suites.rs"));

pub(crate) fn datalog_cases(path: &str) -> Option<Cow<'static, [u8]>> {
    find(&DATALOG_CASES, path)
}

fn find(
    files: &[(&str, &'static [u8])],
    path: &str,
) -> Option<Cow<'static, [u8]>> {
    let at = files.binary_search_by_key(&path, |(name, _)| name).ok()?;
    Some(Cow::Borrowed(files[at].1))
}
