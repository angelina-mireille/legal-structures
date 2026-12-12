# Assessments of Product X (synthetic example) as of 2026-06-01

Prototype analysis, not legal advice. Each line follows from the rules and facts supplied. Where the interpretations of a rule differ, v0 prefers none of them.

Regimes are shown side by side. This report draws no conclusion across regimes.

Product X, its graph and its matches to the excluded-source records are synthetic; the rules and records come from the public sources each memo cites. The software product-x is assessed under three US regimes, and the model component-m under one EU rule; they are different subjects. Each result is what v0's interpretations of the rules produce on the facts supplied, not a conclusion on how the rules apply.

## Three lineages under two settings

| Lineage | [TEST-INT-DIFFER-001] (s1) | [TEST-INT-THREE-001] (s2) |
|---|---|---|
| Base row | UNSETTLED (U1) | UNSETTLED (U2) |
| Alt row | APPLIES | UNSETTLED (U3) |

## The base case under each setting

| Rule | s1 | s2 |
|---|---|---|
| [TEST-INT-AGREE-001] | APPLIES | APPLIES |
| [TEST-INT-ALLOPEN-001] | APPLIES | APPLIES |
| [TEST-INT-COND-001] | UNSETTLED (U4) | UNSETTLED (U5) |
| [TEST-INT-DIFFER-001] | UNSETTLED (U1) | DOES_NOT_APPLY (TEST_NOT_MET) |
| [TEST-INT-OPEN-001] | UNSETTLED (U6) | UNSETTLED (U7) |
| [TEST-INT-THREE-001] | UNSETTLED (U8) | UNSETTLED (U2) |

- `s1`: synthetic setting one.
- `s2`: synthetic setting two.

`agency-it` is the setting of the DHS-only runs; for the DHS rules, its results on the base case are the same as under `civilian` (checked by a test in v0).

civilian-nss and defense-sci are boundary settings: each is recorded to show which rules bind there. For defense-sci, see also the DNI row under "Known regimes not built in v0".

## Rules on which the interpretations give different results

