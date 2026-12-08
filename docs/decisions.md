# Decisions

## 2026-10-25 (A2): full text stored only for US federal government works
Records keep the full text only for US federal government works (CFR, Federal Register, FinCEN guidance, FAR), which are public domain. Every other source (e.g. Cal. Fin. Code s. 3102) gets the URL and hash only; the downloaded copy is deleted after hashing.

## 2026-10-25 (A2): sha256 covers the raw bytes as retrieved or saved
The hash is of the file's exact bytes (HTML, PDF), not of extracted text, so anyone can re-check it with `shasum -a 256` and no extraction tool is involved.

## 2026-10-25 (A2): five sources saved by hand from a browser
Automated download was blocked for eCFR (31 CFR 1010.100, 501.601, 501.603, 501.604: redirected to a "Request Access" page) and for leginfo (Cal. Fin. Code s. 3102: HTTP 403 challenge page). The user saved these five pages from a browser on 2026-10-25. Their sha256 covers the file as saved, which may differ from the bytes a script would receive, so a later re-fetch can give a different hash without the law having changed. No unofficial copies were used.

## 2026-10-25 (A2): one record for FR 2026-21447, notice and appendix
The record `fr-2026-21447` covers both the notice and its appendix (the signed order), which are in the same govinfo PDF; the user checked that pages 2-5 contain the signed order. The govinfo PDF is used rather than the Federal Register XML, which has only image references for the appendix.

## 2026-10-25 (A2): FinCEN URL recorded after redirect
FIN-2019-G001 is recorded at the final `/system/files/` URL that served the hashed bytes (the `/sites/default/files/` link redirects there).

## 2026-10-27 (B1): EU output label renamed to "indicative criterion met (para 60)"
The EU output label is renamed from 'presumptively provider' to 'indicative criterion met (para 60)'. Reason: para 60 of the Commission GPAI guidelines calls the one-third test an indicative criterion; para 59 makes significant change the test; 'presumed' appears only in para 67, about high-impact capabilities.

## 2026-10-29 (B2): OCR for scanned pages of fr-2026-21447
Quotes from scanned pages of fr-2026-21447 are OCR transcriptions, each checked against the page image by me and marked as such.

## 2026-11-08 (plan): Downstream v0 built before Perimeter v1a
Build order is now thin core, then Downstream v0, then Perimeter v1a. Reasons: public commentary on the DHS order filled quickly; vendors face provenance questionnaires now; three overlapping US regimes apply different tests, which is Downstream's thesis. LLM milestones C7a and C7b move after Downstream v0. The Perimeter brief is written as cited rule files during Phase D.

## 2026-11-08 (DS0): brief draft kept as an internal analysis
docs/downstream-brief.md is renamed docs/downstream-analysis.md with history kept. It is not polished or published; it is the source for the DS0 rule list and facts register.

## 2026-11-08 (C1): the graph records facts; readings stay in rules
Lineage edges record what happened (distilled from, trained on outputs of, developed with a tool). Which edges count under Reading A or Reading B of "developed using" is decided by the DHS rules (DS3), not tagged in the input, so a lineage file never encodes a legal conclusion. Added beyond the plan doc: trained_on (model to dataset), incorporates (software to a component), and the derived_from method continued_pretraining. Ownership percent is a Decimal so threshold boundaries compare exactly. Domain fields (compute, location) wait for DS1, after the law they serve is read.

## 2026-11-08 (C2): rule files and fail-closed loading
Rules carry law_status (in_force or proposed), named apart from verification.status. A rule has either one trigger or two or more interpretations, never both. Clocks carry an amount and a unit (hours, calendar_days or business_days), because some reporting deadlines are set in hours. Every rule's citation names a source record by id, and the loader checks that the record exists and that its URL matches the rule's source_url. A pack with any invalid file fails to load as a whole; staleness (more than 90 days) and non-verified status are warnings returned with the pack, not errors.

## 2026-11-09 (C3a): evaluator semantics
- D1 Input: the evaluator takes facts as a mapping from fact name to Fact (value TRUE, FALSE or UNKNOWN; grade required for TRUE and FALSE, absent for UNKNOWN; "missing" rejected). A name absent from the mapping is UNKNOWN. No graph access.
- D2 Grades: suspected < declared < documented < verified. A TRUE or FALSE fact graded below a leaf's min_grade is UNKNOWN for that leaf; the trace keeps the supplied value and grade.
- D3 Binding: the binding rule is evaluated first, recursively. Binding FALSE: the trigger is not evaluated and the value is FALSE. Binding TRUE: the value is the trigger value. Binding UNKNOWN: the trigger is evaluated and the value is the Kleene AND of binding and trigger. No binding counts as bound TRUE.
- D4 Output: raw values with a leaf trace; no outcome labels in the evaluator.
- Strong Kleene: a result is definite whenever the known facts settle it (FALSE AND UNKNOWN is FALSE), so no fact is asked for that cannot change the result.

Rejected alternatives:
- Deciding the graph mapping now: it depends on the DS0 facts register and the DS1 schema, and many facts are not graph-derived.
- Weak Kleene: it asks for facts that cannot change the result.
- Below-grade as FALSE: under not, weak evidence becomes a definite TRUE.
- Accepted-grade sets: they need a C2 schema change.
- Binding UNKNOWN stops with UNKNOWN: it asks the binding question even when the trigger is definitely false.
- Binding UNKNOWN treated as bound: a hidden legal assumption.
- Bare values without a trace: C3b would have to re-walk the tree.

Open items:
- Graph-to-facts mapping (DS1/DS3).
- Numeric thresholds need a comparison leaf or a precomputed fact, and the threshold must stay in the cited rule (decide before DS4).
- Grades ignore the direction of a fact: an exculpatory self-declaration counts the same as an admission.
- Whether CONDITIONAL covers results resting on a suspected FALSE (C3b).
- "Decisive fact" means a fact whose removal changes the result (C3b).
- Interpretations and unless (C3b).
- A binding rule may be about a different subject than the rule it binds (e.g. entity vs model); the facts mapping then carries facts about both subjects. Decide namespacing with the graph-to-facts mapping.

## 2026-11-24 (C3b): outcomes
- D1 Relevance: a fact is relevant to a rule's result if some TRUE/FALSE assignment of the other unknown facts makes setting it TRUE rather than FALSE change the rule value. It is computed by re-running the C3a evaluator with hypothetical facts at grade verified. More than 12 distinct unknown facts raises OutcomeError (fail closed).
- D2 Decisive facts: for a TRUE or FALSE rule value, a fact is decisive if removing it from the facts mapping changes the value (by C3a monotonicity, to UNKNOWN).
- D3 Outcome order for a rule with one trigger, from the rule-level value (binding included):
  1. Bound FALSE: see S1 (revised).
  2. Value TRUE or FALSE, and removing every suspected fact makes it UNKNOWN: CONDITIONAL, direction APPLIES_IF_CONFIRMED (TRUE) or DOES_NOT_APPLY_IF_CONFIRMED (FALSE); facts_to_confirm are the removed suspected facts relevant (D1) to the reduced result. A result resting on a suspected FALSE is CONDITIONAL too.
  3. Value TRUE: APPLIES. Value FALSE: DOES_NOT_APPLY, reason TEST_NOT_MET, binding_unresolved when bound is UNKNOWN.
  4. Value UNKNOWN: INSUFFICIENT_FACTS, one question per relevant unknown fact, sorted by fact: MISSING (absent or supplied as UNKNOWN) or NEEDS_STRONGER_EVIDENCE (with the current grade and the highest min_grade among the leaves that downgraded it).
- D4 Interpretations: each reading's trigger is evaluated with the rule's binding and given a D3 outcome; every per-reading outcome is kept. Readings identical in (outcome, reason, direction) collapse to that outcome with readings_agree True; otherwise the outcome is UNSETTLED.
- D5 Unless: not applied in C3b; the outcome carries the unless ids as exemptions_pending.
- S1 (revised) Bound FALSE: evaluate again with every suspected fact removed. Reduced bound still FALSE: DOES_NOT_APPLY, NOT_BOUND. Reduced value UNKNOWN: CONDITIONAL, DOES_NOT_APPLY_IF_CONFIRMED, with the relevant removed suspected facts to confirm. Reduced value FALSE (the trigger fails on its own): DOES_NOT_APPLY, TEST_NOT_MET, binding_unresolved. A suspected fact never yields a definite DOES_NOT_APPLY through the binding.
- S2 binding_unresolved is True only with DOES_NOT_APPLY / TEST_NOT_MET; a CONDITIONAL never carries it.
- S3 When readings collapse, the rule's decisive_facts are those decisive in every reading (so removing one still gives INSUFFICIENT_FACTS); facts_to_confirm and questions are the union across readings, and a fact needing stronger evidence takes the highest required grade.
- S4 A fact counts as unknown for D1 if any leaf reads it as UNKNOWN (including a fact readable in one leaf but below another leaf's min_grade); each hypothetical replaces the fact in every leaf.
- Overdetermined results have no decisive facts: when two facts each support the result on their own (any(TRUE, TRUE), or a suspected FALSE binding with a verified FALSE trigger), no single removal changes it, so decisive_facts is empty.

Rejected alternatives:
- Listing every unknown leaf as a question: over-asks facts that cannot change the result.
- A sixth outcome for weak evidence: breaks the five outcomes.
- A NOT_BOUND outcome, or omitting unbound rules: a reader cannot see why a regime is silent.
- CONDITIONAL only on a suspected TRUE: a suspected exculpatory fact would read as a conclusion.
- Always UNSETTLED when interpretations exist: contradicts the demo and DS3's done-when.

Open items for C3c:
- Exemptions (strict, flagged).
- Clocks (display only).
- Result model by subject and regime.
- applies_to and law_status filtering.
- Whether the cap of 12 fits real rules.

## 2026-11-24 (C3c): exemptions, clocks and the result model
- D6 Exemptions are strict. Start from the C3b RuleOutcome (the base outcome).
  - Base DOES_NOT_APPLY (NOT_BOUND or TEST_NOT_MET): kept; exemptions are not evaluated.
  - Otherwise each rule in unless is assessed with the same C3c logic, recursively, so an exemption's own exemptions apply.
  - An exemption applies only if its final outcome is APPLIES (and D6a holds). If any applies: final outcome DOES_NOT_APPLY, reason EXEMPT, exempted_by = the applying ids (sorted), no direction, no clock.
  - If none applies: the base outcome, reason and direction stand. An exemption whose final outcome is CONDITIONAL, INSUFFICIENT_FACTS or UNSETTLED is listed as unresolved, carrying its questions and facts_to_confirm. An exemption that is DOES_NOT_APPLY is listed as not applying, with no flag.
  - An exemption written with interpretations follows the same rule: UNSETTLED means it is not applied, and it is flagged.
  - A repeated id in the exemption chain raises ResultError (guard for hand-built packs).
- D6a Pessimistic nesting: an exemption counts as applying only if its final outcome is APPLIES and none of its own exemptions is unresolved. Otherwise it is listed as APPLIES, not applied, unresolved, carrying the open sub-exemptions' questions and facts_to_confirm. Whoever relies on an exemption bears the uncertainty at every level: an open carve-back (a sub-exemption) stops the exemption applying, just as an open exemption does not displace the rule. This also keeps T12 monotone: under D6 alone, removing a carve-back fact could turn INSUFFICIENT_FACTS into DOES_NOT_APPLY / EXEMPT.
- D6b An UNSETTLED exemption carries the union of its readings' questions and facts_to_confirm, merged as in C3b S3.
- EXEMPT exists only at the C3c layer: a C3b RuleOutcome rejects it, and assess_rule never produces it.
- D7 Clocks are display only; no date arithmetic. When the rule has a clock, a ClockNote copies amount, unit and trigger exactly:
  - status APPLIES when the final outcome is APPLIES;
  - status IF_CONFIRMED when it is CONDITIONAL with direction APPLIES_IF_CONFIRMED;
  - status UNDER_READINGS when it is UNSETTLED and at least one reading is APPLIES or CONDITIONAL with APPLIES_IF_CONFIRMED, listing those reading ids;
  - no clock otherwise.
  - Every ClockNote carries the fixed text: "Start date not computed; when the clock starts is for counsel."
- D8 Result model: assess_subject(subject_id, subject_kind, pack, facts, include_proposed=False) -> SubjectResult.
  - Top-level rules: applies_to equals subject_kind (applies_to is a single node kind), excluding any rule named in any rule's binding or unless (helper rules are evaluated inside the rules that use them).
  - law_status proposed rules are excluded unless include_proposed is True; the excluded top-level ids are listed in excluded_proposed.
  - If an included rule relies on a proposed rule through binding or unless, at any depth, while include_proposed is False: ResultError naming both rules. Pending-law dependencies are DS8's job.
  - Results are grouped by regime: RegimeResult(regime, rules sorted by id, conflict). conflict is reserved for v1 and must be None.
  - An unknown subject_kind raises ResultError.

Rejected alternatives:
- Kleene exemptions (rule AND NOT exemption): "applies" would never show while any exemption is open.
- A per-rule field choosing who bears the uncertainty: right long term, but a schema change, so later.
- Clocks only on APPLIES: a reporting clock matters most while a fact is being confirmed.
- Reporting helper rules as their own results: noisy, and the binding question already shows through NOT_BOUND and binding_unresolved.

Open items:
- A per-rule burden choice for exemptions.
- Pending-law dependencies (DS8).
- Fact namespacing when a binding or exemption rule applies to a different node kind than the rule it serves.

## 2026-11-26 (C3d): effective dates and as-of evaluation
- D9 Schema: a rule gains effective {from, to, published, basis}. The dates are dates or null, and basis is text or null. In the Python model the field is from_ (alias "from"), because from is a Python keyword. An omitted block counts as all null. from is inclusive and to is exclusive. basis says where in the primary text the dates come from. The loader fails closed:
  - law_status in_force with no from;
  - from on or after to;
  - from set without a basis.
  Proposed rules may leave from empty.
- D10 as_of is a required, keyword-only argument to assess_subject and assess_rule_final. It has no default, and the code never reads the clock. A datetime raises TypeError, matching load_rule_pack's handling of today. evaluator.py and outcomes.py are unchanged.
- D11 Filtering happens in results.py:
  - A top-level rule outside its dates is left out, and its id is listed (sorted) in not_in_effect, beside excluded_proposed. The proposed filter runs first, so a proposed rule outside its dates is listed only in excluded_proposed when include_proposed is False.
  - A helper rule (binding or unless, at any depth) outside its dates raises ResultError naming both rules. The check is static: it walks every reference, whether or not evaluation reaches it.
  - assess_rule_final on a rule that is itself outside its dates raises ResultError naming the rule and as_of.
  - A proposed rule with no from is included when include_proposed is True.
- D12 Published: a rule in effect at as_of whose published date is after as_of is included, and its RuleResult carries in_force_unpublished = True. Otherwise the flag is False, including when published is null. The outcome is unchanged; the flag is display only.
  - RuleResult gains law_status, copied from the rule. A validator refuses in_force_unpublished = True unless law_status is in_force, so a proposed rule is never flagged. Reason: renderers and the pending-law toggle need each result to say whether it comes from law in force or proposed law.
- D13 as_of is recorded on SubjectResult and survives the JSON round trip.

Rejected alternatives:
- as_of defaulting to today: breaks the fixed-date rule in CLAUDE.md.
- The date check in the evaluator: C3a D4 keeps outcome labels out of the evaluator.
- Treating an out-of-date helper as false: a hidden legal assumption.
- Storing published without using it: loses the "in force but unpublished" signal.

Open items:
- What an out-of-date binding or exemption should mean, once a real time-limited helper appears.
- The static helper date check may be stricter than needed once real time-limited helpers exist.
- Warnings for rules taking effect in the future.
- How to record a date the primary text leaves unclear (basis says so, and the rule stays unverified).

## 2026-11-26 (C4): diff engine and divergence table
- D14 What is compared: diff_subjects(subject_id, subject_kind, pack, facts_before, facts_after, *, as_of_before, as_of_after, include_proposed=False) -> SubjectDiff in src/core/diff.py.
  - It calls assess_subject once per side, with the same pack, subject and include_proposed, so a result can never be paired with the wrong facts.
  - as_of_before and as_of_after are both required and keyword-only, with no default; the code never reads the clock. A datetime raises TypeError, as in assess_subject.
  - SubjectDiff carries both SubjectResults and the fields below.
  - Comparing two packs is out of scope (DS8).
- D15 Flips and detail changes, for a rule assessed on both sides:
  - flip: the final (outcome, reason, direction) on RuleResult differs (the key C3b uses to collapse readings);
  - detail change: no flip, but at least one of these differs: base (the base outcome, reason and direction), base.binding_unresolved, base.decisive_facts, base.facts_to_confirm, base.questions, readings (each interpretation's id, outcome, reason, direction), exemptions (each exemption's rule_id, outcome, applied, unresolved, questions, facts_to_confirm), exempted_by, clock (status, readings), in_force_unpublished;
  - otherwise unchanged.
  - "base" was added when the plan was approved. Reason: under an exemption that applies on both sides, the underlying rule can change while every other listed field stays the same, and that change matters if the exemption later falls away.
  - An exemption's questions and facts_to_confirm were added to "exemptions" before commit. Reason: otherwise a fact that changes only an open exemption's questions puts the rule in unchanged_despite_changes, which reads as "this change did not matter".
  - Every changed rule, flip or detail, lists the names of the detail fields that differ (sorted), not their values; the values are in the two results the diff carries.
  - A rule assessed on one side only goes in entered_effect (not in effect before, assessed after) or left_effect (the reverse), sorted. Nothing else is said about it.
- D16 Changed facts:
  - A fact has changed when its (value, grade) differs between facts_before and facts_after. An absent fact counts as UNKNOWN with no grade, so absent versus UNKNOWN is not a change. A change of grade alone is a change.
  - The facts a rule refers to are read statically from the pack, not from the trace: every leaf in its trigger or in each interpretation, in its binding rule at any depth, and in each rule in its unless list at any depth (including their bindings and their own unless rules). Reason: ExemptionResult has no trace, and the trace skips the trigger when the binding is FALSE.
  - Each changed rule lists every changed fact it refers to, with the before and after Fact (None when absent) and every place the fact appears: FactRead(rule_id = the rule whose expression holds the leaf, via = "self" | "binding" | "unless" (the first step from the changed rule), interpretation_id = the reading id or None).
  - These are changed facts the rule refers to. The diff makes no claim that any of them caused the change.
  - unchanged_despite_changes: sorted ids of rules assessed on both sides, unchanged, that refer to at least one changed fact.
  - Guard: a flip that refers to no changed fact raises DiffError (with one pack this cannot happen, so reaching it means a bug). A detail change that refers to no changed fact raises DiffError unless its only changed field is in_force_unpublished, which can come from the dates alone.
- D17 Divergence table: divergence_table(result: SubjectResult, pack) -> DivergenceTable in src/core/divergence.py.
  - One row per assessed rule, sorted by (regime, rule_id): regime, rule_id, effect (looked up in the pack), law_status, outcome, reason, direction, decisive_facts (from base), exempted_by, in_force_unpublished, and for an UNSETTLED rule its readings (id, outcome, reason, direction).
  - The table also copies subject_id, subject_kind, as_of, not_in_effect and excluded_proposed.
  - No aggregation across regimes: no "regimes disagree" flag, no grouping by effect, no winner. RegimeResult.conflict stays reserved.
  - A rule id missing from the pack, or whose regime differs from the pack's, raises DivergenceError.
  - No rendering of any kind; that is C6 and DS6.
- D18 Models: every new model is a frozen pydantic model with extra="forbid". Every tuple is sorted, and validators refuse unsorted input, as in results.py. SubjectDiff and DivergenceTable survive a JSON round trip. No I/O, no logging, no clock; inputs are never changed.
  - Added when the plan was approved: a SubjectDiff validator refuses before and after results whose subject_id or subject_kind differ.

Rejected alternatives:
- Diffing two SubjectResults supplied by the caller: nothing checks they came from the facts given.
- Facts read from the trace: exemptions carry no trace; unbound triggers are skipped.
- Flip by outcome alone: hides EXEMPT versus TEST_NOT_MET.
- Calling changed facts causes: a counterfactual claim the diff does not test.
- Grouping rules across regimes by effect: effect labels are free text per rule, so a match would be coincidence.

Open items:
- A way to mark rules in different regimes as answering the same question (a rule field, decided at DS0 with real text).
- Diffing two packs (DS8), where the no-changed-fact guard will not hold.
- Which changed facts were decisive on each side, if C6 needs it.
- Effect on RuleResult instead of a pack lookup, if C6 needs results that describe themselves.
- unless on a rule used as a binding rule is never applied (the evaluator follows binding; results.py applies unless only to the assessed rule and its exemptions), and the loader does not refuse it. _fact_reads mirrors this by following binding links only. A loader check is a C2 change; to do before DS3.

## 2026-11-27 (C6): renderers
- D19 Scope: two new modules.
  - src/core/templates.py holds every fixed sentence, as constants.
  - src/core/render.py holds:
    - render_memo(result, pack, facts) -> str: the counsel memo in Markdown for one SubjectResult;
    - render_result_json(result, pack, facts) -> str;
    - render_json(model) -> str, for SubjectDiff and DivergenceTable.
  - There is no memo for SubjectDiff or DivergenceTable (DS6, DS8). No I/O, no logging, no clock.
- D20 Inputs match. render_memo and render_result_json re-run assess_subject(result.subject_id, result.subject_kind, pack, facts, as_of=result.as_of), first with include_proposed False and, if that is not equal to the result, with True. If neither equals the result, they raise RenderError. Reason: a memo must never show facts that did not produce its result. SubjectResult does not record include_proposed, so both settings are tried rather than changing results.py.
  - Added at plan approval: a ResultError on either re-run counts as "not equal". It occurs when an included rule relies on a proposed rule while include_proposed is False. If neither re-run matches, the RenderError is chained from that ResultError. EvaluationError and OutcomeError propagate unchanged.
- D21 Memo layout and rule IDs.
  - Fixed order:
    - title, disclaimer, no-aggregation line;
    - one "## Regime <regime>" section per regime, sorted;
    - in each regime, one "### [<id>] <title>" section per assessed rule, sorted by id;
    - then "## Not in effect on <as_of>" and "## Proposed law not assessed", each only when non-empty.
    - One blank line separates blocks.
  - Within a rule section, in this order, each line only when it applies:
    1. warnings
    2. result
    3. base under exemption
    4. binding unresolved
    5. readings
    6. decisive facts or a no-decisive line (APPLIES, DOES_NOT_APPLY and CONDITIONAL only)
    7. facts to confirm
    8. questions
    9. exemptions with their open points
    10. clock
    11. in force but unpublished
    12. proposed assessed
    13. source
    14. effective dates
  - Every statement line starts with "- [<id>] ": the rule of its section, or in the two list sections, the rule listed. The only lines without it are: the title, the disclaimer, the no-aggregation line, the "## Regime ..." headings, the two list-section headings, and blank lines. Rule headings carry their id.
  - A fact is shown as "<name> (<VALUE>, <grade>)", as "<name> (UNKNOWN)" when supplied as UNKNOWN, or as "<name> (not supplied)". Values are in capitals (TRUE, FALSE); grades are as stored. Fact names are raw.
  - Several facts or ids in one line are comma-separated and sorted; ids are each in square brackets.
  - Added at plan approval:
    - Full fact form everywhere, including questions and exemption open points (T3, T4 below). Reason: the form already shows the grade, and it tells "UNKNOWN" apart from "not supplied".
    - Under DOES_NOT_APPLY / EXEMPT, neither decisive line is printed. Reason: base.decisive_facts belong to the base outcome, and nothing computes decisive facts for the final result. With a base of INSUFFICIENT_FACTS, the no-decisive line would be false: removing the exemption's fact would change the result. Questions and facts to confirm are still printed from the base, as the base-under-exemption sentence promises.
    - NO_DECISIVE is for single-trigger rules only. A rule with agreeing readings and empty decisive_facts gets DECISIVE_NONE_ALL_READINGS (T2).
    - Under an exemption, open points are listed as questions first (by fact), then facts to confirm (by fact).
    - A proposed rule with effective.to but no effective.from raises RenderError. Reason: the no-date line would silently drop the to date.
- D22 Templates. Every sentence is a constant in src/core/templates.py; placeholders are filled with str.format. The memo text is built only from these constants plus rule and fact data.
  - There is one outcome template (label and sentence) per valid final (outcome, reason, direction), eight in all, looked up by outcome_text. An unknown combination raises RenderError.
  - The fact and list formats (FACT_STATED, FACT_UNKNOWN, FACT_NOT_SUPPLIED, ID_REF, LIST_SEPARATOR) are constants too. The clock note itself stays results.CLOCK_NOTE.
  - Changes to the planned wording, made at plan approval or snapshot review:
    - T1 READING is "- [{id}] Reading {reading_id}: {label}.", with no sentence. Reason: the outcome sentences describe the whole rule, so on a reading line they read as contradictions, and the INSUFFICIENT_FACTS sentence promises a list that is not there.
    - T2 DECISIVE_NONE_ALL_READINGS is "- [{id}] No single fact is decisive under every reading." Reason: for agreeing readings, decisive_facts is the intersection across readings. Empty does not mean no fact matters: removing one reading's fact can make the rule UNSETTLED.
    - T3 QUESTION_STRONGER is "- [{id}] Stronger evidence needed for {fact}: this rule requires at least {required}."
    - T4 EXEMPTION_OPEN_STRONGER is "- [{id}] Open point for exemption [{ex_id}]: stronger evidence needed for {fact}; at least {required} is required." Reason for T3 and T4: the full fact form already shows the current grade.
    - T5 EXEMPTION_LABEL_CONDITIONAL is "CONDITIONAL". Reason: ExemptionResult records the outcome but not the direction, so an unresolved CONDITIONAL exemption has no full label. INSUFFICIENT_FACTS and UNSETTLED exemptions use their outcome labels, and an unresolved APPLIES exemption (D6a) uses "APPLIES, but an exemption to it is open".
    - T6 HELPER_WARNING is "- [{id}] Warning {code} on [{helper_id}], which this rule relies on: {message}" (see D23).
    - CLOCK_UNDER_READINGS is " Shown because this rule's conditions are met, or would be met if confirmed, under these readings: {readings}." It was changed at snapshot review because the earlier wording read badly with one reading.
  - The template wording in templates.py was reviewed by the user before commit. tests/test_render.py checks every constant word for word and checks that each appears in a memo snapshot.
- D23 Unverified and stale rules are shown, not hidden. Every pack warning for a rule (STALE, NOT_VERIFIED) is printed at the top of that rule's section, and the rule's verification status is in its source line. Whether a regime pack leaves out unverified rules is a policy for DS0, not core.
  - Added at plan approval: after the rule's own warnings (sorted by code), a HELPER_WARNING line is printed for every warning on a rule it relies on, sorted by (helper id, code). The rules relied on are:
    - its binding rule at any depth (binding links only);
    - each rule in its unless list at any depth, with each one's binding chain.
    This is the same walk as diff._fact_reads, written locally in render.py. Reason: an EXEMPT result can rest entirely on an exemption rule whose warning would otherwise appear nowhere a reader looks.
- D24 Snapshots and determinism.
  - Golden files in tests/snapshots/ (memo_full.md, memo_small.md, result_small.json, diff_small.json, divergence_small.json) are compared byte for byte. There is no new dependency and no auto-update option: a missing or different snapshot fails the test.
  - Each snapshot was created by running the renderer once from a one-off command that calls write_snapshots in tests/test_render.py (not a test option), then reviewed in full by the user. After the CLOCK_UNDER_READINGS change they were regenerated the same way, and only that line changed.
  - Output is UTF-8 with "\n" line endings and exactly one trailing newline. There is no timestamp anywhere: the only date is as_of plus the rule dates.
  - Added at plan approval: a STALE warning line may state the pack's load date (the loader's message, printed as it is). That date is a fixed input to load_rule_pack, not a clock read.
