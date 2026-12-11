# Assessment of syn-app (software) as of 2026-11-30

Prototype analysis, not legal advice. Each line follows from the rules and facts supplied. Where the interpretations of a rule differ, v0 prefers none of them.

Regimes are shown side by side. This memo draws no conclusion across regimes.

## Regime US-DHS

### [US-DHS-2026-01-EXCLUDE] DHS Exclusion and Removal Order #2026-01, Required Action 1: exclusion from civilian agency procurements (products only)

#### Result

- [US-DHS-2026-01-EXCLUDE] Result: CONDITIONAL (APPLIES_IF_CONFIRMED). The result rests on facts graded only as suspected. If they are confirmed, the conditions of this rule are met.
- [US-DHS-2026-01-EXCLUDE] Every interpretation of this rule gives this result.
- [US-DHS-2026-01-EXCLUDE] Summary of the narrow interpretation: 'Their products' are products that the named source or an affiliate provides. Footnote 13 does not extend the exclusion to third-party implementations of the named source.
- [US-DHS-2026-01-EXCLUDE] Summary of the broad interpretation: 'Their products' are also products that the named source or an affiliate developed. Footnote 13 extends the exclusion to a third-party implementation of a model that the named source developed, or of a model derived from one, if the implementation is used to provide products and services to civilian agencies.

#### Decisive facts

