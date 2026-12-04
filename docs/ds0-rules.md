Working document, not legal advice. Rule content comes only from notes/b1-extracts.md; anything not yet read from primary text is marked pending.

Quote convention: each quote block is the entry's Text field copied character for character from notes/b1-extracts.md, without the outer quotation marks. An excerpt is a continuous run of characters from that Text field, labelled as such. Each quote gives the entry heading and the page as that file gives them. Outside quotes, the excluded source is called "the named source" (the entity the order names; matched later against the DS2 excluded-source record).

### US-DHS-2026-01-APPLIES

- Regime: US-DHS
- Role: binding
- applies_to: software
- Title: Order #2026-01 reaches Federal Civilian Executive Branch Agency IT and procurement (Applies To)
- Test in words: the product is in, or offered for, the information technology systems or procurements of a Federal Civilian Executive Branch Agency, other than its national security systems and secure compartmented information systems. The order's Applies To line names agencies, not products; tying a product to it through its use in agency IT or procurement is a modelling choice (D31), not the order's words.
- Readings: none (one test)
- Binding: none
- Exemptions: none
- Effect: WITHIN_APPLIES_TO
- Citation: fr-2026-21447; "Order, Applies To". Quoted for open points: "Footnote 8", "Footnote 11".
- Quotes (copied):
  - "Order, Applies To" (Page: PDF p.2 / 91 FR 66347)

    ```text
    Applies To: Federal Civilian Executive Branch Agencies except for their national security systems and secure compartmented information systems
    ```

  - "Footnote 8" (Location: PDF p. 3 / 91 FR 66348)

    ```text
    The Secretary of Homeland Security's authority to issue exclusion and removal orders is applicable to civilian agencies, to the extent not covered by the authority of the Secretary of Defense and Director of National Intelligence, as defined by 41 U.S.C. § 1323(5)(A)(ii) or (iii).
    (ii)The Secretary of Defense, for exclusion and removal orders applicable to the Department of Defense and national security systems other than sensitive compartmented information systems.
    (iii)The Director of National Intelligence, for exclusion and removal orders applicable to the intelligence community and sensitive compartmented information systems, to the extent not covered by clause (ii).
    ```

  - "Footnote 11" (Location: PDF p. 3 / 91 FR 66348)

    ```text
    Pursuant to 41 U.S.C. § 1323(c)(5)(A)(i), orders issued by the Secretary of Homeland Security would apply to civilian "information and communications technology," as that term is defined by 41 U.S.C. § 1321(5).
    ```

- Facts read: context.civilian_agency_it_or_procurement, context.nss_or_sci_system
- Verification: verified
- Effective:
  - from: 2026-07-24
  - to: null
  - published: 2026-10-20
  - basis: Order prints 'Original Release Date: July 24, 2026' (PDF p. 2, 91 FR 66347) and no issuance or signature date. Required Actions 1 and 2 take effect 'immediately after' issuance (PDF p. 4, 91 FR 66349). from is the Original Release Date, read as the issuance date: a reading, not stated in the order. published is the Federal Register date (91 FR 66346, 20 Oct 2026). 41 U.S.C. § 1328 provides that the subchapter containing § 1323 shall terminate on December 31, 2033; to is left null because the order prints no end date and the effect of that termination on orders issued under § 1323 is not stated (counsel flag termination_1328).
- Open points:
  - Footnote 8 carves out the authority of the Secretary of Defense and the Director of National Intelligence. It prints the statute as "41 U.S.C. § 1323(5)(A)(ii) or (iii)", with no "(c)"; footnotes 11 and 14 print "41 U.S.C. § 1323(c)(5)(A)(i)". Statute copied (D43-D45, notes/usc-currency-check.md); the order's citation without '(c)' is recorded as printed. No conclusion.
  - Footnotes 11 and 14 tie the order to "information and communications technology" as defined by 41 U.S.C. § 1321(5), which refers to § 4713 (statute copied, D43-D45). Settled for v0 (D85, flag ict_definition): v0 does not test whether the product fits that definition; the § 4713 question is open for v0.1 (Q10c).
  - "Applies To" says "secure compartmented information systems"; footnote 8's (ii) and (iii) lines and 41 U.S.C. § 1323(c)(5)(A)(ii)-(iii) say "sensitive compartmented information systems". Settled for v0 (D85, flag secure_vs_sensitive): v0 does not determine whether the terms are coextensive and applies the user's answer to context.nss_or_sci_system as given.
  - End date: 41 U.S.C. § 1328 says the subchapter containing § 1323 "shall terminate on December 31, 2033"; its effect on orders issued under § 1323 is not stated there. Settled for v0 (D85, flag termination_1328): effective.to stays null.

### US-DHS-2026-01-EXCLUDE

- Regime: US-DHS
- Role: top-level
- applies_to: software
- Title: Order #2026-01, Required Action 1: exclusion from civilian agency procurements (product limb)
- Test in words: the product is a product of the named source or of an affiliate of it. Affiliate means the footnote 9/12 control test: an individual or business is an affiliate if, directly or indirectly, either one controls or can control the other, or a third party controls or can control both.
- Readings:
  - narrow: Narrow: 'their products' means products provided by the named source or an affiliate, and footnote 13 does not extend the exclusion.
  - broad: Broad: 'their products' also covers products the named source or an affiliate developed, and footnote 13 extends the exclusion to third-party implementations of a named-source model used to provide products and services to civilian agencies.
- Binding: US-DHS-2026-01-APPLIES
- Exemptions: none in v0 (US-DHS-2026-01-EXCEPTION not built; flag exceptions)
- Effect: EXCLUDE_FROM_CIVILIAN_PROCUREMENT
- Citation: fr-2026-21447; "Order, Scope paragraph" (limb 1), "Order, Required Actions 1-2" (item 1), "Order, footnote 9", "Order, footnote 12", "Order, footnote 10", "Order, footnote 13". Quoted for open points: "Order, company name (Summary of Risks from Source)", "Notice, company name".
- Quotes (copied):
  - "Order, Scope paragraph" (Page: PDF p.3 / 91 FR 66348), excerpt: limb 1 only

    ```text
    (1) exclude DeepSeek, DeepSeek-affiliated entities[fn 9], and their products from civilian agency procurements,[fn 10]
    ```

  - "Order, Required Actions 1-2" (Page: PDF p.4 / 91 FR 66349), excerpt: item 1 only

    ```text
    1. Exclude DeepSeek, DeepSeek-affiliated entities,[fn 12] and their products from civilian agency procurements,[fn 13] effective immediately after issuance of this Order, to include agency-approved products lists, service provider equipment lists, e-commerce markets, and other similar functions that facilitate the procurement of information technology hardware, software, and services.
    ```

  - "Order, footnote 9" (Page: PDF p.3 / 91 FR 66348)

    ```text
    For purposes of this Order, an individual or business is an "affiliated entity" or "affiliate" of DeepSeek AG if, directly or indirectly, either one controls or can control the other; or a third party controls or can control both. See 48 C.F.R. § 2.101 (definition of "affiliates").
    ```

  - "Order, footnote 12" (Page: PDF p.4 / 91 FR 66349)

    ```text
    For purposes of this Order, an individual or business is an "affiliated entity" or "affiliate" of DeepSeek AG if, directly or indirectly, either one controls or can control the other; or a third party controls or can control both. See 48 C.F.R. § 2.101 (definition of "affiliates").
    ```

  - "Order, footnote 10" (Page: PDF p.3 / 91 FR 66348). The extract notes that "to" before "civilian agencies" is missing in the source (a typo, checked by AM); footnote 13 has it.

    ```text
    To include third party implementations of DeepSeek used to provide products and services civilian agencies.
    ```

  - "Order, footnote 13" (Page: PDF p.4 / 91 FR 66349)

    ```text
    To include third party implementations of DeepSeek used to provide products and services to civilian agencies.
    ```

  - "Order, company name (Summary of Risks from Source)" (Page: PDF p.2 / 91 FR 66347)

    ```text
    Hangzhou DeepSeek Artificial Intelligence Basic Technology Research Co., Ltd. (hereinafter DeepSeek)
    ```

  - "Notice, company name" (Page: PDF p.1 / 91 FR 66346)

    ```text
    Hangzhou DeepSeek Artificial Intelligence Co., Ltd (DeepSeek)
    ```

- Facts read:
  - narrow: software.provided_by_named_source, software.provided_by_affiliate_of_named_source
  - broad: software.provided_by_named_source, software.provided_by_affiliate_of_named_source, software.developed_by_named_source, software.developed_by_affiliate_of_named_source, and software.is_third_party_implementation_of_named_source_model together with context.used_to_provide_to_civilian_agencies
  - completeness inputs, not facts (D33, D82): the attestations and the screening statement in the register's "Completeness inputs (not facts)" table. They replace software.provider_and_control_record_declared_complete.