- D25 JSON.
  - render_result_json returns json.dumps(indent=2, ensure_ascii=False) plus "\n" of an object with these keys, in this order:
    - "format_version": "0.1"
    - "kind": "subject_result"
    - "disclaimer": the disclaimer text
    - "facts": one {"fact", "value", "grade"} per supplied fact, sorted by name, with value and grade as stored, e.g. "true", "verified", or "unknown" and null
    - "rules_in_pack": one {"id", "version", "regime", "law_status", "verification_status", "last_verified", "source_id"} for every rule in the pack, sorted by id
    - "result": result.model_dump(mode="json")
    The D20 check applies.
  - render_json(model) returns the same layout with only format_version, kind ("subject_diff" or "divergence_table"), disclaimer and "data": model.model_dump(mode="json"). Any other type raises RenderError.
  - The "result" and "data" parts validate back into equal models. The three round-trip assertions use model_validate_json on the re-serialised part, as the C3c and C4 tests do. Reason: Fact.value is strict, so Python-mode model_validate refuses the JSON string "true" for a TriValue. JSON-mode validation accepts it, and that is what reading the file back means.

Rejected alternatives:
- A memo for the diff in C6: DS8 needs it, not v0.
- Rendering from a result alone: the memo could not show the facts relied on.
- Rendering from result and facts with no check: a memo could show facts that did not produce its result.
- Rule IDs in section headings only: a copied line loses its source, and the done-when is not testable.
- Templates in YAML: a loader and fail-closed checks for no gain, while the wording is edited through git.
- Hiding unverified rules in core: a policy for each regime pack, at DS0.
- A snapshot auto-update option: a changed memo could be accepted without being read.

Open items:
- Human-readable fact labels (DS0 facts register).
- Per-reading detail in the memo (decisive facts and questions for each reading); the JSON already carries it.
- Whether a regime pack leaves out unverified rules (DS0).
- include_proposed recorded on SubjectResult, if trying both settings in D20 proves awkward.
- Prose rendering of SubjectDiff (DS8) and DivergenceTable (DS6).
- Decisive facts for an EXEMPT result.
- Effective dates for proposed rules with a to date but no from date (DS8); today they raise RenderError.
- Clock units are printed raw (for example calendar_days); a display form is decided at DS0.

## 2026-11-27 (C2b): the loader refuses helper-rule features the engine ignores
- D26 Scope. A new whole-pack check in rules.py, _helper_feature_problems, is called from _pack_problems after the reference checks. It refuses:
  - (a) a rule named in any rule's binding that has a non-empty unless. Reason: the evaluator follows binding, and results.py applies unless only to the assessed rule and its exemptions, so the exemption would never be applied.
  - (b) a rule named in any rule's binding that has interpretations. Reason: the evaluator evaluates a binding rule by its trigger only and raises at evaluation time; this moves the failure to load time.
  - (c) a rule named in any rule's binding or unless that has a clock. Reason: only top-level rules get a result or a memo section, so a helper rule's clock is silently dropped.
  - "Named in any rule's binding" covers binding chains at any depth, since every link is named in some rule's binding; the same holds for unless chains. So the check is one flat pass over every reference, with no recursion.
  - References to unknown rules are skipped here (they are reported elsewhere), as in _reference_cycles.
  - Added at plan approval: self-references are skipped too, as in _reference_cycles, because "names itself" is already reported.
  - The evaluator's own refusal of a binding rule with interpretations stays, as a guard for hand-built packs.
- D27 Refuse, do not support.
  - Making unless on a binding rule work would need a decision on what an exempted binding condition means. That waits for a real text that needs it.
  - A helper clock is refused now. Showing one becomes a feature to design when a real exemption deadline appears.
- D28 Messages. There is one problem per (helper rule, rule that names it, field), and each names both rules, worded exactly:
  - (a) "{helper}: used as binding by {user}, but has unless; unless on a binding rule is never applied"
  - (b) "{helper}: used as binding by {user}, but has interpretations; a binding rule is evaluated by its trigger only"
  - (c) "{helper}: used as {field} by {user}, but has a clock; a helper rule's clock is never shown" (field is "binding" or "unless")
  - They join the other whole-pack problems in the single sorted RuleError, as before; nothing is short-circuited.
- Earlier tests changed, approved at plan time, because their packs hit the new check:
  - test_effective "behind-helper" is now TEST-H-TOP unless [TEST-H-MID], TEST-H-MID binding TEST-H-OLD.
  - test_evaluator test_t15_binding_rule_with_interpretations and test_outcomes test_e_binding_rule_with_interpretations_still_raises now build hand-built packs.
  - TEST-OUTER is removed from test_outcomes' shared pack.
- This closes the C4 open item on unless on a rule used as a binding rule.

Rejected alternatives:
- Supporting unless on a binding rule: needs a legal-design decision on what an exempted binding condition means.
- Refusing only unless on binding rules: the other two cases fail the same way, silently or only at evaluation.
- A warning instead of an error: warnings only show in CI, and a silently dropped exemption or clock changes a result.

Open items:
- The meaning of unless on a binding rule, if a real text needs it.
- Showing a helper rule's clock, if a real exemption deadline appears.
- Helper rules that apply to a different node kind than the rule they serve (fact namespacing, DS1/DS3).

## 2026-11-27 (DS0): rule list, facts register and threshold representation
- D29 Threshold representation: precomputed boolean fact (option b), computed by Downstream's graph-to-facts mapping (DS1/DS3/DS4/DS5). No core change.
  - Each threshold fact's register row records the threshold and the comparison exactly as the source prints them, the source id and pinpoint, and the inputs.
  - When the mapping is written, a test pins each constant in mapping code to its register row, and the boundary tests sit on the mapping.
  - Reason: Guidelines para 60 compares two facts (the modification's training compute against a third of the original's), so a comparison leaf against a constant cannot express it. A cited parameter in the rule (option c) would move only the constant while the comparison stays in mapping code, and it still needs a C2 schema change (and exact decimals in YAML).
  - Revisit if the NDAA s. 1532 text (task C) makes (c) clearly better.
- D30 Aggregation is a reading. Whether ownership or control counts through chains, and whether a lineage path counts at any depth, is decided for each rule from its text and recorded in the rule list. There is no default. Owns edges hold direct stakes only (C1).
- D31 applies_to:
  - The DHS rules apply to software (the order reaches "products and services"). DoW and NDAA rules are expected to be software too; this is confirmed when tasks B and C are read. The EU rule applies to model.
  - Product X is assessed as two subjects: its software node for the US rules, its model component for the EU rule.
  - The divergence table lines rules up within one subject kind only; nothing compares across kinds.
  - A helper rule (binding or exemption) has the same applies_to as the rule it serves.
- D32 Fact names: "<kind>.<property>", where kind is the assessed subject's node kind (software., model.).
  - A fact about another node reached from the subject is precomputed into the subject's namespace, with the relation in its name (for example software.provided_by_affiliate_of_named_source).
  - "context." holds facts about the deployment or contract setting that the graph does not record; the user supplies them.
  - Names match ^[a-z][a-z0-9_.]{0,127}$.
- D33 Derived facts fail closed.
  - A derived path fact (lineage, provider and control) is TRUE when the graph shows a qualifying path, graded at the weakest grade on the strongest such path. It is FALSE only when a graded statement that the relevant record is complete supports it (a separate supplied fact, such as software.lineage_declared_complete), at that statement's grade. Otherwise it is UNKNOWN. A missing edge never makes a fact FALSE.
  - Threshold facts (D29) are TRUE or FALSE from the compared values, graded at the weakest grade among their inputs, and UNKNOWN when any input is missing. A completeness statement is not needed for a threshold fact.
  - Completeness statements are inputs to the graph-to-facts mapping, not leaves in any rule's trigger.
  - Added at review: software.provider_and_control_record_declared_complete, the completeness statement for software.provided_by_named_source and software.provided_by_affiliate_of_named_source. Reason: without it, a provided_by fact can never be FALSE, so US-DHS-2026-01-EXCLUDE could never be DOES_NOT_APPLY.
- D34 Register layout: docs/facts-register.md has one Markdown table per namespace (software., model., context.), with these columns in this order: Fact | Meaning (plain words) | Node kind | Derived from (graph pattern) or supplied by | Read by (rule ids) | min_grade | Memo label | Status.
  - The fact name goes in backticks in the first column, one row per fact, so a later test can parse it.
  - A later code milestone adds a test that every fact a rule reads is registered; DS0 does not.
- D35 DHS dates, for US-DHS-2026-01-APPLIES, -EXCLUDE and -REMOVE: effective.from 2026-07-24; effective.to null; effective.published 2026-10-20.
  - Basis text for the three rules: "Order prints 'Original Release Date: July 24, 2026' (PDF p. 2, 91 FR 66347) and no issuance or signature date. Required Actions 1 and 2 take effect 'immediately after' issuance (PDF p. 4, 91 FR 66349). from is the Original Release Date, read as the issuance date: a reading, not stated in the order. published is the Federal Register date (91 FR 66346, 20 Oct 2026)."
  - Verification status of the three rules: verified. Reason: the test is checked against the order, and the date reading is stated in the basis, which the memo prints.
  - Changed at review: US-DHS-2026-01-EXCEPTION's dates, basis and verification are pending task G. Reason: the D35 basis covers Required Actions 1 and 2 only, and the Exceptions section has not been read.
- D36 No clocks in v0.
  - "Immediately" has no amount or unit, so it goes into effective.basis (D35), not a clock.
  - The 60-day sentence sets a deadline for agencies' exception requests. It says "days" with no calendar or business qualifier, and it would sit on an exemption rule, where C2b refuses a clock. It is recorded against the exception rule only.
  - The clock unit display form is deferred until a v0 or later rule has a clock.
- D37 Unclear dates: recorded in basis text plus verification status. No new field.
- D38 Unverified rules: the Downstream pack shows them, flagged (core default, D23). None are excluded. Which status a rule sourced from the SAM.gov record gets is decided at the task B review.
- D39 Regimes without public text: listed in docs/ds0-rules.md with status "text not public" and the secondary source that reports them. They are not rule files: a rule needs a source record and a quote hash. How DS6 lists them is decided at DS6.
- D40 No cross-regime "same question" marker in v0. Rules sit side by side, and the report makes no claim that two rules answer the same question.
- D41 DS0 done-when, reworded (v0 table): "Every v0 rule has an ID, regime, test, citation, status and effective date taken from primary text, or is marked 'pending task <X>' with nothing filled from memory or commentary; every fact a listed rule reads is in the facts register."
- D42 New legal task G (no repo change): copy the order's whole Exceptions section (PDF p. 4, including the numbered list after the 60-day sentence) into the extracts before DS3. The exception rule stays pending task G.
- Also settled at review:
  - Regime ids: US-DHS, US-DOW, US-NDAA, EU-AIA.
  - US-DHS-2026-01-APPLIES has effect WITHIN_APPLIES_TO: it names the order's "Applies To" line and is a helper's label, not a conclusion. US-DHS-2026-01-EXCEPTION's effect is pending task G.
  - Rule content in docs/ds0-rules.md is copied only from notes/b1-extracts.md; outside quotes, rules and facts say "the named source".
- This closes the C3a open item on numeric thresholds (D29), the C4 open item on a same-question marker (D40), and the C6 open item on leaving out unverified rules (D38). It also closes the C3d open item on recording a date the text leaves unclear (D37), and, for v0 only, the C3c and C2b open items on helper rules of a different node kind (D31: a helper has the same applies_to as the rule it serves; not enforced in code). The C6 item on human-readable fact labels is partly met: the register records a memo label for each fact, but the memo still prints raw names until a renderer change uses them. The C6 item on clock unit display is deferred (D36).

Rejected alternatives:
- A comparison leaf with numeric facts: para 60 compares two facts, not a fact against a constant.
- A cited parameter in the rule: moves only the constant, leaves the comparison in mapping code, and needs a C2 schema change.
- A notes field on rules for "immediately": effective.basis already carries it, which the memo prints.
- DHS rules marked unverified because of the date reading: a NOT_VERIFIED warning on every headline DHS rule for a doubt the basis already shows.
- Hiding unverified rules: a reader could not see that a regime has a rule at all.
- A cross-regime marker: the report would claim two rules answer the same question.

Open items:
- Task A: copy 41 U.S.C. § 1323 and § 1321(5); footnote 8 prints "§ 1323(5)(A)(ii) or (iii)" with no "(c)", footnotes 11 and 14 print "§ 1323(c)(5)(A)(i)" (US-DHS-2026-01-APPLIES).
- Whether the § 1321(5) definition narrows what counts as a product here: open (DS3) (US-DHS-2026-01-APPLIES).
- "Applies To" says "secure compartmented information systems", footnote 8 says "sensitive compartmented information systems": open (DS3); statute wording copied in task A (US-DHS-2026-01-APPLIES, context.nss_or_sci_system).
- Exemptions of US-DHS-2026-01-EXCLUDE and US-DHS-2026-01-REMOVE: pending task G.
- Which name anchors the affiliate test (order body, notice and footnotes 9/12 differ): open (DS2) (US-DHS-2026-01-EXCLUDE).
- Whether footnote 13 extends the exclusion to third-party implementations, as a second limb or a reading: open (DS3) (US-DHS-2026-01-EXCLUDE, software.is_third_party_implementation_of_named_source_model).
- How the graph records the capacity to control, apart from controls edges: open (DS1) (US-DHS-2026-01-EXCLUDE, software.provided_by_affiliate_of_named_source).
- How "provided by" is recorded, with developed_by but no "provides" edge: open (DS1) (US-DHS-2026-01-EXCLUDE, software.provided_by_named_source).
- Whether Required Action 1's "their products" and Required Action 2's "products provided by" are the same set: open (DS3) (US-DHS-2026-01-EXCLUDE, -REMOVE).
- Whether affiliate control counts through chains: open (D30, DS3) (software.provided_by_affiliate_of_named_source).
- The entity limb of the exclusion is not built in v0 (US-DHS-2026-01-EXCLUDE).
- reading_a and reading_b graph patterns: proposed; settled in DS3 (US-DHS-2026-01-REMOVE).
- Scope limb 2 and Required Action 2 word the entities differently; both recorded: open (DS3) (US-DHS-2026-01-REMOVE).
- Lineage path depth: open (D30, DS3) (US-DHS-2026-01-REMOVE and the lineage facts).
- Which reading, if any, covers uses_code_from and trained_on edges: open (DS3) (US-DHS-2026-01-REMOVE).
- US-DHS-2026-01-EXCEPTION title, test, readings, binding, exemptions, effect, facts and verification: pending task G.
- US-DHS-2026-01-EXCEPTION dates and basis: pending task G (the Exceptions section has not been read).
- Whether exceptions cover Required Action 1, Required Action 2 or both: pending task G.
- Task G: copy the order's whole Exceptions section into the extracts before DS3 (D42).
- NDAA s. 1532 rule: pending task C; check P.L. 119-60 s. 6604 while the statute is open; threshold and aggregation from the text (D29, D30).
- DoW order rule: pending task B; moves to v0.1 if the SAM.gov record does not carry the operative text; its verification status is decided at the task B review (D38).
- EU-AIA-GPAI-PARA60 verification and effective dates: pending task D (and its four facts).
- How law_status fits non-binding guidelines: open (DS5) (EU-AIA-GPAI-PARA60).
- The para 61 figures are "currently" and borrowed from Art. 51(2) AI Act and Section 2.1, not in sources/: open (DS5) (EU-AIA-GPAI-PARA60).
- Training compute fields in the graph wait for DS1 (model.modification_compute_over_one_third_original, model.modification_compute_over_fallback_threshold).
- How an entity node is marked as the named source (the graph holds no names): DS1/DS2.
- DNI order: text not public; secondary source not yet identified: pending task E.
- Further DHS order reported by CRS IF13336 (27 Oct 2026): text not public: pending task E.
- How DS6 lists regimes without public text: DS6 (D39).
- The clock unit display form, once a rule has a clock (D36).

