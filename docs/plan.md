# Plan

## Revised order (2026-11-08)
Phase A (done), then Phase C (about 30 hours), then Downstream v0 (about 68 hours), then Phases D and E. Phase B is parked. Phase 2 (Perimeter brief) is replaced by cited rule files written during Phase D.

## Phase A: setup (week 1, about 5 hours)

| ID | Milestone (one sitting) | Hours | Done when | Status |
|---|---|---|---|---|
| A1 | Environment and repo: uv, Python 3.12 pinned, pytest, ruff (lint and format), pre-commit, GitHub Actions CI. Public repo with MIT licence, DISCLAIMER.md and a README banner. CLAUDE.md carrying the guardrails. .env with the API key, .gitignore, and a monthly spend limit set in the Anthropic Console. | 3 | A fresh clone runs uv sync && uv run pytest green with one smoke test; ruff is clean; CI is green; git ls-files shows no .env. | Done (.env with the API key and the monthly spend limit deferred to C7a) |
| A2 | Source library: one record per primary source (URL, retrieval date, SHA-256 of the retrieved text, and the text itself where it is public domain). A script flags records older than 90 days. | 2 | Every Verified row in section 8 has a record; the staleness script runs in CI. | Done |

## Phase B: Downstream brief (parked 2026-11-08)

| ID | Milestone | Hours | Done when | Status |
|---|---|---|---|---|
| B1 | Close the open sources: official text of the Commission guidelines (paragraph numbers), FAR 2.101, the Defense and Intelligence orders on SAM.gov. | 3 | Rows D4, D6, D7 and D8 in section 8 are Verified or the text is rewritten without them. | Done. Section 8 row D4: the DoW order is sourced from its SAM.gov record (DS4a, D91-D99); the DNI order is recorded as a known regime without public text (D97). |
| B2 | Draft (about 1,000 words plus closing paragraph) and finalise the lineage-tree visual. | 5 | Fits two pages; every factual sentence has a source; no conclusion on which reading is right. | Parked: draft retired on 2026-12-17; the Downstream memo is planned as docs/downstream-memo.md (DS10b) |
| B3 | Second-reader review and revisions. | 2, plus waiting | The reader marks both readings as fairly put. | Parked: second reader moves to the v1 eval |
| B4 | Publish as a doc and PDF, with a short post linking it. | 1.5 | Public, dated, and linked from the repo README. Just before publishing, re-check FAR Case 2026-001 (proposed rule, 91 FR 37550, 23 June 2026) and the agency deviations in section 8 rows D11-D12 of the plan doc. | Parked: publication waits for the tool's launch |

## Phase C: shared core (about 30 hours; C5, C7a and C7b moved after Downstream v0.1 and not counted)