- Verification: verified
- Effective:
  - from: 2026-07-24
  - to: null
  - published: 2026-10-20
  - basis: Order prints 'Original Release Date: July 24, 2026' (PDF p. 2, 91 FR 66347) and no issuance or signature date. Required Actions 1 and 2 take effect 'immediately after' issuance (PDF p. 4, 91 FR 66349). from is the Original Release Date, read as the issuance date: a reading, not stated in the order. published is the Federal Register date (91 FR 66346, 20 Oct 2026). 41 U.S.C. § 1328 provides that the subchapter containing § 1323 shall terminate on December 31, 2033; to is left null because the order prints no end date and the effect of that termination on orders issued under § 1323 is not stated (counsel flag termination_1328).
- Open points:
  - (i) Which name anchors the affiliate test. Three names appear and differ: the order body's (quote "Order, company name (Summary of Risks from Source)"), the notice's (quote "Notice, company name") and the one footnotes 9 and 12 name (quotes "Order, footnote 9", "Order, footnote 12"). No conclusion. Open; recorded in the excluded-source record's open_points (D59) and flagged on the rule (flag anchor_name): matches are graded against all printed names. DS2 settled only how an entity is marked as the named source: a graded match in a match file (D63).
  - (ii) Whether footnote 13 extends the exclusion to third-party implementations. Settled as a reading (D85, flag bundled_readings): the broad reading extends it, the narrow reading does not.
  - (iii) Footnotes 9 and 12 say "controls or can control". A controls edge records actual control or the capacity to control, and means says which (D50). Revisit at DS4 if NDAA s. 1532 distinguishes them.
  - (iv) "Provided by" is recorded by a provided_by edge, separate from developed_by (D49). Settled (D49; mapping D79).
  - (v) Required Action 1 reaches "their products"; Required Action 2 reaches "products provided by". Settled as a reading (D85, flag bundled_readings): narrow reads "their products" as products the named source or an affiliate provides; broad adds products they developed. US-DHS-2026-01-REMOVE reads "products provided by" through the software.provided_by_* facts under both its readings.
  - The entity limb (excluding the named source and its affiliated entities themselves, not only their products) is not built in v0 (D85, flag entity_limb). The rule applies to software only.

### US-DHS-2026-01-REMOVE

- Regime: US-DHS
- Role: top-level
- applies_to: software
- Title: Order #2026-01, Required Action 2: removal from civilian agency information technology systems
- Test in words: the product is provided by the named source or an affiliate of it, or it is a third-party product or service "developed using" implementations of the named source. Products provided by the named source or an affiliate are reached under both readings. The readings differ on "developed using".
- Readings:
  - reading_a: Reading A (narrow): the order reaches products provided by the named source or an affiliate, including software from the named source incorporated as a component, and 'developed using ... implementations' covers only products that run on, or are built from, a named-source model's weights.
  - reading_b: Reading B (broad): any development use counts, including distillation, training on outputs, training on a dataset, use of code or use of a development tool from the named source.
- Binding: US-DHS-2026-01-APPLIES
- Exemptions: none in v0 (US-DHS-2026-01-EXCEPTION not built; flag exceptions)
- Effect: REMOVE_FROM_CIVILIAN_IT
- Citation: fr-2026-21447; "Order, Scope paragraph" (limb 2), "Order, Required Actions 1-2" (item 2), "Footnote 14".
- Quotes (copied):
  - "Order, Scope paragraph" (Page: PDF p.3 / 91 FR 66348), excerpt: limb 2 only

    ```text
    (2) remove products provided by DeepSeek and DeepSeek entities, and third-party products and services developed using DeepSeek implementations, from civilian agency information technology systems.[fn 11]
    ```

  - "Order, Required Actions 1-2" (Page: PDF p.4 / 91 FR 66349), excerpt: item 2 only

    ```text
    2. Remove products provided by DeepSeek, DeepSeek-affiliated entities, and third-party products and services developed using DeepSeek implementations, from civilian agency information technology systems[fn 14] immediately after the issuance of the Order, or seek an Exception, as described below.
    ```

  - "Footnote 14" (Location: PDF p. 4 / 91 FR 66349)

    ```text
    Pursuant to 41 U.S.C. § 1323(c)(5)(A)(i), orders issued by the Secretary of Homeland Security would apply to civilian "information and communications technology," as that term is defined by 41 U.S.C. § 1321(5).
    ```

- Facts read:
  - both readings (reading_a, reading_b): software.provided_by_named_source, software.provided_by_affiliate_of_named_source, software.incorporates_named_source_model, software.incorporates_model_derived_from_named_source_model, software.incorporates_named_source_software
  - reading_b only: software.lineage_to_named_source_includes_distillation, software.lineage_to_named_source_includes_training_on_outputs, software.lineage_to_named_source_includes_tool_use, software.lineage_to_named_source_includes_code_use, software.lineage_to_named_source_includes_dataset_training
  - completeness inputs, not facts (D33, D82): the attestations and the screening statement in the register's "Completeness inputs (not facts)" table. They replace software.lineage_declared_complete and software.provider_and_control_record_declared_complete.
- Verification: verified
- Effective:
  - from: 2026-07-24
  - to: null
  - published: 2026-10-20
  - basis: Order prints 'Original Release Date: July 24, 2026' (PDF p. 2, 91 FR 66347) and no issuance or signature date. Required Actions 1 and 2 take effect 'immediately after' issuance (PDF p. 4, 91 FR 66349). from is the Original Release Date, read as the issuance date: a reading, not stated in the order. published is the Federal Register date (91 FR 66346, 20 Oct 2026). 41 U.S.C. § 1328 provides that the subchapter containing § 1323 shall terminate on December 31, 2033; to is left null because the order prints no end date and the effect of that termination on orders issued under § 1323 is not stated (counsel flag termination_1328).
- Open points:
  - Scope limb 2 says "DeepSeek and DeepSeek entities"; Required Action 2 says "DeepSeek, DeepSeek-affiliated entities". Both are recorded. Settled for v0 (D85, flag scope_limb_wording): v0 applies the defined term "affiliate" (footnotes 9 and 12) to the removal rule and draws no conclusion on the difference.
  - Path depth: settled as a reading (D79, flag lineage_depth): a lineage path of any length counts.
  - uses_code_from and trained_on edges: settled (D79): both count under reading_b only (flag code_first for code use).
  - Which name anchors the affiliate test: open, as US-DHS-2026-01-EXCLUDE open point (i) (flag anchor_name).

### US-DHS-2026-01-EXCEPTION

- Regime: US-DHS
- Role: exemption
- applies_to: software
- Title: Order #2026-01, Exceptions (agency requests)
- Test in words: not built in v0
- Readings: not built in v0
- Binding: not built in v0
- Exemptions: not built in v0
- Effect: not built in v0
- Citation: fr-2026-21447; "Order, Exceptions, full section", "Order, Exceptions, 60-day sentence"
- Quotes (copied):
  - "Order, Exceptions, full section" (Page: PDF p.4 / 91 FR 66349)

    ```text
    Exceptions:
      Executive agencies may request an exception from the DHS Issuing Official under 41 C.F.R. § 201-1.304(b), such as asking that the order not apply to the agency, certain actions, or for a delay in compliance.
      Executive agency requests for exceptions must be submitted in writing within 60 days of the issuance of this order and include all necessary information for the issuing official to review and evaluate it, including:
      1. Identification of the applicable exclusion order or removal order;
      2. A description of the exception sought, including, if limited to only a portion of the order, a description of the order provisions from which an exception is sought;
      3. The name or a description sufficient to identify the covered article or the product or service provided by a source that is subject to the order from which an exception is sought;
      4. Compelling justification for why an exception should be granted, such as the impact of the order on the agency’s ability to fulfill its mission-critical functions, or considerations related to the national interest, including national security reviews, national security investigations, or national security agreements; and
      5. Any alternative mitigations to be undertaken to reduce the risks addressed by the exclusion or removal order.
      CISA will review requests for exceptions and provide a written approval or disapproval. Please submit any exception requests to FASCSA.Orders@cisa.dhs.gov.
    ```

  - "Order, Exceptions, 60-day sentence" (Page: PDF p.4 / 91 FR 66349). The extract notes that the numbered list after this sentence is not extracted.

    ```text
    Executive agency requests for exceptions must be submitted in writing within 60 days of the issuance of this order and include all necessary information for the issuing official to review and evaluate it, including:
    ```

- Facts read: not built in v0
- Verification: not built in v0
- Effective: not built in v0
- Open points:
  - Why not built in v0 (D85, flag exceptions on US-DHS-2026-01-EXCLUDE and -REMOVE):
    - Exceptions are requested by executive agencies, not vendors; the text does not provide for a vendor or product to claim one.
    - An exception may cover only a portion of the order, or be a delay in compliance; a delay is not the order not applying.
    - Who decides is stated three ways: the "DHS Issuing Official" (p.4), "CISA will review requests for exceptions" (p.4), and "DHS will review requests for exceptions … for the department" (p.5). Recorded; no conclusion (DS3 decisions, task G open items).
  - The 60-day sentence sets a deadline for agencies' exception requests. It says "days" with no calendar or business qualifier. It is recorded here only, on the exception that is not built, not as a clock (D36).
  - Whether exceptions cover Required Action 1, Required Action 2 or both: not built in v0. The section lets an exception cover a portion of the order, and item 1 asks for the applicable "exclusion order or removal order"; no conclusion.