## 2026-11-28 (sources): US Code sections for the DHS order's statutory references
- D43 Four source records, one per US Code section, in the existing format (id, title, publisher, url, retrieved, sha256, stored, text_file). Record id = filename stem. The sha256 is of the PDF's raw bytes as downloaded (A2). stored is true, because the US Code is a US federal government work (A2).
- D44 URLs: each url is the govinfo address for that section in the US Code 2024 edition. The address was found from govinfo's own metadata for USCODE-2024-title41, and on 2026-11-27 each address served bytes with exactly the sha256 recorded here. retrieved is the date the user downloaded the file: 2026-11-09 for §§ 1321, 1323 and 4713, and 2026-11-27 for § 1328.
- D45 The task A notes (currency check against the Office of the Law Revision Counsel site, source credits, and extracts copied from the PDFs' text layer) are copied unchanged into notes/usc-currency-check.md, so later rule files can quote from a file in the repo.
- This closes the DS0 open item 'Task A: copy 41 U.S.C. § 1323 and § 1321(5)…': the extracts and the currency check are in notes/usc-currency-check.md.

Open items:
- What the end of subchapter III on 31 Dec 2033 (41 U.S.C. § 1328) means for orders issued under § 1323, and so for effective.to on the DHS rules: open (DS3).
- 41 U.S.C. § 1323(c)(5)(A)(ii) and (iii) say "sensitive compartmented information systems"; the order's Applies To line says "secure": recorded in notes/usc-currency-check.md; still open (DS3).
- The usc-41-1321, -1323 and -4713 records were retrieved on 2026-11-09, so they start STALE warnings after 7 Feb 2027 (CI only warns).

## 2026-11-28 (task G): DHS order Exceptions section
- D46 The order's whole Exceptions section (PDF p.4) and the "Actions by DHS and its Cybersecurity and Infrastructure Security Agency (CISA)" list (PDF p.5) are added to notes/b1-extracts.md as two entries. Capture: the pages have no text layer, so the text is OCR (tesseract, 300 dpi), corrected line by line against the page image by Claude, then checked against the page image by AM on 2026-11-28. This differs from the earlier order extracts (Apple Vision / Live Text OCR checked by AM), so each entry's Capture line says so.
- D47 The entries are copied by script from ~/Documents/legal-reads/task-g-exceptions.md, never retyped. That file's sha256 is 07c77a0369bb86d6cce0a7df727f6d6b794e7eef9c60d251bb4ed435189f389e.
- This closes the DS0 open item 'Task G: copy the order's whole Exceptions section into the extracts before DS3 (D42)'.

Open items:
- Exceptions are requested by executive agencies; the text does not provide for a vendor or product to claim one. How US-DHS-2026-01-EXCEPTION is modelled: open (DS3).
- An exception may be that the order "not apply to the agency, certain actions, or for a delay in compliance", and may cover only a portion of the order. A delay is not the order not applying: open (DS3).
- The list refers to "exclusion order or removal order" (item 1) and "exclusion or removal order" (item 5). How the exception rule records which required actions it covers: open (DS3).
- Who decides: the "DHS Issuing Official" (p.4), "CISA will review requests for exceptions" (p.4), "DHS will review requests for exceptions … for the department" (p.5). Recorded; no conclusion (DS3).
- The 60-day window runs from issuance, whose date the order does not print (D35).
- 41 C.F.R. § 201-1.304(b) is cited and is not in sources/: it needs a source record if a rule relies on it.
- The annual review (p.5, item 3) is a review, not an end date.
- docs/ds0-rules.md still shows US-DHS-2026-01-EXCEPTION as "pending task G"; DS3 fills it from these entries.

## 2026-11-28 (DS1): lineage schema additions and the Product X example
- D48 Scope: DS1 adds schema fields and the Product X example only. No graph-to-facts code (DS3, once the readings are tested) and no file for user-supplied setting facts (DS3).
- D49 New edge kind provided_by: from a model, dataset or software node to an entity node. It records which entity offers or supplies the thing, and has no extra fields.
  - developed_by stays as it is; the two are separate facts (the DHS order says "provided by"; the DoW record says "developed or otherwise provided by").
  - It is not a lineage kind. The existing duplicate-edge and endpoint checks apply to it unchanged; a provided_by and a developed_by edge between the same pair are not duplicates.
- D50 "Controls or can control": no schema change. The ControlsEdge docstring now says a controls edge records actual control or the capacity to control, and that means says which.
  - Revisit at DS4: if NDAA s. 1532 (task C) distinguishes control from the capacity to control, add a field to controls edges then.
- D51 Marking an entity as the named source is not built in DS1. DS2 designs it with the excluded-source records it points to, and should give each match an evidence grade (the DHS notice, the order body and footnotes 9/12 print three different names).
- D52 Completeness statements live in the graph: Graph has an optional attestations field (a tuple of Attestation, default empty, after edges). schema_version stays 1, because every existing graph file stays valid.
  - Attestation fields: id, scope (lineage or provider_and_control), subject, evidence. Extra fields are refused.
  - Ids are unique across nodes, edges and attestations together.
  - Whole-graph checks: the subject exists; it is a model, dataset or software node (never an entity); no two attestations share scope and subject. Every problem is reported in one error.
  - An attestation makes nothing FALSE by itself; the graph-to-facts mapping (DS3, D33) decides how it is used.
- D53 Training-compute fields wait for DS5, after task D and after reading guidelines para 115 (which says how "training compute" is understood).
- D54 No location fields in v0: no v0 rule depends on location.
- D55 Product X: examples/product-x/graph.yaml, graph_id product-x. Synthetic, generic ids only, no real product, model or company names. Every evidence block has recorded_by user, recorded_on 2026-11-28 and a source_ref starting "synthetic: ".
  - 9 nodes, 10 edges and 2 attestations (att-lineage documented, att-provider declared), fixed by tests/test_product_x.py by id, kind, endpoints, grade and listed fields.
  - The only link between product-x and source-co is e-trained-on-output (component-m trained on outputs of teacher-t, which source-co developed). No owns or controls edge touches source-co.
  - The tests compute no legal result.
- D56 The "no identity fields" test (test_schema_has_no_identity_properties) uses substring matching: it fails if any property name in the graph schema contains name, label, nationality, citizen, ethnic, language or country.
- D57 Product X variants are not built in DS1. Each would change one thing: a vendor controlled by an affiliate of source-co (a positive affiliate case); the distillation edge at grade suspected (CONDITIONAL); no lineage attestation (INSUFFICIENT_FACTS, with the questions to ask); an extra developed_with_tool edge to a source-co tool (a second path only reading_b counts); and a before-and-after pair for the diff. DS3, DS6 and DS10a decide which to build.
- This closes the DS0 open item on how "provided by" is recorded (D49) and, for v0, the item on recording the capacity to control (D50, with the DS4 revisit). The DS0 item on training compute fields moves to DS5 (D53).

Open items:
- DS4: if NDAA s. 1532 distinguishes control from the capacity to control, add a field to controls edges (D50).
- DS2: marking an entity as the named source, with an evidence grade per match (D51).
- DS3: the graph-to-facts mapping, including how attestations make derived facts FALSE (D33, D52), the user-supplied setting facts file, and the depth cases (D30).
- DS5: training-compute fields, after task D and para 115 (D53).
- DS3/DS6/DS10a: which Product X variants to build (D57).
- controls: whether an edge records actual control or the capacity to control is in free text (means). If a rule distinguishes them, the edge needs a structured field; check when the NDAA s. 1532 rule is written from primary text (DS4).
- Attestations: one per scope and subject for v0; multiple attestations from different sources may need allowing later.
- D56: a law-keyed jurisdiction field (if DS4 needs one) would fail the identity-term test; that requires a deliberate amendment to D56, not a test edit.

## 2026-11-28 (DS2): excluded-source records, match file, no-source-names test
- D58 Scope: one excluded-source record, for the named source of DHS order #2026-01 (data/excluded-sources/us-dhs-2026-01-named-source.yaml). No DoW or NDAA record; those are later data updates with no code change. The plan row says "DHS record only".
- D59 One record per named source per order (src/downstream/excluded_sources.py): id, regime (US-DHS), order_source_id (must exist in sources/), printed_names (id, text, extract_heading, page), open_points, search_terms, verification (the rules Verification model). It lists every printed name with where it is printed and has no anchor field. load_excluded_sources fails closed like load_rule_pack (same folder rules, one error, last_verified after today refused) and gives the same STALE and NOT_VERIFIED warnings.
- D60 Six printed names, copied by script from four extracts entries: the full name and the bracketed short form from "Order, company name (Summary of Risks from Source)" and from "Notice, company name" ("hereinafter" dropped), and the name in "Order, footnote 9" and "Order, footnote 12". Tests check that each text is inside its entry's Text field and that each page equals its entry's Page line.
- D61 Verification: verified, by AM, last_verified 2026-11-28. The three order entries were checked against the page image on 2026-10-29. "Notice, company name" (text layer) had no check date. AM re-checked it against the notice, PDF p.1 / 91 FR 66346, on 2026-11-28: every word and comma matches, there is no full stop after "Ltd", and the wording is identical in SUMMARY and SUPPLEMENTARY INFORMATION. Its Capture line now records this. last_verified is the latest of the four dates.
- D62 printed_names and CLAUDE.md: the rule against name fields covers fields that describe people or entities in the graph and in inputs. The record holds the order's own printed text, outside the graph. The graph schema is unchanged and D56 still applies to it.
- D63 The link between a graph entity and a record lives in a match file next to the graph (examples/product-x/matches.yaml), not in the graph. graph.py and the graph schema do not change. A match has id, entity (an entity node in the graph), excluded_source (a loaded record), printed_names (at least one id from that record, unique) and evidence (never "missing"). Match ids are unique, no (entity, excluded_source) pair repeats, and graph_id must equal the graph's. The grade says how well the user has shown that this entity is the entity behind the cited printed names; it is not a grade on the order. Product X: one match, source-co to the DHS record, all six printed names, documented.
- D64 Each record has search_terms; each term is lowercase and appears in one of the record's printed names. DHS: ["deepseek"], which every printed name contains; a place name was rejected. tests/test_no_source_names.py scans every UTF-8 text file under src/, scripts/ and rules/ (once it exists), case-insensitive, and reports file:line. docs/, notes/, tests/ and data/ are not scanned; data/ is added to the CLAUDE.md layout.
- D65 Tests use a synthetic TEST record (tests/fixtures/excluded_sources/test-named-source-1.yaml, source test-source-1). A guard checks that it has regime TEST and contains none of the real search terms.
- This closes the DS0 open item "How an entity node is marked as the named source (the graph holds no names): DS1/DS2" and the DS1 open item "DS2: marking an entity as the named source, with an evidence grade per match (D51)".

Open items:
- DoW and NDAA records: data updates after tasks B and C.
- Which printed name anchors the affiliate test (open point (i)): still open, now recorded in the record's open_points.
- DS3 grades a derived fact at the weaker of the match grade and the provided_by edge grade.

## 2026-11-29 (DS3a): attestation coverage and scopes, screening statements, setting facts, counsel flags
- D66 Attestation coverage: Attestation gains coverage, required, "upstream" or "direct", with no default. direct covers only the subject's own edges of the scope's kinds. upstream covers those edges of the subject and of every node upstream of it (for controllers: every entity above it, through chains). DS3a stores coverage and documents it in the Attestation docstring; DS3b decides how it is used.
  - Reason: composing component attestations needs each one to say how far it reaches; a default would claim more than the attester said.
- D67 Attestation scopes: lineage, developers, providers, controllers. Each scope is one edge-kind family over an exact set of nodes and is never widened later; more coverage means a new scope.
  - LINEAGE_SCOPE_KINDS (graph.py) = derived_from, distilled_from, trained_on_output_of, trained_on, uses_code_from, developed_with_tool, incorporates. It differs from LINEAGE_KINDS (the cycle check), which is unchanged.
  - lineage: the edges of LINEAGE_SCOPE_KINDS out of the subject (direct), or out of the subject and every node reached from it over LINEAGE_SCOPE_KINDS edges (upstream). Incorporates edges are covered: without that, nothing vouches that a component list is complete, and no fact about a component could be FALSE.
  - developers: the developed_by edges of the subject (direct), or of the subject and every node reached from it over LINEAGE_SCOPE_KINDS edges (upstream).
  - providers: the provided_by edges of the subject (direct), or of the subject and every node reached from it over LINEAGE_SCOPE_KINDS edges (upstream).
  - controllers: the controls edges into the subject entity (direct), or into it and every entity above it, through chains (upstream). It covers control however it arises, including through ownership; owns edges are not read as control.
  - Subjects: controllers needs an entity; lineage, developers and providers need a model, dataset or software node.
  - provider_and_control is removed. Reason: a software node's components may be provided by the named source (the DS3 fact software.incorporates_named_source_software), and no scope covered the provided_by edges of upstream nodes; and the control record around a provider is better attested on the provider entity itself, through controllers, by someone who can know it. Each scope is now one edge-kind family. This amends D52's scope list; nothing outside Product X and test fixtures used provider_and_control.
  - Reason for developers: without it, no attestation covers who developed upstream models, so a lineage fact ending at the named source could never be FALSE; a separate scope keeps its grade separate.
  - Reason for controllers on entities: "a third party controls both" can be FALSE only if the named source's controllers are known, and a vendor cannot vouch for them. This amends D52 (never an entity subject) for this scope only.
- D68 Attestation subject checks (whole graph, one GraphError listing every problem): controllers needs an entity subject; every other scope needs a model, dataset or software subject (unchanged). One attestation per scope and subject (unchanged). Ids unique across nodes, edges and attestations (unchanged).
- D69 schema_version stays 1. Making coverage required invalidates older graph files; the only real one is Product X, updated here. The test fixtures with attestations (valid/12, invalid/12-15) gained coverage: upstream and still fail only for their own reason; valid/12's provider_and_control attestation became providers. schemas/graph.schema.json and schemas/rule.schema.json are regenerated.
- D70 Screening statements: the match file gains an optional top-level list, screenings (default empty), each {id, excluded_source, evidence}. Meaning: every entity node in this graph was checked against that excluded-source record, so an entity with no match counts as "checked, not matched" at the screening's grade. At most one screening per excluded_source. excluded_source must name a loaded record, as a match's does. Ids are unique across matches and screenings. Evidence uses the graph's evidence model.
  - Reason: a missing match is as uninformative as a missing edge (D33); without a screening statement no named-source fact could be FALSE.
- D71 Setting-facts file: src/downstream/settings.py. One YAML file per deployment setting, next to the graph (examples/product-x/setting-<id>.yaml), with setting_id, graph_id, subject and facts (fact string to {value, evidence}). value is YAML true or false only; a fact left out is UNKNOWN, and there is no "unknown" value. load_settings(path, graph, today, allowed) refuses, in one error listing every problem: a fact not in allowed; a fact not starting "context." or not matching D32's pattern; graph_id not matching the graph; a subject missing from the graph or not a software node; recorded_on after today; unknown fields; duplicate keys. The caller passes allowed (DS3b's fact-spec table will supply it); the loader hard-codes no fact names. It returns, keyed by fact string, a core Fact (TRUE or FALSE, graded from the evidence) plus the evidence. As in load_matches, schema errors are reported before the cross-checks run.
- D72 Counsel flags: Rule gains counsel_flags, a tuple of CounselFlag {id, text}, default empty. id matches ^[a-z][a-z0-9_]{0,63}$; text is non-empty; ids are unique within a rule, and a duplicate is a RuleError naming the rule. Nothing renders them in DS3a.
  - Reason: flags must travel with the rule to the output, not live only in docs.
- D73 Product X:
  - att-lineage gains coverage: upstream.
  - att-provider becomes scope providers, coverage upstream; evidence unchanged.
  - New att-developers (developers, product-x, upstream, documented), att-controllers-source-co (controllers, source-co, upstream, documented) and att-controllers-vendor-co (controllers, vendor-co, the entity e-provided points to; upstream, declared).
  - matches.yaml gains screening scr-dhs (us-dhs-2026-01-named-source, documented).
  - New setting-agency-it.yaml: context.civilian_agency_it_or_procurement true, context.nss_or_sci_system false, context.used_to_provide_to_civilian_agencies true, each declared.
  - Nodes and edges unchanged (9 and 10); 5 attestations. New evidence blocks are recorded_on 2026-11-29, which amends D55's single date for these blocks only.
- D74 Identity terms: no new property in the graph, match or setting schemas contains name, label, nationality, citizen, ethnic, language or country (D56). The D56 test now also covers the MatchFile and SettingFile schemas. Setting facts are keyed by the fact string, not by a "name" field.
  - One exemption, keyed to its exact location: the printed_names property of the Match model in the match schema. Reason (D62, D63): printed_names refers to the order's own printed text, not an identity field. A property named printed_names anywhere else (graph schema, setting schema, or another model in the match schema) still fails. The test also fails if the exempted property no longer exists, saying the exemption is stale and should be removed.
- This closes the D48 open item on the user-supplied setting-facts file.

Open items:
- DS3b uses coverage, the scopes and screenings in the FALSE walk.
- DS3b renames the register's software.provider_and_control_record_declared_complete to match the providers and controllers scopes, and the FALSE walk for the affiliate facts uses providers on the software, controllers on each provider and on the named source, and the screening.
- DS6 renders counsel flags (JSON and memo).
- Multiple attestations per scope and subject stay out of v0 (D52 item).

