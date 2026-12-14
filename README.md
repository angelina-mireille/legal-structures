# legal-structures

> **Disclaimer:** This is a prototype for research and portfolio use. It is not legal advice
> and is not compliance-grade. See [DISCLAIMER.md](DISCLAIMER.md).

This repository builds prototype legal-reasoning tools for two areas: agent payments
(Perimeter) and AI model lineage (Downstream). Downstream v0 is built. Perimeter is planned
(see [docs/plan.md](docs/plan.md)).

## Downstream

Downstream takes a model lineage graph. The graph records which models were fine-tuned,
merged or distilled from which, which were trained on the outputs of others and which software
incorporates them. It also records who developed and provided each of them. Between entities,
it records who owns, controls, funds or supports whom. Each recorded fact carries an
evidence grade: declared, documented, verified or suspected. A match file records which of the
graph's entities and models correspond to records of excluded sources, and on what basis.
Downstream maps the graph and the matches onto rules built from public legal texts. For each
rule, it reports whether the rule's conditions are met on the facts supplied, which facts are
decisive and which are missing or need stronger evidence.

Where an instrument does not define a term, or is silent on a point, the output says so in a
counsel flag, with what v0 did and the status of that choice. Where contested words change a
result, v0 applies two interpretations, the narrow and the broad. It reports the result
under each and expresses no view on the questions of interpretation on which they differ.

## Status

Downstream v0 is a prototype. It builds rules for three US regimes and one EU criterion:

- DHS Exclusion and Removal Order #2026-01;
- the DoW FASCSA order, as its SAM.gov exclusion record prints it;
- P.L. 119-60 s. 1532 (the National Defense Authorization Act for Fiscal Year 2026);
- the indicative criterion in paragraph 60, with paragraph 61, of the Commission's guidelines
  on the scope of the obligations for providers of general-purpose AI models, C(2025) 7719 final.

Every lineage in this repository is synthetic, and v0 assesses no named third-party product.
No evaluation against labelled cases has been run or published. Downstream v0.1 is planned to add 12
gold cases, with their labels fixed before the first run.

Each rule file in [rules/](rules/)
records when it was last checked against its source, and
[docs/ds0-rules.md](docs/ds0-rules.md) sets out each rule's test, sources and quotes.

## Run the demo

With [uv](https://docs.astral.sh/uv/) installed, from the repository root:

```sh
uv sync
uv run python scripts/product_x_demo.py
```

This prints the [Product X report](tests/snapshots/product_x_report.md), a synthetic example,
as of 30 November 2026. To write the report, the three memos and their JSON results as well:

```sh
uv run python scripts/product_x_demo.py --out ~/product-x-demo
```

The folder must be outside the repository. Each file the demo prints or writes is the same,
byte for byte, as its copy in [tests/snapshots/](tests/snapshots/). A test checks this.

## What the report shows

Product X is a synthetic software product that incorporates a model with a recorded lineage.
The report assesses the software under the three US regimes in several settings. It assesses
the model under the EU criterion, as a separate subject. It shows:

- how results for the same lineage differ between regimes and between settings;
- for each rule on which the interpretations give different results, the facts that are
  decisive under each interpretation;
- for ten variants, each a recorded change to the base case, which rule results change.

The report draws no conclusion across regimes. The report prints no counsel flags; the three memos print them for the runs they cover.

## Limits

- Prototype analysis, not legal advice. Each line of the output follows from the rules and facts supplied.
  The outputs are not compliance-grade and must not be relied on for compliance decisions.
- Product X, its graph and its matches to the excluded-source records are synthetic; the rules
  and records come from the public sources each memo cites.
- v0 builds only the rules listed above. Known regimes it does not build are listed in
  [docs/ds0-rules.md](docs/ds0-rules.md#known-regimes-not-built-in-v0). Of the EU guidelines,
  v0 builds only the indicative criterion and not the paragraph 59 test.
- The DoW rules apply the text of the SAM.gov exclusion record, not the signed order.
- v0 relies on the facts recorded and does not assess the evidence for them beyond its
  recorded grade.
- Where the interpretations of a rule differ, v0 prefers none of them.
- Results are as of fixed dates and do not update when a source changes.
- v0 does not advise on how to bring a product or a lineage within or outside any rule.
- A rule marked "verified" has been checked against its source text; that check is not legal review.
- Nothing in this repository has been reviewed by a lawyer.

## Planned

- Downstream v0.1: a determinism check, a questionnaire pack, a pending-law toggle, the 12
  gold cases, an importer for bills of materials that record model lineage and this README as
  a legal memo with the evaluation.
- Perimeter: rules for agent payments, after Downstream.

## Layout

- `src/core/`: graph model, rule loader, evaluator, diff engine and renderers.
- `src/downstream/`: Downstream's facts, records and Product X.
- `rules/`: one rule per YAML file. `sources/`: primary-source records (URL, retrieval date,
  SHA-256). `data/`: excluded-source records and the known regimes.
- `examples/`: the synthetic Product X graph, matches and settings.
- `tests/snapshots/`: the pinned outputs, including the report.
- `docs/plan.md`: milestones. `docs/decisions.md`: decision log.

## License

MIT. See [LICENSE](LICENSE).