### US-NDAA-1532-APPLIES-SYSTEMS

- Regime: US-NDAA-1532
- Role: binding
- applies_to: software
- Title: P.L. 119-60 s. 1532(a)(1): systems and devices of the Department of Defense (setting)
- Test in words: The software is in a system or device of the Department of Defense.
- Readings: none (one test)
- Binding: none
- Exemptions: none
- Effect: WITHIN_DOD_SYSTEMS_OR_DEVICES
- Citation: pl-119-60; P.L. 119-60 s. 1532(a)(1), 139 Stat. 1157; "P.L. 119-60 s. 1532(a)(1)".
- Quotes (copied):
  - "P.L. 119-60 s. 1532(a)(1)" (Page: PDF p.441 / 139 Stat. 1157)

    ```text
    SEC. 1532. GUIDANCE AND PROHIBITION ON USE OF CERTAIN ARTIFICIAL INTELLIGENCE.
      (a) GUIDANCE AND PROHIBITIONS.—
      (1) EXCLUSION AND REMOVAL FROM DEPARTMENT SYSTEMS
      AND DEVICES.—Except as provided in subsection (b), not later
      than 30 days after the date of the enactment of this Act,
      the Secretary of Defense shall require the exclusion and
      removal of covered artificial intelligence from the systems and
      devices of the Department of Defense.
    ```

- Facts read: context.dod_system_or_device
- Verification: verified
- Effective:
  - from: 2026-01-17
  - to: null
  - published: 2025-12-18
  - basis: Section 1532(a)(1) and (a)(3)(A) set a deadline of "not later than 30 days after the date of the enactment of this Act"; that deadline is 17 January 2026 given that P.L. 119-60 was enacted on 18 December 2025. v0 applies the rules from 17 January 2026 and does not assess whether they took effect earlier. Section 1532 sets no end date, and v0 sets none.
- Open points: none

### US-NDAA-1532-REMOVE

- Regime: US-NDAA-1532
- Role: top-level
- applies_to: software
- Title: P.L. 119-60 s. 1532(a)(1): exclusion and removal of covered artificial intelligence from the systems and devices of the Department of Defense
- Test in words: Bound by US-NDAA-1532-APPLIES-SYSTEMS. The software is or incorporates covered artificial intelligence, as each interpretation reads that term: artificial intelligence developed by (a) the clause (A) named source; or (b) the clause (B) named source, an entity owned by, funded by or supported by it, or an entity in which it directly or indirectly owns at least a 20 percent stake.
- Readings:
  - narrow: 'Owned by' adds nothing to the 20 percent stake limb, and only an equity interest is a 'stake'. Funding or support falls within clause (B) only if recorded from the clause (B) named source to the developer, directly or through a named intermediary. A derived model is artificial intelligence developed only by the party that derived it, not by the developer of the original model.
  - broad: 'Owned by' covers any ownership interest that the clause (B) named source holds directly in the developer, and an interest on any recorded basis (equity, voting or unknown) is a 'stake'. A chain of separately recorded funding or support relationships from the clause (B) named source to the developer is also funding or support by that source. A product that incorporates a derived model also contains artificial intelligence developed by the developer of the original model.
- Binding: US-NDAA-1532-APPLIES-SYSTEMS
- Exemptions: none in v0 (flag s1532_waiver)
- Effect: EXCLUDE_AND_REMOVE_FROM_DOD_SYSTEMS_AND_DEVICES
- Citation: pl-119-60; P.L. 119-60 s. 1532(a)(1), 139 Stat. 1157; "P.L. 119-60 s. 1532(a)(1)". Quoted for open points: "P.L. 119-60 s. 1532(a)(2)", "P.L. 119-60 s. 1532(a)(3)(B)", "P.L. 119-60 s. 1532(b)", "P.L. 119-60 s. 1532(c)(1)", "P.L. 119-60 s. 1532(c)(2)".
- Quotes (copied):
  - "P.L. 119-60 s. 1532(a)(1)" (Page: PDF p.441 / 139 Stat. 1157)

    ```text
    SEC. 1532. GUIDANCE AND PROHIBITION ON USE OF CERTAIN ARTIFICIAL INTELLIGENCE.
      (a) GUIDANCE AND PROHIBITIONS.—
      (1) EXCLUSION AND REMOVAL FROM DEPARTMENT SYSTEMS
      AND DEVICES.—Except as provided in subsection (b), not later
      than 30 days after the date of the enactment of this Act,
      the Secretary of Defense shall require the exclusion and
      removal of covered artificial intelligence from the systems and
      devices of the Department of Defense.
    ```

  - "P.L. 119-60 s. 1532(a)(2)" (Page: PDF p.441 / 139 Stat. 1157)

    ```text
    (2) CONSIDERATION OF GUIDANCE FOR DEPARTMENT SYSTEMS
      AND DEVICES.—Not later than 30 days after the date of the
      enactment of this Act, the Secretary of Defense shall consider
      issuing Department of Defense-wide guidance to exclude and
      remove from systems and devices of the Department artificial
      intelligence developed by a covered artificial intelligence company which the Secretary determines poses a risk to national
      security.
    ```

  - "P.L. 119-60 s. 1532(a)(3)(B)" (Page: PDF p.441-442 / 139 Stat. 1157-1158)

    ```text
    (B) USE OF ARTIFICIAL INTELLIGENCE DEVELOPED BY
      A COVERED ARTIFICIAL INTELLIGENCE COMPANY.—Except as
      provided in subsection (b), if the Secretary of Defense issues
      guidance described in paragraph (2) with respect to an
      artificial intelligence described in such paragraph, no contractor may, during the period of performance of such contractor under a contract with the Department of Defense,
      use such artificial intelligence with respect to the performance of a contract with the Department.
    ```

  - "P.L. 119-60 s. 1532(b)" (Page: PDF p.442 / 139 Stat. 1158)

    ```text
    (b) WAIVER.—
      (1) IN GENERAL.—The Secretary of Defense may waive a
      prohibition under subsection (a), on a case-by-case basis, if
      the Secretary determines that the waiver is necessary—
      (A) for the purpose of scientifically valid research (as
      defined in section 102 of the Education Sciences Reform
      Act of 2002 (20 U.S.C. 9501));
      (B) for the purpose of evaluation, training, testing,
      or other analysis needed for national security;
      (C) for the purpose of conducting counter terrorism,
      counterintelligence, or other operational military activities
      supporting national security; or
      (D) for the purpose of fulfilling mission critical functions.
      (2) MITIGATION OF RISKS.—If the Secretary of Defense
      issues a waiver pursuant to paragraph (1), the Secretary shall
      take such steps as the Secretary considers necessary to mitigate
      any risks due to the issuance of the waiver.
    ```

  - "P.L. 119-60 s. 1532(c)(1)" (Page: PDF p.442 / 139 Stat. 1158)

    ```text
    (c) DEFINITIONS.—In this section:
      (1) The term ‘‘artificial intelligence’’ has the meaning given
      such term in section 5002 of the National Artificial Intelligence
      Initiative Act of 2020 (15 U.S.C. 9401) and includes the systems
      and techniques described in paragraphs (1) through (5) of section 238(g) of the John S. McCain National Defense Authorization Act for Fiscal Year 2019 (Public Law 115–232; 10 U.S.C.
      4061 note prec.).
    ```

  - "P.L. 119-60 s. 1532(c)(2)" (Page: PDF p.442 / 139 Stat. 1158)

    ```text
    (2) The term ‘‘covered artificial intelligence’’ means—
      (A) any artificial intelligence, or successor artificial
      intelligence, developed by the Chinese company DeepSeek;
      or
      (B) any artificial intelligence, or successor artificial
      intelligence, developed by High Flyer or an entity owned
      by, funded by, or supported by High Flyer or an entity
      with respect to which High Flyer directly or indirectly
      owns at least a 20 percent stake.
    ```

- Facts read:
  - both interpretations (narrow, broad): c2a.software.is_or_incorporates_ai_developed_by_named_source, c2b.software.is_or_incorporates_ai_developed_by_named_source, c2b.software.is_or_incorporates_ai_developed_by_entity_funded_by_named_source, c2b.software.is_or_incorporates_ai_developed_by_entity_supported_by_named_source
  - narrow only: c2b.software.is_or_incorporates_ai_developed_by_entity_with_named_source_stake_equity
  - broad only: c2a.software.incorporates_model_derived_from_model_developed_by_named_source, c2b.software.is_or_incorporates_ai_developed_by_entity_owned_by_named_source, c2b.software.is_or_incorporates_ai_developed_by_entity_with_named_source_stake_any_basis, c2b.software.is_or_incorporates_ai_developed_by_entity_funded_through_chain, c2b.software.is_or_incorporates_ai_developed_by_entity_supported_through_chain, c2b.software.incorporates_model_derived_from_model_developed_by_named_source, c2b.software.incorporates_model_derived_from_model_developed_by_entity_owned_by_named_source, c2b.software.incorporates_model_derived_from_model_developed_by_entity_with_named_source_stake_any_basis, c2b.software.incorporates_model_derived_from_model_developed_by_entity_funded_by_named_source, c2b.software.incorporates_model_derived_from_model_developed_by_entity_funded_through_chain, c2b.software.incorporates_model_derived_from_model_developed_by_entity_supported_by_named_source, c2b.software.incorporates_model_derived_from_model_developed_by_entity_supported_through_chain
  - completeness inputs, not facts (D33, D82): the attestations and the screening statement in the register's "Completeness inputs (not facts)" table.