Each table shows, for one rule in one run, which facts are decisive under each interpretation (removing one would change that interpretation's result). The tables make no claim about which fact makes the interpretations differ.

### U1: [TEST-INT-DIFFER-001] in base, all records, s1

- Narrow interpretation: DOES_NOT_APPLY (TEST_NOT_MET).
- Broad interpretation: APPLIES.

| Fact | Value | Decisive under the narrow interpretation | Decisive under the broad interpretation |
|---|---|---|---|
| F1 Synthetic fact d1 | (FALSE, verified) | yes |  |

### U2: [TEST-INT-THREE-001] in base, all records, s2

- Narrow interpretation: APPLIES.
- Broad interpretation: DOES_NOT_APPLY (TEST_NOT_MET).
- Third interpretation: INSUFFICIENT_FACTS.

| Fact | Value | Decisive under the narrow interpretation | Decisive under the broad interpretation | Decisive under the third interpretation |
|---|---|---|---|---|
| F2 Synthetic fact t1 | (TRUE, verified) | yes |  |  |
| F3 Synthetic fact t2 | (FALSE, verified) |  | yes |  |

- Missing fact under the third interpretation: F4 Synthetic fact t3.

### U3: [TEST-INT-THREE-001] in alt, all records, s2

- Narrow interpretation: DOES_NOT_APPLY (TEST_NOT_MET).
- Broad interpretation: DOES_NOT_APPLY (TEST_NOT_MET).
- Third interpretation: INSUFFICIENT_FACTS.

| Fact | Value | Decisive under the narrow interpretation | Decisive under the broad interpretation | Decisive under the third interpretation |
|---|---|---|---|---|
| F2 Synthetic fact t1 | (FALSE, verified) | yes |  |  |
| F3 Synthetic fact t2 | (FALSE, verified) |  | yes |  |

- Missing fact under the third interpretation: F4 Synthetic fact t3.

### U4: [TEST-INT-COND-001] in base, all records, s1

- Narrow interpretation: APPLIES.
- Broad interpretation: CONDITIONAL (APPLIES_IF_CONFIRMED).

| Fact | Value | Decisive under the narrow interpretation | Decisive under the broad interpretation |
|---|---|---|---|
| F5 Synthetic fact c1 | (TRUE, verified) | yes |  |
| F6 Synthetic fact c2 | (TRUE, suspected) |  | yes |

### U5: [TEST-INT-COND-001] in base, all records, s2

- Narrow interpretation: APPLIES.
- Broad interpretation: CONDITIONAL (APPLIES_IF_CONFIRMED).

| Fact | Value | Decisive under the narrow interpretation | Decisive under the broad interpretation |
|---|---|---|---|
| F5 Synthetic fact c1 | (TRUE, verified) | yes |  |
| F6 Synthetic fact c2 | (TRUE, suspected) |  | yes |

### U6: [TEST-INT-OPEN-001] in base, all records, s1

- Narrow interpretation: INSUFFICIENT_FACTS.
- Broad interpretation: APPLIES.

| Fact | Value | Decisive under the narrow interpretation | Decisive under the broad interpretation |
|---|---|---|---|
| F7 Synthetic fact p1 | (TRUE, verified) |  | yes |

- Missing fact under the narrow interpretation: F8 Synthetic fact k13.

### U7: [TEST-INT-OPEN-001] in base, all records, s2

- Narrow interpretation: INSUFFICIENT_FACTS.
- Broad interpretation: APPLIES.

| Fact | Value | Decisive under the narrow interpretation | Decisive under the broad interpretation |
|---|---|---|---|
| F7 Synthetic fact p1 | (TRUE, verified) |  | yes |

- Missing fact under the narrow interpretation: F8 Synthetic fact k13.

### U8: [TEST-INT-THREE-001] in base, all records, s1

- Narrow interpretation: APPLIES.
- Broad interpretation: DOES_NOT_APPLY (TEST_NOT_MET).
- Third interpretation: INSUFFICIENT_FACTS.

| Fact | Value | Decisive under the narrow interpretation | Decisive under the broad interpretation | Decisive under the third interpretation |
|---|---|---|---|---|
| F2 Synthetic fact t1 | (TRUE, verified) | yes |  |  |
| F3 Synthetic fact t2 | (FALSE, verified) |  | yes |  |

- Missing fact under the third interpretation: F4 Synthetic fact t3.

## Changes from the base case

Each variant changes its base as described. For each rule whose result changed, or whose result under an interpretation changed, the facts it refers to that changed are listed; the list makes no claim about which of them made the difference.

### alt: Synthetic: test.d1 recorded TRUE.

- Base: base, all records, s1.
- Results: the headline row "Alt row".
- Changed fact for [TEST-INT-DIFFER-001]: F1 Synthetic fact d1: (FALSE, verified) in the base; (TRUE, verified) here.
- Base: base, all records, s2.
- Results: the headline row "Alt row".
- Changed fact for [TEST-INT-THREE-001]: F2 Synthetic fact t1: (TRUE, verified) in the base; (FALSE, verified) here.

### flip: Synthetic: test.d1 recorded TRUE under s1.

- Base: base, all records, s1.
- [TEST-INT-DIFFER-001]: UNSETTLED in the base; APPLIES here.
- Changed fact for [TEST-INT-DIFFER-001]: F1 Synthetic fact d1: (FALSE, verified) in the base; (TRUE, verified) here.

### third: Synthetic: test.t3 recorded FALSE.

- Base: base, all records, s1.
- [TEST-INT-THREE-001], third interpretation: INSUFFICIENT_FACTS in the base; DOES_NOT_APPLY (TEST_NOT_MET) here.
- Changed fact for [TEST-INT-THREE-001]: F4 Synthetic fact t3: (not supplied) in the base; (FALSE, verified) here.

### unknown: Synthetic: test.d2 UNKNOWN and test.d3 FALSE.

- Base: base, all records, s1.
- [TEST-INT-DIFFER-001], broad interpretation: APPLIES in the base; INSUFFICIENT_FACTS here.
- Changed fact for [TEST-INT-DIFFER-001]: F9 Synthetic fact d2: (TRUE, verified) in the base; (UNKNOWN) here.
- Changed fact for [TEST-INT-DIFFER-001]: F10 Synthetic fact d3: (TRUE, verified) in the base; (FALSE, verified) here.

### unread: Synthetic: a fact no rule reads is recorded.

- Base: base, all records, s1.
- No rule's result changed.

### decisive: Synthetic: test.d3 recorded FALSE.

- Base: base, all records, s1.
- No rule's result changed.

## The model subject: component-m under the EU rule

- Run: base, EU rule.
- [TEST-INT-AGREE-001] Result: APPLIES. On the facts supplied, the conditions of this rule are met.
- Run: eu1, EU rule (the base of eu8 and eu10).
- Synthetic: test.g1 and test.g2 recorded FALSE.
- [TEST-INT-AGREE-001] Result: DOES_NOT_APPLY (TEST_NOT_MET). On the facts supplied, the conditions of this rule are not met.
- component-m's EU result is the same in the direct, derived, listed-teacher and clause-b-chain scenarios (checked by a test in v0).

## Known regimes not built in v0

| Regime | Status |
|---|---|
| Synthetic regime | none found |

## Facts referred to in this report

Fact numbers are used only in this report. A fact's value can differ between runs, so this list gives each fact's label and identifier only.

- F1 Synthetic fact d1: `test.d1`.
- F2 Synthetic fact t1: `test.t1`.
- F3 Synthetic fact t2: `test.t2`.
- F4 Synthetic fact t3: `test.t3`.
- F5 Synthetic fact c1: `test.c1`.
- F6 Synthetic fact c2: `test.c2`.
- F7 Synthetic fact p1: `test.p1`.
- F8 Synthetic fact k13: `test.k13`.
- F9 Synthetic fact d2: `test.d2`.
- F10 Synthetic fact d3: `test.d3`.
