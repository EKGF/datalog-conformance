# datalog-conformance

**Test whether the right facts follow from your Datalog rules, in the notation that your product reads.**

"If there is a road from a to b, and b reaches c, then a reaches c." Datalog is the usual name for rules of that sort. There is no standard for
it, and each system writes rules in its own way. This crate has small cases with rules, data and the facts that follow. You connect your
product through one trait of [`conformance-core`](https://github.com/EKGF/conformance-core). It asks the questions, judges the answers and shows the
results.

Your product depends on this crate, as a development dependency. This crate depends on no rule engine.

## The suite

`DatalogSuite::datalog_cases()` has 67 cases with 180 checks. The data and the expected facts are there once for each case, and the rules in up to three
notations:

| Notation | What it is |
| --- | --- |
| `Notation::Rdfox` | As the public documentation of RDFox 7.7 describes it |
| `Notation::Classic` | Like Prolog, with predicates of any number of terms |
| `Notation::SparqlRl` | SPARQL 1.2 RL, a draft of the W3C |

`checks(part)` selects the checks for a notation, for a level such as `Level::Stratified`, or for an extra such as `Feature::NamedGraphs`. So a product
without named graphs is not asked about them.

## Connect your product

Put this in `tests/datalog.rs`, and `harness = false` for that test in `Cargo.toml`:

```rust,no_run
use datalog_conformance::conformance_core::{
    index::MediaType,
    judge::Answer,
    product::{FactSink, Product, ProductIdentity, Question, Reply},
    runner::Runner,
};
use datalog_conformance::{DatalogSuite, Level, Notation};
use std::process::ExitCode;

struct MyRules;

impl Product for MyRules {
    fn identity(&self) -> Option<ProductIdentity> {
        Some(ProductIdentity { name: "my-rules".into(), version: "1.0.0".into(), iri: None })
    }

    fn reads(&self, media_type: &MediaType) -> bool {
        ["application/n-quads", Notation::Classic.media_type()].contains(&media_type.as_str())
    }

    async fn answer(&self, question: &Question, facts: &mut FactSink) -> Reply {
        // Look at `question.asked`, read the documents, and answer. What your product can't do is "unsupported".
        let _ = (question, facts);
        Answer::Unsupported("not yet".into()).into()
    }
}

#[tokio::main]
async fn main() -> ExitCode {
    let suite = DatalogSuite::datalog_cases().expect("the suite is in the crate");
    Runner::new(MyRules).select(suite.checks(Level::Stratified)).main().await
}
```

`cargo test --test datalog` then has a test for each check. A product in another language is a process that answers questions, such as
`scripts/small_worker.py`.

## Where the answers come from

Never from a product. Each case says how its facts are found by hand, and a small evaluator that is written for this suite finds them again. See
[The cases](https://ekgf.org/datalog-conformance/cases/).

RDFox is a product of Oxford Semantic Technologies. This suite is not made, checked or approved by them. The checks in its notation were written from
the public documentation, and were not compared with the product.

## Licence

- **The code and our own cases:** [MIT](https://github.com/EKGF/datalog-conformance/blob/main/LICENSE).
- **The texts: this page, `CONTRIBUTING.md` and the pages in `docs/`:** [CC BY-SA 4.0](https://github.com/EKGF/datalog-conformance/blob/main/LICENSE-CC-BY-SA-4.0.txt). The examples of code in them are MIT too, so
  you can copy them into your product.