- Verification: verified
- Effective:
  - from: 2026-01-17
  - to: null
  - published: 2025-12-18
  - basis: Section 1532(a)(1) and (a)(3)(A) set a deadline of "not later than 30 days after the date of the enactment of this Act"; that deadline is 17 January 2026 given that P.L. 119-60 was enacted on 18 December 2025. v0 applies the rules from 17 January 2026 and does not assess whether they took effect earlier. Section 1532 sets no end date, and v0 sets none.
- Open points:
  - clause_a_entity: v0 expresses no view on which entity clause (A) denotes, or on whether it reaches an entity that [the named source] owns, controls, funds or supports. (D156)
  - ai_definition_convention (D156)
  - successor_ai (D156)
  - developed_by_not_using (D156)
  - discretionary_limb: v0 does not assess this limb and expresses no view on whether it applies. (D156)
  - s1532_waiver: v0 does not assess, and expresses no view on, whether the Secretary has granted or could grant a waiver. (D156)
  - removal_direction: v0 treats covered artificial intelligence in a system or device of the Department as within that requirement and expresses no view on how the requirement is implemented. (D156)

### US-NDAA-1532-APPLIES-CONTRACTS

- Regime: US-NDAA-1532
- Role: binding
- applies_to: software
- Title: P.L. 119-60 s. 1532(a)(3)(A): contractor use with respect to the performance of a Department of Defense contract (setting)
- Test in words: A contractor uses the software, during its period of performance under a contract with the Department of Defense, with respect to the performance of a contract with the Department.
- Readings: none (one test)
- Binding: none
- Exemptions: none
- Effect: WITHIN_DOD_CONTRACT_PERFORMANCE
- Citation: pl-119-60; P.L. 119-60 s. 1532(a)(3)(A), 139 Stat. 1157; "P.L. 119-60 s. 1532(a)(3)(A)".
- Quotes (copied):
  - "P.L. 119-60 s. 1532(a)(3)(A)" (Page: PDF p.441 / 139 Stat. 1157)

    ```text
    (3) PROHIBITION FOR CONTRACTORS.—
      (A) USE OF COVERED ARTIFICIAL INTELLIGENCE.—Except
      as provided in subsection (b), not later than 30 days after
      the date of enactment of this Act, no contractor may, during
      the period of performance of such contractor under a contract with the Department of Defense, use covered artificial
      intelligence with respect to the performance of a contract
      with the Department.
    ```

- Facts read: context.dod_contract_performance_use
- Verification: verified
- Effective:
  - from: 2026-01-17
  - to: null
  - published: 2025-12-18
  - basis: Section 1532(a)(1) and (a)(3)(A) set a deadline of "not later than 30 days after the date of the enactment of this Act"; that deadline is 17 January 2026 given that P.L. 119-60 was enacted on 18 December 2025. v0 applies the rules from 17 January 2026 and does not assess whether they took effect earlier. Section 1532 sets no end date, and v0 sets none.
- Open points: none

### US-NDAA-1532-CONTRACTOR

- Regime: US-NDAA-1532
- Role: top-level
- applies_to: software
- Title: P.L. 119-60 s. 1532(a)(3)(A): prohibition on contractor use of covered artificial intelligence
- Test in words: Bound by US-NDAA-1532-APPLIES-CONTRACTS. The software is or incorporates covered artificial intelligence, as for US-NDAA-1532-REMOVE.
- Readings:
  - narrow: 'Owned by' adds nothing to the 20 percent stake limb, and only an equity interest is a 'stake'. Funding or support falls within clause (B) only if recorded from the clause (B) named source to the developer, directly or through a named intermediary. A derived model is artificial intelligence developed only by the party that derived it, not by the developer of the original model.
  - broad: 'Owned by' covers any ownership interest that the clause (B) named source holds directly in the developer, and an interest on any recorded basis (equity, voting or unknown) is a 'stake'. A chain of separately recorded funding or support relationships from the clause (B) named source to the developer is also funding or support by that source. A product that incorporates a derived model also contains artificial intelligence developed by the developer of the original model.
- Binding: US-NDAA-1532-APPLIES-CONTRACTS
- Exemptions: none in v0 (flag s1532_waiver)
- Effect: PROHIBIT_DOD_CONTRACTOR_USE
- Citation: pl-119-60; P.L. 119-60 s. 1532(a)(3)(A), 139 Stat. 1157; "P.L. 119-60 s. 1532(a)(3)(A)". Quoted for open points: "P.L. 119-60 s. 1532(a)(2)", "P.L. 119-60 s. 1532(a)(3)(B)", "P.L. 119-60 s. 1532(b)", "P.L. 119-60 s. 1532(c)(1)", "P.L. 119-60 s. 1532(c)(2)".
- Quotes (copied):
  - "P.L. 119-60 s. 1532(a)(3)(A)" (Page: PDF p.441 / 139 Stat. 1157)

    ```text
    (3) PROHIBITION FOR CONTRACTORS.—
      (A) USE OF COVERED ARTIFICIAL INTELLIGENCE.—Except
      as provided in subsection (b), not later than 30 days after
      the date of enactment of this Act, no contractor may, during
      the period of performance of such contractor under a contract with the Department of Defense, use covered artificial
      intelligence with respect to the performance of a contract
      with the Department.
    ```

  - "P.L. 119-60 s. 1532(a)(2)" (Page: PDF p.441 / 139 Stat. 1157)

    ```text
    (2) CONSIDERATION OF GUIDANCE FOR DEPARTMENT SYSTEMS
      AND DEVICES.—Not later than 30 days after the date of the
      enactment of this Act, the Secretary of Defense shall consider
      issuing Department of Defense-wide guidance to exclude and
      remove from systems and devices of the Department artificial
      intelligence developed by a covered artificial intelligence company which the Secretary determines poses a risk to national
      security.
    ```

  - "P.L. 119-60 s. 1532(a)(3)(B)" (Page: PDF p.441-442 / 139 Stat. 1157-1158)

    ```text
    (B) USE OF ARTIFICIAL INTELLIGENCE DEVELOPED BY
      A COVERED ARTIFICIAL INTELLIGENCE COMPANY.—Except as
      provided in subsection (b), if the Secretary of Defense issues
      guidance described in paragraph (2) with respect to an
      artificial intelligence described in such paragraph, no contractor may, during the period of performance of such contractor under a contract with the Department of Defense,
      use such artificial intelligence with respect to the performance of a contract with the Department.
    ```

  - "P.L. 119-60 s. 1532(b)" (Page: PDF p.442 / 139 Stat. 1158)

    ```text
    (b) WAIVER.—
      (1) IN GENERAL.—The Secretary of Defense may waive a
      prohibition under subsection (a), on a case-by-case basis, if
      the Secretary determines that the waiver is necessary—
      (A) for the purpose of scientifically valid research (as
      defined in section 102 of the Education Sciences Reform
      Act of 2002 (20 U.S.C. 9501));
      (B) for the purpose of evaluation, training, testing,
      or other analysis needed for national security;
      (C) for the purpose of conducting counter terrorism,
      counterintelligence, or other operational military activities
      supporting national security; or
      (D) for the purpose of fulfilling mission critical functions.
      (2) MITIGATION OF RISKS.—If the Secretary of Defense
      issues a waiver pursuant to paragraph (1), the Secretary shall
      take such steps as the Secretary considers necessary to mitigate
      any risks due to the issuance of the waiver.
    ```

  - "P.L. 119-60 s. 1532(c)(1)" (Page: PDF p.442 / 139 Stat. 1158)

    ```text
    (c) DEFINITIONS.—In this section:
      (1) The term ‘‘artificial intelligence’’ has the meaning given
      such term in section 5002 of the National Artificial Intelligence
      Initiative Act of 2020 (15 U.S.C. 9401) and includes the systems
      and techniques described in paragraphs (1) through (5) of section 238(g) of the John S. McCain National Defense Authorization Act for Fiscal Year 2019 (Public Law 115–232; 10 U.S.C.
      4061 note prec.).
    ```

  - "P.L. 119-60 s. 1532(c)(2)" (Page: PDF p.442 / 139 Stat. 1158)

    ```text
    (2) The term ‘‘covered artificial intelligence’’ means—
      (A) any artificial intelligence, or successor artificial
      intelligence, developed by the Chinese company DeepSeek;
      or
      (B) any artificial intelligence, or successor artificial
      intelligence, developed by High Flyer or an entity owned
      by, funded by, or supported by High Flyer or an entity
      with respect to which High Flyer directly or indirectly
      owns at least a 20 percent stake.
    ```