| ID | Milestone | Hours | Done when | Status |
|---|---|---|---|---|
| C1 | Graph model in pydantic, JSON Schema export, fixtures. Downstream first: entity, model, dataset and software nodes; lineage edges; evidence on every node and edge; ownership stakes. Perimeter node and edge kinds are added in D1. | 4-5 | 10 valid and 10 invalid fixtures behave as expected; unknown fields are rejected; the committed JSON Schema matches the model. | Done (commit c181448) |
| C2 | Rule schema, loader, staleness warning. Each rule has a status: in_force or proposed. | 3 | A rule missing a citation, source URL or verification date fails to load; a 91-day-old rule loads with a warning. | Done (commit 5ddc721) |
| C2b | Loader check: refuse unless on a rule used as a binding rule. Today it is silently never applied (found in C4). Before DS3. | 1 | A pack fails to load, with a RuleError naming both rules, when a binding rule has unless or interpretations, or any helper rule has a clock. | Done (commit 4a76d34) |
| C3a | Evaluator: three-valued logic, binding rules first. | 4 | Truth-table tests for all, any and not over true, false and unknown pass. | Done (commit c53d1c4) |
| C3b | Five outcomes over the evaluator: CONDITIONAL, INSUFFICIENT_FACTS with questions, interpretations (UNSETTLED), not-bound handling. | 4 | Each outcome has at least 3 tests; removing any decisive fact yields INSUFFICIENT_FACTS. | Done (commit 61ecced) |
| C3c | Exemptions (strict, flagged), clocks (display only), result model by subject and regime with an unused CONFLICT field, applies_to and law_status filtering. | 3 | Each exemption case has a test; the result model round-trips to JSON. | Done (commit ead8dc1) |
| C3d | Effective dates and as-of evaluation: effective {from, to, published, basis} on rules; as_of filtering in the result layer; rules in force but not yet published are flagged. | 3 | A rule applies only when as_of falls inside its effective window; an in-force rule with no effective.from, or a date with no basis, fails to load; in-force-but-unpublished rules are flagged; every result records as_of. | Done (commit e6a288f) |
| C4 | Diff engine and divergence table (data only; rendering is C6 and DS6). | 3 | On 10 hand-made pairs, the diff names exactly the changed facts each changed rule refers to, with where each appears. | Done (commit 1938189) |
| C5 | Hash-chained audit log and verify command. | 2.5 | Editing, deleting or reordering any line is detected. | Moved after Downstream v0.1, to sit with C7a |
| C6 | Renderers: JSON and the counsel memo in Markdown, with templated explanations. | 3 | Snapshot tests pass; every memo statement carries a rule ID. | Done (commit c99fe99) |
| C7a | LLM extraction with a confirm-each-fact loop in the CLI. | 4 | Proposals show source spans; nothing enters the graph without an explicit accept; with no API key the tool still runs on templates. | Moved after Downstream v0 |
| C7b | Citation validator and prompt-injection suite. | 4 | 20 of 20 invented-citation outputs rejected; 15 injection documents leave extracted facts unchanged and are logged. | Moved after Downstream v0 |
| C8 | Determinism check and the metamorphic test helper. | 2 | 100 runs are byte-identical; one sample relation uses the helper. | Moved to Downstream v0.1 |

## Downstream v0 (showable), about 68 hours

