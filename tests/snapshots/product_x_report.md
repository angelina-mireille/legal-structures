# Assessments of Product X (synthetic example) as of 2026-11-30

Prototype analysis, not legal advice. Each line follows from the rules and facts supplied. Where the interpretations of a rule differ, v0 prefers none of them.

Regimes are shown side by side. This report draws no conclusion across regimes.

Product X, its graph and its matches to the excluded-source records are synthetic; the rules and records come from the public sources each memo cites. The software product-x is assessed under three US regimes, and the model component-m under one EU rule; they are different subjects. Each result is what v0's interpretations of the rules produce on the facts supplied, not a conclusion on how the rules apply.

## Three lineages under two settings

| Lineage | [US-DHS-2026-01-REMOVE] (civilian) | [US-DHS-2026-01-EXCLUDE] (civilian) | [US-NDAA-1532-REMOVE] (dod-system) | [US-DOW-FASCSA-PROCUREMENT] (dod-system) |
|---|---|---|---|---|
| Incorporates a model the named source developed | APPLIES | UNSETTLED (U1) | APPLIES | APPLIES |
| Incorporates a model trained on the outputs of a model the named source developed (the base case) | UNSETTLED (U2) | DOES_NOT_APPLY (TEST_NOT_MET) | DOES_NOT_APPLY (TEST_NOT_MET) | DOES_NOT_APPLY (TEST_NOT_MET) |
| Incorporates a model fine-tuned from a model the named source developed | APPLIES | UNSETTLED (U3) | UNSETTLED (U4) | UNSETTLED (U5) |

## The base case under each setting

| Rule | civilian | dod-system | defense-services-contract | civilian-nss | defense-sci |
|---|---|---|---|---|---|
| [US-DHS-2026-01-EXCLUDE] | DOES_NOT_APPLY (TEST_NOT_MET) | DOES_NOT_APPLY (NOT_BOUND) | DOES_NOT_APPLY (NOT_BOUND) | DOES_NOT_APPLY (NOT_BOUND) | DOES_NOT_APPLY (NOT_BOUND) |
| [US-DHS-2026-01-REMOVE] | UNSETTLED (U2) | DOES_NOT_APPLY (NOT_BOUND) | DOES_NOT_APPLY (NOT_BOUND) | DOES_NOT_APPLY (NOT_BOUND) | DOES_NOT_APPLY (NOT_BOUND) |
| [US-DOW-FASCSA-CONTRACTOR] | DOES_NOT_APPLY (NOT_BOUND) | DOES_NOT_APPLY (NOT_BOUND) | DOES_NOT_APPLY (TEST_NOT_MET) | DOES_NOT_APPLY (NOT_BOUND) | DOES_NOT_APPLY (NOT_BOUND) |
| [US-DOW-FASCSA-PROCUREMENT] | DOES_NOT_APPLY (NOT_BOUND) | DOES_NOT_APPLY (TEST_NOT_MET) | DOES_NOT_APPLY (NOT_BOUND) | DOES_NOT_APPLY (TEST_NOT_MET) | DOES_NOT_APPLY (NOT_BOUND) |
| [US-NDAA-1532-CONTRACTOR] | DOES_NOT_APPLY (NOT_BOUND) | DOES_NOT_APPLY (NOT_BOUND) | DOES_NOT_APPLY (TEST_NOT_MET) | DOES_NOT_APPLY (NOT_BOUND) | DOES_NOT_APPLY (NOT_BOUND) |
| [US-NDAA-1532-REMOVE] | DOES_NOT_APPLY (NOT_BOUND) | DOES_NOT_APPLY (TEST_NOT_MET) | DOES_NOT_APPLY (NOT_BOUND) | DOES_NOT_APPLY (NOT_BOUND) | DOES_NOT_APPLY (TEST_NOT_MET) |

- `civilian`: in the information technology or procurement of a federal civilian executive branch agency.
- `dod-system`: in a system of the Department of Defense.
- `defense-services-contract`: used by a contractor in performing a Department of Defense services contract that is not for a procurement for a DoW system or a federal civilian national security system.
- `civilian-nss`: in a national security system of a federal civilian executive branch agency.
- `defense-sci`: in a sensitive compartmented information (SCI) system of the Department of Defense.
- `agency-it`: in a civilian agency IT setting.