- [US-DHS-2026-01-EXCLUDE] Decisive fact (removing it would change the result): F1 In, or offered for, the information technology systems or procurements of a federal civilian executive branch agency (TRUE, declared).
- [US-DHS-2026-01-EXCLUDE] Decisive fact (removing it would change the result): F2 National security system, or compartmented information system ('secure' in the order's Applies To; 'sensitive' in footnote 8 and the statute) (FALSE, declared).
- [US-DHS-2026-01-EXCLUDE] Decisive fact (removing it would change the result): F3 Provided by the named source (TRUE, suspected).

#### Open points

- [US-DHS-2026-01-EXCLUDE] Fact to confirm: F3 Provided by the named source (TRUE, suspected).

#### Notes on the facts

- [US-DHS-2026-01-EXCLUDE] Notes for F3:
- [US-DHS-2026-01-EXCLUDE] Path (1 link): syn-app -[provided_by]-> syn-src.
- [US-DHS-2026-01-EXCLUDE] Match basis for F3: printed name.
- [US-DHS-2026-01-EXCLUDE] Fact named in a counsel flag below: F4 Provided by an entity linked to the named source by recorded control (FALSE, documented).
- [US-DHS-2026-01-EXCLUDE] Fact named in a counsel flag below: F5 Developed by an entity linked to the named source by recorded control (FALSE, documented).
- [US-DHS-2026-01-EXCLUDE] Fact named in a counsel flag below: F6 Incorporates a model the named source developed, or a model derived from one (treated as a third-party implementation) (FALSE, documented).

#### Routes that no fact found true explains

- [US-DHS-2026-01-EXCLUDE] Routes to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: v0 stopped after 20 routes, which are listed at the end of regime US-DHS; others may exist.

#### Counsel flags

- [US-DHS-2026-01-EXCLUDE] Counsel flag indirect_control, for F4, F5: Footnotes 9 and 12 treat an individual or business as an affiliate of [the named source] if, "directly or indirectly, either one controls or can control the other; or a third party controls or can control both", and refer to 48 C.F.R. § 2.101. The footnotes themselves state no test of control or of the capacity to control. v0 treats an entity as an affiliate if a recorded control relationship, or a chain of them, links it to [the named source], or if recorded control links a third entity to both. v0 relies on each recorded relationship, whether it is recorded as control or as the capacity to control. v0 expresses no view on what "controls or can control" requires.
- [US-DHS-2026-01-EXCLUDE] Counsel flag owns_not_control, for F4, F5: Footnotes 9 and 12 define an affiliate by control ("controls or can control") and do not refer to ownership. v0 links an entity to [the named source] only through recorded control, does not treat ownership of any size as control, and expresses no view on whether ownership alone can amount to control or to the capacity to control. v0 relies on the recorded statement that the controllers of each entity concerned are fully recorded, including control that arises through ownership. v0 reports routes to [the named source] through ownership that no fact found true explains. The report is not exhaustive.
- [US-DHS-2026-01-EXCLUDE] Counsel flag implementation_pattern, for F6: Footnotes 10 and 13 refer to "third party implementations" of [the named source] and do not define "implementations". v0 treats software as a third-party implementation of [the named source] if it incorporates a model that [the named source] developed, or a model derived from one. v0 does not treat distillation, training on outputs, or use of code, tools or datasets as implementation. This is an interpretation, not a conclusion.
- [US-DHS-2026-01-EXCLUDE] Counsel flag lineage_depth, for F6: The order states no limit on how many steps of incorporation, derivation or development may separate a product from [the named source]. v0 treats a recorded path of any length as linking the product to [the named source]. This is an interpretation, not a conclusion.
- [US-DHS-2026-01-EXCLUDE] Counsel flag secure_vs_sensitive: The order's Applies To line covers Federal Civilian Executive Branch Agencies "except for their national security systems and secure compartmented information systems". Footnote 8, which describes the exclusion and removal authority of the Secretary of Defense and the Director of National Intelligence, refers instead to "sensitive compartmented information systems". v0 relies on the recorded statement of whether the system is a national security system or a compartmented information system, and expresses no view on whether the two phrases describe the same systems.
- [US-DHS-2026-01-EXCLUDE] Counsel flag bundled_interpretations: Required Action 1 directs the exclusion of [the named source], its affiliated entities "and their products" from civilian agency procurements, and footnote 13 adds "To include third party implementations" of [the named source] "used to provide products and services to civilian agencies". The order does not state whether "their products" covers products that [the named source] or an affiliate developed but did not provide, or what footnote 13 adds to the exclusion. Under the narrow interpretation, v0 treats "their products" as products that [the named source] or an affiliate provides, and gives footnote 13 no separate effect. Under the broad interpretation, v0 also treats products that [the named source] or an affiliate developed, and third-party implementations so used, as within the exclusion. Each interpretation takes the same position on both questions. v0 expresses no view on what "their products" covers or on whether footnote 13 extends the exclusion.
- [US-DHS-2026-01-EXCLUDE] Counsel flag entity_limb: Required Action 1 directs the exclusion of [the named source] and its affiliated entities themselves, as well as their products, from civilian agency procurements. v0 assesses software only, does not assess the exclusion of entities, and expresses no view on whether the exclusion applies to a given entity.
- [US-DHS-2026-01-EXCLUDE] Counsel flag anchor_name: The Federal Register notice, the order's body and footnotes 9 and 12 print the name of [the named source] in three different forms. Footnotes 9 and 12 define an affiliate by reference to the form they print. v0 treats an entity matched on any of these forms as the named source, and expresses no view on which form identifies the entity to which the affiliate definition refers.
- [US-DHS-2026-01-EXCLUDE] Counsel flag exceptions: The order's Exceptions section permits an executive agency to request an exception from the DHS issuing official, "such as asking that the order not apply to the agency, certain actions, or for a delay in compliance", in writing within 60 days of the order's issuance. v0's results take no account of any exception, including a delay in compliance. v0 does not assess, and expresses no view on, whether an exception has been or could be granted.
- [US-DHS-2026-01-EXCLUDE] Counsel flag termination_1328: 41 U.S.C. § 1328 provides that the subchapter containing § 1323 "shall terminate on December 31, 2033", and does not state the effect of that termination on orders issued under § 1323. v0 sets no end date and expresses no view on that effect.

#### Source and dates

- [US-DHS-2026-01-EXCLUDE] Source: DHS Exclusion and Removal Order #2026-01, Required Action 1 (91 FR 66349), https://www.govinfo.gov/content/pkg/FR-2026-10-20/pdf/2026-21447.pdf (source record `fr-2026-21447`). Verification: verified, last checked 2026-12-05.
- [US-DHS-2026-01-EXCLUDE] In effect from 2026-07-24. Basis for the dates: The order prints an Original Release Date of "July 24, 2026" and no date of issuance, signature or end. It states that Required Actions 1 and 2 take effect "immediately after" its issuance. v0 applies the rules from 24 July 2026 on the interpretation that the order was issued on its Original Release Date, which is not a conclusion. v0 treats the order's Federal Register date, 20 October 2026, as its publication date, and sets no end date.

### [US-DHS-2026-01-REMOVE] DHS Exclusion and Removal Order #2026-01, Required Action 2: removal from civilian agency information technology systems

#### Result

- [US-DHS-2026-01-REMOVE] Result: CONDITIONAL (APPLIES_IF_CONFIRMED). The result rests on facts graded only as suspected. If they are confirmed, the conditions of this rule are met.
- [US-DHS-2026-01-REMOVE] Every interpretation of this rule gives this result.
- [US-DHS-2026-01-REMOVE] Summary of the narrow interpretation: Products 'provided by' the named source or an affiliate include software that incorporates other software that the named source provided or developed. A third-party product is 'developed using' implementations of the named source only if it incorporates a model the named source developed, or a model derived from one.
- [US-DHS-2026-01-REMOVE] Summary of the broad interpretation: Products 'provided by' the named source or an affiliate include software that incorporates other software that the named source provided or developed. A third-party product is 'developed using' implementations of the named source if it incorporates a model the named source developed, or a model derived from one. It is also so developed if its recorded lineage leads to a model, dataset or software that the named source developed, through distillation, training on outputs, training on a dataset, use of code or use of a development tool.

#### Decisive facts

- [US-DHS-2026-01-REMOVE] Decisive fact (removing it would change the result): F1 In, or offered for, the information technology systems or procurements of a federal civilian executive branch agency (TRUE, declared).
- [US-DHS-2026-01-REMOVE] Decisive fact (removing it would change the result): F2 National security system, or compartmented information system ('secure' in the order's Applies To; 'sensitive' in footnote 8 and the statute) (FALSE, declared).
- [US-DHS-2026-01-REMOVE] Decisive fact (removing it would change the result): F3 Provided by the named source (TRUE, suspected).

#### Open points

- [US-DHS-2026-01-REMOVE] Fact to confirm: F3 Provided by the named source (TRUE, suspected).

#### Notes on the facts

- [US-DHS-2026-01-REMOVE] Notes for F3:
- [US-DHS-2026-01-REMOVE] Path (1 link): syn-app -[provided_by]-> syn-src.
- [US-DHS-2026-01-REMOVE] Match basis for F3: printed name.
- [US-DHS-2026-01-REMOVE] Fact named in a counsel flag below: F4 Provided by an entity linked to the named source by recorded control (FALSE, documented).
- [US-DHS-2026-01-REMOVE] Fact named in a counsel flag below: F7 Incorporates a model the named source developed (FALSE, documented).
- [US-DHS-2026-01-REMOVE] Fact named in a counsel flag below: F8 Incorporates a model derived from a model the named source developed (FALSE, documented).
- [US-DHS-2026-01-REMOVE] Fact named in a counsel flag below: F9 Incorporates software the named source provided or developed (FALSE, documented).
- [US-DHS-2026-01-REMOVE] Fact named in a counsel flag below: F10 Recorded lineage to a model, dataset or software the named source developed includes distillation (FALSE, documented).
- [US-DHS-2026-01-REMOVE] Fact named in a counsel flag below: F11 Recorded lineage to a model, dataset or software the named source developed includes training on outputs (FALSE, documented).
- [US-DHS-2026-01-REMOVE] Fact named in a counsel flag below: F12 Recorded lineage to a model, dataset or software the named source developed includes use of a development tool (FALSE, documented).
- [US-DHS-2026-01-REMOVE] Fact named in a counsel flag below: F13 Recorded lineage to a model, dataset or software the named source developed includes use of code (FALSE, documented).
- [US-DHS-2026-01-REMOVE] Fact named in a counsel flag below: F14 Recorded lineage to a model, dataset or software the named source developed includes training on a dataset (FALSE, documented).

#### Routes that no fact found true explains

- [US-DHS-2026-01-REMOVE] Routes to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: v0 stopped after 20 routes, which are listed at the end of regime US-DHS; others may exist.

#### Counsel flags

- [US-DHS-2026-01-REMOVE] Counsel flag indirect_control, for F4: Footnotes 9 and 12 treat an individual or business as an affiliate of [the named source] if, "directly or indirectly, either one controls or can control the other; or a third party controls or can control both", and refer to 48 C.F.R. § 2.101. The footnotes themselves state no test of control or of the capacity to control. v0 treats an entity as an affiliate if a recorded control relationship, or a chain of them, links it to [the named source], or if recorded control links a third entity to both. v0 relies on each recorded relationship, whether it is recorded as control or as the capacity to control. v0 expresses no view on what "controls or can control" requires.
- [US-DHS-2026-01-REMOVE] Counsel flag owns_not_control, for F4: Footnotes 9 and 12 define an affiliate by control ("controls or can control") and do not refer to ownership. v0 links an entity to [the named source] only through recorded control, does not treat ownership of any size as control, and expresses no view on whether ownership alone can amount to control or to the capacity to control. v0 relies on the recorded statement that the controllers of each entity concerned are fully recorded, including control that arises through ownership. v0 reports routes to [the named source] through ownership that no fact found true explains. The report is not exhaustive.
- [US-DHS-2026-01-REMOVE] Counsel flag lineage_depth, for F7, F8, F9, F10, F11, F12, F13, F14: The order states no limit on how many steps of incorporation, derivation or development may separate a product from [the named source]. v0 treats a recorded path of any length as linking the product to [the named source]. This is an interpretation, not a conclusion.
- [US-DHS-2026-01-REMOVE] Counsel flag component_as_provided, for F9: Required Action 2 directs the removal of "products provided by" [the named source] and does not state whether a product that incorporates other software from [the named source] is itself so provided. v0 treats software that incorporates, at any level, other software that [the named source] provided or only developed as a product provided by [the named source]. This is an interpretation, not a conclusion.
- [US-DHS-2026-01-REMOVE] Counsel flag code_first, for F13: Required Action 2 directs the removal of third-party products "developed using" implementations of [the named source] and does not define "implementations". v0 treats a product whose development used code that [the named source] developed as within that phrase under the broad interpretation only. v0 expresses no view on whether "implementations" refers to code.
- [US-DHS-2026-01-REMOVE] Counsel flag secure_vs_sensitive: The order's Applies To line covers Federal Civilian Executive Branch Agencies "except for their national security systems and secure compartmented information systems". Footnote 8, which describes the exclusion and removal authority of the Secretary of Defense and the Director of National Intelligence, refers instead to "sensitive compartmented information systems". v0 relies on the recorded statement of whether the system is a national security system or a compartmented information system, and expresses no view on whether the two phrases describe the same systems.
- [US-DHS-2026-01-REMOVE] Counsel flag ict_definition: Footnotes 11 and 14, which the order attaches to the removal limb of its Scope paragraph and to Required Action 2, state that orders issued by the Secretary of Homeland Security would apply to civilian "information and communications technology" as defined by 41 U.S.C. § 1321(5). v0 does not assess, and expresses no view on, whether the software falls within that definition.
- [US-DHS-2026-01-REMOVE] Counsel flag scope_limb_wording: The removal limb of the order's Scope paragraph omits the word "affiliated" that the exclusion limb and Required Action 2 use to describe the entities whose products are covered. Footnotes 9 and 12, which the order attaches to the exclusion limb and to Required Action 1, define "affiliated entity" and "affiliate". v0 treats the removal rule as covering products provided by an affiliate, as Required Action 2's wording does, and applies the definition in footnotes 9 and 12 to it. This is an interpretation, not a conclusion.
- [US-DHS-2026-01-REMOVE] Counsel flag developed_using: Required Action 2 directs the removal of third-party products and services "developed using" implementations of [the named source], and the order defines neither "developed using" nor "implementations". Under the narrow interpretation, v0 treats a product as so developed only if it incorporates a model that [the named source] developed, or a model derived from one. Under the broad interpretation, v0 also treats a product as so developed if its recorded lineage leads to a model, dataset or software that [the named source] developed, through distillation, training on outputs, training on a dataset, use of code or use of a development tool. v0 expresses no view on what "developed using" implementations of [the named source] covers.
- [US-DHS-2026-01-REMOVE] Counsel flag anchor_name: The Federal Register notice, the order's body and footnotes 9 and 12 print the name of [the named source] in three different forms. Footnotes 9 and 12 define an affiliate by reference to the form they print. v0 treats an entity matched on any of these forms as the named source, and expresses no view on which form identifies the entity to which the affiliate definition refers.
- [US-DHS-2026-01-REMOVE] Counsel flag exceptions: The order's Exceptions section permits an executive agency to request an exception from the DHS issuing official, "such as asking that the order not apply to the agency, certain actions, or for a delay in compliance", in writing within 60 days of the order's issuance. v0's results take no account of any exception, including a delay in compliance. v0 does not assess, and expresses no view on, whether an exception has been or could be granted.
- [US-DHS-2026-01-REMOVE] Counsel flag termination_1328: 41 U.S.C. § 1328 provides that the subchapter containing § 1323 "shall terminate on December 31, 2033", and does not state the effect of that termination on orders issued under § 1323. v0 sets no end date and expresses no view on that effect.

#### Source and dates

- [US-DHS-2026-01-REMOVE] Source: DHS Exclusion and Removal Order #2026-01, Required Action 2 (91 FR 66349), https://www.govinfo.gov/content/pkg/FR-2026-10-20/pdf/2026-21447.pdf (source record `fr-2026-21447`). Verification: verified, last checked 2026-12-05.
- [US-DHS-2026-01-REMOVE] In effect from 2026-07-24. Basis for the dates: The order prints an Original Release Date of "July 24, 2026" and no date of issuance, signature or end. It states that Required Actions 1 and 2 take effect "immediately after" its issuance. v0 applies the rules from 24 July 2026 on the interpretation that the order was issued on its Original Release Date, which is not a conclusion. v0 treats the order's Federal Register date, 20 October 2026, as its publication date, and sets no end date.

### Regime US-DHS: routes that no fact found true explains

- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-01 -[developed_by]-> syn-src.
- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-02 -[developed_by]-> syn-src.
- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-03 -[developed_by]-> syn-src.
- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-04 -[developed_by]-> syn-src.
- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-05 -[developed_by]-> syn-src.
- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-06 -[developed_by]-> syn-src.
- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-07 -[developed_by]-> syn-src.
- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-08 -[developed_by]-> syn-src.
- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-09 -[developed_by]-> syn-src.
- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-10 -[developed_by]-> syn-src.
- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-11 -[developed_by]-> syn-src.
- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-12 -[developed_by]-> syn-src.
- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-13 -[developed_by]-> syn-src.
- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-14 -[developed_by]-> syn-src.
- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-15 -[developed_by]-> syn-src.
- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-16 -[developed_by]-> syn-src.
- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-17 -[developed_by]-> syn-src.
- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-18 -[developed_by]-> syn-src.
- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-19 -[developed_by]-> syn-src.
- Route to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: syn-app <-[uses_code_from]- syn-fork-20 -[developed_by]-> syn-src.
- Routes to Named source (excluded-source record `us-dhs-2026-01-named-source`) that no fact found true explains: v0 stopped after 20 routes; others may exist.

## Regime US-DOW

### [US-DOW-FASCSA-CONTRACTOR] DoW FASCSA order (SAM.gov record): prohibition on contractors providing or using covered articles in the performance of a federal contract

#### Warnings

- [US-DOW-FASCSA-CONTRACTOR] Warning NOT_VERIFIED: verification status is secondary
- [US-DOW-FASCSA-CONTRACTOR] Warning NOT_VERIFIED on [US-DOW-FASCSA-APPLIES-CONTRACTS], which this rule relies on: verification status is secondary

#### Result

- [US-DOW-FASCSA-CONTRACTOR] Result: DOES_NOT_APPLY (NOT_BOUND). On the facts supplied, the binding condition in [US-DOW-FASCSA-APPLIES-CONTRACTS] is not met, so v0 does not assess the other conditions of this rule.
- [US-DOW-FASCSA-CONTRACTOR] Every interpretation of this rule gives this result.
- [US-DOW-FASCSA-CONTRACTOR] Summary of the narrow interpretation: The record's 'and variants' refers only to variants that the named source developed or provided. An unlisted entity is within the definition only if recorded, with evidence, as a subordinate, subsidiary or affiliated entity. The contractor prohibition reaches only contracts for procurements to which the order applies (DoW systems and federal civilian national security systems, other than SCI systems).
- [US-DOW-FASCSA-CONTRACTOR] Summary of the broad interpretation: The record's 'and variants' also covers a model that another party derived from a listed model or from a model the named source developed or provided. An unlisted entity linked to the named source by a chain of control is also within the definition. The contractor prohibition reaches the performance of any federal contract.

#### Decisive facts

- [US-DOW-FASCSA-CONTRACTOR] Decisive fact (removing it would change the result): F15 Provided or used in the performance of a federal contract, as prime contractor or subcontractor at any tier (FALSE, declared).

#### Counsel flags

- [US-DOW-FASCSA-CONTRACTOR] Counsel flag implement: The record covers applications or services that "implement" one or more artificial intelligence models developed or provided by [the named source], and does not define "implement". v0 treats software as implementing a model if the software incorporates that model, directly or through other incorporated software at any level. This is an interpretation, not a conclusion.
- [US-DOW-FASCSA-CONTRACTOR] Counsel flag distillation_not_variant: The record lists covered models "and variants" but does not define "variants". v0 does not treat a model that another party developed through distillation, training on outputs, or use of the named source's code, tools or datasets as a variant of a listed model. v0 treats a model that the named source itself developed by distillation as developed by the named source. This is an interpretation, not a conclusion.
- [US-DOW-FASCSA-CONTRACTOR] Counsel flag defined_term_affiliates: The record defines the named source to include its "subordinate, subsidiary, or affiliated offices or entities", including those it lists. v0 treats a listed entity as within that definition and reports whether each fact rests on the named source or on a listed entity.
- [US-DOW-FASCSA-CONTRACTOR] Counsel flag unlisted_affiliates: The record's list of affiliated entities is non-exhaustive and states no test for a "subordinate, subsidiary, or affiliated" entity. Under both interpretations, v0 treats an unlisted entity as within the definition if it is recorded, with evidence, as a subordinate, subsidiary or affiliated entity. Under the broad interpretation, v0 also treats an entity linked to the named source by a chain of control as within it. v0 expresses no view on whether a link by control alone brings an entity within the definition.
- [US-DOW-FASCSA-CONTRACTOR] Counsel flag contractor_scope: The record states that the order "applies to executive agency procurements for" two classes of systems, and separately that it "prohibits prime contractors and subcontractors at any tier from providing or using in the performance of a federal contract any covered articles". The record does not state whether the contractor prohibition is limited to contracts for those procurements. Under the narrow interpretation, v0 treats only contracts for those procurements as within the prohibition; under the broad interpretation, it treats the performance of any federal contract as within it. v0 expresses no view on the scope of the contractor prohibition.
- [US-DOW-FASCSA-CONTRACTOR] Counsel flag record_not_order: The text applied is the Additional Comments field of the SAM.gov exclusion record, not the signed order; the record gives no title, date or number for the order. The record names the issuing official as the "Under Secretary of War for Acquisition and Sustainment", lists the excluding agency as "DEPT OF DEFENSE", and cites the authority as "41 U.S.C. section 1323(c)(S)(A)(ii)". v0 applies the record's text as printed and expresses no view on whether it reproduces the signed order.
- [US-DOW-FASCSA-CONTRACTOR] Counsel flag termination_1328: 41 U.S.C. § 1328 provides that the subchapter containing § 1323 "shall terminate on December 31, 2033", and does not state the effect of that termination on orders issued under § 1323. v0 sets no end date and expresses no view on that effect.

#### Source and dates

- [US-DOW-FASCSA-CONTRACTOR] Source: SAM.gov exclusion record (DoW FASCSA order), Additional Comments, https://sam.gov/exclusion/7933c63b-b9ff-41d3-b0a6-6ca982e43c14/view (source record `sam-dow-exclusion-2026-11-27`). Verification: secondary, last checked 2026-12-04.
- [US-DOW-FASCSA-CONTRACTOR] In effect from 2026-09-08. Basis for the dates: The record gives no date for the order; its Active Date field reads "Sep 8, 2026", its Create Date field reads "Oct 16, 2026", and its Termination Date field reads "Indefinite". v0 applies the rules from 8 September 2026 on the interpretation that the order took effect on the Active Date, which is not a conclusion. v0 treats the Create Date, 16 October 2026, as the date the record's text became public, and sets no end date.

### [US-DOW-FASCSA-PROCUREMENT] DoW FASCSA order (SAM.gov record): prohibition on procuring covered articles and on issuing contracts whose performance may involve their use

#### Warnings

- [US-DOW-FASCSA-PROCUREMENT] Warning NOT_VERIFIED: verification status is secondary
- [US-DOW-FASCSA-PROCUREMENT] Warning NOT_VERIFIED on [US-DOW-FASCSA-APPLIES-SYSTEMS], which this rule relies on: verification status is secondary

#### Result

- [US-DOW-FASCSA-PROCUREMENT] Result: UNSETTLED. The facts supplied do not show, under any interpretation of this rule, whether its conditions are met: under each, they are insufficient to assess the rule, or the result rests on facts graded only as suspected. The interpretations' results are not all the same. The result and summary of each interpretation are listed below, followed by any decisive facts and open points for each. If the open points are resolved, the interpretations could give the same result or different results. If they give different results, v0 expresses no view on the questions of interpretation on which the summaries differ.
- [US-DOW-FASCSA-PROCUREMENT] Narrow interpretation: INSUFFICIENT_FACTS.
- [US-DOW-FASCSA-PROCUREMENT] Summary of the narrow interpretation: The rule covers both the procurement of covered articles and the issuance of contracts whose performance may involve their use. The record's 'and variants' refers only to variants that the named source developed or provided. An unlisted entity is within the definition only if recorded, with evidence, as a subordinate, subsidiary or affiliated entity.
- [US-DOW-FASCSA-PROCUREMENT] Broad interpretation: CONDITIONAL (APPLIES_IF_CONFIRMED).
- [US-DOW-FASCSA-PROCUREMENT] Summary of the broad interpretation: The rule covers both the procurement of covered articles and the issuance of contracts whose performance may involve their use. The record's 'and variants' also covers a model that another party derived from a listed model or from a model the named source developed or provided. An unlisted entity linked to the named source by a chain of control is also within the definition.

#### Decisive facts

- [US-DOW-FASCSA-PROCUREMENT] Decisive fact under the broad interpretation (removing it would change its result): F16 For a DoW system (the record's term) (TRUE, declared).
- [US-DOW-FASCSA-PROCUREMENT] Decisive fact under the broad interpretation (removing it would change its result): F17 A sensitive compartmented information (SCI) system (FALSE, declared).
- [US-DOW-FASCSA-PROCUREMENT] Decisive fact under the broad interpretation (removing it would change its result): F18 Incorporates a model developed or provided by an entity linked to the named source by a chain of control (TRUE, suspected).

#### Open points

- [US-DOW-FASCSA-PROCUREMENT] Missing fact under the narrow interpretation: F19 Is or incorporates a listed model or application (not supplied).
- [US-DOW-FASCSA-PROCUREMENT] Missing fact under the narrow interpretation: F20 Incorporates a model developed or provided by a listed entity (UNKNOWN).
- [US-DOW-FASCSA-PROCUREMENT] Fact to confirm under the broad interpretation: F18 Incorporates a model developed or provided by an entity linked to the named source by a chain of control (TRUE, suspected).

#### Notes on the facts

- [US-DOW-FASCSA-PROCUREMENT] Notes for F18:
- [US-DOW-FASCSA-PROCUREMENT] Rests on: Named source (excluded-source record `us-dow-fascsa-named-source`).
- [US-DOW-FASCSA-PROCUREMENT] Path (3 links): syn-app -[incorporates]-> syn-model -[developed_by]-> syn-lab <-[controls: "board appointment right, by shareholder agreement"]- syn-src-d.
- [US-DOW-FASCSA-PROCUREMENT] Match basis for F18: printed name.
- [US-DOW-FASCSA-PROCUREMENT] Notes for F20:
- [US-DOW-FASCSA-PROCUREMENT] Rests on: Listed entity (excluded-source record `us-dow-fascsa-listed-affiliates`).
- [US-DOW-FASCSA-PROCUREMENT] Gap in the facts (not an open question of law). No screening against the excluded-source record `us-dow-fascsa-listed-affiliates` is recorded.
- [US-DOW-FASCSA-PROCUREMENT] Notes for F21 Incorporates a model developed or provided by the named source (FALSE, documented):
- [US-DOW-FASCSA-PROCUREMENT] Rests on: Named source (excluded-source record `us-dow-fascsa-named-source`).
- [US-DOW-FASCSA-PROCUREMENT] Notes for F22 Incorporates a model derived from a model developed or provided by the named source (FALSE, documented):
- [US-DOW-FASCSA-PROCUREMENT] Rests on: Named source (excluded-source record `us-dow-fascsa-named-source`).
- [US-DOW-FASCSA-PROCUREMENT] Notes for F23 Incorporates a model derived from a model developed or provided by an entity linked to the named source by a chain of control (FALSE, documented):
- [US-DOW-FASCSA-PROCUREMENT] Rests on: Named source (excluded-source record `us-dow-fascsa-named-source`).
- [US-DOW-FASCSA-PROCUREMENT] Notes for F24 Incorporates a model derived from a model developed or provided by a listed entity (UNKNOWN):
- [US-DOW-FASCSA-PROCUREMENT] Rests on: Listed entity (excluded-source record `us-dow-fascsa-listed-affiliates`).
- [US-DOW-FASCSA-PROCUREMENT] Gap in the facts (not an open question of law). No screening against the excluded-source record `us-dow-fascsa-listed-affiliates` is recorded.

#### Routes that no fact found true explains

- [US-DOW-FASCSA-PROCUREMENT] Routes to Named source (excluded-source record `us-dow-fascsa-named-source`) that no fact found true explains: none.
- [US-DOW-FASCSA-PROCUREMENT] Routes to Listed entity (excluded-source record `us-dow-fascsa-listed-affiliates`) that no fact found true explains: none.

#### Counsel flags

- [US-DOW-FASCSA-PROCUREMENT] Counsel flag otherwise_provided, for F18, F21, F22, F23: The record covers models "developed or otherwise provided by" the named source and does not define "otherwise provided". v0 treats a model or application recorded as provided by the named source as within the term and expresses no view on whether other forms of provision fall within it.
- [US-DOW-FASCSA-PROCUREMENT] Counsel flag ownership_not_control, for F18, F23: The record states no test for a "subordinate, subsidiary, or affiliated" entity. Under the broad interpretation, v0 links an entity to [the named source] only through recorded control, does not treat ownership of any size as control, and expresses no view on whether ownership alone brings an entity within the definition. v0 reports routes to [the named source] through ownership that no fact found true explains. The report is not exhaustive.
- [US-DOW-FASCSA-PROCUREMENT] Counsel flag otherwise_provided, for F20, F24: The record covers models "developed or otherwise provided by" the named source and does not define "otherwise provided". v0 treats a model or application recorded as provided by a listed entity as within the term and expresses no view on whether other forms of provision fall within it.
- [US-DOW-FASCSA-PROCUREMENT] Counsel flag implement: The record covers applications or services that "implement" one or more artificial intelligence models developed or provided by [the named source], and does not define "implement". v0 treats software as implementing a model if the software incorporates that model, directly or through other incorporated software at any level. This is an interpretation, not a conclusion.
- [US-DOW-FASCSA-PROCUREMENT] Counsel flag distillation_not_variant: The record lists covered models "and variants" but does not define "variants". v0 does not treat a model that another party developed through distillation, training on outputs, or use of the named source's code, tools or datasets as a variant of a listed model. v0 treats a model that the named source itself developed by distillation as developed by the named source. This is an interpretation, not a conclusion.
- [US-DOW-FASCSA-PROCUREMENT] Counsel flag defined_term_affiliates: The record defines the named source to include its "subordinate, subsidiary, or affiliated offices or entities", including those it lists. v0 treats a listed entity as within that definition and reports whether each fact rests on the named source or on a listed entity.
- [US-DOW-FASCSA-PROCUREMENT] Counsel flag unlisted_affiliates: The record's list of affiliated entities is non-exhaustive and states no test for a "subordinate, subsidiary, or affiliated" entity. Under both interpretations, v0 treats an unlisted entity as within the definition if it is recorded, with evidence, as a subordinate, subsidiary or affiliated entity. Under the broad interpretation, v0 also treats an entity linked to the named source by a chain of control as within it. v0 expresses no view on whether a link by control alone brings an entity within the definition.
- [US-DOW-FASCSA-PROCUREMENT] Counsel flag may_involve_use: The record states that the order prohibits procurement of covered articles "or the issuance of contracts whose performance may involve the use of covered articles", and does not define "may involve". v0 relies on the recorded statement that the procurement is for a system of a class to which the order applies, and does not test separately whether a contract's performance may involve the use of the software. v0 expresses no view on whether a given contract falls within that limb.
- [US-DOW-FASCSA-PROCUREMENT] Counsel flag record_not_order: The text applied is the Additional Comments field of the SAM.gov exclusion record, not the signed order; the record gives no title, date or number for the order. The record names the issuing official as the "Under Secretary of War for Acquisition and Sustainment", lists the excluding agency as "DEPT OF DEFENSE", and cites the authority as "41 U.S.C. section 1323(c)(S)(A)(ii)". v0 applies the record's text as printed and expresses no view on whether it reproduces the signed order.
- [US-DOW-FASCSA-PROCUREMENT] Counsel flag termination_1328: 41 U.S.C. § 1328 provides that the subchapter containing § 1323 "shall terminate on December 31, 2033", and does not state the effect of that termination on orders issued under § 1323. v0 sets no end date and expresses no view on that effect.

#### Source and dates

- [US-DOW-FASCSA-PROCUREMENT] Source: SAM.gov exclusion record (DoW FASCSA order), Additional Comments, https://sam.gov/exclusion/7933c63b-b9ff-41d3-b0a6-6ca982e43c14/view (source record `sam-dow-exclusion-2026-11-27`). Verification: secondary, last checked 2026-12-04.
- [US-DOW-FASCSA-PROCUREMENT] In effect from 2026-09-08. Basis for the dates: The record gives no date for the order; its Active Date field reads "Sep 8, 2026", its Create Date field reads "Oct 16, 2026", and its Termination Date field reads "Indefinite". v0 applies the rules from 8 September 2026 on the interpretation that the order took effect on the Active Date, which is not a conclusion. v0 treats the Create Date, 16 October 2026, as the date the record's text became public, and sets no end date.

## Regime US-NDAA-1532

### [US-NDAA-1532-CONTRACTOR] P.L. 119-60 s. 1532(a)(3)(A): prohibition on contractor use of covered artificial intelligence

#### Result

- [US-NDAA-1532-CONTRACTOR] Result: UNSETTLED. The facts supplied show, under at least one interpretation of this rule, whether its conditions are met. Under at least one other, they are insufficient to assess the rule, or the result under that interpretation rests on facts graded only as suspected. The result and summary of each interpretation are listed below, followed by any decisive facts and open points for each. If the open points are resolved, the interpretations could give the same result or different results. If they give different results, v0 expresses no view on the questions of interpretation on which the summaries differ.
- [US-NDAA-1532-CONTRACTOR] Narrow interpretation: INSUFFICIENT_FACTS.
- [US-NDAA-1532-CONTRACTOR] Summary of the narrow interpretation: 'Owned by' adds nothing to the 20 percent stake limb, and only an equity interest is a 'stake'. Funding or support falls within clause (B) only if recorded from the clause (B) named source to the developer, directly or through a named intermediary. A derived model is artificial intelligence developed only by the party that derived it, not by the developer of the original model.
- [US-NDAA-1532-CONTRACTOR] Broad interpretation: APPLIES.
- [US-NDAA-1532-CONTRACTOR] Summary of the broad interpretation: 'Owned by' covers any ownership interest that the clause (B) named source holds directly in the developer, and an interest on any recorded basis (equity, voting or unknown) is a 'stake'. A chain of separately recorded funding or support relationships from the clause (B) named source to the developer is also funding or support by that source. A product that incorporates a derived model also contains artificial intelligence developed by the developer of the original model.

#### Decisive facts

- [US-NDAA-1532-CONTRACTOR] Decisive fact under the broad interpretation (removing it would change its result): F25 Is or incorporates artificial intelligence developed by an entity linked to the named source by a chain of separately recorded support relationships (TRUE, documented).
- [US-NDAA-1532-CONTRACTOR] Decisive fact under the broad interpretation (removing it would change its result): F26 Used by a contractor, during its period of performance, with respect to the performance of a Department of Defense contract (TRUE, declared).

#### Open points

- [US-NDAA-1532-CONTRACTOR] Missing fact under the narrow interpretation: F27 Is or incorporates artificial intelligence developed by the named source (UNKNOWN).
- [US-NDAA-1532-CONTRACTOR] Missing fact under the narrow interpretation: F28 Is or incorporates artificial intelligence developed by an entity in which the named source holds an equity stake of at least 20 percent (UNKNOWN).

#### Notes on the facts

- [US-NDAA-1532-CONTRACTOR] Notes for F25:
- [US-NDAA-1532-CONTRACTOR] Path (4 links): syn-app -[incorporates]-> syn-model -[developed_by]-> syn-lab <-[supports: "engineering staff"; through syn-bank]- syn-mid <-[supports: "compute credits"]- syn-src-b.
- [US-NDAA-1532-CONTRACTOR] Match basis for F25: printed name.
- [US-NDAA-1532-CONTRACTOR] Notes for F27:
- [US-NDAA-1532-CONTRACTOR] Gap in the facts (not an open question of law). No screening against the excluded-source record `us-pl-119-60-s1532-c2a` is recorded.
- [US-NDAA-1532-CONTRACTOR] Notes for F28:
- [US-NDAA-1532-CONTRACTOR] Open question of law (not a gap in the facts). Not resolved: the provision states no method for measuring an indirect stake.
- [US-NDAA-1532-CONTRACTOR] Notes for F29 Is or incorporates artificial intelligence developed by an entity in which the named source holds a stake of at least 20 percent on any recorded basis (equity, voting or unknown) (UNKNOWN):
- [US-NDAA-1532-CONTRACTOR] Open question of law (not a gap in the facts). Not resolved: the provision states no method for measuring an indirect stake.
- [US-NDAA-1532-CONTRACTOR] Fact named in a counsel flag below: F30 Is or incorporates artificial intelligence developed by an entity funded by the named source, directly or through a named intermediary (FALSE, documented).
- [US-NDAA-1532-CONTRACTOR] Fact named in a counsel flag below: F31 Is or incorporates artificial intelligence developed by an entity supported by the named source, directly or through a named intermediary (FALSE, documented).
- [US-NDAA-1532-CONTRACTOR] Fact named in a counsel flag below: F32 Is or incorporates artificial intelligence developed by an entity linked to the named source by a chain of separately recorded funding relationships (FALSE, documented).
- [US-NDAA-1532-CONTRACTOR] Fact named in a counsel flag below: F33 Incorporates a model derived from a model developed by an entity funded by the named source, directly or through a named intermediary (FALSE, documented).
- [US-NDAA-1532-CONTRACTOR] Fact named in a counsel flag below: F34 Incorporates a model derived from a model developed by an entity linked to the named source by a chain of separately recorded funding relationships (FALSE, documented).
- [US-NDAA-1532-CONTRACTOR] Fact named in a counsel flag below: F35 Incorporates a model derived from a model developed by an entity supported by the named source, directly or through a named intermediary (FALSE, documented).
- [US-NDAA-1532-CONTRACTOR] Fact named in a counsel flag below: F36 Incorporates a model derived from a model developed by an entity linked to the named source by a chain of separately recorded support relationships (FALSE, documented).

#### Routes that no fact found true explains

- [US-NDAA-1532-CONTRACTOR] Routes to Clause (A) named source (excluded-source record `us-pl-119-60-s1532-c2a`) that no fact found true explains: none.
- [US-NDAA-1532-CONTRACTOR] Routes to Clause (B) named source (excluded-source record `us-pl-119-60-s1532-c2b`) that no fact found true explains: 1, listed at the end of regime US-NDAA-1532.

#### Counsel flags

- [US-NDAA-1532-CONTRACTOR] Counsel flag supported_by_undefined, for F25, F31, F35, F36: Section 1532(c)(2)(B) defines neither "supported by" nor any threshold for it. v0 treats any support recorded from [the named source] to the developer, including support recorded as passing through a named intermediary, as within the term, prints the recorded means of support, and expresses no view on whether the recorded support falls within it.
- [US-NDAA-1532-CONTRACTOR] Counsel flag support_chain, for F25, F36: Section 1532(c)(2)(B) says "directly or indirectly" of a stake but not of support. Under the broad interpretation, v0 treats a chain of separately recorded support relationships from [the named source] to the developer as support by [the named source], and prints the recorded means of support at each link; the narrow interpretation does not. v0 expresses no view on whether the provision reaches indirect support.
- [US-NDAA-1532-CONTRACTOR] Counsel flag indirect_stake, for F28, F29: Section 1532(c)(2)(B) reaches a stake that [the named source] "directly or indirectly owns" but states no method for measuring an indirect stake. v0 computes no indirect stake, records this limb as unknown, and expresses no view on whether it is met.
- [US-NDAA-1532-CONTRACTOR] Counsel flag funded_by_undefined, for F30, F32, F33, F34: Section 1532(c)(2)(B) defines neither "funded by" nor any threshold for it. v0 treats any funding recorded from [the named source] to the developer, including funding recorded as passing through a named intermediary, as within the term, and expresses no view on whether funding of a given amount or kind falls within it.
- [US-NDAA-1532-CONTRACTOR] Counsel flag funding_chain, for F32, F34: Section 1532(c)(2)(B) says "directly or indirectly" of a stake but not of funding. Under the broad interpretation, v0 treats a chain of separately recorded funding relationships from [the named source] to the developer as funding by [the named source]; the narrow interpretation does not. v0 expresses no view on whether the provision reaches indirect funding.
- [US-NDAA-1532-CONTRACTOR] Counsel flag clause_a_entity: Section 1532(c)(2)(A) covers artificial intelligence "developed by" [the named source] and prints no legal name for [the named source]. Clause (A) refers to no entity other than [the named source]; clause (B) extends to an entity "owned by, funded by, or supported by" the source it names. v0 treats artificial intelligence as within clause (A) only if its recorded developer is an entity matched to the record of [the named source]. v0 expresses no view on which entity clause (A) denotes, or on whether it reaches an entity that [the named source] owns, controls, funds or supports.
- [US-NDAA-1532-CONTRACTOR] Counsel flag ai_definition_convention: Section 1532(c)(1) defines "artificial intelligence" by reference to 15 U.S.C. 9401 and section 238(g) of the John S. McCain National Defense Authorization Act for Fiscal Year 2019. v0 treats a model as artificial intelligence, and software as artificial intelligence if it incorporates a model. v0 does not assess whether a given model or product meets the definition. This is a modelling convention, not a conclusion.
- [US-NDAA-1532-CONTRACTOR] Counsel flag successor_ai: Section 1532(c)(2) does not define "successor artificial intelligence". v0 treats "developed by" as qualifying both "any artificial intelligence" and "successor artificial intelligence". On that basis, successor artificial intelligence is covered only if a source that section 1532(c)(2) names, or an entity described in clause (B), developed it, and the term has no separate effect. This is an interpretation, not a conclusion.
- [US-NDAA-1532-CONTRACTOR] Counsel flag developed_by_not_using: Section 1532(c)(2) encompasses artificial intelligence "developed by" a source that it names, or by an entity described in clause (B), and does not refer to artificial intelligence developed using the models, outputs, code, tools or datasets of that source or entity. v0 therefore does not treat a model so developed by another party as developed by that source or entity. This is an interpretation, not a conclusion.
- [US-NDAA-1532-CONTRACTOR] Counsel flag discretionary_limb: Section 1532(a)(2) requires the Secretary of Defense to consider issuing guidance to exclude and remove artificial intelligence developed by a "covered artificial intelligence company" that the Secretary determines poses a risk to national security. Section 1532(a)(3)(B) bars contractor use of that artificial intelligence only if the Secretary issues that guidance. A search of public sources on 1 December 2026 found no guidance under section 1532(a)(2). v0 does not assess this limb and expresses no view on whether it applies.
- [US-NDAA-1532-CONTRACTOR] Counsel flag s1532_waiver: Section 1532(b) permits the Secretary of Defense to waive a prohibition under subsection (a) on a case-by-case basis if the Secretary determines that the waiver is necessary for one of four stated purposes, and requires the Secretary to take steps to mitigate the resulting risks. v0 does not assess, and expresses no view on, whether the Secretary has granted or could grant a waiver.
- [US-NDAA-1532-CONTRACTOR] Counsel flag contract_performance_use: Section 1532(a)(3)(A) bars a contractor, during its period of performance under a contract with the Department of Defense, from using covered artificial intelligence "with respect to the performance of a contract with the Department", and does not define "with respect to". v0 relies on the recorded statement that the product is so used and expresses no view on whether a given use falls within the provision.

#### Source and dates

- [US-NDAA-1532-CONTRACTOR] Source: P.L. 119-60 s. 1532(a)(3)(A), 139 Stat. 1157, https://www.congress.gov/119/plaws/publ60/PLAW-119publ60.pdf (source record `pl-119-60`). Verification: verified, last checked 2026-12-04.
- [US-NDAA-1532-CONTRACTOR] In effect from 2026-01-17. Basis for the dates: Section 1532(a)(1) and (a)(3)(A) set a deadline of "not later than 30 days after the date of the enactment of this Act"; that deadline is 17 January 2026 given that P.L. 119-60 was enacted on 18 December 2025. v0 applies the rules from 17 January 2026 and does not assess whether they took effect earlier. Section 1532 sets no end date, and v0 sets none.

### [US-NDAA-1532-REMOVE] P.L. 119-60 s. 1532(a)(1): exclusion and removal of covered artificial intelligence from the systems and devices of the Department of Defense

#### Result

- [US-NDAA-1532-REMOVE] Result: DOES_NOT_APPLY (NOT_BOUND). On the facts supplied, the binding condition in [US-NDAA-1532-APPLIES-SYSTEMS] is not met, so v0 does not assess the other conditions of this rule.
- [US-NDAA-1532-REMOVE] Every interpretation of this rule gives this result.
- [US-NDAA-1532-REMOVE] Summary of the narrow interpretation: 'Owned by' adds nothing to the 20 percent stake limb, and only an equity interest is a 'stake'. Funding or support falls within clause (B) only if recorded from the clause (B) named source to the developer, directly or through a named intermediary. A derived model is artificial intelligence developed only by the party that derived it, not by the developer of the original model.
- [US-NDAA-1532-REMOVE] Summary of the broad interpretation: 'Owned by' covers any ownership interest that the clause (B) named source holds directly in the developer, and an interest on any recorded basis (equity, voting or unknown) is a 'stake'. A chain of separately recorded funding or support relationships from the clause (B) named source to the developer is also funding or support by that source. A product that incorporates a derived model also contains artificial intelligence developed by the developer of the original model.

#### Decisive facts

- [US-NDAA-1532-REMOVE] Decisive fact (removing it would change the result): F37 In a system or device of the Department of Defense (FALSE, declared).

#### Counsel flags

- [US-NDAA-1532-REMOVE] Counsel flag clause_a_entity: Section 1532(c)(2)(A) covers artificial intelligence "developed by" [the named source] and prints no legal name for [the named source]. Clause (A) refers to no entity other than [the named source]; clause (B) extends to an entity "owned by, funded by, or supported by" the source it names. v0 treats artificial intelligence as within clause (A) only if its recorded developer is an entity matched to the record of [the named source]. v0 expresses no view on which entity clause (A) denotes, or on whether it reaches an entity that [the named source] owns, controls, funds or supports.
- [US-NDAA-1532-REMOVE] Counsel flag ai_definition_convention: Section 1532(c)(1) defines "artificial intelligence" by reference to 15 U.S.C. 9401 and section 238(g) of the John S. McCain National Defense Authorization Act for Fiscal Year 2019. v0 treats a model as artificial intelligence, and software as artificial intelligence if it incorporates a model. v0 does not assess whether a given model or product meets the definition. This is a modelling convention, not a conclusion.
- [US-NDAA-1532-REMOVE] Counsel flag successor_ai: Section 1532(c)(2) does not define "successor artificial intelligence". v0 treats "developed by" as qualifying both "any artificial intelligence" and "successor artificial intelligence". On that basis, successor artificial intelligence is covered only if a source that section 1532(c)(2) names, or an entity described in clause (B), developed it, and the term has no separate effect. This is an interpretation, not a conclusion.
- [US-NDAA-1532-REMOVE] Counsel flag developed_by_not_using: Section 1532(c)(2) encompasses artificial intelligence "developed by" a source that it names, or by an entity described in clause (B), and does not refer to artificial intelligence developed using the models, outputs, code, tools or datasets of that source or entity. v0 therefore does not treat a model so developed by another party as developed by that source or entity. This is an interpretation, not a conclusion.
- [US-NDAA-1532-REMOVE] Counsel flag discretionary_limb: Section 1532(a)(2) requires the Secretary of Defense to consider issuing guidance to exclude and remove artificial intelligence developed by a "covered artificial intelligence company" that the Secretary determines poses a risk to national security. Section 1532(a)(3)(B) bars contractor use of that artificial intelligence only if the Secretary issues that guidance. A search of public sources on 1 December 2026 found no guidance under section 1532(a)(2). v0 does not assess this limb and expresses no view on whether it applies.
- [US-NDAA-1532-REMOVE] Counsel flag s1532_waiver: Section 1532(b) permits the Secretary of Defense to waive a prohibition under subsection (a) on a case-by-case basis if the Secretary determines that the waiver is necessary for one of four stated purposes, and requires the Secretary to take steps to mitigate the resulting risks. v0 does not assess, and expresses no view on, whether the Secretary has granted or could grant a waiver.
- [US-NDAA-1532-REMOVE] Counsel flag removal_direction: Section 1532(a)(1) directs the Secretary of Defense to "require the exclusion and removal of covered artificial intelligence from the systems and devices of the Department of Defense". v0 treats covered artificial intelligence in a system or device of the Department as within that requirement and expresses no view on how the requirement is implemented.

#### Source and dates

- [US-NDAA-1532-REMOVE] Source: P.L. 119-60 s. 1532(a)(1), 139 Stat. 1157, https://www.congress.gov/119/plaws/publ60/PLAW-119publ60.pdf (source record `pl-119-60`). Verification: verified, last checked 2026-12-04.
- [US-NDAA-1532-REMOVE] In effect from 2026-01-17. Basis for the dates: Section 1532(a)(1) and (a)(3)(A) set a deadline of "not later than 30 days after the date of the enactment of this Act"; that deadline is 17 January 2026 given that P.L. 119-60 was enacted on 18 December 2025. v0 applies the rules from 17 January 2026 and does not assess whether they took effect earlier. Section 1532 sets no end date, and v0 sets none.

### Regime US-NDAA-1532: routes that no fact found true explains

- Route to Clause (B) named source (excluded-source record `us-pl-119-60-s1532-c2b`) that no fact found true explains: syn-app <-[uses_code_from]- syn-user -[developed_by]-> syn-user-dev <-[funds; through syn-bank]- syn-src-b.

## Facts referred to in this memo

Fact numbers are used only in this memo. The JSON output identifies each fact by the identifier shown in backticks.

- F1 In, or offered for, the information technology systems or procurements of a federal civilian executive branch agency (TRUE, declared): `context.civilian_agency_it_or_procurement`.
- F2 National security system, or compartmented information system ('secure' in the order's Applies To; 'sensitive' in footnote 8 and the statute) (FALSE, declared): `context.nss_or_sci_system`.
- F3 Provided by the named source (TRUE, suspected): `dhs.software.provided_by_named_source`.
- F4 Provided by an entity linked to the named source by recorded control (FALSE, documented): `dhs.software.provided_by_affiliate_of_named_source`.
- F5 Developed by an entity linked to the named source by recorded control (FALSE, documented): `dhs.software.developed_by_affiliate_of_named_source`.
- F6 Incorporates a model the named source developed, or a model derived from one (treated as a third-party implementation) (FALSE, documented): `dhs.software.is_third_party_implementation_of_named_source_model`.
- F7 Incorporates a model the named source developed (FALSE, documented): `dhs.software.incorporates_named_source_model`.
- F8 Incorporates a model derived from a model the named source developed (FALSE, documented): `dhs.software.incorporates_model_derived_from_named_source_model`.
- F9 Incorporates software the named source provided or developed (FALSE, documented): `dhs.software.incorporates_named_source_software`.
- F10 Recorded lineage to a model, dataset or software the named source developed includes distillation (FALSE, documented): `dhs.software.lineage_to_named_source_includes_distillation`.
- F11 Recorded lineage to a model, dataset or software the named source developed includes training on outputs (FALSE, documented): `dhs.software.lineage_to_named_source_includes_training_on_outputs`.
- F12 Recorded lineage to a model, dataset or software the named source developed includes use of a development tool (FALSE, documented): `dhs.software.lineage_to_named_source_includes_tool_use`.
- F13 Recorded lineage to a model, dataset or software the named source developed includes use of code (FALSE, documented): `dhs.software.lineage_to_named_source_includes_code_use`.
- F14 Recorded lineage to a model, dataset or software the named source developed includes training on a dataset (FALSE, documented): `dhs.software.lineage_to_named_source_includes_dataset_training`.
- F15 Provided or used in the performance of a federal contract, as prime contractor or subcontractor at any tier (FALSE, declared): `context.federal_contract_performance`.
- F16 For a DoW system (the record's term) (TRUE, declared): `context.dow_system`.
- F17 A sensitive compartmented information (SCI) system (FALSE, declared): `context.sci_system`.
- F18 Incorporates a model developed or provided by an entity linked to the named source by a chain of control (TRUE, suspected): `dow_named.software.incorporates_model_developed_or_provided_by_control_affiliate_of_named_source`.
- F19 Is or incorporates a listed model or application (not supplied): `dow_assets.software.is_or_incorporates_listed_model_or_application`.
- F20 Incorporates a model developed or provided by a listed entity (UNKNOWN): `dow_listed.software.incorporates_model_developed_or_provided_by_named_source`.
- F21 Incorporates a model developed or provided by the named source (FALSE, documented): `dow_named.software.incorporates_model_developed_or_provided_by_named_source`.
- F22 Incorporates a model derived from a model developed or provided by the named source (FALSE, documented): `dow_named.software.incorporates_model_derived_from_model_developed_or_provided_by_named_source`.
- F23 Incorporates a model derived from a model developed or provided by an entity linked to the named source by a chain of control (FALSE, documented): `dow_named.software.incorporates_model_derived_from_model_developed_or_provided_by_control_affiliate_of_named_source`.
- F24 Incorporates a model derived from a model developed or provided by a listed entity (UNKNOWN): `dow_listed.software.incorporates_model_derived_from_model_developed_or_provided_by_named_source`.
- F25 Is or incorporates artificial intelligence developed by an entity linked to the named source by a chain of separately recorded support relationships (TRUE, documented): `c2b.software.is_or_incorporates_ai_developed_by_entity_supported_through_chain`.
- F26 Used by a contractor, during its period of performance, with respect to the performance of a Department of Defense contract (TRUE, declared): `context.dod_contract_performance_use`.
- F27 Is or incorporates artificial intelligence developed by the named source (UNKNOWN): `c2a.software.is_or_incorporates_ai_developed_by_named_source`.
- F28 Is or incorporates artificial intelligence developed by an entity in which the named source holds an equity stake of at least 20 percent (UNKNOWN): `c2b.software.is_or_incorporates_ai_developed_by_entity_with_named_source_stake_equity`.
- F29 Is or incorporates artificial intelligence developed by an entity in which the named source holds a stake of at least 20 percent on any recorded basis (equity, voting or unknown) (UNKNOWN): `c2b.software.is_or_incorporates_ai_developed_by_entity_with_named_source_stake_any_basis`.
- F30 Is or incorporates artificial intelligence developed by an entity funded by the named source, directly or through a named intermediary (FALSE, documented): `c2b.software.is_or_incorporates_ai_developed_by_entity_funded_by_named_source`.
- F31 Is or incorporates artificial intelligence developed by an entity supported by the named source, directly or through a named intermediary (FALSE, documented): `c2b.software.is_or_incorporates_ai_developed_by_entity_supported_by_named_source`.
- F32 Is or incorporates artificial intelligence developed by an entity linked to the named source by a chain of separately recorded funding relationships (FALSE, documented): `c2b.software.is_or_incorporates_ai_developed_by_entity_funded_through_chain`.
- F33 Incorporates a model derived from a model developed by an entity funded by the named source, directly or through a named intermediary (FALSE, documented): `c2b.software.incorporates_model_derived_from_model_developed_by_entity_funded_by_named_source`.
- F34 Incorporates a model derived from a model developed by an entity linked to the named source by a chain of separately recorded funding relationships (FALSE, documented): `c2b.software.incorporates_model_derived_from_model_developed_by_entity_funded_through_chain`.
- F35 Incorporates a model derived from a model developed by an entity supported by the named source, directly or through a named intermediary (FALSE, documented): `c2b.software.incorporates_model_derived_from_model_developed_by_entity_supported_by_named_source`.
- F36 Incorporates a model derived from a model developed by an entity linked to the named source by a chain of separately recorded support relationships (FALSE, documented): `c2b.software.incorporates_model_derived_from_model_developed_by_entity_supported_through_chain`.
- F37 In a system or device of the Department of Defense (FALSE, declared): `context.dod_system_or_device`.