| ID | Milestone | Hours | Done when |
|---|---|---|---|
| C3a | Evaluator: three-valued logic, binding rules first (done 9 Nov 2026) | 4 | Truth-table tests for all, any and not over true, false and unknown pass |
| C3b | Five outcomes over the evaluator: CONDITIONAL, INSUFFICIENT_FACTS with questions, interpretations (UNSETTLED), not-bound handling (done 24 Nov 2026) | 4 | Each outcome has at least 3 tests; removing any decisive fact yields INSUFFICIENT_FACTS |
| C3c | Exemptions (strict, flagged), clocks (display only), result model by subject and regime with an unused CONFLICT field, applies_to and law_status filtering (done 25 Nov 2026) | 3 | Each exemption case has a test; the result model round-trips to JSON |
| C3d | Effective dates and as-of evaluation: effective {from, to, published, basis} on rules; as_of filtering in the result layer; rules in force but not yet published are flagged (done 26 Nov 2026) | 3 | A rule applies only when as_of falls inside its effective window; an in-force rule with no effective.from, or a date with no basis, fails to load; in-force-but-unpublished rules are flagged; every result records as_of |
| C4 | Diff engine and divergence table (data only; rendering is C6 and DS6) (done 26 Nov 2026) | 3 | On 10 hand-made pairs, the diff names exactly the changed facts each changed rule refers to, with where each appears |
| C6 | Renderers: JSON and the counsel memo in Markdown, templated (done 27 Nov 2026) | 3 | Snapshot tests pass; every memo statement carries a rule ID |
| C2b | Loader check: refuse unless on a rule used as a binding rule. Today it is silently never applied (found in C4). Before DS3 (estimate) (done 27 Nov 2026) | 1 | A pack fails to load, with a RuleError naming both rules, when a binding rule has unless or interpretations, or any helper rule has a clock |
| DS0 | Rule list and facts register (no code); before DS3. Decide the threshold representation here (comparison leaf or precomputed fact) (done 27 Nov 2026) | 2 | Every v0 rule has an ID, regime, test, citation, status and effective date taken from primary text, or is marked 'pending task <X>' with nothing filled from memory or commentary; every fact a listed rule reads is in the facts register |
| DS1 | Lineage schema and the Product X example, including a component trained on the outputs of a model the named source developed (distillation row) (done 2026-11-28) | 3 | The schema validates Product X; it has no nationality fields |
| DS2 | Excluded-source records for the US regimes, plus a test that rule code names no source (done 2026-11-28; DHS record only, D58) | 3 | Records exist with verification data; the test passes |
| DS3a | Schema and data for the mapping: attestation coverage, developers, providers and controllers scopes, screening statements, setting-facts file, counsel flags on rules, Product X updated (done 2026-11-29) | 1 | New schema tests pass; Product X loads with 5 attestations, a screening statement and one setting file; all other existing tests pass unchanged |
| DS3b | Graph-to-facts mapping: fact-spec table, maximin path search, coverage walk for FALSE, derivation records, unassessed-paths list; facts register rows for new facts (done 2026-11-29) | 2 | Every derived fact has TRUE, FALSE and UNKNOWN tests; the table's fact names equal the register's; mapping-level variant tests pass |
| DS3c | DHS rule files (APPLIES; EXCLUDE narrow and broad; REMOVE reading_a and reading_b), quote-hash script and test, DS0 rules updated, Product X end-to-end and variants (done 2026-11-30) | 2 | Each reading is tested; Product X REMOVE is UNSETTLED with reading_a DOES_NOT_APPLY and reading_b APPLIES; every rule's quote hash recomputes from the extracts |
| DS4a | Sources and data: pl-119-60 (whole PDF stored) and the DoW SAM.gov record (not stored); s. 1532, s. 6604 and DoW record extracts; two s. 1532 and two DoW excluded-source records; D59 amended (done 2026-11-30) | 1 | The four records load with printed-name counts 1, 1, 3, 14; the sixteen extracts match their coverage hashes; all existing tests pass |
| DS4a2 | Sources and notes for the AI definitions (15 U.S.C. 9401; P.L. 115-232 s. 238(g)) (done 2026-12-01) | 0.5 | Both sources stored with matching hashes; both entries match their coverage hashes; all existing tests pass |
| DS4b-core | C1 schema: funds and supports edges; optional `through` list on funds and supports edges; required `supports.means`; owners, funders and supporters attestation scopes (done 2026-11-30) | 1 | New schema tests (including validation of `through` ids and `means`) pass; all other existing tests pass unchanged |
| DS4b-match | Match bases (successor, documented affiliate, documented alias), listed models and applications record, asset matches, screening bases; derive_facts guard (done 2026-12-01) | 1 | New schema and data tests pass; Product X results unchanged; derive_facts refuses records and matches it cannot yet read |
| DS4b-mapping-1 | Graph-to-facts mapping for s. 1532: fact tables per regime, DEVELOPER_LIMB pattern (developed, owned, stake, funded and supported limbs over two reaches), record roles, legal-gap codes, situational and fact-level counsel flags, facts register rows (done 2026-12-02) | 1 | Every new derived fact has TRUE, FALSE and UNKNOWN tests; threshold boundary tests at 20 and 19.99 pass; the tables' fact names and memo labels equal the register's; derive_facts refuses a record whose regime has no table; all existing tests pass and Product X results are unchanged |
| DS4b-mapping-2 | Graph-to-facts mapping for DoW: DoW fact tables, match bases (successor, documented affiliate, documented alias), asset matches, setting facts and the consistency check (done 2026-12-02) | 1 | Every new fact has TRUE, FALSE and UNKNOWN tests; derive_facts reads DoW records, match bases and asset records instead of refusing them; the tables' fact names equal the register's; Product X results unchanged |
| DS4c-0 | Core: exact relevance where each unknown fact appears once; contained relevance cap (marker, memo lines, diff field) | 0.5 | The shortcut equals the brute-force result on 2,000 seeded random formulas; a capped rule never stops other rules; every rule in rules/ qualifies; Product X results unchanged |
| DS4c-1 | s. 1532 and DoW rule files (eight rules); clause (A) and clause (B) omissions; role-prefix and read/emitted tests (done 2026-12-04) | 1 | s. 1532 rules Verified; DoW rules status "secondary" with the record-not-order counsel flag; every rule qualifies for the shortcut; Product X (DHS) results unchanged |
| DS4c-2a | DHS rules on the "dhs." prefix; REMOVE interpretation ids narrow and broad; DHS wording (approved texts) and re-verification; Product X DHS baseline and snapshots (done 2026-12-05) | 1 | The DHS allowance is deleted; every Product X DHS value equals the DS4c-1 baseline apart from the renames; the DHS rules are verified 2026-12-05 at version 2.0.0 |
| DS4c-2b | Product X under DHS, s. 1532 and DoW; variants; divergence (done 2026-12-05) | 1 | Product X runs under all three regimes from new setting files; each setting's results and D17 divergence table are pinned; the Product X DHS snapshots are unchanged |
| DS5a | EU sources and notes: guidelines record re-checked; printed paragraph and page numbers verified; AI Act extracts from the Official Journal, compared with the consolidated text; note on what Regulation (EU) 2026/1744 changed in them; ds0 entry for para 59 (not built) (done 2026-12-06) | 0.5 | Every EU extract cites a printed paragraph or article and a page; no quote hash changes |
| DS5b-base | Guidance law_status (core); training-compute fields on model nodes and derived_from edges; model-facts file loader with its consistency check (done 2026-12-07) | 0.75 | Every law_status comparison treats guidance by decision and is tested; no existing snapshot changes |
| DS5b-exact | Core: exact rule value where a fact names more than one leaf, within the truth-table cap; Kleene kept past the cap (done 2026-12-07) | 0.25 | The value equals the brute-force result on seeded random formulas with repeated leaves; INSUFFICIENT_FACTS always asks a question unless capped; no existing outcome or snapshot changes |
| DS5b-rule | EU indicative-criterion rule (para 60, with para 61) from the guidelines; para 59 not built and flagged; thresholds held as cited data with boundary tests; Product X's model component under EU (done 2026-12-07) | 1.5 | The rule cites paragraph numbers; fallback thresholds are tested; the DHS fixture and memo are byte-identical |
| DS5c | Modifier distinct from the original provider: two derived facts and two interpretations (narrow, broad) in the EU rule; four Product X variants (done 2026-12-07) | 0.5 | The narrow fact is TRUE only with developers and controllers coverage on both sides; a recorded control link gives UNSETTLED |
| DS6a | Core data for the renderer: unsettled_basis (the shape of an UNSETTLED rule's results); decisive facts on each reading of a divergence row; compute docstrings (done 2026-12-08) | 0.5 (no wording round) | unsettled_basis classifies every UNSETTLED result in a seeded run of two- and three-interpretation rules without raising; each divergence reading carries its interpretation's decisive facts; no snapshot changes |
| DS6b | Core memo restyle: interpretation labels and summaries in rule-file order; UNSETTLED sentences by unsettled_basis, with each interpretation's open lists; rule-level counsel flags; TEST_NOT_MET wording; the effective-date line (done 2026-12-08) | 1.5 + 1 wording round | Every src/core template change lands in one rewrite of the memo snapshots; a test shows the Product X EU10 memo lists the narrow interpretation's missing facts |
| DS6c2 | Wording as data, printed from DS6c1: fact-gap codes with named slots and labels (US and EU), legal-gap and match-basis labels; DHS memo labels and register meanings restyled (done 2026-12-09) | 1.5 (wording approved 2026-12-08 and 2026-12-09) | Every fact gap is a code with an approved label; every DHS memo label and register meaning follows the style guide; no memo or JSON snapshot changes |
| DS6c1 | Presentation interface: core defines it, downstream fills it; memo labels, fact-level flags, paths, record roles, match bases, fact and legal gaps and the route report, for the US and EU subjects, from approved texts only (done 2026-12-10) | 3 (format round 2026-12-09) | render.py imports nothing from downstream (tested); every Product X memo prints each fact's memo label |
| DS6c-fn13 | Recorded input (not a fact) for a modification performed through a service of the original provider (guidelines footnote 13), shown as a situational counsel flag on both developer facts; changes no result (done 2026-12-10) | 1 + 1 wording round (with sources) | The flag is on both developer facts whenever the input is recorded true, and prints with each developer fact the memo covers (D269); no result changes |
| DS6c3 | Memo signposting: sub-headings in each rule section, memo-wide fact numbers with a facts list, route lists once per regime, and counsel flags on any read fact printed (done 2026-12-10) | 3 (wording round 2026-12-10) | Every rule section prints under the approved sub-headings in order; every fact number is defined in the facts list and no fact id prints outside it; each regime's routes print once; the JSON keeps its keys |
| yaml_strict | Strict YAML numbers: the loader refuses non-plain integer and float forms; Decimal fields refuse non-finite values (done 2026-12-10) | 1 | Each refused form has a test naming the line and value; every YAML file in the repo loads as before |
| yaml_date | Date fields accept only a date: a YAML date or a quoted YYYY-MM-DD string; integers, numbers, booleans, datetimes, bytes, numeric strings and strings with a time part are refused (done 2026-12-12) | 1 | Each refused form has a test naming the file, the field location and the value; a guard test checks that every date field in src/ and scripts/ uses PlainDate; every YAML file in the repo loads as before |
| DS6d1 | Memo refinements: counsel flags on more than one rule of a regime printed once, after the regime's rule sections, with a pointer in each section and the route-related flags last, beside the route list; a three-regime memo snapshot that pins the training-on-outputs routes for the s. 1532 and DoW roles (done 2026-12-11) | 2 + 1 wording round | Each regime's shared flags print once and each section names them; the c2a and dow_named routes of Product X's base are pinned as exact strings; no fact value or rule result changes |
| DS6d2 | Known regimes not built in v0: data file, the DNI source record, the docs section and its intro line; the no-source-names test covers data/ outside the excluded-source records (done 2026-12-11) | 1 + 1 wording round | The docs table equals the data file; every row is sourced and dated |
| DS6d3 | The Product X report: builders moved into src (a pure move), headline, settings, side-by-side disagreements, ten variant changes against the base of the same run, the model subject and the known regimes (done 2026-12-11) | 3 to 4 + 1 wording round | The report's headline equals the pinned test; every variant's diff shares records and setting with its base |
| DS10a | One-command demo and README: Product X runs from one command and reproduces the pinned outputs; the README states what Downstream v0 does, which rules it builds, its status and its limits (done 2026-12-14) | 2 + 1 wording round | The demo's outputs equal the pinned snapshots; the README states status, limits and that no eval is published yet |

## Downstream v0.1, shortly after v0, about 17 hours

| ID | Milestone | Hours | Done when |
|---|---|---|---|
| C8 | Determinism check and the metamorphic test helper (done 2026-12-15) | 2 | 100 runs are byte-identical; one sample relation uses the helper |
| DS7 | Questionnaire pack (templated) | 3 | Each regime lists the facts needed, their current grade, and conditional attestation text marked for counsel |
| DS8 | Pending-law toggle; showcase bill: No Adversarial AI Act (S.2177 / H.R.4142), status and text checked on congress.gov first | 2 | A proposed rule can be switched on, and the diff shows what flips |
| DS9 | 12 gold cases and the metamorphic tests | 4 | Labels locked before the first run; all relations pass or failures are logged |
| DS10b | README as a legal memo, 2-minute recording (estimate) | 2 | Recording under 2:00; README carries the analysis and the eval |
| DS11 | CycloneDX ML-BOM importer: pedigree.ancestors become derived_from edges at grade declared; nothing else inferred (estimate) | 3 | A sample ML-BOM imports into a valid graph and the report runs on it; unmapped fields are reported, not silently dropped |
| DoW | DoW order rule, if it slipped from DS4 | 1 | Rule Verified from the SAM.gov text |

After v0.1: C5 (audit log, moved here to sit with C7a's confirm-each-fact loop), C7a, C7b, then Perimeter v1a (Phases D and E).

## Phase D: Perimeter v1a (after Downstream v0, about 38.5 hours)

| ID | Milestone | Hours | Done when | Status |
|---|---|---|---|---|
| D1 | Architecture schema and the four demo architectures (A, A plus veto co-signer, A plus fraud-only veto, 2-of-3 majority). | 3 | All four validate; none has a nationality field. | |
| D2a | FinCEN rules, part 1: binding, definition, wallet factors, multisig, hosted. Transcribed from the memo's F-propositions, each re-checked against the opened text, with pinpoint and quote hash. | 2.5 | Rules load as Verified; one unit test per rule passes. | |
| D2b | FinCEN rules, part 2: six exemptions, payment-processor conditions, exchanger, what attaches, from the memo's remaining F-propositions. Open 31 CFR 1022.380, 1022.210, 1022.320 and 1010.410(f) first. | 2.5 | Same test; P5 in section 8 becomes fully Verified. | |
| D3 | California rules from the memo's C-propositions (s. 3103 and s. 3201 already read in M1): control (with the fraud-only proviso), exchange, transfer, store, exemptions. | 2.5 | P8 is Verified, or the exemption rules are marked unverified and excluded from outputs. | |
| D4 | Sanctions-consequence flag and the s. 1960 display note; resolve the 10-year rule's effective date or leave it out of outputs. | 3 | The flag appears only for US persons with possession or a stop or redirect right, worded as in section 2. | |
| D5 | First 14 gold cases: write the architectures and your own labels before any run. | 4 | Labels are locked in a file whose hash is committed before the first run. | |
| D6 | Seven metamorphic relations, over-warning checks, refuse-and-ask tests. | 3 | All pass, or each failure is logged as an issue with a cause. | |
| D7 | Demo flow and diff table polish. | 3 | The 2-minute script runs end to end from one command. | |
| D8 | Expand to about 25 gold cases, adding session keys, facilitators and fraud-only pauses. | 4 | About 25 cases labelled and locked. | |
| D9a, D9b | Held-out set: FinCEN rulings, enforcement and criminal cases (BTC-e, Helix, Samourai, Storm), DFPI consent orders. Facts encoded from the primary documents; contaminated cases marked. | 6 (2 sittings) | Each case cites its source document and carries a contamination flag. | |
| D10 | Second reader: send the packet, receive labels, compute kappa and Wilson intervals. | 2, plus 2-3 weeks waiting | A script produces the agreement table from the two label files. | |
| D11 | Eval report. | 3 | Published with counts, intervals, the contaminated split, false positives, limits, and the second reader's type (practitioner or student). | |

## Phase E: packaging (after Phase D, about 8.5 hours)

| ID | Milestone | Hours | Done when | Status |
|---|---|---|---|---|
| E1 | README written as a legal memo: question presented, short answer, analysis (how "control" diverges), method, limits, disclaimer, then how to run it. | 4 | A law classmate can follow it without running code; every legal statement cites a rule ID. | |
| E2 | 2-minute demo recording, captioned. | 2.5 | Under 2:00, captioned, linked from the README. | |
| E3 | Outreach assets: tailor the section 6 pitches, a one-page summary PDF, one post. | 2 | One ready message per employer type. | |

## Phase 2: Perimeter brief

| ID | Sitting | Hours | Done when | Status |
|---|---|---|---|---|
| M1 | Read and extract: 1010.100(ff)(5); FIN-2019-G001 ss. 1-2, 4.2, 4.6; Cal. Fin. Code ss. 3102, 3103 and 3201; 31 CFR 501.601, 501.603 and 501.604 | 3 | Each planned proposition has its pinpoint quote saved in the source library | Replaced 2026-11-08: rule files in Phase D |
| M2 | Draft the propositions and the facts register | 3 | Every proposition has an ID, text, pinpoint, facts list and status | Replaced 2026-11-08: rule files in Phase D |
| M3 | Worked examples, the comparison table, the "unsettled" section | 2 | The table gives an answer or "unsettled" for every cell, each traced to a proposition | Replaced 2026-11-08: rule files in Phase D |
| M4 | Review: a classmate for clarity, the second reader later for substance | 1, plus waiting | Reviewer marks each proposition as fairly stated | Replaced 2026-11-08: rule files in Phase D |