## 2026-11-29 (DS3b): graph-to-facts mapping
- D75 Shape: src/downstream/facts.py holds a fact-spec table, data only (frozen pydantic models, no lambdas), one entry per fact: fact string, pattern type and parameters, memo label, and fact-level counsel flags (core.rules.CounselFlag). It exports SUPPLIED_FACTS (the supplied entries, for load_settings' allowed argument). derive_facts(graph, subject_id, matches, record, setting) returns a FactSet: facts (fact string to core Fact), derivations (fact string to Derivation), unassessed_paths and unassessed_truncated. Only matches and screenings for record's id count. Every table fact is emitted; UNKNOWN is explicit (grade None), and a supplied fact left out of the setting is UNKNOWN. derive_facts refuses, in one FactsError listing every problem: a subject missing or not software; a match file whose graph_id is not the graph's; a setting whose subject is not subject_id. A record with no match and no screening is not an error.
  - settings.py gains LoadedSetting {setting_id, subject, facts} and load_setting_file, which derive_facts takes, so the setting's subject can be checked. D71's load_settings is unchanged: same signature, and it returns load_setting_file(...).facts.
- D76 The algorithm (D33 made exact). Grades rank by GRADE_RANK. A path's grade is its weakest link; a fact's grade is that of its strongest qualifying path ("weakest link on the strongest path", D33). Links are edges plus the match, which counts as the last link of any path ending at a named source. Node evidence grades are not links: a node's evidence records what it is, not the relation. Edges are followed in stored direction, allowed kinds only, never revisiting a node within one path (cycles are possible outside LINEAGE_KINDS).
  - TRUE: at least one qualifying path. FALSE: no qualifying path at any grade, and the pattern's completeness evidence is present, graded at the weakest piece used, taking the strongest available piece for each requirement. UNKNOWN otherwise. A path plus completeness evidence is TRUE.
  - Reason for completeness evidence and screening: a missing edge or a missing match is uninformative (D33).
  - Derivation: value and grade; for TRUE, the reported path (strongest, then fewest edges, then sorted edge ids) as ordered edge ids, the match id and the path length in edges; for FALSE, the attestation and screening ids used; for UNKNOWN, sorted plain-word reasons; and the fact's flag ids.
- D77 Coverage (D66, D67). A lineage, developers or providers attestation covers its subject and, with coverage upstream, every node reached from it over LINEAGE_SCOPE_KINDS edges. A controllers attestation covers its subject entity and, with coverage upstream, every entity with a chain of controls edges leading to it (controls edges run controller to controlled). A requirement "node N covered by scope s" is met by the strongest attestation of scope s that covers N.
- D78 Named-source nodes. S is the set of entities with a match to the record. A named-source model, dataset or tool is a node with a developed_by edge to an entity in S; for the end node of software.incorporates_named_source_software only, a provided_by edge to S also counts. Every FALSE that depends on an entity not being in S needs the record's screening (D70).
- D79 Pattern types (subject = the assessed software node).
  - DIRECT_PARTY(P), P provided_by or developed_by: TRUE if the subject has a P edge to S. FALSE needs the subject covered by providers or developers, and the screening. Facts: software.provided_by_named_source, software.developed_by_named_source.
  - AFFILIATE_PARTY(P): for each entity V not in S that the subject's P edges reach, C(X) = X plus every entity with a controls chain to X. TRUE if an S-entity is in C(V), V is in C(s) for some s in S, or a third entity is in both. Grade: maximin over the P edge, the controls edges used and the match. FALSE needs the subject covered by the P scope, every entity in C(V) and in C(s) covered by controllers, and the screening. Owns edges are never read as control. Facts: software.provided_by_affiliate_of_named_source, software.developed_by_affiliate_of_named_source. Readings, flagged: indirect control through chains (indirect_control); ownership not read as control (owns_not_control).
  - LINEAGE_WALK(segments, contains, end): an ordered segment path from the subject, optionally containing one edge of a given kind, to an end node passing the end test, then its developed_by (or, where allowed, provided_by) edge to S and the match. The walk set W is the subject plus every node reachable by a prefix of the segments. FALSE needs every node in W covered by lineage, every possible end node in W covered by developers (and providers where provided_by is allowed), and the screening. Facts:
    - software.incorporates_named_source_model: [incorporates 1+], end a model developed by S.
    - software.incorporates_model_derived_from_named_source_model: [incorporates 1+, derived_from 1+], end a model developed by S.
    - software.is_third_party_implementation_of_named_source_model: [incorporates 1+, derived_from 0+], end a model developed by S. Reading, flagged implementation_pattern.
    - software.incorporates_named_source_software: [incorporates 1+], end a software node provided or developed by S. Reading, flagged component_as_provided.
    - reading_b facts, [LINEAGE_SCOPE_KINDS 1+] in any order, end a model, dataset or software node developed by S, each containing one kind: software.lineage_to_named_source_includes_distillation (distilled_from), software.lineage_to_named_source_includes_training_on_outputs (trained_on_output_of), software.lineage_to_named_source_includes_tool_use (developed_with_tool), software.lineage_to_named_source_includes_code_use (uses_code_from; reading, flagged code_first), software.lineage_to_named_source_includes_dataset_training (trained_on).
    - Every LINEAGE_WALK fact counts a path of any length: a reading, flagged lineage_depth.
  - SUPPLIED: context.civilian_agency_it_or_procurement, context.nss_or_sci_system, context.used_to_provide_to_civilian_agencies; value and grade from the setting, UNKNOWN if absent.
- D80 Fact-level counsel flags, exact text: lineage_depth, indirect_control, owns_not_control, implementation_pattern, component_as_provided, code_first (the texts are in src/downstream/facts.py, and a test pins each one character for character). Each derivation lists its fact's flag ids. Rendering is DS6.
- D81 Unassessed paths. After removing every edge on the reported path of every TRUE fact (for affiliate facts, the P edge and the controls chains used), the shortest simple path from the subject to any entity in S, over remaining edges of every kind taken as undirected (ties: fewer edges, then sorted edge ids), is reported with each edge's kind and its edges removed; repeat until none is left or 20 are reported (truncated is flagged). It changes no fact. The paths share no edges, so overlapping routes are not all shown: the list is for visibility, not completeness. Reason: what the tool does not model stays visible.
- D82 Facts register: rows for software.developed_by_named_source, software.developed_by_affiliate_of_named_source, software.incorporates_named_source_software, software.lineage_to_named_source_includes_code_use and software.lineage_to_named_source_includes_dataset_training (read by: pending DS3c rule files). Every software. row's "Derived from" states the settled pattern and its status is "settled (DS3b)". The two completeness rows leave the software. table for a new "Completeness inputs (not facts)" table (the four attestation scopes and the screening statement). Reason: they were never facts (D33). context.nss_or_sci_system's memo label names both wordings. A test pins the table's software. and context. facts to the register's.
- D83 No source names: nothing in src/, including flag texts and memo labels, contains an excluded-source search term (D64).
- D84 Five reading_b facts are renamed, with patterns unchanged: software.lineage_has_distillation_from_named_source_model to software.lineage_to_named_source_includes_distillation; software.lineage_has_training_on_named_source_outputs to software.lineage_to_named_source_includes_training_on_outputs; software.developed_with_named_source_tool to software.lineage_to_named_source_includes_tool_use; software.lineage_uses_named_source_code to software.lineage_to_named_source_includes_code_use; software.lineage_trained_on_named_source_dataset to software.lineage_to_named_source_includes_dataset_training. Each Meaning now reads "A lineage path from the software to a named-source model, dataset or software node includes at least one <step> step; the node at that step need not itself be the named source's.", and each memo label "Lineage path to the named source includes <step>".
  - Reason: under the agreed "contains" pattern (D79) the fact tests only that a path to a named-source node includes a step of that kind, not that the step's own node is the named source's; the old names and meanings claimed more than the fact tests, and the memo prints raw fact names until DS6.
  - A test pins each table memo label to the register's Memo label.
- This closes the D33 and D52 open items on how attestations make derived facts FALSE (D76-D79), the DS3a open items on using coverage, scopes and screenings and on the provider_and_control rename (D77, D79, D82), the D30 depth and control-chain items as readings (lineage_depth, indirect_control), and the DS0 open items on the reading_a and reading_b graph patterns and on which reading covers uses_code_from and trained_on (D79, reading_b, code_first).

Open items:
- DS3c: rule files, and which facts each reading reads.
- DS6: rendering of derivations, counsel flags, path length and unassessed paths.
- v0.1: a depth sensitivity line (how the result changes if lineage depth is capped).
- DS3c updates the register's Read by cells (EXCLUDE narrow and broad, REMOVE reading_a and reading_b) and the DS0 rules' fact names.

## 2026-11-30 (DS3c): DHS rule files
- D85 Rule files. rules/ holds US-DHS-2026-01-APPLIES, -EXCLUDE and -REMOVE (version 1.0.0, regime US-DHS, in_force, applies_to software, unless [], clock null, no min_grade on any leaf), with source fr-2026-21447 and the govinfo URL of the source record.
  - APPLIES: binding none; trigger all [context.civilian_agency_it_or_procurement, not context.nss_or_sci_system]; effect WITHIN_APPLIES_TO. Flags: secure_vs_sensitive, ict_definition, termination_1328.
  - EXCLUDE: binding APPLIES; narrow = any [provided_by_named_source, provided_by_affiliate_of_named_source]; broad = narrow's facts plus developed_by_named_source, developed_by_affiliate_of_named_source, and all [is_third_party_implementation_of_named_source_model, context.used_to_provide_to_civilian_agencies]; effect EXCLUDE_FROM_CIVILIAN_PROCUREMENT. Flags: bundled_readings, entity_limb, anchor_name, exceptions, termination_1328.
  - REMOVE: binding APPLIES; reading_a = any [provided_by_named_source, provided_by_affiliate_of_named_source, incorporates_named_source_model, incorporates_model_derived_from_named_source_model, incorporates_named_source_software]; reading_b = reading_a's five plus the five lineage_to_named_source_includes_* facts; effect REMOVE_FROM_CIVILIAN_IT. Flags: scope_limb_wording, anchor_name, exceptions, termination_1328.
  - The reading summaries and the rule-level flag texts are as written in the rule files.
  - REMOVE reading_a's summary was reworded at review to separate Required Action 2's first limb from 'developed using' and to name components.
  - REMOVE's scope_limb_wording flag was corrected at AM's review: the Scope paragraph's exclusion limb (1) also says '-affiliated entities'; only its removal limb (2) says 'entities'.
  - Effective (all three): from 2026-07-24, to null, published 2026-10-20; basis = the D35 text plus a sentence on 41 U.S.C. § 1328 (the subchapter containing § 1323 "shall terminate on December 31, 2033"; to is left null because the order prints no end date and the effect on orders under § 1323 is not stated; flag termination_1328).
  - Verification: verified, last_verified 2026-11-30, by AM. "verified" means AM read each rule file against the order on that date.
  - US-DHS-2026-01-EXCEPTION gets no rule file (not built in v0).
- D86 Citation.extract_heading (C2): non-empty text or null, default null; the loader checks only that it is non-empty when present. schemas/rule.schema.json is regenerated; existing fixtures are unaffected.
  - Reason: the hash test needs the link from a rule to its extract in the rule itself; primary stays a printable pinpoint.
- D87 Quote hashes (Q12/Q12a): scripts/quote_hash.py finds the one line in notes/b1-extracts.md that is exactly "### <heading>" or "#### <heading>" (no match or two matches fails). The Text field runs from just after `- Text: "` to the closing `"` on the last line before the next line matching ^- [A-Z][A-Za-z ]*: (or the next heading, or the end of the file). Indentation is kept as stored, LF, no normalisation, no trailing newline; a last line not ending in `"` fails. The hash is "sha256:" + the hex digest of the UTF-8 bytes. It can be run as a script or imported. Every rule's pinpoint_quote_hash was produced by the script, never typed, and tests/test_quote_hash.py recomputes each one.
- D88 Facts check: a test checks that every fact any rule in rules/ reads is in FACT_SPECS and is a row in docs/facts-register.md.
- D89 Docs: docs/ds0-rules.md now matches the rule files (readings, facts read, completeness inputs, exemptions, basis, open points marked with decision and flag). The US-DHS-2026-01-EXCEPTION entry is filled as "not built in v0", with its reasons and a quote of "Order, Exceptions, full section" copied by script (indent kept). docs/facts-register.md Read by cells give each rule's readings, and the context. rows are settled (DS3c).
- D90 Product X end to end (tests/test_product_x_rules.py, as_of 2026-11-30): base EXCLUDE DOES_NOT_APPLY with the readings agreeing; REMOVE UNSETTLED, reading_a DOES_NOT_APPLY and reading_b APPLIES on software.lineage_to_named_source_includes_training_on_outputs. Twelve one-change variants are pinned (suspected edge, missing attestations or screening, incorporated named-source model or software, three control shapes, an owns stake, NSS, missing setting fact, distillation, code use).
- This closes: the DS0 items on the EXCLUDE and REMOVE readings (footnote 13, "their products" vs "provided by", scope limb wording) and on the US-DHS-2026-01-EXCEPTION entry (task G); D36's note on the 60-day sentence (recorded on the not-built exception); D34's register test (D88); and the DS3b open items (rule files and which facts each reading reads; Read by cells and DS0 fact names).

Open items:
- DS6: rendering of counsel flags, reading labels, and the case of an UNSETTLED rule where one reading is INSUFFICIENT_FACTS (missing facts).
- Q10c: whether the product fits "information and communications technology" under § 4713 (v0.1).
- Open point (i): which printed name anchors the affiliate test.
- Open point (iii): "controls or can control" (DS4 revisit, D50).

## 2026-11-30 (DS4a): sources and data for P.L. 119-60 s. 1532 and s. 6604 and the DoW SAM.gov record
- D91 DS4 is split: DS4a sources and data (this milestone); DS4b-core (C1 schema: funds and supports edges, with an optional `through` list on both and a required `supports.means`; owners, funders and supporters scopes); DS4b-mapping (facts, patterns, record roles); DS4c (s. 1532 and DoW rules, Product X divergence). DS4a makes no rule, fact, schema or mapping changes.
- D92 Sources.
  - pl-119-60: the whole PDF is stored in sources/text/pl-119-60.pdf, copied byte for byte with cp and the hash re-checked after the copy; sha256 is of the stored file. The title was read from p. 1 with macOS PDFKit (pdftotext is not installed here); line 1 and the title are joined with ': ' (not printed).
  - sam-dow-exclusion-2026-11-27: stored: false. The saved PDF stays off the repo (its footer, like every SAM.gov page, mentions Controlled Unclassified Information); sha256 is of that saved copy. Only the copied record text is in notes.
  - Viewing details and the not-amended note are YAML comments in the source records; no schema change.
- D93 Extract cut rules and coverage hashes.
  - Extracts are copied by a one-off script (not committed), never retyped. No character, quote or spacing changes, except: blank lines removed; the two "[page break: ...]" lines in the s. 1532 file removed; the leading four spaces removed from the SAM lines. Heading lines (section, subsection, paragraph) go with the first entry under them.
  - All sixteen entries are in house style: first line on the Text line, continuation lines with the two-space indent (unindented, the DoW fields entry's "- Label:" lines would read as fields under D87). quote_hash.py is unchanged.
  - Coverage hashes, pinned in tests/test_ndaa_dow_records.py: read each entry's Text field as quote_hash.py does; assert every continuation line starts with two spaces and remove exactly those two; join a group's de-indented texts with "\n" in entry order; sha256 of the UTF-8 bytes. s. 1532 (nine entries) 6224386e63025e862cb1c6fd004308421f289163d9d79a54573e3763d9a56b8f; s. 6604 (five entries) d47ae8fae933390d04aeb7b69cb94a2c924ce28cde7d6b1b3eb36d91c46f9f49; Additional Comments e5e587d5b8bc6c273ec15fa6823d13afaa2a1bc3b18b3b121fee2cef3bb8b8ee; fields 5c4868e2cf6366a8b65c72f2ee3f62cfb3472571aca31d5561aa4a3503abb8ad. These equal the hashes of the cut extracts before indenting.
  - Raw house-style quote hashes: Additional Comments sha256:02bd7a6c606f5069541da82d754cf303482dcd23df8c60ae8255a50ff0792427; fields sha256:fc5092fc33c67a7939ec25df04a3d5f7bedeed433197cac50c6f3d494282e8f8.
- D94 Capture record (task C).
  - pl-119-60 sha256 5e9498daff9caa63fd1bd9415501a4406c9525352236331e5aad37c19d099b27.
  - Extracts: s. 1532 676ec9cf4c29b5385e145789b65604d641cda309862b479e3bb83137eb474447; s. 6604 47d7d527864d7e4ee08573686b9670915f7d12cd449ca9da289c2cc8a76abd38; SAM notes d427edb383b840ffe22e3c225c6c63497b5ac30898a277cff652e32d7f64bb04.
  - Both extracts checked by AM against the page images 2026-11-30; their "NOT YET CHECKED" header line was left unedited to keep the hash.
  - DoW record text (notes lines 13-24, 44-46, 49-80, 87-93) checked by AM against screenshots 13.37.32 and 13.38.18 on 2026-11-30.
  - s. 1532 and s. 6604 unamended as of P.L. 119-149 (checked 2026-11-28); re-check before publishing.
- D95 D59 amended: one record per named source per order, plus at most one listed-affiliates record per order where the order prints a list. Regime is any regime id, not only US-DHS.
- D96 Records (data/excluded-sources/).
  - us-pl-119-60-s1532-c2a ("DeepSeek") and us-pl-119-60-s1532-c2b ("High Flyer"): regime US-NDAA-1532, order_source_id pl-119-60, from s. 1532(c)(2); status verified. Search terms: deepseek; high flyer.
  - us-dow-fascsa-named-source (record_name, defined_term, cross_reference_aka) and us-dow-fascsa-listed-affiliates (affiliate_01 to affiliate_14, split from the comments by script; affiliate_12 repeats affiliate_08, kept as printed): regime US-DOW, order_source_id sam-dow-exclusion-2026-11-27; status "secondary" (record text, not the signed order). Search terms: deepseek; and deepseek, high-flyer, highflyer, huanfang, magic square, chengcai, chengpu, chengxin, cheng'en, chenghe, huiyi jiangchen.
  - All four: last_verified 2026-11-30, by AM ("verified" means AM checked the records against the notes entries on that date).
  - DS4c's DoW rules will carry status "secondary" and a counsel flag that the text is the SAM.gov record's Additional Comments field, not the signed order.
- D97 s. 6604: no rule in v0. The extract is committed as the statutory basis for the DNI row of the DS0 known-regimes table.
- D98 Search terms (D64): no search term in src/, scripts/ or rules/, and none in notes headings (rules will cite them).
- D99 Tests.
  - tests/fixed_dates.py holds RECORDS_TODAY (2026-11-30, equal to the records' last_verified). Real-record loads in test_excluded_sources.py, test_no_source_names.py, test_product_x.py and test_product_x_facts.py use it; synthetic tests keep their dates.
  - test_real_records_load_with_no_warnings is renamed test_real_records_load_with_expected_warnings: the exact set of five record ids, NOT_VERIFIED for the two DoW records only, no warning for any verified record.
  - tests/test_stored_source_hashes.py re-hashes the text_file of every source record with stored: true against its sha256 (18 records).
  - New-record printed-name checks collapse whitespace runs (spaces and line breaks) to one space on both sides; the DHS check stays exact.

## 2026-11-30 (DS4b-core): funds and supports edges, owners, funders and supporters scopes
- D100 New edge kind funds: entity -> entity, from the backer to the backed (the same direction as controls). Fields: the common edge fields and through. No amount, percent or date fields.
- D101 New edge kind supports: entity -> entity, backer -> backed. Required means: non-empty text after stripping whitespace, describing the support. Optional through. No amount or date fields.
- D102 through (funds and supports only): an ordered list of entity ids, the route of traced funding or support; default empty, meaning direct. Every id must exist and be an entity node; neither endpoint of the edge may appear in it; no id may repeat. through ids are not edges and create no edges. funds and supports, like owns and controls, may form cycles.
- D103 Uniqueness: for funds and supports the duplicate-edge key is (kind, from, to, through), so a direct and a traced edge between the same pair can coexist (as owns edges may differ by basis). Exact duplicates are refused. Other kinds keep their key.
- D104 Scopes owners, funders and supporters, entity subjects only (any other subject kind is refused, as for controllers). owners covers owns edges into the subject (direct), or into it and every entity above it through chains of owns edges (upstream); funders the same over funds edges; supporters over supports edges. Each scope covers exactly one edge kind and is never widened (D67): owners never covers controls, funds or supports edges, and so on. through lists are not walked and confer no coverage.
- D105 Exception to "no mapping changes": src/downstream/facts.py changes in one place. _coverage gains the three scopes at node level, mirroring controllers (direct: the subject; upstream: plus every entity reached by walking that scope's edge kind backwards), with the helper _entities_above. A public scope_coverage(graph) exposes it for tests. No fact spec, pattern, completeness need, record role or rule changes; those remain DS4b-mapping. Reason: otherwise derive_facts raises on a graph carrying the new scopes, and coverage could not be tested.
- D106 Existing kinds, scopes and coverage are unchanged; Product X data and results are unchanged. schema_version stays 1 (every existing graph stays valid). schemas/graph.schema.json is regenerated. docs/facts-register.md's completeness-inputs table lists the three scopes as used by nothing yet.

Open items:
- DS4b-mapping builds the facts that use owners, funders and supporters coverage and through routes. Design settled before DS4b-mapping: traced routes count under both readings; chains of separately recorded funds or supports edges count only under the broad reading.
- funds and supports edges appear in D81 unassessed paths (every edge kind is walked). This is deliberate: unassessed paths show funding and support routes that no TRUE fact explains.

## 2026-12-01 (DS4a2): sources and notes for the "artificial intelligence" definitions
- D107 Purpose: P.L. 119-60 s. 1532(c)(1) defines "artificial intelligence" by reference to 15 U.S.C. 9401 and P.L. 115-232 s. 238(g). DS4c's s. 1532 rules are not marked Verified until both are committed. No rule, fact, record, schema or mapping changes.
- D108 Sources, both stored and copied byte for byte with cp, hash re-checked after the copy.
  - pl-115-232 (sha256 46927b5a8580d24789fde05d95a9b6b2edabda4396fe1c2d30545a7352c7563c): Star Print (corrected reprint, per the cover). Title read from p. 1 with macOS PDFKit as for pl-119-60 (D92); lines 2-3 joined with a space.
  - usc-15-9401 (sha256 d2ad2ae710daa4f1312098e50b612e872238d8a96987a34495f7c8d88250c5da): US Code 2024 ed., credit line Pub. L. 116-283, div. E, § 5002, 134 Stat. 4523; no amendment notes in this edition.
- D109 Extract rules. Copied by a one-off script (not committed) from the text below "--- TEXT ---" of AM's checked extracts (sha256 d84819bac36be8ce832c06404faa8db971c83295f501ee69b35486b49eaa5c10 and 89c4ccf1392961809dd3f56789010c7eb0552bb55a6ac377821df105eafe9b75): blank lines and the "[page break: ...]" / "[column break: ...]" lines removed; house style as D93; no other change. s. 9401: each column of p. 2569 cut with a crop box (pdftotext's default mode interleaves the columns); one labelled correction in the extract, 'humanbased' (text layer) to 'human-based' (as printed, AM's check 2026-12-01). U.S. Code entries use Page "PDF p.N / US Code 2024 ed. p.N".
- D110 Coverage hashes (method of D93), pinned in tests/test_ai_definition_extracts.py: P.L. 115-232 s. 238(g) cecea78c6cc6be9a3770cfc39097a309d2bb9c66cea87cf7b821d30db26d7168 (16 lines); 15 U.S.C. 9401(1)-(3) 20cea15bb29f62d0bd1d50e37c8ae077415b3d23ac5183aced4ef108201db6e0 (20 lines). The stored-source hash test now covers 20 records.
- D111 Amendment status and pending checks. s. 238(g): not marked amended in the current statutory note and identical to the enacted text (checked 2026-12-01 against a secondary reproduction); official OLRC check pending; a FY2027 NDAA floor amendment (16 Jun 2026) would redesignate s. 238(f) and (g), enactment not checked. 15 U.S.C. 9401: title 15 not listed as positive law (to confirm), so the Code is prima facie evidence; OLRC currency check pending. Re-check both before publishing.

## 2026-12-01 (DS4b-match): match bases, listed models and applications, screening bases
- D112 Records gain listed_kind: "entity" (default) or "asset". An asset record lists models or applications; an asset is a model or software node. Existing records are unchanged and stay entity records.
- D113 Records gain match_bases (default empty): a list of {basis, extract_heading, page}, basis one of successor, documented_affiliate, documented_alias, each citing the notes entry that supports it. Entity records only; an asset record with match_bases is refused. No basis may be declared twice.
- D114 Match gains basis (default printed_name; allowed printed_name and the three D113 bases) and note (required, non-empty, when basis is not printed_name). printed_names stays required; for a non-default basis it cites the record's printed names that the entity succeeds, is affiliated with, or is another name of. A non-default basis must be declared in the record's match_bases. A Match against an asset record is refused.
- D115 MatchFile gains asset_matches (default empty): {id, node, excluded_source, printed_names (at least one, no repeats), basis (declared_name or published_hash), note (required), evidence}. The node exists and is a model or software node; the record's listed_kind is asset; each printed name is in the record; one asset match per (node, record); ids are unique across matches, asset_matches and screenings.
- D116 Screening gains bases_checked (default empty, no repeated value). Entity record: empty means printed names only; any value is printed_name or a basis the record declares. Asset record: required, non-empty, a subset of {declared_name, published_hash}; the statement means every model and software node was checked.
- D117 Exception to "no mapping changes" (fail closed): derive_facts raises FactsError naming the record when the record's listed_kind is asset, or when any match for it has a basis other than printed_name; such records and matches are not yet read by the mapping (DS4b-mapping). bases_checked is not read yet. No other mapping change.
- D118 D59 (as amended by D95) amended again: one record per named source per order, plus at most one listed-affiliates record per order where the order prints a list, plus at most one listed-assets record per order where the order prints a list of models or applications.
- D119 Data. New record us-dow-fascsa-listed-models-apps: listed_kind asset; regime US-DOW; order_source_id sam-dow-exclusion-2026-11-27; listed_01 to listed_13 copied by a one-off script (not committed) from the Additional Comments Text (de-indented, lines joined with single spaces, text after the second "include, but are not limited to:" up to " This order applies", split on "•", stripped, empties dropped, final "." removed); kept as printed, including "and variants" and "Rl". Search terms deepseek, janus. us-dow-fascsa-named-source gains match_bases successor, documented_affiliate, documented_alias; us-dow-fascsa-listed-affiliates gains successor, documented_alias; each cites the Additional Comments entry and its page. All three DoW records: status secondary, last_verified 2026-12-01, by AM.
- D120 Tests. RECORDS_TODAY is 2026-12-01; the real-record load in test_product_x_rules.py uses it (its rule-pack load keeps 2026-11-30). test_real_records_load_with_expected_warnings expects six record ids and NOT_VERIFIED for the three DoW records only. tests/test_dow_listed_models.py also checks that each match_bases page equals its notes entry's Page. tests/test_graph.py exempts ("match", "AssetMatch", "printed_names") from the identity-term check: it holds ids of entries printed in an order's list of models and applications (D115), not name text, on the same basis as Match.printed_names (D62, D63). Product X data, the DHS record and the s. 1532 records are unchanged; Product X results are unchanged.

## 2026-12-01 (DS4-docs): documentation pass; s. 1532 discretionary limb
- D121 S. 1532's discretionary limb ((a)(2), (a)(3)(B); "covered artificial intelligence company", (c)(4)) is not built in v0: it has effect only if the Secretary of Defense issues guidance under (a)(2), and a web search on 2026-12-01 found none. It is listed in the DS0 known-regimes table; the s. 1532 rules (DS4c) will carry a rule-level counsel flag on it. No location field is added (D56 unchanged). Task G: re-check for guidance before publishing.
- D122 Documentation pass: .gitignore excludes .claude/settings.local.json; plan.md rows B1 and DS5 updated; graph.py module docstring corrected on edge direction (no code change). owns edges run from the owner to the entity owned; the code, the Product X example and the tests already use this direction, and D104 presupposes it, but no earlier decision stated it.

## 2026-12-02 (DS4b-mapping-1): s. 1532 facts, developer-limb pattern, record roles, legal-gap codes
- D123 Fact tables per regime. FACT_SPECS stays the DHS table, unchanged (16 entries). S1532_FACT_SPECS holds 18 entries (16 derived, 2 supplied). FACT_TABLES, a plain dict, maps "US-DHS" to FACT_SPECS and "US-NDAA-1532" to S1532_FACT_SPECS; derive_facts selects the table by record.regime and refuses a record whose regime has no table, naming record and regime, in the same FactsError as the other input problems and before any fact is derived. The DoW records stay refused until DS4b-mapping-2. SUPPLIED_FACTS is the union of all tables' supplied entries; ALL_FACT_SPECS (all tables) is what the register tests compare against. Tests that use synthetic TEST-regime records add "TEST" -> FACT_SPECS with an autouse monkeypatch fixture; production code has no TEST entry, and a test checks FACT_TABLES has exactly the two keys.
- D124 Record roles (src/downstream/roles.py). RECORD_ROLES maps us-dhs-2026-01-named-source to dhs, us-pl-119-60-s1532-c2a to c2a and us-pl-119-60-s1532-c2b to c2b (data only). derive_role_facts runs derive_facts once per record and returns a RoleFactSet: derived facts and derivations keyed "<role>.<fact>"; supplied context. facts unprefixed and present once; unassessed paths and truncation keyed by role. Two runs that give the same context fact must give equal derivations (value, grade, reasons and flags); otherwise FactsError naming the fact. Refused in one FactsError: no records; a record id with no role; the same role twice. derive_facts keeps its signature and unprefixed output; the DHS rules are untouched.
- D125 DEVELOPER_LIMB pattern (data only): reach, limb and threshold; a validator requires a threshold for stake_equity and stake_any_basis and refuses one for every other limb. S = the entities matched to the record (D78). Reach is_or_incorporates: simple walks from the software over incorporates edges; the end nodes are every model reached in one or more steps and every software node in the walk set (the software included) that has an incorporates path to a model. Reach incorporates_derived: incorporates edges one or more, then derived_from edges one or more; the end nodes are the models reached after at least one derived_from step. Only nodes that pass the end test are end nodes. D, the developer of an end node, is the entity on its developed_by edge; each developed_by edge is a separate candidate. Limbs (s in S): developed_by (D in S); owned_by (an owns edge s -> D, any percent, any basis); stake_equity (an owns edge s -> D, basis equity, percent at least the threshold); stake_any_basis (an owns edge s -> D, any basis, percent at least the threshold); funded_by and supported_by (one funds or supports edge s -> D, with or without a through list); funded_through_chain and supported_through_chain (a simple path of two or more such edges from s to D; a single edge never counts). Owns, funds and supports run backer -> backed (D100-D102, D122); an edge from D to s never counts. A candidate path is, in order: the walk edges; for a software end node, an incorporates path from it to a model; the developed_by edge; the limb's edges, from the edge into D outward to s; and the match as the last link. The whole candidate is a simple path: a software end node's path to a model may not revisit a node of the walk. All such paths are candidates, so the strongest one is used. Grading as D76: weakest link; fact grade = strongest candidate; ties by fewer edges, then sorted edge ids. TRUE: at least one candidate.
- D126 Legal gaps and fact gaps (stake limbs only; only when the fact is not TRUE). Derivation gains legal_gaps, a sorted tuple of codes (default empty), separate from reasons. Codes: indirect_stake_method_not_stated, when a simple path of two or more owns edges runs from some s to the developer of some end node (any basis for stake_any_basis; for stake_equity every link equity or unknown); stake_aggregation_not_stated, when for the developer D of some end node two or more distinct entities in S each hold a direct owns edge to D below the threshold on the same known basis the limb counts (stake_equity: equity; stake_any_basis: equity or voting) and their percents on that basis total at least the threshold. Equity and voting are never summed with each other. An unknown basis is a missing fact, not a basis of its own. Fact gaps (a reason, no code): for stake_equity, an owns edge s -> D at or above the threshold with basis unknown, reason "owns edge <id>: <s> holds <percent> percent of <D> on an unknown basis"; and, for both stake limbs, for the developer D of an end node for which no legal-gap code fires and each basis b the limb counts, if the direct owns edges below the threshold from entities in S to D on basis b, plus every direct owns edge below the threshold from entities in S to D with basis unknown, together reach the threshold, reason "<D>: owns edges <ids> reach <threshold> percent only if the stakes on an unknown basis are <b> stakes". This applies whether the edges come from one entity in S or several. Precedence: TRUE over any gap; a legal gap or fact gap over FALSE. An UNKNOWN derivation lists its codes in legal_gaps and its fact-gap and missing-coverage reasons together, sorted, in reasons.
- D127 FALSE for DEVELOPER_LIMB: no candidate, no legal gap, no fact gap, and all completeness evidence present, graded at the weakest piece used (the strongest available piece per requirement): lineage coverage of every node in the walk set (D79; this is what rules out unrecorded end nodes); developers coverage of every end node; for each developer D of an end node: owners coverage (direct suffices) for owned_by; owners coverage with coverage upstream for the two stake limbs; funders (direct suffices) for funded_by; funders upstream for funded_through_chain; supporters (direct suffices) for supported_by; supporters upstream for supported_through_chain; nothing more for developed_by; and the record's screening (D78). An upstream requirement is met only by an attestation with coverage upstream that covers D (on D itself or on an entity below D through that scope's chains); a missing one gives the reason "<D> is not covered by an upstream <scope> attestation".
- D128 Counsel flags. Static, on every derivation of the fact (D80): funded_by_undefined on the funded_by facts; funded_by_undefined and funding_chain on the funded_through_chain facts; supported_by_undefined on the supported_by facts; supported_by_undefined and support_chain on the supported_through_chain facts. Situational: indirect_stake and stake_aggregation are not fact-level flags; a stake derivation lists each only when its code is in legal_gaps. Texts are in src/downstream/facts.py, pinned character for character by tests.
- D129 Threshold as data (D29): STAKE_THRESHOLD holds Decimal("20"), citation "P.L. 119-60 s. 1532(c)(2)(B), 139 Stat. 1158", extract heading "P.L. 119-60 s. 1532(c)(2)" and the printed words "at least a 20 percent stake". Labels and flag texts that state the figure are built from it; 20 appears nowhere else in mapping code. Tests pin the constant to the four stake rows of the register and find the printed words in that notes entry's Text (whitespace runs collapsed); boundary tests at 20 and 19.99.
- D130 Unchanged: the D117 guard (s. 1532 records use printed names only); bases_checked not read; FACT_SPECS, DHS outputs, Product X data and results; no rule files; no change to src/core/. Nothing in src/ contains an excluded-source search term (D64, D83).

Open items:
- DS4b-mapping-2: DoW fact tables; match bases; asset matches; setting facts; the consistency check.
- DS4c: the check that rules read only role-prefixed facts; the DHS rules move to the "dhs." prefix.
- DS6: rendering of legal_gaps and situational flags.
- Every model node, and every software node with an incorporates path to a model, is treated as artificial intelligence; DS4c's s. 1532 rules carry the approved rule-level flag ai_definition_convention.
- "Successor artificial intelligence" has no separate effect in these facts; DS4c's s. 1532 rules carry the approved rule-level flag successor_ai.

## 2026-12-02 (DS4b-mapping-2): DoW facts, match bases, asset matches, setting check
- D131 Fact tables by (regime, listed_kind). FACT_TABLES maps ("US-DHS", "entity") to FACT_SPECS, ("US-NDAA-1532", "entity") to S1532_FACT_SPECS, ("US-DOW", "entity") to DOW_ENTITY_FACT_SPECS and ("US-DOW", "asset") to DOW_ASSET_FACT_SPECS. derive_facts selects by (record.regime, record.listed_kind) and refuses a record with no table, naming the record, its regime and its listed_kind ("record <id> (regime <R>, listed_kind <K>) has no fact table"). Test fixtures key ("TEST", "entity"). ALL_FACT_SPECS lists each distinct FactSpec once; the four DoW setting specs are the same objects in both DoW tables. This replaces D117's asset-record refusal: an asset record of any other regime is refused because it has no table. Amends D123.
- D132 DoW entity table (dow_named, dow_listed). S is every entity matched to the run's record, on any basis the record declares (D113, D114). E1 software.incorporates_model_developed_or_provided_by_named_source: LINEAGE_WALK [incorporates 1+], end a model, end parties developed_by and provided_by. E2 software.incorporates_model_derived_from_model_developed_or_provided_by_named_source: [incorporates 1+, derived_from 1+]. E1 and E2 reuse LINEAGE_WALK unchanged, including developers and providers coverage on end-kind nodes that cannot end the walk. E3 and E4 (the control-affiliate facts) use AFFILIATE_LINEAGE (D133) over the same two segment lists. Then the four setting facts (Supplied). Static flags: otherwise_provided on all four; ownership_not_control also on E3 and E4.
  - Why the end test is model-only: the record covers artificial intelligence models "developed or otherwise provided by" the named source, not "artificial intelligence" as s. 1532 does. A software node is reached only on the way to a model.
  - Recording convention (register note 5): where the named source runs a service that serves a model, a provided_by edge from the model to the named source is recorded.
- D133 AFFILIATE_LINEAGE (data only: segments, end_kinds {model}, end_parties {developed_by, provided_by}, anchor_bases {printed_name, documented_alias}). Anchors are the entities in S whose match basis is in anchor_bases. A candidate is the segment walk to an end model, then an end-party edge to an entity V not in S, then a controls walk between V and an anchor a (as _affiliate_walks: a controls V, V controls a, or a third entity controls both), with a's match as the last link. The whole candidate is a simple path. Grading as D76; owns edges are never read as control. FALSE needs: lineage coverage of the walk set; developers and providers coverage of every end-kind node in it; controllers coverage of every member of C(V) for every entity V not in S on an end-party edge of any end-kind node in the walk set, not only the V on candidate paths; controllers coverage of every member of C(a) for every anchor a; and the screening (D135). No anchors is not an error: there is no candidate, and FALSE follows from the rest.
  - Why the anchors are only the named source's own matches on a printed name or a documented alias: the record attaches affiliates to "its", meaning the named source. Anchoring on successors, documented affiliates or listed entities would add a second construction step the record does not state, with a risk of over-inclusion.
- D134 DoW asset table (dow_assets) and ASSET_WALK (data only: segments, end_kinds). A1 software.is_or_incorporates_listed_model_or_application: [incorporates 0+], end a model or software node; the subject itself can be the end (an empty path). A2 software.incorporates_model_derived_from_listed_model: [incorporates 1+, derived_from 1+], end a model. Then the same four setting facts. A candidate is a segment walk to an end node with an asset match to the run's record, the asset match as the last link (graded as D76). FALSE needs lineage coverage of the walk set and the screening; no developers or providers coverage. An entity record's run never reads asset_matches, and an asset record's run never reads matches.
  - Recording convention (register note 5): only the listed model or application itself, or a variant the named source developed or provided, is asset-matched; a third party's derived model is reached through derived_from. This keeps third-party variants out of the narrow interpretation.
- D135 Screening bases (D116 applied). For every pattern that needs the screening, the screening counts only if it checked every basis that could make the fact TRUE. Entity record: required is {printed_name} plus the record's declared bases; checked is bases_checked, or {printed_name} if bases_checked is empty. Asset record: required is {declared_name, published_hash}. Each missing basis gives the reason "screening <id> did not check basis <basis>" and the fact is UNKNOWN, never FALSE. The DHS and s. 1532 records declare no bases, so they are unaffected.
- D136 Match basis on derivations, the tie-break and situational flags. Derivation gains match_basis: the basis of the match or asset match that ends the reported path. It is set on every derived TRUE derivation in every table and is None otherwise; supplied facts have no match. Reported path: strongest grade, then a printed_name match, then fewer edges, then sorted edge ids. Situational flags, listed after the static flags and only on a TRUE derivation whose reported path's match has that basis: successor gives successor_match; documented_affiliate gives documented_affiliate_match; documented_alias gives documented_alias_match; any asset match gives listed_asset_match. None of these is ever in a FactSpec's flags.
- D137 The D117 guard, amended. The refusal of matches on a basis other than printed_name stays for every table except those in MATCH_BASIS_TABLES (data: {("US-DOW", "entity")}). Its message is now "record <id>: match <m> has basis <b>; the record's fact table does not read match bases".
- D138 Setting consistency check. SETTING_IMPLICATIONS (data, in facts.py) holds two pairs: context.civilian_nss TRUE requires context.nss_or_sci_system not FALSE, and context.sci_system TRUE requires the same. derive_facts refuses a setting that breaks a pair, in its input FactsError ("setting <sid>: <a> is true but <b> is false"). A pair is checked only when both facts are present. settings.py is unchanged.
  - Why the check sits in derive_facts and not the loader: every derivation passes through derive_facts, so the check cannot be bypassed; and settings.py names no facts (D71).
- D139 Roles. RECORD_ROLES gains us-dow-fascsa-named-source -> dow_named, us-dow-fascsa-listed-affiliates -> dow_listed and us-dow-fascsa-listed-models-apps -> dow_assets. ROLE_OMITTED_FACTS (data) = {"dow_listed": E3 and E4}. derive_facts gains a keyword argument omit (default empty): facts in omit are not derived, do not appear in the result, and so never remove edges from the unassessed-paths search. An omit entry not in the record's table is refused. derive_role_facts passes each role's omissions. ROLE_TERMS fills the slot "{matched}": dhs, c2a, c2b and dow_named fill it with "the named source"; dow_listed with "a listed entity"; dow_assets has no term. ROLE_LABELS: dow_named "Named source", dow_listed "Listed entity", dow_assets "Listed model or application". resolve_text(role, text) fills the slot and raises ValueError if the text has the slot and the role has no term. Rendering is DS6. Every "<role>.<fact>" fits FactName (longest 116 characters).
- D140 Flag texts. New fact-level flags otherwise_provided and ownership_not_control (static), and successor_match, documented_affiliate_match, documented_alias_match and listed_asset_match (situational, D136). The texts are in src/downstream/facts.py and pinned character for character. The six s. 1532 flag texts (indirect_stake, stake_aggregation, funded_by_undefined, supported_by_undefined, funding_chain, support_chain) changed under the style revision of 2026-12-02: "draws no conclusion" became "expresses no view", and "reading" became "interpretation"; each ending now names the open question ("whether it is met", "whether the provision reaches indirect funding", "whether the provision reaches indirect support"); "No conclusion is drawn." was removed; and "such stakes" became "separate stakes". Ids are unchanged, and stake_aggregation still builds the figure from STAKE_THRESHOLD. The DHS flags are unchanged.
- D141 Unassessed paths for asset records (an extension of D81). In an asset record's run the search ends at any node with an asset match to the record, other than the subject: a zero-length route is not a route, and without the exclusion an asset-matched subject would yield 20 empty routes. Edges of TRUE A1 and A2 paths are removed first; walking and ties are as D81. A route such as distillation from a listed model, which neither A1 nor A2 covers, is therefore reported. Entity runs are unchanged (the search ends at S).
- D142 Unchanged: src/core/, excluded_sources.py, settings.py, the rule files, data/, examples/ and schemas/; FACT_SPECS; the S1532_FACT_SPECS entries apart from the six flag texts; every DHS and s. 1532 value, grade, path, match id, reason, legal gap and flag id (match_basis is new); Product X results. Nothing in src/ contains an excluded-source search term (D64, D83).
- D143 Tests. tests/test_dow_facts.py runs against the three real DoW records. It pins the Product X (DHS) and s. 1532 derivations recorded from the DS4b-mapping-1 code, and the unassessed paths of the s. 1532 TRUE cases. The existing tests were updated for the table keys, the refusal messages, the six roles and the six s. 1532 flag texts.

Open items:
- DS4c: the DoW rules, with the record-text counsel flag (D96); the check that rules read only role-prefixed facts.
- DS4c: the contractor-setting recording convention (the setting facts describe the procurement the contract is for).
- DS4c: the DoW and s. 1532 rule-level flags from the approved texts, and the DHS flags reworded to the revised style.
- DS6: rendering of match_basis, situational flags, role terms (resolve_text) and role labels.
- DS6: legal-gap labels begin "Not resolved:".

## 2026-12-03 (DS4c-0): exact relevance and a contained relevance cap
- D144 Method. D1's definition is unchanged, S4 included; only the way it is computed changes. The formula is the AND of the rule's trigger and, recursively, each binding rule's own trigger. With an interpretation id, that interpretation's trigger replaces the rule's trigger at the top level only. The formula is built from the rules in the pack, not from the evaluation. Leaves are counted by fact name across the whole formula, whatever each leaf reads (known, missing or below min_grade). If every fact in the unknown set names exactly one leaf, an exact shortcut is used. Unknown leaves are free, and every other leaf keeps its evaluated value, with min_grade applied as in C3a. For each node, whether it can be TRUE and whether it can be FALSE is computed bottom-up: AND can be TRUE if every child can, and FALSE if any child can; OR is the dual; NOT swaps the two. An unknown fact is relevant if and only if every sibling at each AND above its leaf can be TRUE, and every sibling at each OR above it can be FALSE. Because each unknown fact appears once, siblings are independent and this equals D1. A leaf that the evaluator did not trace (a trigger skipped because a binding is FALSE) is treated as free. There the FALSE binding already makes no fact relevant, as the truth table also finds. Otherwise the C3b truth table is used, with MAX_RELEVANCE_FACTS = 12 unchanged.
  - Why: the s. 1532 rules in DS4c-1 read up to 17 facts under the broad interpretation, and the truth table stops at 12. A seeded test of 2,000 random formulas checks the shortcut against the truth table.
- D145 Containment. Inside the assessment (D3), when the truth table would exceed the cap, the rule does not raise. INSUFFICIENT_FACTS gets one question per fact in the unknown set, built as in D3 step 4 and sorted by fact. CONDITIONAL gets as facts_to_confirm the removed suspected facts that are in the reduced evaluation's unknown set, sorted. Outcome, reason, direction, decisive facts and binding_unresolved are unchanged, because they are set before relevance runs. The public relevant_facts() still raises OutcomeError, naming the count, when the truth table would exceed the cap. This reverses C3b's rejected alternative "Listing every unknown leaf as a question" for the capped case only, and the marker (D146) says so in the output.
  - Why: one wide rule stopped the whole assessment, because assess_subject does not catch OutcomeError. A capped rule now affects only its own result.
- D146 Marker. relevance_capped (default False) on InterpretationOutcome, RuleOutcome and ExemptionResult. A rule with interpretations is capped if any reading is, including when the rule is UNSETTLED. Validators:
  - InterpretationOutcome refuses True with any outcome other than INSUFFICIENT_FACTS or CONDITIONAL.
  - RuleOutcome refuses True with any outcome other than INSUFFICIENT_FACTS, CONDITIONAL or UNSETTLED.
  - A RuleOutcome with interpretations must have relevance_capped equal to whether any reading is capped.
  - ExemptionResult refuses True unless the exemption is unresolved.

  An exemption is capped if its base is (for an UNSETTLED exemption, any reading, as in D6b). For an APPLIES exemption with an open carve-back, it is capped if any open carve-back is.
- D147 Diff. DetailField gains relevance_capped. It compares (base.relevance_capped, ((exemption id, that exemption's relevance_capped), ...)), with exemptions sorted by id. A change in either part is a detail change. The exemptions detail is unchanged.
  - Why the exemption part: the exemptions detail does not read the new field, so without it a change in an exemption's marker would not show in the diff.
- D148 Memo lines (texts approved by AM).
  - RELEVANCE_CAPPED = "- [{id}] v0 did not narrow this list: it shows every unknown fact the rule reads, not only those that could change the result." It comes immediately before the rule's facts-to-confirm line and question lines.
  - EXEMPTION_RELEVANCE_CAPPED = "- [{id}] For exemption [{ex_id}], v0 did not narrow this list: it shows every unknown fact the exemption reads, not only those that could change its result." It comes immediately before that exemption's open-point lines.
  - Each line is printed only when its marker is True and the list it introduces is non-empty. An UNSETTLED rule's lists live in its readings, so its line is not printed; printing per-reading lists for UNSETTLED rules is left to DS6.
  - The marker appears in the JSON output either way, as the models dump it.
- D149 Snapshots. A new tests/snapshots/memo_capped.md renders a small synthetic pack with one capped rule and one capped exemption. The template-coverage and rule-id tests read it too. memo_full.md and memo_small.md are unchanged, and the JSON snapshots change only by the new fields.
  - Why a third memo: no input of the existing memos is capped, and they stay unchanged; the coverage test needs every template to appear in a memo snapshot. A separate snapshot keeps both rules enforced.
- D150 Real-pack test. A test loads rules/ and checks that every rule's trigger, and every interpretation's trigger, combined with its binding chain as in D144, names each fact in at most one leaf. Every real rule therefore takes the shortcut whatever facts are supplied.
- D151 Unchanged: D1's definition; MAX_RELEVANCE_FACTS; every outcome, reason, direction, decisive fact and binding_unresolved; src/downstream/, rules/, data/, examples/, sources/, notes/ and schemas/; Product X results; memo_full.md and memo_small.md.

Open items:
- DS4c-1: every new rule must pass the D150 test.

## 2026-12-04 (DS4c-1): s. 1532 and DoW rule files
- D152 Shape. One setting-only binding rule per provision, instead of the single APPLIES binding rule per regime planned before DS4c (a binding rule cannot carry interpretations, D26). A binding rule tests only setting facts; the operative rule is bound by it and tests covered artificial intelligence or a covered article.
  - US-NDAA-1532-APPLIES-SYSTEMS (binding none; WITHIN_DOD_SYSTEMS_OR_DEVICES) binds US-NDAA-1532-REMOVE (EXCLUDE_AND_REMOVE_FROM_DOD_SYSTEMS_AND_DEVICES).
  - US-NDAA-1532-APPLIES-CONTRACTS (WITHIN_DOD_CONTRACT_PERFORMANCE) binds US-NDAA-1532-CONTRACTOR (PROHIBIT_DOD_CONTRACTOR_USE).
  - US-DOW-FASCSA-APPLIES-SYSTEMS (WITHIN_PROCUREMENT_SCOPE) binds US-DOW-FASCSA-PROCUREMENT (PROHIBIT_PROCUREMENT_OR_CONTRACT_ISSUANCE).
  - US-DOW-FASCSA-APPLIES-CONTRACTS (WITHIN_FEDERAL_CONTRACT_PERFORMANCE) binds US-DOW-FASCSA-CONTRACTOR (PROHIBIT_CONTRACTOR_PROVISION_OR_USE).
  - All eight: version 1.0.0, in_force, applies_to software, unless [], clock null, no min_grade on any leaf. Regime US-NDAA-1532 for the s. 1532 rules and US-DOW for the DoW rules, the regimes of their excluded-source records. The four binding rules are not top-level, so assess_subject reports only the four operative rules.
  - The DoW narrow contractor scope sits inside US-DOW-FASCSA-CONTRACTOR's narrow interpretation, not in a binding rule: a binding rule may carry no interpretations (D26), and the scope differs between the interpretations (flag contractor_scope).
  - US-DOW-FASCSA-APPLIES-SYSTEMS's trigger is all [any [context.dow_system, context.civilian_nss], not context.sci_system]. It is equivalent, also in three-valued logic, to "(dow_system AND NOT sci_system) OR (civilian_nss AND NOT sci_system)", and it reads context.sci_system once, so every rule takes the DS4c-0 shortcut (D150).
- D153 Triggers. Each fact appears once per formula, binding chain included.
  - s. 1532 binding rules: context.dod_system_or_device; context.dod_contract_performance_use.
  - US-NDAA-1532-REMOVE and US-NDAA-1532-CONTRACTOR have identical interpretations. Narrow: any of c2a developed_by and, for c2b, developed_by, stake_equity, funded_by and supported_by (is_or_incorporates reach only). Broad: any of c2a developed_by on both reaches; and, for c2b on both reaches, developed_by, owned_by, stake_any_basis, funded_by, funded_through_chain, supported_by and supported_through_chain.
  - Clauses (A) and (B) combine in one OR: the c2a and c2b facts sit in the same any list, so covered artificial intelligence under either clause meets the test.
  - US-DOW-FASCSA-PROCUREMENT. Narrow: any of E1 (dow_named, dow_listed) and A1 (dow_assets). Broad: any of E1 and E2 (dow_named, dow_listed), E3 and E4 (dow_named only) and A1 and A2 (dow_assets). dow_listed never reads E3 or E4 (D139).
  - US-DOW-FASCSA-CONTRACTOR. Narrow: PROCUREMENT's narrow any list AND the procurement-setting test of US-DOW-FASCSA-APPLIES-SYSTEMS. Broad: PROCUREMENT's broad any list alone.
- D154 Broad reads both the owned_by and the stake_any_basis facts. owned_by covers any direct ownership interest. The stake_any_basis fact also carries the legal gaps indirect_stake_method_not_stated and stake_aggregation_not_stated (D126), which owned_by does not: reading both keeps a stake reached indirectly, or only in aggregate, visible as UNKNOWN with its code rather than lost. Narrow reads stake_equity and not owned_by ("owned by" adds nothing to the 20 percent stake limb).
- D155 Derived models. Under the broad interpretation, v0 treats a derived model as within clause (A) and within all seven clause (B) limbs: broad reads the incorporates_derived fact of every limb it reads on the is_or_incorporates reach. Narrow reads no derived-model fact. The interpretation components are revised to say so: narrow "a derived model is artificial intelligence developed only by the party that derived it, not by the developer of the original model."; broad "a product that incorporates a derived model also contains artificial intelligence developed by the developer of the original model.".
- D156 Rule-level counsel flags, listed in each file in this order (the s. 1532 binding rules carry none):
  - US-NDAA-1532-REMOVE: clause_a_entity, ai_definition_convention, successor_ai, developed_by_not_using, discretionary_limb, s1532_waiver, removal_direction.
  - US-NDAA-1532-CONTRACTOR: the first six as REMOVE, then contract_performance_use.
  - US-DOW-FASCSA-APPLIES-SYSTEMS and US-DOW-FASCSA-APPLIES-CONTRACTS: record_not_order, termination_1328.
  - US-DOW-FASCSA-PROCUREMENT: implement, distillation_not_variant, defined_term_affiliates, unlisted_affiliates, may_involve_use, record_not_order, termination_1328.
  - US-DOW-FASCSA-CONTRACTOR: implement, distillation_not_variant, defined_term_affiliates, unlisted_affiliates, contractor_scope, record_not_order, termination_1328.
  - developed_by_not_using and successor_ai were amended to cover both sources section 1532(c)(2) names and the entities clause (B) describes. clause_a_entity and may_involve_use are new. record_not_order is the record-text flag D96 called for. The texts (approved by AM) are in the rule files and pinned character for character in tests/test_rule_pack.py.
- D157 Effective dates, verification and citations.
  - s. 1532 (all four): from 2026-01-17, to null, published 2025-12-18 (the enactment date; the source record's title prints "DEC. 18, 2025"). Basis: (a)(1) and (a)(3)(A) set a deadline of "not later than 30 days after the date of the enactment of this Act", which is 17 January 2026; v0 does not assess whether the rules took effect earlier; s. 1532 sets no end date. Status verified, by AM.
  - DoW (all four): from 2026-09-08 (the record's Active Date, on the interpretation that the order took effect on that date, which is not a conclusion), to null (Termination Date "Indefinite"), published 2026-10-16 (the Create Date, which v0 treats as the date the record's text became public). Status secondary (D96), by AM.
  - Each binding rule has its operative rule's dates, so D11 holds. last_verified 2026-12-04 for all eight.
  - Citations. US-NDAA-1532-APPLIES-SYSTEMS and -REMOVE: "P.L. 119-60 s. 1532(a)(1), 139 Stat. 1157", extract "P.L. 119-60 s. 1532(a)(1)", sha256:a54ccc5beeb3ff8b0ad1a1d4075f6c9e72fc4eb1b35dd02dbe4506ea64436795. -APPLIES-CONTRACTS and -CONTRACTOR: "P.L. 119-60 s. 1532(a)(3)(A), 139 Stat. 1157", extract "P.L. 119-60 s. 1532(a)(3)(A)", sha256:ca56685ae54470b00944ffcd8952ec2c4b68eaade0e26c6036ed98779207d87e. All four DoW rules: "SAM.gov exclusion record (DoW FASCSA order), Additional Comments", extract "DoW FASCSA record (SAM.gov), Additional Comments (record text)", sha256:02bd7a6c606f5069541da82d754cf303482dcd23df8c60ae8255a50ff0792427, equal to the raw house-style hash in D93. Every hash was produced by scripts/quote_hash.py (D87); source URLs are copied from the source records.
  - Why the s. 1532 rules cite the prohibition each applies and not (c)(2): a citation pins the provision whose effect the rule states, exclusion and removal under (a)(1) or the contractor prohibition under (a)(3)(A). (c)(2) defines covered artificial intelligence; it is read through the facts and the flags, and docs/ds0-rules.md quotes it, with (c)(1), for the open points.
- D158 Role omissions (ROLE_OMITTED_FACTS, data only).
  - c2a omits every s. 1532 derived fact except software.is_or_incorporates_ai_developed_by_named_source and software.incorporates_model_derived_from_model_developed_by_named_source (14 facts; built from S1532_FACT_SPECS, pinned exactly by a test). Reason: clause (A) covers only artificial intelligence "developed by" the source it names. Without the omission, a TRUE clause (A) owned, funded or supported fact, which no rule reads, would remove its edges from the unassessed-paths search (D81, D139).
  - c2b omits software.incorporates_model_derived_from_model_developed_by_entity_with_named_source_stake_equity. No rule reads it: narrow reads no derived-model facts, and broad reads the any-basis stake fact. The omission changes no unassessed path, because any path that makes it TRUE also makes the derived any-basis stake fact TRUE.
- D159 RULES_TODAY (tests/fixed_dates.py) equals the rules' last_verified, 2026-12-04. Every load of the real rule pack uses it (test_dhs_rules.py, test_product_x_rules.py, test_relevance.py, and test_quote_hash.py, an edit beyond the milestone's file list approved by AM, in which the now-unused TODAY constant was also removed), because the loader refuses a last_verified later than the date the pack is loaded with. as_of dates for assessments are unchanged.
- D160 Tests.
  - tests/test_rule_pack.py (new): the pack loads exactly the 11 rule ids, with NOT_VERIFIED for the four DoW rules as the only warnings; D88 extended (every fact read, any role prefix removed, is in ALL_FACT_SPECS and the register); every fact a rule reads is a supplied context fact or "<role>.<fact>" with a role of the rule's regime, worked out from RECORD_ROLES and the real records, with DHS_UNPREFIXED_ALLOWANCE (the three DHS rule ids) the only exception; for c2a, c2b, dow_named, dow_listed and dow_assets, the facts a run emits equal the facts the rules read; the reads of each rule and interpretation; and titles, summaries, effects, bindings, flag ids, flag texts, effective dates and bases, verification and citations.
  - tests/test_dhs_rules.py keeps its two tests, narrowed to the regime-US-DHS rules.
  - tests/test_product_x_rules.py: on Product X's DHS facts alone, the four new operative rules are each INSUFFICIENT_FACTS with relevance_capped False, assess_subject completes, and every DHS result is unchanged.
  - Re-pinned: test_dow_facts.py test_role_omitted_facts (the c2a and c2b entries); test_roles.py test_derived_facts_are_prefixed_by_role and test_each_role_keeps_its_own_values (c2a emits 2 facts and c2b 15).
  - The DS4c-0 real-pack test (D150), test_quote_hash and test_no_source_names pass with the new files.
- D161 Contractor-setting convention (register note 5, item 4). "In a setting where the software is provided or used in the performance of a federal contract, context.dow_system, context.civilian_nss, context.sci_system and, if recorded, context.nss_or_sci_system describe the system that the contract's procurement is for, not a system in which the software is used. A contract that is not for a procurement of either class is recorded with context.dow_system and context.civilian_nss false."
  - D138's check is unchanged and stays consistent under this convention: in a contractor setting, the facts it compares describe the same system, so it refuses only a setting whose facts contradict each other. The convention also governs how context.nss_or_sci_system, a DHS fact, is recorded in contractor settings; this is to be confirmed in DS4c-2's DHS re-verification.
- D162 Docs. No company names in docs/ prose; names appear only inside quotes copied by script from primary text, as in the DHS entries (D89). D64 and D98 are unchanged: src/, scripts/ and rules/ contain no search term. docs/ds0-rules.md replaces the US-NDAA and US-DOW placeholders with eight entries; their quotes are copied by script from notes/b1-extracts.md: s. 1532(a)(1) or (a)(3)(A), and on the two operative rules also (a)(2), (a)(3)(B), (b), (c)(1) and (c)(2); on every DoW rule the full Additional Comments entry and the header and cross-reference fields entry. Each open point is a counsel flag's id, then that flag's own "expresses no view" sentence copied from the rule file where it has one, then the decision number; no new wording. The DoW placeholder's open point (moving to v0.1 if the record lacks the operative text) is struck, closed by D96. docs/facts-register.md's Read by cells replace "pending DS4c".
- This closes: the DS0 open items "NDAA s. 1532 rule: pending task C" and "DoW order rule: pending task B"; the DS4b-mapping-1 items on the ai_definition_convention and successor_ai flags; the DS4b-mapping-2 items on the DoW rules with the record-text counsel flag, the contractor-setting convention, and the DoW and s. 1532 rule-level flags; and the DS4c-0 item that every new rule must pass the D150 test. The check that rules read only role-prefixed facts is in place, with the DHS allowance.

Open items:
- DS4c-2: delete DHS_UNPREFIXED_ALLOWANCE (an acceptance criterion); DHS joins the emitted-equals-read test.
- DS4c-2: the DHS tidy-up (the "dhs." prefix, DHS flags reworded to the revised style) and Product X under DHS, s. 1532 and DoW, with the divergence report.
- DS4c-2: confirm the contractor-setting convention for context.nss_or_sci_system in the DHS re-verification (D161).

## 2026-12-05 (DS4c-2a): DHS rules on the "dhs." prefix, wording and re-verification
- D163 Five steps, one kind of change each; each passed pytest, ruff check and ruff format --check before the next. 0 Baseline: tests only, on the DS4c-1 code. 1 Prefix move: DHS derived fact names gain "dhs.". 2 Interpretation ids: REMOVE's reading_a and reading_b become narrow and broad. 3 Wording: titles, summaries, flags, citations, effective-date basis, fact-level flag texts and triage fixes. 4 Version and verification: 2.0.0, the verification date, the two date constants and the Product X DHS snapshots. No other Product X DHS value changed.
  - Baseline. tests/snapshots/product_x_dhs_baseline.json was written once from the DS4c-1 code by write_baseline (called by no test) and not rewritten. For Product X base and each variant (v1 to v12, with v5's three cases: 15 cases) it records every fact (value, grade); every derivation whole; the unassessed paths and truncation; and, for each of the six top-level rules, outcome, reason, direction, readings_agree, binding_unresolved, relevance_capped, decisive facts, facts to confirm and questions, and for each interpretation its id, outcome, reason, direction, relevance_capped, facts to confirm, questions and the facts its trigger read as TRUE.
  - The baseline test compares each case through mapped(), the only place the renames are expressed: a DHS derived fact name gains "dhs." wherever a fact name is a key or a value (a derivation's own fact field stays unprefixed); REMOVE's ids are renamed and, because RuleOutcome keeps interpretations sorted by id, reordered. The per-variant tests also pin decisive_facts, facts_to_confirm and relevance_capped False for EXCLUDE and REMOVE.
  - Why: pins written after the change would only record the new state.
- D164 Prefix move. The three DHS rules read dhs.software.<fact> for all 13 DHS derived facts; the three context. facts stay unprefixed (supplied facts, D124). DHS_UNPREFIXED_ALLOWANCE is deleted: every fact any of the eleven rules reads is a supplied context fact or "<role>.<fact>" with a role of the rule's regime. "dhs" joins the emitted-equals-read test with no ROLE_OMITTED_FACTS entry: all 13 DHS derived facts are read by a rule. tests/test_product_x_rules.py derives through derive_role_facts with the DHS record only; a bridge test shows, for all 15 cases, that this equals derive_facts with "dhs." added (derived keys prefixed, context keys unchanged, the same derivation objects with unprefixed fact fields, unassessed paths and truncation under "dhs", no other role). tests/test_product_x_facts.py stays on derive_facts. tests/test_dhs_rules.py checks each read, prefix removed, against FACT_SPECS.
- D165 Interpretation ids. REMOVE's interpretations are narrow and broad, as EXCLUDE's already were. The private helper _reading_b is renamed _broad_lineage; behaviour is unchanged. Historical entries (D90 and earlier) keep reading_a and reading_b, as do the synthetic TEST rules in tests/.
- D166 Rule-level counsel flags, in file order:
  - US-DHS-2026-01-APPLIES: termination_1328.
  - US-DHS-2026-01-EXCLUDE: secure_vs_sensitive, bundled_interpretations, entity_limb, anchor_name, exceptions, termination_1328.
  - US-DHS-2026-01-REMOVE: secure_vs_sensitive, ict_definition, scope_limb_wording, developed_using, anchor_name, exceptions, termination_1328.
  - bundled_readings is renamed bundled_interpretations. developed_using is new: REMOVE had no flag stating that the order defines neither "developed using" nor "implementations", which is the question on which Product X's REMOVE result is UNSETTLED. Placement follows the DS4c-1 rule (provision-specific flags on operative rules; instrument-wide flags on every rule): secure_vs_sensitive moves from APPLIES to EXCLUDE and REMOVE, and ict_definition to REMOVE only, because the order attaches footnotes 11 and 14 to the removal limb of its Scope paragraph and to Required Action 2; termination_1328 is on all three rules, with the text of the four DoW rule files.
  - The DHS titles, interpretation summaries, citation primaries, effective-date basis, rule-level flags and the six fact-level flag texts (lineage_depth, indirect_control, owns_not_control, implementation_pattern, component_as_provided, code_first) follow the drafting style and were approved by AM (2026-12-04; developed_using 2026-12-05). Tests pin each character for character. component_as_provided now states that v0 treats software that the named source only developed as "provided by" it; the exceptions flag states that v0's results take no account of any exception. Source ids, URLs, extract headings and quote hashes are unchanged.
- D167 Triage (texts approved by AM). Fixed now, because each stated a contested point as settled or claimed more than v0 tests:
  - software.provided_by_affiliate_of_named_source and software.developed_by_affiliate_of_named_source: the meanings no longer define an affiliate as one that "controls or can control" the other (an open point); they state v0's recorded-control test and point to flag indirect_control. Memo labels: "Provided by an entity linked to the named source by recorded control" and "Developed by an entity linked to the named source by recorded control".
  - software.is_third_party_implementation_of_named_source_model: the meaning and memo label state what v0 tests (incorporation of a model the named source developed, or of a model derived from one) and that v0 treats that as a third-party implementation.
  - context.nss_or_sci_system: the meaning's final sentence points to secure_vs_sensitive on EXCLUDE and REMOVE, which the flag's move made necessary.
  - The other DHS memo labels and register meanings wait for the DS6 restyle.
- D168 Version policy. "Major: anything that can change a result or how it is keyed (what the rule reads, interpretation ids, effect, binding). Minor: wording a reader sees (titles, summaries, flags, effective-date basis, citations). Patch: a typo that changes no meaning. A new last_verified date alone is not a version change, because verification records who checked the rule and when, not what the rule says." The DHS rules are 2.0.0 under it.
- D169 Verification. The three DHS rules: verified, by AM, last_verified 2026-12-05 (AM re-verified the rule files against the extracts). tests/fixed_dates.py holds DHS_RULES_VERIFIED (2026-12-05) and S1532_DOW_RULES_VERIFIED (2026-12-04); RULES_TODAY is the later of the two, and every load of the real pack uses it (test_dhs_rules, test_product_x_rules, test_relevance, test_quote_hash, test_rule_pack, and test_render through the Product X snapshot builders). test_verification pins each rule's last_verified to its regime's constant.
  - Why two constants: re-dating the s. 1532 and DoW rules would record a check that was not done.
- D170 Product X DHS snapshots. tests/snapshots/product_x_dhs_memo.md (render_memo) and tests/snapshots/product_x_dhs_result.json (render_result_json) come from a fixed run: the full rule pack in rules/ loaded with RULES_TODAY; the DHS record only; examples/product-x/ graph, matches and setting-agency-it.yaml; derive_role_facts; as_of 2026-11-30. The builders sit in tests/test_product_x_rules.py and are registered in tests/test_render.py's OUTPUTS, so test_snapshot checks them byte for byte. Every existing snapshot is byte-identical.
  - Purpose: with this run fixed and rules/ unchanged, any byte that changes in these files in DS4c-2b means the DS4c-2b data touched DHS.
- D171 D161 is confirmed for context.nss_or_sci_system. No setting check is added. A check refusing context.federal_contract_performance TRUE together with context.civilian_agency_it_or_procurement TRUE would refuse consistent settings: software in agency IT that is also used on a contract.
- D172 Docs. docs/ds0-rules.md: every "Readings:" field is now "Interpretations:". The DHS entries' Title, Interpretations, Effective, Verification and Citation are copied from the rule files by script; Facts read uses dhs. names; Test in words is as approved; open points follow D156, plus fact-level flags marked "(fact-level)", each with its "expresses no view" sentence copied by script; APPLIES's footnote 8 point is no longer an open point: its Citation line records that the order prints its citation as "41 U.S.C. § 1323(5)(A)(ii) or (iii)", without "(c)"; the unbuilt EXCEPTION entry's title is "DHS Exclusion and Removal Order #2026-01, Exceptions (agency requests)"; quotes are unchanged. docs/facts-register.md: the DHS Read by cells name the role and the interpretations, plus the D167 fixes; in the Derived from cells, "LINEAGE_WALK, reading_b" is now "LINEAGE_WALK, broad" (five cells) and every "Readings:" label is now "Interpretations:" (nine cells), with no other wording change. docs/plan.md: DS4c-2 is split into DS4c-2a and DS4c-2b.
- D173 Unchanged: src/core/; the s. 1532 and DoW rule files; data/, examples/, sources/, notes/ and schemas/; quote hashes and extract headings; every existing snapshot; every Product X DHS result apart from the renames.
- This closes: the DS4c-1 open items (delete DHS_UNPREFIXED_ALLOWANCE; DHS in the emitted-equals-read test; the DHS tidy-up; confirm D161 for context.nss_or_sci_system), and the DS4b-mapping-2 item on rewording the DHS flags to the revised style.

Open items:
- DHS rules in contractor settings: v0 records no convention for context.civilian_agency_it_or_procurement where software is only used by a contractor in performing a civilian agency contract; settings in DS4c-2b avoid that case.
- DS4c-2b: Product X under DHS, s. 1532 and DoW; variants; divergence.
- DS4c-2b: the fixed DHS snapshot run loads examples/product-x/matches.yaml with the DHS record only, and load_matches refuses a match whose record is not among the records passed. DS4c-2b decides where non-DHS matches are stored without changing the fixed run's inputs.
- The core EFFECTIVE template adds a full stop after a basis that already ends in one, so every real-rule memo's date line ends in "..". To fix in src/core/templates.py (not in DS4c-2a).
- DS6: restyle the remaining DHS memo labels and register meanings.

## 2026-12-05 (DS4c-2b): Product X under DHS, s. 1532 and DoW
- D174 The fixed DHS run, restated. Product X has one match file, examples/product-x/matches.yaml. Every test loads it with all six excluded-source records (load_excluded_sources with RECORDS_TODAY), and every DHS run, including the baseline and the two snapshot builders, calls derive_role_facts with the DHS record only. derive_facts reads only the matches and the screening for the record it runs, so DHS output cannot change. D170's purpose is unchanged, and tests/snapshots/product_x_dhs_baseline.json, product_x_dhs_memo.md and product_x_dhs_result.json stayed byte-identical through every step. tests/test_product_x_facts.py loads the match file the same way (an edit beyond the milestone's file list approved by AM).
- D175 Base data, all synthetic, recorded by the user on 2026-12-05. No node or edge was added, and the graph's header comment stays true.
  - Matches, both on printed names, documented: source-co to us-pl-119-60-s1532-c2a on c2a; source-co to us-dow-fascsa-named-source on record_name and cross_reference_aka. The DoW match does not cite defined_term: the record defines that term to include the named source's subordinate, subsidiary or affiliated entities, and the record's open point leaves open whether matching treats it as the company alone.
  - Screenings, one per record, documented, each with the bases D135 requires: c2a and c2b on printed names only (the records declare no bases); the DoW named-source record on printed_name, successor, documented_affiliate and documented_alias; the listed-affiliates record on printed_name, successor and documented_alias; the listed models and applications record on declared_name and published_hash.
  - Attestations, coverage upstream: owners (documented), funders (declared) and supporters (declared) of vendor-co and of base-dev, the developers of Product X's end nodes, as D127 requires for the s. 1532 facts; and controllers of base-dev (documented), for the DoW chain-of-control facts (D133).
  - With these, every derived fact for c2a, c2b, dow_named, dow_listed and dow_assets is FALSE on base.
- D176 Five setting files: setting-civilian, setting-dod-system, setting-defense-services-contract, setting-civilian-nss and setting-defense-sci. Every fact is declared. setting-agency-it.yaml is unchanged. Minimal-facts principle: a setting records exactly the facts that resolve every binding rule. The one exception is context.used_to_provide_to_civilian_agencies in setting-civilian, which is kept by name: it is read by US-DHS-2026-01-EXCLUDE's broad interpretation, not by a binding rule, and it decides that interpretation in the derived variant. The test: on base, under each setting, no operative rule has binding_unresolved True (sufficient), and removing any one recorded fact makes at least one operative rule's binding_unresolved True, apart from the allowlisted fact (minimal). tests/fixed_dates.py holds PRODUCT_X_SETTINGS_TODAY (2026-12-05), the recorded_on of the five files, and every load of them uses it; setting-agency-it.yaml keeps its load date. as_of stays 2026-11-30: evidence dates are not compared with as_of (as-of analysis with dated evidence is a v0.1 item). setting-defense-services-contract follows D161: its contract is not for a procurement for a DoW system or a federal civilian national security system, so context.dow_system and context.civilian_nss are false.
- D177 No single setting for all three regimes. The DHS binding rule tests whether the software is in, or offered for, the information technology systems or procurements of a federal civilian executive branch agency, other than a national security or compartmented information system; the s. 1532 binding rules test a system or device of the Department of Defense, or a contractor's use in performing a Department of Defense contract. A setting describes one deployment or one contract, so no setting in v0's data binds every rule. Each setting therefore has its own D17 divergence table, and nothing is aggregated across settings, as nothing is aggregated across regimes (D17). This describes v0's binding rules, not the reach of the instruments.
- D178 Boundary settings, recorded as binding differences only. setting-civilian-nss binds only US-DOW-FASCSA-PROCUREMENT: the DHS rules are not bound there, because context.nss_or_sci_system is TRUE. setting-defense-sci binds only US-NDAA-1532-REMOVE: US-DOW-FASCSA-PROCUREMENT is not bound there, because context.sci_system is TRUE. Both record context.nss_or_sci_system TRUE, as D138 requires. For setting-defense-sci, the Director of National Intelligence's orders are not modelled: a rule NOT_BOUND there is outside the three regimes modelled, not a statement about the law.
- D179 Variants, built in tests from the base data, each one change from base: V1 direct (product-x incorporates teacher-t, the construction of v3); V2 derived (e-dev-base points to source-co instead of base-dev; the training-on-outputs edge stays); V3 listed_teacher (teacher-t asset-matched to us-dow-fascsa-listed-models-apps on listed_02, basis declared_name); V4 clause_b_chain (fund-f funds hold-h, which funds vendor-co, as two separate funds edges with no through list; fund-f is matched to the c2b and listed-affiliates records). V4's chain is two edges because a single edge with hold-h in through records funding through a named intermediary, which both interpretations treat as direct (D125, flag funded_by_undefined). Curated scenario-setting set: base under all five settings; V1 under civilian, dod-system and defense-services-contract; V2 under civilian and dod-system; V3 and V4 under dod-system. Each table is pinned row by row.
  - Headline, as v0's results under its interpretations: under setting-civilian, US-DHS-2026-01-REMOVE applies to V1 and V2 under both interpretations and is UNSETTLED on base, and US-DHS-2026-01-EXCLUDE is UNSETTLED for V1 and V2 and does not apply on base; under setting-dod-system, US-NDAA-1532-REMOVE and US-DOW-FASCSA-PROCUREMENT apply to V1 under both interpretations, do not apply on base, and are UNSETTLED for V2.
  - V1 under defense-services-contract: US-DOW-FASCSA-CONTRACTOR's narrow interpretation reads its article fact as TRUE and fails only on the procurement-setting test, so the split is contractor scope alone (D152).
  - V3: both dow_assets facts are FALSE, and the dow_assets unassessed route [e-incorporates, e-trained-on-output] is the trace that the listed model is reached only through training on outputs, which v0 reports and does not test (D141).
- D180 V4's double match. fund-f is matched separately to the s. 1532(c)(2)(B) record and to the DoW listed-affiliates record, and each match carries a note saying so (D59): "Synthetic. This entity is also matched, separately, to the DoW listed-affiliates record; v0 does not assess any relation between the two records." and "Synthetic. This entity is also matched, separately, to the s. 1532(c)(2)(B) record; v0 does not assess any relation between the two records." Under dod-system, US-NDAA-1532-REMOVE is UNSETTLED (broad applies on the funded-through-chain fact; the funded_by fact is FALSE), US-DOW-FASCSA-PROCUREMENT does not apply, dow_listed reports the route over the two funds edges, and the DHS unassessed paths equal base's.
- D181 Steps, each passing pytest, ruff check and ruff format --check before the next: 0 loading (1409 passed); 1 base data, settings and base tests (1433); 2 variants, headline test and curated pins (1444); 3 docs. Tests: tests/test_product_x_regimes.py (new) holds the three-regime runs, the all-facts-resolved test, the sufficient and minimal tests, the base and curated divergence tables, the DHS-unchanged test, the V1, V3 and V4 pins and the headline test. tests/test_product_x.py pins the new attestations, matches, screenings and setting files with their approved texts. tests/test_match_bases.py's Product X match-file test is re-pinned to the new matches and screenings (approved by AM). The existing Product X DHS guards in test_dow_facts.py, test_s1532_facts.py, test_roles.py and test_match_bases.py passed untouched.
- D182 Unchanged: src/, rules/, data/, sources/, notes/ and schemas/; the nodes and edges of examples/product-x/graph.yaml; setting-agency-it.yaml; every existing snapshot; every Product X DHS result. No rule file changed, so there is no version bump and no re-verification.
- This closes: the DS4c-2a open items "DS4c-2b: Product X under DHS, s. 1532 and DoW; variants; divergence" and "where non-DHS matches are stored without changing the fixed run's inputs" (D174).

Open items:
- As-of analysis with dated evidence (evidence dates compared with as_of): v0.1.

## 2026-12-06 (DS5a): EU sources and notes for the GPAI indicative criterion
- D183 Split. DS5 is split into four milestones:
  - DS5a: sources and notes, no code;
  - DS5b-base: a guidance law_status value, compute fields in the graph schema, and a model-facts file loader;
  - DS5b-rule: the EU rule, its mapping and cited thresholds, and Product X under EU;
  - DS5c: a derived fact for a modifier distinct from the original provider.
  Reason: the rule must rest on citations checked against the printed texts before any rule text is written, and the core and schema changes are reviewed apart from the legal content.
- D184 Guidelines record. On 6 December 2026, the file served at the record's address, which the Commission's library page links as the English version, had the same SHA-256 as the copy retrieved on 27 October 2026, and the file served at the communication record's address also matched its record. The library page showed a last update of 20 April 2026. The guidelines file is the Communication from the Commission dated 19 November 2025, C(2025) 7719 final. The communication approving the content of the draft guidelines is dated 18 July 2025, C(2025) 5045 final. v0 cites the text of C(2025) 7719 final. Both records keep their 27 October 2026 retrieval date. A header comment on each record notes the re-check; the guidelines record's comment also gives the address of the Commission's library page. The texts stay hash-only (A2). Whether to store EU texts is a later docs decision.
- D185 Paragraph numbers (correction). The note on the EU extracts said that paragraph numbers were assigned by counting paragraph blocks, because the margin numbers extract out of place. On 6 December 2026, the text layer, extracted with the layout kept, showed the printed margin numbers (1) to (141) in order, none missing or repeated. Every existing entry's text appears in the paragraph its heading names. AM checked each entry's paragraph number and page against the page on screen on 6 December 2026. The counted numbers were correct, and the note now says the numbers are the printed ones. Footnote 13's marker is in para 57.
- D186 Pages. Each EU guidelines entry gains a Page line and a Capture line between Source and Text, as in the fr-2026-21447 entries. No Text changes, so no quote hash changes (tests/test_quote_hash.py). The ds0 quotes cite the pages.
- D187 New guidelines extracts:
  - para 7, first sentence: the guidelines' basis in Art. 96(1);
  - para 17: the criterion with the 10^23 figure that para 61 refers to;
  - para 57, second sentence: downstream actors;
  - footnote 12: fine-tuning as a form of modification;
  - para 115: training compute;
  - para 120, first sentence: estimates and the 30 percent margin;
  - Annex headings A.1 and A.2, which para 61 refers to.
  Footnote markers are left out of the quotes, and each entry's Note says so. Paras 116 and 118 are not extracted, because no planned text cites them.
- D188 AI Act sources. Three hash-only records, retrieved 6 December 2026: the Official Journal text of Regulation (EU) 2024/1689; the Official Journal text of Regulation (EU) 2026/1744; and EUR-Lex's consolidated text of Regulation (EU) 2024/1689, dated 27 July 2026, which states that it "is meant purely as a documentation tool and has no legal effect". The consolidated text lists Regulation (EU) 2026/1744 as its only amending act. Its date, 27 July 2026, is the day on which that Regulation entered into force: Article 4 of Regulation (EU) 2026/1744 sets entry into force on the third day following its publication in the Official Journal, and its Official Journal date is 24 July 2026. Extracts are copied from the Official Journal text of Regulation (EU) 2024/1689, one sentence at most per entry, and each is compared with the consolidated text. A search of EUR-Lex by AM on 6 December 2026 found no publication of the guidelines in the Official Journal.
- D189 Changes made by Regulation (EU) 2026/1744. Article 1 of Regulation (EU) 2026/1744 contains no amending point for Article 51 or Article 52, and refers to them only in point (37). Point (37) replaces Article 97(2), (3) and (6), which govern the delegated powers, including those under Article 51(3) and Article 52(4); it does not change the words of Article 51 or Article 52. Point (4) amends point (14) of Article 3, setting out its full new text, and inserts points (14a) and (14b); Article 3(63) is unchanged. Point (36) replaces point (a) of the first subparagraph of Article 96(1), adds a point (g) to that subparagraph, and replaces the second subparagraph; the opening words of Article 96(1) are unchanged. Point (39) replaces Article 111(2) and adds Article 111(4); Article 111(3) is unchanged. Point (40) replaces points (a) and (c) of the third paragraph of Article 113 and adds a point (d); point (b) is unchanged. For each extracted provision, the consolidated text prints the same words as the Official Journal text. notes/eu-ai-act-omnibus-check.md records each comparison and every reference in Regulation (EU) 2026/1744 to the provisions cited. On that basis, para 61's figure of 10^25 FLOP matches Art. 51(2) as at 27 July 2026, the date of the consolidated text, and no flag on that figure is needed.
- D190 ds0. A new entry, EU-AIA-GPAI-PARA59 (not built), records that para 59 states the test and that v0 does not build it. EU-AIA-GPAI-PARA60 gains pages on its quotes, and its open point on the para 61 figures records the Art. 51(2) extract and D189. Its verification and effective dates move from "pending task D", which no document defines, to "pending DS5b-rule".
- D191 Plan. The DS5 row in docs/plan.md is replaced by four rows.

Open items:
- The law_status of non-binding guidance (DS5b-base).
- Storing EU texts and amending A2: a later docs decision, after AM reads the Commission and EUR-Lex notices.
- The Commission's GPAI page says the 10^25 presumption threshold is under review. Re-check Art. 51 before publishing.

## 2026-12-07 (DS5b-base): guidance law_status, training-compute fields, model-facts loader
- D192 Guidance law_status. law_status "guidance" identifies a rule whose source describes itself as not binding (for the EU rule, Guidelines para 9). A guidance rule requires an effective start date and a basis, as an in-force rule does. It is included in the assessment by default (include_proposed does not affect it), it is never treated as proposed law, and it is never flagged as in force but unpublished. Its memo prints the line in the template GUIDANCE_NOT_BINDING: "- [{id}] This rule is based on guidance that describes itself as not binding. v0 expresses no view on the legal effect of that guidance."
- D193 Guidance at each site. In rules.py, the Rule law_status values gain "guidance", and _effective_problems requires effective.from for a guidance rule as for an in-force one ("guidance rule needs effective.from"); a from date still needs a basis. In results.py, the RuleResult values gain "guidance". The RuleResult validator and _unpublished already allow in_force_unpublished only for in_force; the filtering in assess_subject already leaves out only proposed rules; and _check_no_proposed already refuses only proposed helpers. Their code is unchanged, and a test pins each. In divergence.py, the DivergenceRow values gain "guidance". In render.py, a guidance rule gets the GUIDANCE_NOT_BINDING line where a proposed rule gets PROPOSED_ASSESSED. In templates.py, GUIDANCE_NOT_BINDING follows PROPOSED_ASSESSED; EFFECTIVE_NONE ("(proposed law)") cannot be reached for a guidance rule, because from is required. The law_status enum in schemas/rule.schema.json gains "guidance". FORMAT_VERSION stays "0.1": no key was added, and every existing output is byte-identical.
- D194 Guidance fixtures and snapshot. The guidance fixtures are in tests/fixtures/rules/guidance/, not in tests/fixtures/rules/pack/, because a rule added there would rewrite tests/snapshots/result_small.json. pack/ holds a top-level guidance rule published after the test as_of, a guidance helper, and an in-force rule bound by that helper. no-from/ holds a guidance rule without from, in its own folder because the loader refuses a whole folder for one bad file. Two existing tests in tests/test_render.py required every template to be listed in EXPECTED_TEMPLATES and to appear in a memo snapshot. With AM's approval, EXPECTED_TEMPLATES gains GUIDANCE_NOT_BINDING, and test_every_template_appears_in_a_snapshot also reads a new snapshot, tests/snapshots/memo_guidance.md. The new memo is built from the guidance pack by its own builder, build_memo_guidance in tests/test_render.py. The builder is kept out of OUTPUTS, so write_snapshots does not rewrite the other snapshots, and test_memo_guidance_snapshot compares the file byte for byte. To rebuild it, call build_memo_guidance alone, write its output to tests/snapshots/memo_guidance.md, and review the file by hand:
  `uv run python -c "import sys, tempfile; from pathlib import Path; sys.path[:0] = ['tests', 'scripts']; import test_render as t; (t.SNAPSHOTS / 'memo_guidance.md').write_bytes(t.build_memo_guidance(Path(tempfile.mkdtemp())).encode('utf-8'))"`
- D195 Compute fields. graph.py gains two models. TrainingCompute (flop, measure, basis, evidence) is the training compute of a model used as the original model, held in ModelNode.training_compute. ModificationCompute (flop, measure, evidence) is the compute of a derived_from modification, held in DerivedFromEdge.compute. It has no basis, because the figure is the modifier's own. Both fields are optional and default to null. Each block's evidence is separate from the node's or edge's evidence. The unit is FLOP only; there is no unit field. No new property name contains a D56 identity term. schemas/graph.schema.json is re-exported. No graph in examples/ and no existing fixture graph changed.
- D196 Measure values (both models):
  - parameter_updates: "the total amount of compute directly contributing to parameter updates in the model" (Guidelines para 115, first bullet).
  - cumulative: "the cumulative amount of compute used to train the model" (Guidelines para 115, second bullet).

  Basis values (TrainingCompute only):
  - communicated: the provider of the original model communicated the figure to the modifier.
  - published: the figure is published.
  - estimated: an estimate made as Sections A.1 and A.2 of the Annex to the guidelines describe.
- D197 Numbers. flop is an exact Decimal. Accepted forms: a YAML integer; a YAML float, which the strict loader reads as an exact Decimal from its text; and a string in plain decimal or exponent form. In YAML 1.1, unquoted 1e24 and 3.0e24 are strings, because a YAML float needs a decimal point and a signed exponent; 1.0e+24 is a float. Tests pin each of 1e24, 1.0e+24, "1e24", 1000000000000000000000000 and 3.0e24 with its exact Decimal, digits and exponent included. Refused: any value written with a minus sign, -0.0 and "-0" included ("flop must not be negative"); NaN and infinity; booleans; null; lists; and any other string, including quoted strings with spaces or underscores, which Python's Decimal would accept.

  The YAML loader reads some unquoted values before graph.py sees them. Unquoted -0 becomes the integer 0, so it loads as 0. Other YAML 1.1 integer forms also become integers: 1_000 is read as 1000, 010 as 8 (octal), 0x10 as 16, 0b101 as 5 and 1:30 as 90. graph.py cannot tell these from plain integers, and tests pin each. The same reading applies to every integer in every YAML file the repo loads, not only to flop.
- D198 Nothing reads the new compute fields yet (D48). DS5b-rule's mapping will read them.
- D199 Model-facts files. A model-facts file, examples/<graph>/model-facts-<subject>.yaml, records supplied facts about one model subject, as a setting file does for a software subject (D71). It has graph_id, subject and facts. Each fact is keyed by its fact string, with a YAML true or false value and an evidence block; a fact left out is UNKNOWN. No file is added in this milestone; tests use fixtures in tests/fixtures/model_facts/. load_model_facts_file(path, graph, today, allowed) returns the subject and a SettingFact per fact, keyed by fact string. It raises one ModelFactsError listing every problem, schema errors first, as load_setting_file does. It checks: graph_id matches the graph; the subject exists and has kind model; each fact is in allowed, starts with "model." and matches the D32 pattern; each recorded_on is not after today; and the consistency check (D201). model_facts.py reuses settings.py's SettingValue, SettingFact and FACT_PATTERN, and its private helpers _to_setting_fact and _format_validation_error, so that settings.py stays unchanged. The allowed set is passed by the caller; nothing is added to SUPPLIED_FACTS.
- D200 K1. The constant ORIGINAL_COMPUTE_COMMUNICATED_OR_PUBLISHED in src/downstream/model_facts.py holds K1's name. K1's name and definition:
  - model.original_compute_communicated_or_published: The training compute of the original model has been communicated to the modifier by the provider of the original model, or has been published.
- D201 Consistency check (as D138). The loader refuses the file when the subject's single derived_from edge leads to an original model whose training_compute basis is "communicated" or "published" and the file records K1 FALSE. No check runs if the subject has no single derived_from edge, if the original has no training_compute, or if K1 is not recorded. Basis "estimated" with either K1 value is not a contradiction: the assessor may hold an estimate that the modifier does not.
- D202 single_derived_from_edge(graph, model_id) returns the model's derived_from edge if it has exactly one, and None if it has none or several. Only edges from the model count. It is public because DS5b-rule's mapping will use it: the original model is the immediate parent.
- D203 Steps, each passing pytest, ruff check and ruff format --check before the next: 1 guidance law_status (1467 passed; 1451 before); 2 compute fields (1528); 3 model-facts loader (1557); 4 the loader pins of D197 in tests/test_compute.py (1569), and docs. New test files: tests/test_guidance.py (15 tests), tests/test_compute.py (73) and tests/test_model_facts.py (29). tests/test_render.py gains test_memo_guidance_snapshot and the two approved edits (D194). Unchanged: rules/, examples/, data/, sources/, notes/, src/downstream/settings.py, tests/fixtures/rules/pack/ and every existing snapshot.
- This closes the DS5a open item "The law_status of non-binding guidance (DS5b-base)".

Open items:
- src/core/yaml_strict.py reads YAML 1.1 integer forms (underscores, octal, hexadecimal, binary, base 60) and unquoted -0 as plain integers, in every YAML file the repo loads (graphs, rules, settings, matches). Whether to refuse them is for a separate core milestone; until then, tests/test_compute.py pins today's behaviour.

## 2026-12-07 (DS5b-exact): exact rule value for formulas that leave the shortcut
- D204 Problem. The evaluator uses strong Kleene logic, but relevance is exact (D1, D144). When a fact names more than one leaf of a rule's formula, Kleene can return UNKNOWN where every TRUE/FALSE completion of the unknown facts gives the same value; relevance then finds no relevant fact, and the result is INSUFFICIENT_FACTS with no question. No rule in rules/ can reach this (D150). DS5b-rule's EU rule will: the two facts recording whether the original model's training compute is known to or estimated by the modifier (K1, D200, and K2, added in DS5b-rule) and the systemic-risk proxy each appear in two leaves. Two cases from its trigger: with K1 and K2 FALSE, the proxy UNKNOWN and the modification over both replacement thresholds, Kleene gives UNKNOWN and the exact value is TRUE; with K1 and K2 UNKNOWN and the modification over a third of the original model's figure and over both replacement thresholds, Kleene gives UNKNOWN and the exact value is TRUE.
- D205 The rule. For one rule or reading, at each binding level: the Kleene value is computed as in C3a D3 (bound is the binding rule's value; FALSE stops). At a binding level, the Kleene value is the AND of bound, which may itself be exact, and the trigger's Kleene value; so past the cap a level can still be TRUE or FALSE where its binding was settled exactly. A Kleene TRUE or FALSE stands, and the exact check is not run on it. A Kleene UNKNOWN is kept if the level's D144 formula (its trigger ANDed with its binding chain) qualifies for the shortcut, or if it has more than MAX_RELEVANCE_FACTS (12) distinct unknown facts. Otherwise the value is exact: TRUE if every TRUE/FALSE assignment of the unknown facts at grade verified gives TRUE, FALSE if every one gives FALSE, else UNKNOWN. The assignments are the S4 hypotheticals the D1 truth table uses: each replaces the fact in every leaf, so a fact below min_grade is varied too. Past the cap the Kleene UNKNOWN is kept, which fails closed: it is incomplete, never wrong; D145 containment and the relevance_capped marker apply as before.
- D206 Partly readable facts. A Kleene TRUE or FALSE is never replaced. If the exact value were computed, it could differ from it only as UNKNOWN, never as the opposite value: the completion that keeps every supplied value reproduces the Kleene result. The difference arises when a fact is readable in one leaf and below another leaf's min_grade: any(A, A@verified) with A TRUE at declared is Kleene TRUE, while the S4 completion A FALSE gives FALSE. The result stands, because the rule's own leaf accepted that evidence; it is APPLIES, as before. In the other direction, all(A, not A@verified) with A TRUE at declared is Kleene UNKNOWN with no relevant fact; its exact value is FALSE (DOES_NOT_APPLY). Varying only the leaves that read UNKNOWN would keep it UNKNOWN with no question, which is why S4 is used.
- D207 No runtime guard on Kleene. The exact value is computed only when Kleene is UNKNOWN, so no place holds two definite values to compare. A seeded property test checks instead that the exact value is never the opposite of a definite Kleene value, including on partly readable facts. Within the enumeration, a completion that reads UNKNOWN raises EvaluationError; it cannot happen once every unknown fact is replaced at grade verified.
- D208 One value. The outcome (D3), decisive facts (D2), the CONDITIONAL reduced evaluation, relevance (D1, D144) and the questions all read RuleEvaluation.bound and .value from evaluate_rule. Removing a fact for D2, or the suspected facts for CONDITIONAL, re-runs the same computation. Invariant: a rule or reading whose result is INSUFFICIENT_FACTS and not relevance_capped has at least one question. Either the formula qualifies (Kleene equals the exact value, and the shortcut equals D1), or the exact value is UNKNOWN within the cap, so some completions differ and the truth table finds a fact that flips the value. The unknown set the enumeration uses equals the one relevance uses.
- D209 Where it lives. The computation is in evaluate_rule (src/core/evaluator.py), so every caller gets it: outcomes, the public relevant_facts and decisive_facts, and results and exemptions through assess_rule. The formula is built as the recursion goes (trigger, then the binding's parts) and equals outcomes' _formula. MAX_RELEVANCE_FACTS now bounds evaluation as well as relevance. It moved to evaluator.py with _children, _leaves, _qualifies and the verified hypotheticals, because the evaluator cannot import outcomes; outcomes imports back the ones it uses (_children, _qualifies, the verified hypotheticals and the cap), so those names and the cap are unchanged; _leaves is now used only in the evaluator. evaluate_expression stays plain Kleene: it has no rule and no chain.
- D210 Binding. bound is the binding rule's own value, computed the same way over its own chain only; value is computed over the whole chain. Bound FALSE gives value FALSE with the trigger skipped (D3); value TRUE implies bound TRUE. Bound UNKNOWN with value FALSE can occur when a fact repeats across the binding and the trigger, as with binding P and trigger all(not P, Q) with Q TRUE. It gives DOES_NOT_APPLY, TEST_NOT_MET, binding_unresolved (S2): the rule fails however the binding is confirmed. No real rule's binding chain reaches this today.
- D211 Method not recorded. RuleEvaluation is dumped in the JSON snapshots, so it gains no field, and FORMAT_VERSION stays "0.1". The method follows from the formula and the facts: shortcut, then Kleene; past the cap, Kleene with relevance_capped; otherwise exact. The leaf trace and the trigger's own value stay the Kleene record of what each leaf read.
- D212 Why no existing outcome changes. Every real rule qualifies (D150), and on a qualifying formula Kleene equals the exact value; the seeded test checks this. Every snapshot rule either qualifies or is past the cap. Every snapshot is byte-identical.
- D213 Tests (tests/test_exact.py, 22). Three seeded tests over 2,000 random formulas, with one or two facts repeated across leaves, about half with a binding chain (some two levels), about a fifth with two readings, and partly readable facts forced in a quarter. They check:
  - value and bound against a brute-force reference written in the test;
  - the enumerated unknown set against outcomes' _unknown_facts, and the evaluator's formula against _formula;
  - the never-opposite property, and Kleene equal to exact where the formula qualifies;
  - the section 2 invariant through assess_rule.

  Hand cases: the selector (P and H) or (not P and G); the two-branch selector agreeing and differing; four binding cases (NOT_BOUND, TEST_NOT_MET with and without binding_unresolved, APPLIES); readings becoming exact (UNSETTLED and agreeing); D2 on an exact TRUE; CONDITIONAL on a suspected fact; the two partly readable cases; 13 unknown facts past the cap (Kleene kept, capped, no exception); the invariant on every hand rule; and the UNKNOWN-completion guard, forced with a patched leaf reader. Count 1569 before, 1591 after.

Open items:
- None for the core. DS5b-rule's formulas will be the first real rules outside the shortcut. D150's real-pack test (T11) will then need to allow repeated leaves for that rule, as a decision of that milestone.

## 2026-12-07 (DS5b-rule): EU indicative-criterion rule, mapping and Product X under EU
- D214 Shape. rules/EU-AIA-GPAI-PARA60.yaml: version 1.0.0, regime EU-AIA, applies_to model, law_status guidance (D192), no binding, unless or clock, no interpretations, effect INDICATIVE_CRITERION_MET_PARA_60. Citation: "Guidelines para 60" (ec-gpai-guidelines-en), hash by scripts/quote_hash.py (D87). Ten rule-level counsel flags, in this order: guidance_not_binding, criterion_not_test, fallback_comparison, knowability_proxies, systemic_risk_proxy, compute_measure, modification_convention, gpai_model_convention, downstream_modifier, timing_111_3. There are no fact-level flags. The title, citation primary, effective-date basis and flag texts were approved by AM (7 December 2026); tests/test_eu_rule.py pins each byte for byte. The trigger is any of two branches:
  - para 60: any [K1, K2] and model.modification_compute_over_one_third_original;
  - para 61: not K1, not K2, and any of [P and the comparison with a third of 10^25 FLOP] and [not P and the comparison with a third of 10^23 FLOP].

  K1 is model.original_compute_communicated_or_published, K2 model.original_compute_estimated_by_modifier, and P model.original_has_systemic_risk.
- D215 Exact value. K1, K2 and P each appear in two leaves, so the rule does not take the D144 shortcut. Its value and relevance come from the exact truth-table path (D205). It reads 6 distinct facts, below MAX_RELEVANCE_FACTS (12), so it is never capped; a test pins the count. T11 (D150) exempts this one rule by name. tests/test_eu_rule.py checks the rule's value, relevant facts, outcome and questions against a truth table written in the test, on 16 named combinations of the six facts. They include every branch, the UNKNOWN cases of the mapping, and the Product X cases.
- D216 Cited thresholds (D29, D129). src/downstream/facts.py holds three CitedThreshold constants. Each figure is written only there.
  - ONE_THIRD_DIVISOR: 3, "Guidelines para 60".
  - HIGH_IMPACT_THRESHOLD: 10^25, "AI Act Art. 51(2)".
  - GENERAL_PURPOSE_THRESHOLD: 10^23, "Guidelines para 17".

  A test checks that each constant's printed words appear in its extract. The comparison is 3 x modification > figure, exact in Decimal, with no division. It runs in a local context sized to the operands, with Inexact and Rounded trapped, so any rounding raises; a 41-digit case is tested. Paragraph 61 replaces the threshold and does not restate the comparison. v0 treats the modification as meeting the criterion under paragraph 61 only if its compute is greater than the replacement threshold (flag fallback_comparison). This is an interpretation, not a conclusion.
- D217 Fact specs. Two pattern types join Pattern: ModelSupplied, taken from the model-facts file, and ComputeComparison, whose against names the original model's figure, HIGH_IMPACT_THRESHOLD or GENERAL_PURPOSE_THRESHOLD. EU_FACT_SPECS holds the six facts, with the approved memo labels and no flags. It is in ALL_FACT_SPECS, so the D88 test covers it, but not in FACT_TABLES, which is keyed by excluded-source record; the EU regime has none. derive_facts now checks for LineageWalk explicitly and refuses any other pattern with FactsError. SUPPLIED_FACTS is unchanged and still holds only Supplied facts. MODEL_SUPPLIED_FACTS (K1, K2, P) is the allowed set the EU run passes to load_model_facts_file. One existing assertion, not named in the milestone, changed with AM's approval: tests/test_dow_facts.py test_all_fact_specs_list_each_spec_once now expects ALL_FACT_SPECS to equal the table facts plus the EU facts, disjoint. This follows from EU_FACT_SPECS being in ALL_FACT_SPECS but not in FACT_TABLES.
- D218 Mapping. src/downstream/eu_facts.py: derive_eu_model_facts(graph, subject_id, model_facts) returns an EuFactSet (facts and EuDerivation records); Derivation and FactSet are unchanged. The original model is the target of the subject's single derived_from edge (D202). Distillation and training-on-outputs edges are never read. A comparison is UNKNOWN, with a reason code, in these cases:
  - no_single_derived_from_edge: none, or several;
  - no_modification_compute;
  - for the original comparison only, no_original_training_compute;
  - for the original comparison only, measure_mismatch.

  The replacement-threshold comparisons use the modification's figure with its measure as recorded. A supplied fact left out of the file is UNKNOWN (not_recorded). A derivation records the edge and original model (comparisons) or the evidence (supplied facts), and the grade. A comparison's grade is the weakest of its inputs: the edge, the modification's compute and, against the original, the original's training compute (D76). It reuses _weakest from facts.py. The mapping raises FactsError when the subject is not a model node of the graph, or the model facts are about another subject.
- D219 Reads. A rule of regime EU-AIA may read model. facts; this is the one exception to the role-prefix test (DS4c-2a), and its docstring says so. Pinned both ways: no rule outside EU-AIA reads a model. fact, and the EU rule reads only model. facts. The facts the mapping emits (EU_FACT_SPECS) equal the facts the rule reads.
- D220 Proxies (flags knowability_proxies and systemic_risk_proxy). Each is a modelling convention, not a conclusion.
  - Knowability: if K1 is true, v0 treats the first limb of the paragraph 61 condition ("cannot be expected to know this value") as not met; if K2 is true, v0 treats the second limb ("cannot estimate it") as not met. v0 applies the paragraph 60 threshold if K1 or K2 is recorded true, and the replacement threshold only if both are recorded false. v0 expresses no view on what either limb requires.
  - Systemic risk: model.original_has_systemic_risk records a proxy based on Article 52 of the AI Act, not the original model's status under Article 51. The fact is true if it is recorded that the Commission designated the original model under Article 52(1), third sentence; or designated it under Article 52(4) and has not decided, on reassessment under Article 52(5), that it can no longer be considered to present systemic risks; or rejected its provider's arguments under Article 52(3). It is false only if it is recorded, with evidence, that none of these applies. The fact keeps its name; its register meaning and memo label say that it records the proxy. For a general-purpose AI model with systemic risk that the proxy does not capture, v0 may apply the lower replacement threshold (a third of 10^23 FLOP), which makes v0 more likely to report the criterion as met.
- D221 Effective dates. v0 applies the rule from 19 November 2025, the date of the guidelines (C(2025) 7719 final), records no publication date and sets no end date. This is a modelling convention, not a conclusion. AM's search of EUR-Lex on 6 December 2026 found no publication of the guidelines in the Official Journal (D188). The basis cites Article 113, third paragraph, point (b), of the AI Act, under which Chapter V applies from 2 August 2025. A new extract, "AI Act Chapter V heading" (PDF p.83), was copied by script from the Official Journal text after its SHA-256 matched its record. The same words appear in the consolidated text of 27 July 2026 (p.60). The script used pdfplumber through uv run --with, not added to the project. On 7 December 2026, EUR-Lex's record for Regulation (EU) 2024/1689 listed two consolidated versions, dated 12 July 2024 and 27 July 2026, and, as modifying acts, only Regulation (EU) 2026/1744 and four corrigenda to other language versions. None of its entries concerns Article 3(63), 51, 52 or 111(3), or point (b) of the third paragraph of Article 113, and none is a delegated act. EUR-Lex lists only acts published in the Official Journal.
- D222 Verification. AM verified the rule file against the extracts and the PDFs on 2026-12-07: status verified, by AM. tests/fixed_dates.py holds EU_RULES_VERIFIED (2026-12-07); RULES_TODAY is the latest of the three verification dates, now 2026-12-07. Moving it changed no existing result. test_verification covers the EU rule, and the pack's only warnings are NOT_VERIFIED for the four DoW rules.
- D223 No divergence table for the model subject. A divergence table lays out one subject's results by regime, one row per rule (D17). The model kind has one rule, so a table for component-m would have a single row, and the EU run builds none. The combined Product X report, with the software and model subjects side by side, is DS6.
- D224 Snapshots. Adding the rule changes tests/snapshots/product_x_dhs_result.json only in rules_in_pack, by the EU entry (verified, 2026-12-07); its memo and tests/snapshots/product_x_dhs_baseline.json are byte-identical. New: tests/snapshots/product_x_eu_result.json and product_x_eu_memo.md, from their own run (builders in tests/test_product_x_eu.py, registered in OUTPUTS). The memo prints GUIDANCE_NOT_BINDING. Its date line ends in ".." (the EFFECTIVE template issue open since DS4c-2a), pinned as is. EXPECTED_TEMPLATES is unchanged.
- D225 Product X under EU (synthetic). base-b gains a training_compute of 3.0e24 FLOP (parameter_updates, published), and e-fine-tune a compute of 2.0e22 FLOP (parameter_updates), each with its own evidence (2026-11-28). examples/product-x/model-facts-component-m.yaml records K1 true only (2026-12-05, loaded with PRODUCT_X_SETTINGS_TODAY). The run assesses component-m against the real pack as of 2026-11-30 and reads no setting file. The base gives DOES_NOT_APPLY (TEST_NOT_MET) with no question; e-fine-tune is the only edge read.
  - EU1 (modification 1.2e24): APPLIES.
  - EU2 (exactly 1.0e24; one FLOP more): DOES_NOT_APPLY; APPLIES.
  - EU3 (K1, K2 and P false; no figure on base-b; 5.0e22): APPLIES.
  - EU4 (from EU3, P true): DOES_NOT_APPLY.
  - EU5 (from EU3, P not recorded): 5.0e22 asks only for P; 4.0e24 APPLIES; 2.0e22 DOES_NOT_APPLY with no question.
  - EU6 (from EU3, K2 true, base-b's figure restored with basis estimated): DOES_NOT_APPLY.
  - EU7 (base-b's measure cumulative): INSUFFICIENT_FACTS.
  - With K1 and K2 not recorded: DOES_NOT_APPLY at 2.0e22, INSUFFICIENT_FACTS asking K1 and K2 at 8.0e23 with P false, and APPLIES at 4.0e24 (D205).

  component-m's EU result is unchanged in each of V1-V4 (D179).
- D226 Steps, each passing pytest, ruff check and ruff format --check before the next: 0 Chapter V extract (1591 passed); 1 thresholds, fact specs and mapping (1627); 2 rule, relevance exception and register (1655; 1656 after verification); 3 Product X under EU (1683); 4 docs. Two existing count assertions in tests/test_eu_extracts.py (35 to 36, 15 to 16) changed with X1, with AM's approval. The existing assertions the milestone named also changed: the pack's rule count, id list and warnings, the role-prefix test (D219) and test_verification's date mapping (D222). Unchanged: src/core/, sources/, data/ and schemas/; every other rule file; every existing snapshot except product_x_dhs_result.json's rules_in_pack.
- This closes: the DS5b-exact open item on T11 for the EU rule; and the DS0 open point on how law_status fits the guidelines (now law_status guidance, D192).

Open items:
- src/core/graph.py: the TrainingCompute and ModificationCompute docstrings still say "Nothing reads it yet (D48)". The EU mapping now reads both. To fix in a core milestone.
- The core EFFECTIVE template's ".." (open since DS4c-2a).
- DS5c: a derived fact for a modifier distinct from the original provider (flag downstream_modifier).
- The core TEST_NOT_MET memo line prints "the test in this rule is not met" in the EU memo (tests/snapshots/product_x_eu_memo.md). For the EU rule, paragraph 60 sets out an indicative criterion, not the paragraph 59 test (flag criterion_not_test). To reword with the DS6 memo restyle (src/core/templates.py).