- Facts read:
  - both interpretations (narrow, broad): c2a.software.is_or_incorporates_ai_developed_by_named_source, c2b.software.is_or_incorporates_ai_developed_by_named_source, c2b.software.is_or_incorporates_ai_developed_by_entity_funded_by_named_source, c2b.software.is_or_incorporates_ai_developed_by_entity_supported_by_named_source
  - narrow only: c2b.software.is_or_incorporates_ai_developed_by_entity_with_named_source_stake_equity
  - broad only: c2a.software.incorporates_model_derived_from_model_developed_by_named_source, c2b.software.is_or_incorporates_ai_developed_by_entity_owned_by_named_source, c2b.software.is_or_incorporates_ai_developed_by_entity_with_named_source_stake_any_basis, c2b.software.is_or_incorporates_ai_developed_by_entity_funded_through_chain, c2b.software.is_or_incorporates_ai_developed_by_entity_supported_through_chain, c2b.software.incorporates_model_derived_from_model_developed_by_named_source, c2b.software.incorporates_model_derived_from_model_developed_by_entity_owned_by_named_source, c2b.software.incorporates_model_derived_from_model_developed_by_entity_with_named_source_stake_any_basis, c2b.software.incorporates_model_derived_from_model_developed_by_entity_funded_by_named_source, c2b.software.incorporates_model_derived_from_model_developed_by_entity_funded_through_chain, c2b.software.incorporates_model_derived_from_model_developed_by_entity_supported_by_named_source, c2b.software.incorporates_model_derived_from_model_developed_by_entity_supported_through_chain
  - completeness inputs, not facts (D33, D82): the attestations and the screening statement in the register's "Completeness inputs (not facts)" table.
- Verification: verified
- Effective:
  - from: 2026-01-17
  - to: null
  - published: 2025-12-18
  - basis: Section 1532(a)(1) and (a)(3)(A) set a deadline of "not later than 30 days after the date of the enactment of this Act"; that deadline is 17 January 2026 given that P.L. 119-60 was enacted on 18 December 2025. v0 applies the rules from 17 January 2026 and does not assess whether they took effect earlier. Section 1532 sets no end date, and v0 sets none.
- Open points:
  - clause_a_entity: v0 expresses no view on which entity clause (A) denotes, or on whether it reaches an entity that [the named source] owns, controls, funds or supports. (D156)
  - ai_definition_convention (D156)
  - successor_ai (D156)
  - developed_by_not_using (D156)
  - discretionary_limb: v0 does not assess this limb and expresses no view on whether it applies. (D156)
  - s1532_waiver: v0 does not assess, and expresses no view on, whether the Secretary has granted or could grant a waiver. (D156)
  - contract_performance_use: v0 relies on the recorded statement that the product is so used and expresses no view on whether a given use falls within the provision. (D156)

### US-DOW-FASCSA-APPLIES-SYSTEMS