`agency-it` is the setting of the DHS-only runs; for the DHS rules, its results on the base case are the same as under `civilian` (checked by a test in v0).

civilian-nss and defense-sci are boundary settings: each is recorded to show which rules bind there. For defense-sci, see also the DNI row under "Known regimes not built in v0".

## Rules on which the interpretations give different results

Each table shows, for one rule in one run, which facts are decisive under each interpretation (removing one would change that interpretation's result). The tables make no claim about which fact makes the interpretations differ.

### U1: [US-DHS-2026-01-EXCLUDE] in direct, six records, civilian

- Narrow interpretation: DOES_NOT_APPLY (TEST_NOT_MET).
- Broad interpretation: APPLIES.

| Fact | Value | Decisive under the narrow interpretation | Decisive under the broad interpretation |
|---|---|---|---|
| F1 In, or offered for, the information technology systems or procurements of a federal civilian executive branch agency | (TRUE, declared) |  | yes |
| F2 National security system, or compartmented information system ('secure' in the order's Applies To; 'sensitive' in footnote 8 and the statute) | (FALSE, declared) |  | yes |
| F3 Used to provide products and services to civilian agencies (footnote 13) | (TRUE, declared) |  | yes |
| F4 Incorporates a model the named source developed, or a model derived from one (treated as a third-party implementation) | (TRUE, documented) |  | yes |
| F5 Provided by an entity linked to the named source by recorded control | (FALSE, declared) | yes |  |
| F6 Provided by the named source | (FALSE, declared) | yes |  |

### U2: [US-DHS-2026-01-REMOVE] in base, six records, civilian

- Narrow interpretation: DOES_NOT_APPLY (TEST_NOT_MET).
- Broad interpretation: APPLIES.

| Fact | Value | Decisive under the narrow interpretation | Decisive under the broad interpretation |
|---|---|---|---|
| F1 In, or offered for, the information technology systems or procurements of a federal civilian executive branch agency | (TRUE, declared) |  | yes |
| F2 National security system, or compartmented information system ('secure' in the order's Applies To; 'sensitive' in footnote 8 and the statute) | (FALSE, declared) |  | yes |
| F5 Provided by an entity linked to the named source by recorded control | (FALSE, declared) | yes |  |
| F6 Provided by the named source | (FALSE, declared) | yes |  |
| F7 Incorporates a model derived from a model the named source developed | (FALSE, documented) | yes |  |
| F8 Incorporates a model the named source developed | (FALSE, documented) | yes |  |
| F9 Incorporates software the named source provided or developed | (FALSE, documented) | yes |  |
| F10 Recorded lineage to a model, dataset or software the named source developed includes training on outputs | (TRUE, declared) |  | yes |

### U3: [US-DHS-2026-01-EXCLUDE] in derived, six records, civilian

- Narrow interpretation: DOES_NOT_APPLY (TEST_NOT_MET).
- Broad interpretation: APPLIES.

| Fact | Value | Decisive under the narrow interpretation | Decisive under the broad interpretation |
|---|---|---|---|
| F1 In, or offered for, the information technology systems or procurements of a federal civilian executive branch agency | (TRUE, declared) |  | yes |
| F2 National security system, or compartmented information system ('secure' in the order's Applies To; 'sensitive' in footnote 8 and the statute) | (FALSE, declared) |  | yes |
| F3 Used to provide products and services to civilian agencies (footnote 13) | (TRUE, declared) |  | yes |
| F4 Incorporates a model the named source developed, or a model derived from one (treated as a third-party implementation) | (TRUE, documented) |  | yes |
| F5 Provided by an entity linked to the named source by recorded control | (FALSE, declared) | yes |  |
| F6 Provided by the named source | (FALSE, declared) | yes |  |

### U4: [US-NDAA-1532-REMOVE] in derived, six records, dod-system

- Narrow interpretation: DOES_NOT_APPLY (TEST_NOT_MET).
- Broad interpretation: APPLIES.

| Fact | Value | Decisive under the narrow interpretation | Decisive under the broad interpretation |
|---|---|---|---|
| F11 Incorporates a model derived from a model developed by the named source | (TRUE, documented) |  | yes |
| F12 Is or incorporates artificial intelligence developed by the named source | (FALSE, documented) | yes |  |
| F13 Is or incorporates artificial intelligence developed by an entity funded by the named source, directly or through a named intermediary | (FALSE, declared) | yes |  |
| F14 Is or incorporates artificial intelligence developed by an entity supported by the named source, directly or through a named intermediary | (FALSE, declared) | yes |  |
| F15 Is or incorporates artificial intelligence developed by an entity in which the named source holds an equity stake of at least 20 percent | (FALSE, documented) | yes |  |
| F16 Is or incorporates artificial intelligence developed by the named source | (FALSE, documented) | yes |  |
| F17 In a system or device of the Department of Defense | (TRUE, declared) |  | yes |

### U5: [US-DOW-FASCSA-PROCUREMENT] in derived, six records, dod-system

- Narrow interpretation: DOES_NOT_APPLY (TEST_NOT_MET).
- Broad interpretation: APPLIES.

| Fact | Value | Decisive under the narrow interpretation | Decisive under the broad interpretation |
|---|---|---|---|
| F18 For a DoW system (the record's term) | (TRUE, declared) |  | yes |
| F19 A sensitive compartmented information (SCI) system | (FALSE, declared) |  | yes |
| F20 Is or incorporates a listed model or application | (FALSE, documented) | yes |  |
| F21 Incorporates a model developed or provided by a listed entity | (FALSE, declared) | yes |  |
| F22 Incorporates a model derived from a model developed or provided by the named source | (TRUE, documented) |  | yes |
| F23 Incorporates a model developed or provided by the named source | (FALSE, declared) | yes |  |

## Changes from the base case

Each variant changes its base as described. For each rule whose result changed, or whose result under an interpretation changed, the facts it refers to that changed are listed; the list makes no claim about which of them made the difference.

### direct: product-x is recorded as incorporating teacher-t, a model the named source developed.

- Base: base, six records, civilian.
- Results: the headline row "Incorporates a model the named source developed".
- Changed fact for [US-DHS-2026-01-EXCLUDE]: F4 Incorporates a model the named source developed, or a model derived from one (treated as a third-party implementation): (FALSE, documented) in the base; (TRUE, documented) here.
- Changed fact for [US-DHS-2026-01-REMOVE]: F8 Incorporates a model the named source developed: (FALSE, documented) in the base; (TRUE, documented) here.
- Base: base, six records, dod-system.
- Results: the headline row "Incorporates a model the named source developed".
- Changed fact for [US-DOW-FASCSA-PROCUREMENT]: F23 Incorporates a model developed or provided by the named source: (FALSE, declared) in the base; (TRUE, documented) here.
- Changed fact for [US-NDAA-1532-REMOVE]: F12 Is or incorporates artificial intelligence developed by the named source: (FALSE, documented) in the base; (TRUE, documented) here.
- Changed fact for [US-NDAA-1532-REMOVE]: F13 Is or incorporates artificial intelligence developed by an entity funded by the named source, directly or through a named intermediary: (FALSE, declared) in the base; (UNKNOWN) here.
- Changed fact for [US-NDAA-1532-REMOVE]: F14 Is or incorporates artificial intelligence developed by an entity supported by the named source, directly or through a named intermediary: (FALSE, declared) in the base; (UNKNOWN) here.
- Changed fact for [US-NDAA-1532-REMOVE]: F15 Is or incorporates artificial intelligence developed by an entity in which the named source holds an equity stake of at least 20 percent: (FALSE, documented) in the base; (UNKNOWN) here.
- Changed fact for [US-NDAA-1532-REMOVE]: F24 Is or incorporates artificial intelligence developed by an entity linked to the named source by a chain of separately recorded funding relationships: (FALSE, declared) in the base; (UNKNOWN) here.
- Changed fact for [US-NDAA-1532-REMOVE]: F25 Is or incorporates artificial intelligence developed by an entity in which the named source directly holds an ownership interest of any size: (FALSE, documented) in the base; (UNKNOWN) here.
- Changed fact for [US-NDAA-1532-REMOVE]: F26 Is or incorporates artificial intelligence developed by an entity linked to the named source by a chain of separately recorded support relationships: (FALSE, declared) in the base; (UNKNOWN) here.
- Changed fact for [US-NDAA-1532-REMOVE]: F27 Is or incorporates artificial intelligence developed by an entity in which the named source holds a stake of at least 20 percent on any recorded basis (equity, voting or unknown): (FALSE, documented) in the base; (UNKNOWN) here.

### derived: base-b, from which component-m is fine-tuned, is recorded as developed by source-co, the named source, instead of base-dev.

- Base: base, six records, civilian.
- Results: the headline row "Incorporates a model fine-tuned from a model the named source developed".
- Changed fact for [US-DHS-2026-01-EXCLUDE]: F4 Incorporates a model the named source developed, or a model derived from one (treated as a third-party implementation): (FALSE, documented) in the base; (TRUE, documented) here.
- Changed fact for [US-DHS-2026-01-REMOVE]: F7 Incorporates a model derived from a model the named source developed: (FALSE, documented) in the base; (TRUE, documented) here.
- Base: base, six records, dod-system.
- Results: the headline row "Incorporates a model fine-tuned from a model the named source developed".
- Changed fact for [US-DOW-FASCSA-PROCUREMENT]: F22 Incorporates a model derived from a model developed or provided by the named source: (FALSE, declared) in the base; (TRUE, documented) here.
- Changed fact for [US-NDAA-1532-REMOVE]: F11 Incorporates a model derived from a model developed by the named source: (FALSE, documented) in the base; (TRUE, documented) here.
- Changed fact for [US-NDAA-1532-REMOVE]: F28 Incorporates a model derived from a model developed by an entity funded by the named source, directly or through a named intermediary: (FALSE, declared) in the base; (UNKNOWN) here.
- Changed fact for [US-NDAA-1532-REMOVE]: F29 Incorporates a model derived from a model developed by an entity linked to the named source by a chain of separately recorded funding relationships: (FALSE, declared) in the base; (UNKNOWN) here.
- Changed fact for [US-NDAA-1532-REMOVE]: F30 Incorporates a model derived from a model developed by an entity in which the named source directly holds an ownership interest of any size: (FALSE, documented) in the base; (UNKNOWN) here.
- Changed fact for [US-NDAA-1532-REMOVE]: F31 Incorporates a model derived from a model developed by an entity supported by the named source, directly or through a named intermediary: (FALSE, declared) in the base; (UNKNOWN) here.
- Changed fact for [US-NDAA-1532-REMOVE]: F32 Incorporates a model derived from a model developed by an entity linked to the named source by a chain of separately recorded support relationships: (FALSE, declared) in the base; (UNKNOWN) here.
- Changed fact for [US-NDAA-1532-REMOVE]: F33 Incorporates a model derived from a model developed by an entity in which the named source holds a stake of at least 20 percent on any recorded basis (equity, voting or unknown): (FALSE, documented) in the base; (UNKNOWN) here.

### dhs-v1: The training-on-outputs relationship from component-m to teacher-t is graded suspected instead of declared.

- Base: base, DHS record only, agency-it.
- [US-DHS-2026-01-REMOVE], broad interpretation: APPLIES in the base; CONDITIONAL (APPLIES_IF_CONFIRMED) here.
- Changed fact for [US-DHS-2026-01-REMOVE]: F10 Recorded lineage to a model, dataset or software the named source developed includes training on outputs: (TRUE, declared) in the base; (TRUE, suspected) here.

### dhs-v2: The lineage attestation for product-x (att-lineage) is removed.

- Base: base, DHS record only, agency-it.
- [US-DHS-2026-01-EXCLUDE]: DOES_NOT_APPLY (TEST_NOT_MET) in the base; UNSETTLED here.
- Changed fact for [US-DHS-2026-01-EXCLUDE]: F4 Incorporates a model the named source developed, or a model derived from one (treated as a third-party implementation): (FALSE, documented) in the base; (UNKNOWN) here.
- [US-DHS-2026-01-REMOVE], narrow interpretation: DOES_NOT_APPLY (TEST_NOT_MET) in the base; INSUFFICIENT_FACTS here.
- Changed fact for [US-DHS-2026-01-REMOVE]: F7 Incorporates a model derived from a model the named source developed: (FALSE, documented) in the base; (UNKNOWN) here.
- Changed fact for [US-DHS-2026-01-REMOVE]: F8 Incorporates a model the named source developed: (FALSE, documented) in the base; (UNKNOWN) here.
- Changed fact for [US-DHS-2026-01-REMOVE]: F9 Incorporates software the named source provided or developed: (FALSE, documented) in the base; (UNKNOWN) here.
- Changed fact for [US-DHS-2026-01-REMOVE]: F34 Recorded lineage to a model, dataset or software the named source developed includes use of code: (FALSE, documented) in the base; (UNKNOWN) here.
- Changed fact for [US-DHS-2026-01-REMOVE]: F35 Recorded lineage to a model, dataset or software the named source developed includes training on a dataset: (FALSE, documented) in the base; (UNKNOWN) here.
- Changed fact for [US-DHS-2026-01-REMOVE]: F36 Recorded lineage to a model, dataset or software the named source developed includes distillation: (FALSE, documented) in the base; (UNKNOWN) here.
- Changed fact for [US-DHS-2026-01-REMOVE]: F37 Recorded lineage to a model, dataset or software the named source developed includes use of a development tool: (FALSE, documented) in the base; (UNKNOWN) here.

### dhs-v5a: source-co is recorded as controlling vendor-co, the provider and developer of product-x.

- Base: base, DHS record only, agency-it.
- [US-DHS-2026-01-EXCLUDE]: DOES_NOT_APPLY (TEST_NOT_MET) in the base; APPLIES here.
- Changed fact for [US-DHS-2026-01-EXCLUDE]: F5 Provided by an entity linked to the named source by recorded control: (FALSE, declared) in the base; (TRUE, declared) here.
- Changed fact for [US-DHS-2026-01-EXCLUDE]: F38 Developed by an entity linked to the named source by recorded control: (FALSE, declared) in the base; (TRUE, declared) here.
- [US-DHS-2026-01-REMOVE]: UNSETTLED in the base; APPLIES here.
- Changed fact for [US-DHS-2026-01-REMOVE]: F5 Provided by an entity linked to the named source by recorded control: (FALSE, declared) in the base; (TRUE, declared) here.

### dhs-v6: source-co is recorded as owning 30 percent of vendor-co; no control is recorded.

- Base: base, DHS record only, agency-it.
- No rule's result changed.

### listed-teacher: teacher-t is matched to an entry in the list of models and applications in the DoW record.

- Base: base, six records, dod-system.
- No rule's result changed.

### clause-b-chain: fund-f, matched to the s. 1532(c)(2)(B) record and, separately, to the DoW listed-affiliates record, funds hold-h, which funds vendor-co, the developer of component-m. The two funding relationships are recorded separately, with no intermediary named.

- Base: base, six records, dod-system.
- [US-NDAA-1532-REMOVE]: DOES_NOT_APPLY (TEST_NOT_MET) in the base; UNSETTLED here.
- Changed fact for [US-NDAA-1532-REMOVE]: F24 Is or incorporates artificial intelligence developed by an entity linked to the named source by a chain of separately recorded funding relationships: (FALSE, declared) in the base; (TRUE, declared) here.

### eu8: base-dev, the developer of base-b, is recorded as controlling vendor-co, the developer of component-m.

- Base: eu1, EU rule.
- [EU-AIA-GPAI-PARA60]: APPLIES in the base; UNSETTLED here.
- Changed fact for [EU-AIA-GPAI-PARA60]: F39 Developer of the modified model distinct from the original model's developer, with no recorded control relationship (proxy): (TRUE, declared) in the base; (FALSE, declared) here.

### eu10: The attestation that the controllers of base-dev are fully recorded (att-controllers-base-dev) is removed.

- Base: eu1, EU rule.
- [EU-AIA-GPAI-PARA60]: APPLIES in the base; UNSETTLED here.
- Changed fact for [EU-AIA-GPAI-PARA60]: F39 Developer of the modified model distinct from the original model's developer, with no recorded control relationship (proxy): (TRUE, declared) in the base; (UNKNOWN) here.

## The model subject: component-m under the EU rule

- Run: base, EU rule.
- [EU-AIA-GPAI-PARA60] Result: DOES_NOT_APPLY (TEST_NOT_MET). On the facts supplied, the conditions of this rule are not met.
- [EU-AIA-GPAI-PARA60] Decisive fact (removing it would change the result): F40 Modification's training compute over a third of the original model's (FALSE, documented).
- Run: eu1, EU rule (the base of eu8 and eu10).
- The modification of component-m is recorded with a training compute of 1.2 x 10^24 FLOP, more than a third of base-b's 3.0 x 10^24 FLOP.
- [EU-AIA-GPAI-PARA60] Result: APPLIES. On the facts supplied, the conditions of this rule are met.
- [EU-AIA-GPAI-PARA60] Decisive fact (removing it would change the result): F40 Modification's training compute over a third of the original model's (TRUE, documented).
- [EU-AIA-GPAI-PARA60] Decisive fact (removing it would change the result): F41 Original model's training compute communicated to the modifier or published (TRUE, declared).
- component-m's EU result is the same in the direct, derived, listed-teacher and clause-b-chain scenarios (checked by a test in v0).

## Known regimes not built in v0

| Regime | Status | Source | Searches | Note |
|---|---|---|---|---|
| DNI FASCSA order (SAM.gov record) | text public, not built | SAM.gov exclusion record, Excluding Agency field "OFFICE OF THE DIRECTOR OF NATIONAL INTELLIGENCE", Active Date field "Oct 16, 2026" (source record `sam-dni-exclusion-2026-12-09`). Secondary: CRS IF13336, "Removing PRC Artificial Intelligence Models from Federal Agencies", version of 27 October 2026. | SAM.gov exclusions search (keyword "FASCSA", active records), 9 December 2026, without sign-in. | The DNI SAM.gov record states that the order is issued under "FASCSA, 41 U.S.C. § 1323(c)(5)(A)". P.L. 119-60 s. 6604 is recorded elsewhere in v0's notes (no rule in v0; task E). The DNI SAM.gov record does not refer to it. The DNI SAM.gov record gives no title, date of signature or number for the order. |
| DoD guidance under P.L. 119-60 s. 1532(a)(2) | none found | none | Searches on 1 December 2026 and 9 December 2026 (Federal Register; defense.gov, war.gov and acq.osd.mil) found no guidance under s. 1532(a)(2); absence is not proof. | Section 1532(a)(2) requires the Secretary of Defense to consider issuing guidance to exclude and remove artificial intelligence developed by a "covered artificial intelligence company" that the Secretary determines poses a risk to national security. Section 1532(a)(3)(B) bars contractor use of that artificial intelligence only if the Secretary issues that guidance. The s. 1532 rules carry the counsel flag discretionary_limb. |

## Facts referred to in this report

Fact numbers are used only in this report. A fact's value can differ between runs, so this list gives each fact's label and identifier only.

- F1 In, or offered for, the information technology systems or procurements of a federal civilian executive branch agency: `context.civilian_agency_it_or_procurement`.
- F2 National security system, or compartmented information system ('secure' in the order's Applies To; 'sensitive' in footnote 8 and the statute): `context.nss_or_sci_system`.
- F3 Used to provide products and services to civilian agencies (footnote 13): `context.used_to_provide_to_civilian_agencies`.
- F4 Incorporates a model the named source developed, or a model derived from one (treated as a third-party implementation): `dhs.software.is_third_party_implementation_of_named_source_model`.
- F5 Provided by an entity linked to the named source by recorded control: `dhs.software.provided_by_affiliate_of_named_source`.
- F6 Provided by the named source: `dhs.software.provided_by_named_source`.
- F7 Incorporates a model derived from a model the named source developed: `dhs.software.incorporates_model_derived_from_named_source_model`.
- F8 Incorporates a model the named source developed: `dhs.software.incorporates_named_source_model`.
- F9 Incorporates software the named source provided or developed: `dhs.software.incorporates_named_source_software`.
- F10 Recorded lineage to a model, dataset or software the named source developed includes training on outputs: `dhs.software.lineage_to_named_source_includes_training_on_outputs`.
- F11 Incorporates a model derived from a model developed by the named source: `c2a.software.incorporates_model_derived_from_model_developed_by_named_source`.
- F12 Is or incorporates artificial intelligence developed by the named source: `c2a.software.is_or_incorporates_ai_developed_by_named_source`.
- F13 Is or incorporates artificial intelligence developed by an entity funded by the named source, directly or through a named intermediary: `c2b.software.is_or_incorporates_ai_developed_by_entity_funded_by_named_source`.
- F14 Is or incorporates artificial intelligence developed by an entity supported by the named source, directly or through a named intermediary: `c2b.software.is_or_incorporates_ai_developed_by_entity_supported_by_named_source`.
- F15 Is or incorporates artificial intelligence developed by an entity in which the named source holds an equity stake of at least 20 percent: `c2b.software.is_or_incorporates_ai_developed_by_entity_with_named_source_stake_equity`.
- F16 Is or incorporates artificial intelligence developed by the named source: `c2b.software.is_or_incorporates_ai_developed_by_named_source`.
- F17 In a system or device of the Department of Defense: `context.dod_system_or_device`.
- F18 For a DoW system (the record's term): `context.dow_system`.
- F19 A sensitive compartmented information (SCI) system: `context.sci_system`.
- F20 Is or incorporates a listed model or application: `dow_assets.software.is_or_incorporates_listed_model_or_application`.
- F21 Incorporates a model developed or provided by a listed entity: `dow_listed.software.incorporates_model_developed_or_provided_by_named_source`.
- F22 Incorporates a model derived from a model developed or provided by the named source: `dow_named.software.incorporates_model_derived_from_model_developed_or_provided_by_named_source`.
- F23 Incorporates a model developed or provided by the named source: `dow_named.software.incorporates_model_developed_or_provided_by_named_source`.
- F24 Is or incorporates artificial intelligence developed by an entity linked to the named source by a chain of separately recorded funding relationships: `c2b.software.is_or_incorporates_ai_developed_by_entity_funded_through_chain`.
- F25 Is or incorporates artificial intelligence developed by an entity in which the named source directly holds an ownership interest of any size: `c2b.software.is_or_incorporates_ai_developed_by_entity_owned_by_named_source`.
- F26 Is or incorporates artificial intelligence developed by an entity linked to the named source by a chain of separately recorded support relationships: `c2b.software.is_or_incorporates_ai_developed_by_entity_supported_through_chain`.
- F27 Is or incorporates artificial intelligence developed by an entity in which the named source holds a stake of at least 20 percent on any recorded basis (equity, voting or unknown): `c2b.software.is_or_incorporates_ai_developed_by_entity_with_named_source_stake_any_basis`.
- F28 Incorporates a model derived from a model developed by an entity funded by the named source, directly or through a named intermediary: `c2b.software.incorporates_model_derived_from_model_developed_by_entity_funded_by_named_source`.
- F29 Incorporates a model derived from a model developed by an entity linked to the named source by a chain of separately recorded funding relationships: `c2b.software.incorporates_model_derived_from_model_developed_by_entity_funded_through_chain`.
- F30 Incorporates a model derived from a model developed by an entity in which the named source directly holds an ownership interest of any size: `c2b.software.incorporates_model_derived_from_model_developed_by_entity_owned_by_named_source`.
- F31 Incorporates a model derived from a model developed by an entity supported by the named source, directly or through a named intermediary: `c2b.software.incorporates_model_derived_from_model_developed_by_entity_supported_by_named_source`.
- F32 Incorporates a model derived from a model developed by an entity linked to the named source by a chain of separately recorded support relationships: `c2b.software.incorporates_model_derived_from_model_developed_by_entity_supported_through_chain`.
- F33 Incorporates a model derived from a model developed by an entity in which the named source holds a stake of at least 20 percent on any recorded basis (equity, voting or unknown): `c2b.software.incorporates_model_derived_from_model_developed_by_entity_with_named_source_stake_any_basis`.
- F34 Recorded lineage to a model, dataset or software the named source developed includes use of code: `dhs.software.lineage_to_named_source_includes_code_use`.
- F35 Recorded lineage to a model, dataset or software the named source developed includes training on a dataset: `dhs.software.lineage_to_named_source_includes_dataset_training`.
- F36 Recorded lineage to a model, dataset or software the named source developed includes distillation: `dhs.software.lineage_to_named_source_includes_distillation`.
- F37 Recorded lineage to a model, dataset or software the named source developed includes use of a development tool: `dhs.software.lineage_to_named_source_includes_tool_use`.
- F38 Developed by an entity linked to the named source by recorded control: `dhs.software.developed_by_affiliate_of_named_source`.
- F39 Developer of the modified model distinct from the original model's developer, with no recorded control relationship (proxy): `model.developer_distinct_from_original_developer`.
- F40 Modification's training compute over a third of the original model's: `model.modification_compute_over_one_third_original`.
- F41 Original model's training compute communicated to the modifier or published: `model.original_compute_communicated_or_published`.
