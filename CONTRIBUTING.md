# How to change this crate

You need Rust, Python 3.11 or later and [uv](https://docs.astral.sh/uv/). The toolchain is in `rust-toolchain.toml`.

## Until `conformance-core` and `conformance-profiles` are on crates.io

`Cargo.toml` asks crates.io for `conformance-core`, which needs `conformance-profiles`. Until they are published there, Cargo needs local
copies. Clone [both](https://github.com/EKGF) next to this folder, and write `.cargo/config.toml` here:

```toml
[patch.crates-io]
conformance-core.path = "../conformance-core"
conformance-profiles.path = "../conformance-profiles"
```

Git ignores the file, so it never gets into a commit or a package. Remove it after both releases.

## Test

```sh
cargo fmt --all --check
cargo clippy --lib --tests -- -D warnings
cargo test
python3 -B -m unittest discover -s scripts/tests
uv run scripts/write_cases.py --check
python3 -B scripts/check_cases.py
grapharch build --offline --strict . --output output/grapharch
```

`cog install-hook commit-msg` makes Git check the message, the format and Clippy at every commit.

## The suite

Do not edit the files in `suites/`. A program writes them from `sources/datalog-cases`:

| Command | What it does |
| --- | --- |
| `uv run scripts/write_cases.py` | Writes `datalog-cases`. With `--check` it changes nothing, and fails if something differs |
| `python3 -B scripts/check_cases.py` | Finds the answers again, with the small evaluator in `scripts/small_datalog` |
| `conformance run --suite suites/datalog-cases --profile datalog-stratified -- python3 -B scripts/small_worker.py` | Asks the small evaluator all questions, so that `conformance-core` is the judge. Build the command there with `cargo build --release --features command` |

A case in `sources/datalog-cases` has:

| Field | Meaning |
| --- | --- |
| `id`, `title` | The name, and one sentence that says what is true |
| `level` | The lowest level that has the rules: `nonrecursive`, `positive`, `stratified` or `stratified-aggregates` |
| `needs` | The extras, such as `named-graphs`. `needs-of` has them for one notation, if that differs |
| `follows` | The sections that give the answer, at least one for each notation |
| `why` | How the facts are found by hand |
| `data`, `facts` | In TriG. `facts` has only the new ones |
| `rdfox`, `classic`, `sparql-rl` | The rules. Write `ex:` for `http://example.org/`. The program makes full addresses where a notation has no prefixes |
| `fails` | The notations in which the rules can't be used |
| `member`, `not-member` | Levels that the rules are in, or not |
| `kind` | `read`, `refuse`, `entails` or `not-entails`, if it is not about new facts |
| `origin` | The test in one of our products that gave the idea |

## Rules

- Work out the facts by hand first, and write down `why`. Then run the evaluator. If it disagrees, find out which of the two is wrong.
- A case says what is right by a description that everybody can read, and never what a product does. If the text leaves a choice, don't make a case of it.
- The text decides whether there is a case, never what a product can do. So never leave out a case because a product fails it, also if that product is ours.
- For the notation of RDFox, use only its public documentation. Write your own examples: never copy text or examples from it, and never run the
  product to get an answer.
- The evaluator stays simple. It takes nothing from a product.
- Results of other products don't belong here.
- Suites keep a checksum of each document. So Git never changes line ends here; see `.gitattributes`.

## Release

Nothing can be released while `Cargo.toml` has `publish = false`. That is the gate. With an open gate every push to `main` that passes CI becomes the next patch release.
An owner opens it once, in this order:

1. Release `conformance-core`. Wait until crates.io has it.
2. Here, on `main` and before the first push: remove `.cargo/config.toml`, and run `cargo update --workspace`. `Cargo.lock` now has the source and
   the checksum of both crates. Commit it. Then run `python3 scripts/test_package.py`, which refuses changes that aren't committed.
3. Make the repository `EKGF/datalog-conformance`, push `main`, and set Pages to "GitHub Actions". Make the environments `github-pages` and
   `crates-io`, both only for `main`. Wait until CI passes.
4. On a branch: set `version = "0.0.1"` and `publish = ["crates-io"]`, run `cargo update --workspace`, and commit. Then run `cargo publish` with
   your own key, and push the tag `v0.0.1`.
5. On crates.io, add a trusted publisher: owner `EKGF`, repository `datalog-conformance`, workflow `release.yml`, environment `crates-io`. Remove your key.
6. Merge the branch.