- Regime: US-DOW
- Role: binding
- applies_to: software
- Title: DoW FASCSA order (SAM.gov record): procurements for DoW systems and federal civilian national security systems, other than SCI systems (setting)
- Test in words: The procurement is for a DoW system (the record's term) or for a national security system of a federal civilian executive branch agency, and the system is not an SCI system.
- Readings: none (one test)
- Binding: none
- Exemptions: none
- Effect: WITHIN_PROCUREMENT_SCOPE
- Citation: sam-dow-exclusion-2026-11-27; SAM.gov exclusion record (DoW FASCSA order), Additional Comments; "DoW FASCSA record (SAM.gov), Additional Comments (record text)". Quoted for open points: "DoW FASCSA record (SAM.gov), header and cross-reference fields (record text)".
- Quotes (copied):
  - "DoW FASCSA record (SAM.gov), Additional Comments (record text)" (Page: PDF p.1 / SAM.gov record (saved print, not stored))

    ```text
    In response to a recommendation from the Federal Acquisition Security Council (FASC) and pursuant to
      authorities in title 41 U.S.C. section 1323(c)(S)(A)(ii), the Under Secretary of War for Acquisition and
      Sustainment has issued a Federal Acquisition Supply Chain Security Act (FASCSA) order which prohibits
      procurement of covered articles, or the issuance of contracts whose performance may involve the use of
      covered articles, that implement one or more artificial intelligence (Al) models developed or otherwise provided
      by Hangzhou DeepSeek Artificial Intelligence Basic Technology Research Co., Ltd., and its subordinate,
      subsidiary, or affiliated offices or entities, doing business under various names or assigns thereof ("DeepSeek"),
      to include, but not limited to, those entities listed below. For the purposes of this order, covered articles include
      all applications or services that implement one or more Al models developed or otherwise provided by
      DeepSeek or any successor entity, to include the DeepSeek application for mobile devices, applications
      accessible through DeepSeek's website, and third-party applications that implement a DeepSeek Al model,
      regardless of where it is hosted. DeepSeek's Al models and applications include but are not limited to the Al
      models and applications listed below. DeepSeek Affiliates, Subsidiaries, and Subordinates include, but are not
      limited to: • Beijing DeepSeek • DeepSeek International• Hangzhou Huanfang Technology Ltd Co. {High-Flyer) •
      Magic Square• Ningbo HighFlyer Quantitative Investment Management Partnership (High-Flyer) • Ningbo
      Chengcai Zhanmeng Enterprise Management Consulting Partnership (Limited Partnership)• Ningbo Chengcai
      Qiangyu Enterprise Management Consulting Partnership (Limited Partnership)• Ningbo Chengpu Business
      Consulting Company• Ningbo Chengxin Rouzhao Enterprise Management Consulting Partnership (Limited
      Partnership)• Ningbo Cheng'en Enterprise Management Consulting Partnership• Ningbo Chenghe Business
      Consulting Company• Ningbo Chengpu Business Consulting Company• Ningbo Chengcai Yanfeng Enterprise
      Management Consulting Partnership (Limited Partnership)• Shanghai Huiyi Jiangchen Enterprise Management
      Consulting Partnership (Limited Partnership) DeepSeek Al Models and Applications include, but are not limited
      to: • DeepSeek Rl and variants• DeepSeek V3 and variants• DeepSeek Coder (and DeepSeek Coder-V2) and
      variants• Janus, Janus-Pro, Janus-Pro-7B and variants• DeepSeek VL2 and variants• DeepSeek-Prover-V2 and
      variants• DeepSeek-Math and variants• DeepSeek-LLM and variants• DeepSeek-MoE and variants• DeepSeek App
      and variants• DeepSeek Chat and variants• DeepSeek API and variants • DeepSeek Platform and variants. This
      order applies to executive agency procurements for (1) all DoW systems other than sensitive compartmented
      information (SCI) systems, and (2) Federal civilian executive branch agencies NSS other than SCI systems. This
      order prohibits prime contractors and subcontractors at any tier from providing or using in the performance of a
      federal contract any covered articles. Vendors should direct any questions to the relevant contracting officer.
      Contracting officers should follow any applicable agency procedures, and work with their agency cyber supply
      chain risk management office and agency counsel, as appropriate.
    ```

  - "DoW FASCSA record (SAM.gov), header and cross-reference fields (record text)" (Page: PDF p.1 / SAM.gov record (saved print, not stored))

    ```text
    Header:
      - Name: Hangzhou DeepSeek Artificial Intelligence Basic Technology Research Co., Ltd.
      - Tag: FASCSA Order
      - Classification Type: Special Entity Designation
      - Excluding Agency: DEPT OF DEFENSE
      - Exclusion Type: Prohibition/Restriction
      - Primary Address: Room 1201, Hujin International Building / No. 169 North Huancheng Road / Hangzhou, Zhejiang 310005 / CHN
      - Termination Date: Indefinite
      - Exclusion Status: Active
      - Exclusion Program: FASCSA Order
      - Active Date: Sep 8, 2026
      - Version: Current Version
      - Exclusion Status: Active
      - Create Date: Oct 16, 2026
      - Update Date: Oct 16, 2026
      Cross Reference:
      - Special Entity Designation Name: Hangzhou DeepSeek Artificial Intelligence Co., Ltd., d.b.a. “DeepSeek AI”
      - Cross Reference Type: AKA
      - Excluding Agency: DEPT OF THE AIR FORCE
      - Exclusion Type: Ineligible (Proceedings Pending)
      - Active Date: Jul 10, 2025
      - Termination Date: Indefinite
    ```

- Facts read: context.dow_system, context.civilian_nss, context.sci_system
- Verification: secondary
- Effective:
  - from: 2026-09-08
  - to: null
  - published: 2026-10-16
  - basis: The record gives no date for the order; its Active Date field reads "Sep 8, 2026", its Create Date field reads "Oct 16, 2026", and its Termination Date field reads "Indefinite". v0 applies the rules from 8 September 2026 on the interpretation that the order took effect on the Active Date, which is not a conclusion. v0 treats the Create Date, 16 October 2026, as the date the record's text became public, and sets no end date.
- Open points:
  - record_not_order: v0 applies the record's text as printed and expresses no view on whether it reproduces the signed order. (D156)
  - termination_1328: v0 sets no end date and expresses no view on that effect. (D156)

### US-DOW-FASCSA-PROCUREMENT

- Regime: US-DOW
- Role: top-level
- applies_to: software
- Title: DoW FASCSA order (SAM.gov record): prohibition on procuring covered articles and on issuing contracts whose performance may involve their use
- Test in words: Bound by US-DOW-FASCSA-APPLIES-SYSTEMS. The software is a covered article: it is or incorporates a listed model or application, or incorporates a model developed or provided by the named source or a listed entity. Under the broad interpretation, it is also a covered article if it incorporates a model derived from any of these, or a model developed or provided by an entity linked to the named source by a chain of control, or derived from one. The rule covers both procurement and the issuance of contracts whose performance may involve the use of a covered article.
- Readings:
  - narrow: The rule covers both the procurement of covered articles and the issuance of contracts whose performance may involve their use. The record's 'and variants' refers only to variants that the named source developed or provided. An unlisted entity is within the definition only if recorded, with evidence, as a subordinate, subsidiary or affiliated entity.
  - broad: The rule covers both the procurement of covered articles and the issuance of contracts whose performance may involve their use. The record's 'and variants' also covers a model that another party derived from a listed model or from a model the named source developed or provided. An unlisted entity linked to the named source by a chain of control is also within the definition.
- Binding: US-DOW-FASCSA-APPLIES-SYSTEMS
- Exemptions: none
- Effect: PROHIBIT_PROCUREMENT_OR_CONTRACT_ISSUANCE
- Citation: sam-dow-exclusion-2026-11-27; SAM.gov exclusion record (DoW FASCSA order), Additional Comments; "DoW FASCSA record (SAM.gov), Additional Comments (record text)". Quoted for open points: "DoW FASCSA record (SAM.gov), header and cross-reference fields (record text)".
- Quotes (copied):
  - "DoW FASCSA record (SAM.gov), Additional Comments (record text)" (Page: PDF p.1 / SAM.gov record (saved print, not stored))

    ```text
    In response to a recommendation from the Federal Acquisition Security Council (FASC) and pursuant to
      authorities in title 41 U.S.C. section 1323(c)(S)(A)(ii), the Under Secretary of War for Acquisition and
      Sustainment has issued a Federal Acquisition Supply Chain Security Act (FASCSA) order which prohibits
      procurement of covered articles, or the issuance of contracts whose performance may involve the use of
      covered articles, that implement one or more artificial intelligence (Al) models developed or otherwise provided
      by Hangzhou DeepSeek Artificial Intelligence Basic Technology Research Co., Ltd., and its subordinate,
      subsidiary, or affiliated offices or entities, doing business under various names or assigns thereof ("DeepSeek"),
      to include, but not limited to, those entities listed below. For the purposes of this order, covered articles include
      all applications or services that implement one or more Al models developed or otherwise provided by
      DeepSeek or any successor entity, to include the DeepSeek application for mobile devices, applications
      accessible through DeepSeek's website, and third-party applications that implement a DeepSeek Al model,
      regardless of where it is hosted. DeepSeek's Al models and applications include but are not limited to the Al
      models and applications listed below. DeepSeek Affiliates, Subsidiaries, and Subordinates include, but are not
      limited to: • Beijing DeepSeek • DeepSeek International• Hangzhou Huanfang Technology Ltd Co. {High-Flyer) •
      Magic Square• Ningbo HighFlyer Quantitative Investment Management Partnership (High-Flyer) • Ningbo
      Chengcai Zhanmeng Enterprise Management Consulting Partnership (Limited Partnership)• Ningbo Chengcai
      Qiangyu Enterprise Management Consulting Partnership (Limited Partnership)• Ningbo Chengpu Business
      Consulting Company• Ningbo Chengxin Rouzhao Enterprise Management Consulting Partnership (Limited
      Partnership)• Ningbo Cheng'en Enterprise Management Consulting Partnership• Ningbo Chenghe Business
      Consulting Company• Ningbo Chengpu Business Consulting Company• Ningbo Chengcai Yanfeng Enterprise
      Management Consulting Partnership (Limited Partnership)• Shanghai Huiyi Jiangchen Enterprise Management
      Consulting Partnership (Limited Partnership) DeepSeek Al Models and Applications include, but are not limited
      to: • DeepSeek Rl and variants• DeepSeek V3 and variants• DeepSeek Coder (and DeepSeek Coder-V2) and
      variants• Janus, Janus-Pro, Janus-Pro-7B and variants• DeepSeek VL2 and variants• DeepSeek-Prover-V2 and
      variants• DeepSeek-Math and variants• DeepSeek-LLM and variants• DeepSeek-MoE and variants• DeepSeek App
      and variants• DeepSeek Chat and variants• DeepSeek API and variants • DeepSeek Platform and variants. This
      order applies to executive agency procurements for (1) all DoW systems other than sensitive compartmented
      information (SCI) systems, and (2) Federal civilian executive branch agencies NSS other than SCI systems. This
      order prohibits prime contractors and subcontractors at any tier from providing or using in the performance of a
      federal contract any covered articles. Vendors should direct any questions to the relevant contracting officer.
      Contracting officers should follow any applicable agency procedures, and work with their agency cyber supply
      chain risk management office and agency counsel, as appropriate.
    ```

  - "DoW FASCSA record (SAM.gov), header and cross-reference fields (record text)" (Page: PDF p.1 / SAM.gov record (saved print, not stored))

    ```text
    Header:
      - Name: Hangzhou DeepSeek Artificial Intelligence Basic Technology Research Co., Ltd.
      - Tag: FASCSA Order
      - Classification Type: Special Entity Designation
      - Excluding Agency: DEPT OF DEFENSE
      - Exclusion Type: Prohibition/Restriction
      - Primary Address: Room 1201, Hujin International Building / No. 169 North Huancheng Road / Hangzhou, Zhejiang 310005 / CHN
      - Termination Date: Indefinite
      - Exclusion Status: Active
      - Exclusion Program: FASCSA Order
      - Active Date: Sep 8, 2026
      - Version: Current Version
      - Exclusion Status: Active
      - Create Date: Oct 16, 2026
      - Update Date: Oct 16, 2026
      Cross Reference:
      - Special Entity Designation Name: Hangzhou DeepSeek Artificial Intelligence Co., Ltd., d.b.a. “DeepSeek AI”
      - Cross Reference Type: AKA
      - Excluding Agency: DEPT OF THE AIR FORCE
      - Exclusion Type: Ineligible (Proceedings Pending)
      - Active Date: Jul 10, 2025
      - Termination Date: Indefinite
    ```

- Facts read:
  - both interpretations (narrow, broad): dow_named.software.incorporates_model_developed_or_provided_by_named_source, dow_listed.software.incorporates_model_developed_or_provided_by_named_source, dow_assets.software.is_or_incorporates_listed_model_or_application
  - broad only: dow_named.software.incorporates_model_derived_from_model_developed_or_provided_by_named_source, dow_named.software.incorporates_model_developed_or_provided_by_control_affiliate_of_named_source, dow_named.software.incorporates_model_derived_from_model_developed_or_provided_by_control_affiliate_of_named_source, dow_listed.software.incorporates_model_derived_from_model_developed_or_provided_by_named_source, dow_assets.software.incorporates_model_derived_from_listed_model
  - completeness inputs, not facts (D33, D82): the attestations and the screening statement in the register's "Completeness inputs (not facts)" table.
- Verification: secondary
- Effective:
  - from: 2026-09-08
  - to: null
  - published: 2026-10-16
  - basis: The record gives no date for the order; its Active Date field reads "Sep 8, 2026", its Create Date field reads "Oct 16, 2026", and its Termination Date field reads "Indefinite". v0 applies the rules from 8 September 2026 on the interpretation that the order took effect on the Active Date, which is not a conclusion. v0 treats the Create Date, 16 October 2026, as the date the record's text became public, and sets no end date.
- Open points:
  - implement (D156)
  - distillation_not_variant (D156)
  - defined_term_affiliates (D156)
  - unlisted_affiliates: v0 expresses no view on whether a link by control alone brings an entity within the definition. (D156)
  - may_involve_use: v0 expresses no view on whether a given contract falls within that limb. (D156)
  - record_not_order: v0 applies the record's text as printed and expresses no view on whether it reproduces the signed order. (D156)
  - termination_1328: v0 sets no end date and expresses no view on that effect. (D156)
  - ~~If the SAM.gov record does not carry the operative text, this rule moves to v0.1.~~ Closed by D96.

### US-DOW-FASCSA-APPLIES-CONTRACTS

- Regime: US-DOW
- Role: binding
- applies_to: software
- Title: DoW FASCSA order (SAM.gov record): provision or use in the performance of a federal contract (setting)
- Test in words: The software is provided or used in the performance of a federal contract, by a prime contractor or a subcontractor at any tier.
- Readings: none (one test)
- Binding: none
- Exemptions: none
- Effect: WITHIN_FEDERAL_CONTRACT_PERFORMANCE
- Citation: sam-dow-exclusion-2026-11-27; SAM.gov exclusion record (DoW FASCSA order), Additional Comments; "DoW FASCSA record (SAM.gov), Additional Comments (record text)". Quoted for open points: "DoW FASCSA record (SAM.gov), header and cross-reference fields (record text)".
- Quotes (copied):
  - "DoW FASCSA record (SAM.gov), Additional Comments (record text)" (Page: PDF p.1 / SAM.gov record (saved print, not stored))

    ```text
    In response to a recommendation from the Federal Acquisition Security Council (FASC) and pursuant to
      authorities in title 41 U.S.C. section 1323(c)(S)(A)(ii), the Under Secretary of War for Acquisition and
      Sustainment has issued a Federal Acquisition Supply Chain Security Act (FASCSA) order which prohibits
      procurement of covered articles, or the issuance of contracts whose performance may involve the use of
      covered articles, that implement one or more artificial intelligence (Al) models developed or otherwise provided
      by Hangzhou DeepSeek Artificial Intelligence Basic Technology Research Co., Ltd., and its subordinate,
      subsidiary, or affiliated offices or entities, doing business under various names or assigns thereof ("DeepSeek"),
      to include, but not limited to, those entities listed below. For the purposes of this order, covered articles include
      all applications or services that implement one or more Al models developed or otherwise provided by
      DeepSeek or any successor entity, to include the DeepSeek application for mobile devices, applications
      accessible through DeepSeek's website, and third-party applications that implement a DeepSeek Al model,
      regardless of where it is hosted. DeepSeek's Al models and applications include but are not limited to the Al
      models and applications listed below. DeepSeek Affiliates, Subsidiaries, and Subordinates include, but are not
      limited to: • Beijing DeepSeek • DeepSeek International• Hangzhou Huanfang Technology Ltd Co. {High-Flyer) •
      Magic Square• Ningbo HighFlyer Quantitative Investment Management Partnership (High-Flyer) • Ningbo
      Chengcai Zhanmeng Enterprise Management Consulting Partnership (Limited Partnership)• Ningbo Chengcai
      Qiangyu Enterprise Management Consulting Partnership (Limited Partnership)• Ningbo Chengpu Business
      Consulting Company• Ningbo Chengxin Rouzhao Enterprise Management Consulting Partnership (Limited
      Partnership)• Ningbo Cheng'en Enterprise Management Consulting Partnership• Ningbo Chenghe Business
      Consulting Company• Ningbo Chengpu Business Consulting Company• Ningbo Chengcai Yanfeng Enterprise
      Management Consulting Partnership (Limited Partnership)• Shanghai Huiyi Jiangchen Enterprise Management
      Consulting Partnership (Limited Partnership) DeepSeek Al Models and Applications include, but are not limited
      to: • DeepSeek Rl and variants• DeepSeek V3 and variants• DeepSeek Coder (and DeepSeek Coder-V2) and
      variants• Janus, Janus-Pro, Janus-Pro-7B and variants• DeepSeek VL2 and variants• DeepSeek-Prover-V2 and
      variants• DeepSeek-Math and variants• DeepSeek-LLM and variants• DeepSeek-MoE and variants• DeepSeek App
      and variants• DeepSeek Chat and variants• DeepSeek API and variants • DeepSeek Platform and variants. This
      order applies to executive agency procurements for (1) all DoW systems other than sensitive compartmented
      information (SCI) systems, and (2) Federal civilian executive branch agencies NSS other than SCI systems. This
      order prohibits prime contractors and subcontractors at any tier from providing or using in the performance of a
      federal contract any covered articles. Vendors should direct any questions to the relevant contracting officer.
      Contracting officers should follow any applicable agency procedures, and work with their agency cyber supply
      chain risk management office and agency counsel, as appropriate.
    ```

  - "DoW FASCSA record (SAM.gov), header and cross-reference fields (record text)" (Page: PDF p.1 / SAM.gov record (saved print, not stored))

    ```text
    Header:
      - Name: Hangzhou DeepSeek Artificial Intelligence Basic Technology Research Co., Ltd.
      - Tag: FASCSA Order
      - Classification Type: Special Entity Designation
      - Excluding Agency: DEPT OF DEFENSE
      - Exclusion Type: Prohibition/Restriction
      - Primary Address: Room 1201, Hujin International Building / No. 169 North Huancheng Road / Hangzhou, Zhejiang 310005 / CHN
      - Termination Date: Indefinite
      - Exclusion Status: Active
      - Exclusion Program: FASCSA Order
      - Active Date: Sep 8, 2026
      - Version: Current Version
      - Exclusion Status: Active
      - Create Date: Oct 16, 2026
      - Update Date: Oct 16, 2026
      Cross Reference:
      - Special Entity Designation Name: Hangzhou DeepSeek Artificial Intelligence Co., Ltd., d.b.a. “DeepSeek AI”
      - Cross Reference Type: AKA
      - Excluding Agency: DEPT OF THE AIR FORCE
      - Exclusion Type: Ineligible (Proceedings Pending)
      - Active Date: Jul 10, 2025
      - Termination Date: Indefinite
    ```

- Facts read: context.federal_contract_performance
- Verification: secondary
- Effective:
  - from: 2026-09-08
  - to: null
  - published: 2026-10-16
  - basis: The record gives no date for the order; its Active Date field reads "Sep 8, 2026", its Create Date field reads "Oct 16, 2026", and its Termination Date field reads "Indefinite". v0 applies the rules from 8 September 2026 on the interpretation that the order took effect on the Active Date, which is not a conclusion. v0 treats the Create Date, 16 October 2026, as the date the record's text became public, and sets no end date.
- Open points:
  - record_not_order: v0 applies the record's text as printed and expresses no view on whether it reproduces the signed order. (D156)
  - termination_1328: v0 sets no end date and expresses no view on that effect. (D156)

### US-DOW-FASCSA-CONTRACTOR

- Regime: US-DOW
- Role: top-level
- applies_to: software
- Title: DoW FASCSA order (SAM.gov record): prohibition on contractors providing or using covered articles in the performance of a federal contract
- Test in words: Bound by US-DOW-FASCSA-APPLIES-CONTRACTS. The software is a covered article, as for US-DOW-FASCSA-PROCUREMENT. Under the narrow interpretation, the contract is also for a procurement to which the order applies (the test of US-DOW-FASCSA-APPLIES-SYSTEMS).
- Readings:
  - narrow: The record's 'and variants' refers only to variants that the named source developed or provided. An unlisted entity is within the definition only if recorded, with evidence, as a subordinate, subsidiary or affiliated entity. The contractor prohibition reaches only contracts for procurements to which the order applies (DoW systems and federal civilian national security systems, other than SCI systems).
  - broad: The record's 'and variants' also covers a model that another party derived from a listed model or from a model the named source developed or provided. An unlisted entity linked to the named source by a chain of control is also within the definition. The contractor prohibition reaches the performance of any federal contract.
- Binding: US-DOW-FASCSA-APPLIES-CONTRACTS
- Exemptions: none
- Effect: PROHIBIT_CONTRACTOR_PROVISION_OR_USE
- Citation: sam-dow-exclusion-2026-11-27; SAM.gov exclusion record (DoW FASCSA order), Additional Comments; "DoW FASCSA record (SAM.gov), Additional Comments (record text)". Quoted for open points: "DoW FASCSA record (SAM.gov), header and cross-reference fields (record text)".
- Quotes (copied):
  - "DoW FASCSA record (SAM.gov), Additional Comments (record text)" (Page: PDF p.1 / SAM.gov record (saved print, not stored))

    ```text
    In response to a recommendation from the Federal Acquisition Security Council (FASC) and pursuant to
      authorities in title 41 U.S.C. section 1323(c)(S)(A)(ii), the Under Secretary of War for Acquisition and
      Sustainment has issued a Federal Acquisition Supply Chain Security Act (FASCSA) order which prohibits
      procurement of covered articles, or the issuance of contracts whose performance may involve the use of
      covered articles, that implement one or more artificial intelligence (Al) models developed or otherwise provided
      by Hangzhou DeepSeek Artificial Intelligence Basic Technology Research Co., Ltd., and its subordinate,
      subsidiary, or affiliated offices or entities, doing business under various names or assigns thereof ("DeepSeek"),
      to include, but not limited to, those entities listed below. For the purposes of this order, covered articles include
      all applications or services that implement one or more Al models developed or otherwise provided by
      DeepSeek or any successor entity, to include the DeepSeek application for mobile devices, applications
      accessible through DeepSeek's website, and third-party applications that implement a DeepSeek Al model,
      regardless of where it is hosted. DeepSeek's Al models and applications include but are not limited to the Al
      models and applications listed below. DeepSeek Affiliates, Subsidiaries, and Subordinates include, but are not
      limited to: • Beijing DeepSeek • DeepSeek International• Hangzhou Huanfang Technology Ltd Co. {High-Flyer) •
      Magic Square• Ningbo HighFlyer Quantitative Investment Management Partnership (High-Flyer) • Ningbo
      Chengcai Zhanmeng Enterprise Management Consulting Partnership (Limited Partnership)• Ningbo Chengcai
      Qiangyu Enterprise Management Consulting Partnership (Limited Partnership)• Ningbo Chengpu Business
      Consulting Company• Ningbo Chengxin Rouzhao Enterprise Management Consulting Partnership (Limited
      Partnership)• Ningbo Cheng'en Enterprise Management Consulting Partnership• Ningbo Chenghe Business
      Consulting Company• Ningbo Chengpu Business Consulting Company• Ningbo Chengcai Yanfeng Enterprise
      Management Consulting Partnership (Limited Partnership)• Shanghai Huiyi Jiangchen Enterprise Management
      Consulting Partnership (Limited Partnership) DeepSeek Al Models and Applications include, but are not limited
      to: • DeepSeek Rl and variants• DeepSeek V3 and variants• DeepSeek Coder (and DeepSeek Coder-V2) and
      variants• Janus, Janus-Pro, Janus-Pro-7B and variants• DeepSeek VL2 and variants• DeepSeek-Prover-V2 and
      variants• DeepSeek-Math and variants• DeepSeek-LLM and variants• DeepSeek-MoE and variants• DeepSeek App
      and variants• DeepSeek Chat and variants• DeepSeek API and variants • DeepSeek Platform and variants. This
      order applies to executive agency procurements for (1) all DoW systems other than sensitive compartmented
      information (SCI) systems, and (2) Federal civilian executive branch agencies NSS other than SCI systems. This
      order prohibits prime contractors and subcontractors at any tier from providing or using in the performance of a
      federal contract any covered articles. Vendors should direct any questions to the relevant contracting officer.
      Contracting officers should follow any applicable agency procedures, and work with their agency cyber supply
      chain risk management office and agency counsel, as appropriate.
    ```

  - "DoW FASCSA record (SAM.gov), header and cross-reference fields (record text)" (Page: PDF p.1 / SAM.gov record (saved print, not stored))

    ```text
    Header:
      - Name: Hangzhou DeepSeek Artificial Intelligence Basic Technology Research Co., Ltd.
      - Tag: FASCSA Order
      - Classification Type: Special Entity Designation
      - Excluding Agency: DEPT OF DEFENSE
      - Exclusion Type: Prohibition/Restriction
      - Primary Address: Room 1201, Hujin International Building / No. 169 North Huancheng Road / Hangzhou, Zhejiang 310005 / CHN
      - Termination Date: Indefinite
      - Exclusion Status: Active
      - Exclusion Program: FASCSA Order
      - Active Date: Sep 8, 2026
      - Version: Current Version
      - Exclusion Status: Active
      - Create Date: Oct 16, 2026
      - Update Date: Oct 16, 2026
      Cross Reference:
      - Special Entity Designation Name: Hangzhou DeepSeek Artificial Intelligence Co., Ltd., d.b.a. “DeepSeek AI”
      - Cross Reference Type: AKA
      - Excluding Agency: DEPT OF THE AIR FORCE
      - Exclusion Type: Ineligible (Proceedings Pending)
      - Active Date: Jul 10, 2025
      - Termination Date: Indefinite
    ```

- Facts read:
  - both interpretations (narrow, broad): dow_named.software.incorporates_model_developed_or_provided_by_named_source, dow_listed.software.incorporates_model_developed_or_provided_by_named_source, dow_assets.software.is_or_incorporates_listed_model_or_application
  - narrow only: context.dow_system, context.civilian_nss, context.sci_system
  - broad only: dow_named.software.incorporates_model_derived_from_model_developed_or_provided_by_named_source, dow_named.software.incorporates_model_developed_or_provided_by_control_affiliate_of_named_source, dow_named.software.incorporates_model_derived_from_model_developed_or_provided_by_control_affiliate_of_named_source, dow_listed.software.incorporates_model_derived_from_model_developed_or_provided_by_named_source, dow_assets.software.incorporates_model_derived_from_listed_model
  - completeness inputs, not facts (D33, D82): the attestations and the screening statement in the register's "Completeness inputs (not facts)" table.
- Verification: secondary
- Effective:
  - from: 2026-09-08
  - to: null
  - published: 2026-10-16
  - basis: The record gives no date for the order; its Active Date field reads "Sep 8, 2026", its Create Date field reads "Oct 16, 2026", and its Termination Date field reads "Indefinite". v0 applies the rules from 8 September 2026 on the interpretation that the order took effect on the Active Date, which is not a conclusion. v0 treats the Create Date, 16 October 2026, as the date the record's text became public, and sets no end date.
- Open points:
  - implement (D156)
  - distillation_not_variant (D156)
  - defined_term_affiliates (D156)
  - unlisted_affiliates: v0 expresses no view on whether a link by control alone brings an entity within the definition. (D156)
  - contractor_scope: v0 expresses no view on the scope of the contractor prohibition. (D156)
  - record_not_order: v0 applies the record's text as printed and expresses no view on whether it reproduces the signed order. (D156)
  - termination_1328: v0 sets no end date and expresses no view on that effect. (D156)

### EU-AIA-GPAI-PARA60

- Regime: EU-AIA
- Role: top-level
- applies_to: model
- Title: Commission GPAI guidelines, indicative criterion for a downstream modifier becoming provider (para 60, with para 61)
- Test in words: Indicative criterion (para 60): the training compute used for the modification is greater than a third of the training compute of the original model. Para 59 makes a significant change in the model's generality, capabilities or systemic risk the test; para 60 is an indicative criterion for it, not the test itself. Where the modifier cannot be expected to know that value and cannot estimate it, the para 61 replacement applies: a third of 10^25 FLOP if the original model is a general-purpose AI model with systemic risk, and otherwise a third of 10^23 FLOP.
- Readings: none (one test)
- Binding: none
- Exemptions: none
- Effect: INDICATIVE_CRITERION_MET_PARA_60
- Citation: ec-gpai-guidelines-en; "Guidelines para 59", "Guidelines para 60", "Guidelines para 61, condition", "Guidelines para 61, first replacement", "Guidelines para 61, second replacement". Quoted for open points: "Guidelines para 9, first sentence".
- Quotes (copied):
  - "Guidelines para 59" (no page given in the extract)

    ```text
    Instead, the Commission considers a downstream modifier to become the provider of the modified general-purpose AI model only if the modification leads to a significant change in the model’s generality, capabilities, or systemic risk.
    ```

  - "Guidelines para 60" (no page given in the extract)

    ```text
    Based on the considerations above, an indicative criterion for when a downstream modifier is considered to be the provider of a general-purpose AI model is that the training compute used for the modification is greater than a third of the training compute of the original model (see paragraph 115 for how ‘training compute’ should be understood in these guidelines).
    ```

  - "Guidelines para 61, condition" (no page given in the extract)

    ```text
    However, if the downstream modifier cannot be expected to know this value (for example because it has not been communicated by the provider of the original model) and cannot estimate it (see Sections A.1 and A.2 of the Annex to these guidelines for how to estimate training compute) then the threshold should be replaced as follows.
    ```

  - "Guidelines para 61, first replacement" (no page given in the extract)

    ```text
    If the original model is a general-purpose AI model with systemic risk, the threshold should be replaced with a third of the threshold for a model being presumed to have high-impact capabilities (i.e. currently 10^25 FLOP, see Article 51(2) AI Act).
    ```

  - "Guidelines para 61, second replacement" (no page given in the extract)

    ```text
    Otherwise, it should be replaced with a third of the threshold that is part of the indicative criterion for a model to be considered a general-purpose AI model (i.e. currently 10^23 FLOP, see Section 2.1).
    ```

  - "Guidelines para 9, first sentence" (no page given in the extract)

    ```text
    These guidelines are not binding for providers of general-purpose AI models; an authoritative interpretation of the AI Act may only be given by the Court of Justice of the European Union (‘CJEU’).
    ```

- Facts read: model.modification_compute_over_one_third_original, model.original_compute_knowable, model.original_has_systemic_risk, model.modification_compute_over_fallback_threshold
- Verification: pending task D
- Effective: pending task D
- Open points:
  - The guidelines are not binding (quote "Guidelines para 9, first sentence"). How law_status fits them: open (DS5).
  - The para 61 figures are stated as "currently" and borrowed from Art. 51(2) AI Act and Section 2.1, which are not in sources/. Open (DS5).

## Known regimes without public text

Listed under D39. These are not rule files: a rule needs a source record and a quote hash.

| Regime | Status | Reported by (secondary source) | Next step |
|---|---|---|---|
| DNI order | text not public. Statutory basis: P.L. 119-60 s. 6604 (50 U.S.C. 3334m note), extract in notes/b1-extracts.md. Search 2026-11-30 (web; ODNI policy pages) found no public text of the DNI's s. 6604 standards and guidelines or of a DNI order; absence is not proof | not yet identified (reportedly listed on SAM.gov without text) | pending task E; re-check before publishing |
| DoD guidance under P.L. 119-60 s. 1532(a)(2) | No guidance identified. Section 1532(a)(2) requires the Secretary of Defense to consider issuing guidance to exclude and remove artificial intelligence developed by a covered artificial intelligence company that the Secretary determines poses a risk to national security; section 1532(a)(3)(B) bars contractor use only if such guidance is issued. A web search on 2026-12-01 found no such guidance; absence is not proof. Extracts in notes/b1-extracts.md | none identified | pending task G; re-check before publishing; build in v0.1 if guidance is found |
| Further DHS order | text not public | CRS IF13336, 27 Oct 2026 | pending task E |
