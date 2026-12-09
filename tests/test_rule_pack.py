"""Tests for the whole rule pack in rules/ (DS4c-1).

The pack loads with its twelve rules; every fact a rule reads is specified and registered
(D88, extended to role-prefixed facts); rules read only supplied context facts or facts
prefixed with a role of their own regime; for each s. 1532 and DoW role, the facts a run
emits equal the facts the rules read; and the eight s. 1532 and DoW rules are pinned
field by field, every text character for character. No legal result is computed here,
apart from which rules assess_subject reports.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pytest
from fixed_dates import (
    DHS_RULES_VERIFIED,
    EU_RULES_VERIFIED,
    RECORDS_TODAY,
    RULES_TODAY,
    S1532_DOW_RULES_VERIFIED,
)
from quote_hash import quote_hash

from core.results import assess_subject
from core.rules import AllExpr, AnyExpr, FactExpr, NotExpr, Rule, RulePack, load_rule_pack
from downstream.excluded_sources import ExcludedSource, load_excluded_sources
from downstream.facts import ALL_FACT_SPECS, EU_FACT_SPECS, FACT_TABLES, SUPPLIED_FACTS
from downstream.roles import RECORD_ROLES, ROLE_OMITTED_FACTS

REPO = Path(__file__).resolve().parent.parent
REGISTER = REPO / "docs" / "facts-register.md"

H_APPLIES = "US-DHS-2026-01-APPLIES"
H_EXCLUDE = "US-DHS-2026-01-EXCLUDE"
H_REMOVE = "US-DHS-2026-01-REMOVE"
DHS_IDS = (H_APPLIES, H_EXCLUDE, H_REMOVE)
S_SYSTEMS = "US-NDAA-1532-APPLIES-SYSTEMS"
S_REMOVE = "US-NDAA-1532-REMOVE"
S_CONTRACTS = "US-NDAA-1532-APPLIES-CONTRACTS"
S_CONTRACTOR = "US-NDAA-1532-CONTRACTOR"
D_SYSTEMS = "US-DOW-FASCSA-APPLIES-SYSTEMS"
D_PROCUREMENT = "US-DOW-FASCSA-PROCUREMENT"
D_CONTRACTS = "US-DOW-FASCSA-APPLIES-CONTRACTS"
D_CONTRACTOR = "US-DOW-FASCSA-CONTRACTOR"
S1532_DOW_IDS = (
    S_SYSTEMS,
    S_REMOVE,
    S_CONTRACTS,
    S_CONTRACTOR,
    D_SYSTEMS,
    D_PROCUREMENT,
    D_CONTRACTS,
    D_CONTRACTOR,
)
ALL_IDS = (*DHS_IDS, *S1532_DOW_IDS)
EU_ID = "EU-AIA-GPAI-PARA60"
PACK_IDS = (*ALL_IDS, EU_ID)
DOW_IDS = (D_SYSTEMS, D_PROCUREMENT, D_CONTRACTS, D_CONTRACTOR)

# ---- Fact names -----------------------------------------------------------------------------

IS = "software.is_or_incorporates_ai_developed_by_"
DER = "software.incorporates_model_derived_from_model_developed_by_"
E1 = "software.incorporates_model_developed_or_provided_by_named_source"
E2 = "software.incorporates_model_derived_from_model_developed_or_provided_by_named_source"
E3 = "software.incorporates_model_developed_or_provided_by_control_affiliate_of_named_source"
E4 = (
    "software.incorporates_model_derived_from_model_developed_or_provided_by_control"
    "_affiliate_of_named_source"
)
A1 = "software.is_or_incorporates_listed_model_or_application"
A2 = "software.incorporates_model_derived_from_listed_model"

S1532_NARROW_READS = (
    f"c2a.{IS}named_source",
    f"c2b.{IS}named_source",
    f"c2b.{IS}entity_with_named_source_stake_equity",
    f"c2b.{IS}entity_funded_by_named_source",
    f"c2b.{IS}entity_supported_by_named_source",
)
S1532_BROAD_READS = (
    f"c2a.{IS}named_source",
    f"c2a.{DER}named_source",
    f"c2b.{IS}named_source",
    f"c2b.{IS}entity_owned_by_named_source",
    f"c2b.{IS}entity_with_named_source_stake_any_basis",
    f"c2b.{IS}entity_funded_by_named_source",
    f"c2b.{IS}entity_funded_through_chain",
    f"c2b.{IS}entity_supported_by_named_source",
    f"c2b.{IS}entity_supported_through_chain",
    f"c2b.{DER}named_source",
    f"c2b.{DER}entity_owned_by_named_source",
    f"c2b.{DER}entity_with_named_source_stake_any_basis",
    f"c2b.{DER}entity_funded_by_named_source",
    f"c2b.{DER}entity_funded_through_chain",
    f"c2b.{DER}entity_supported_by_named_source",
    f"c2b.{DER}entity_supported_through_chain",
)
DOW_NARROW_ARTICLE = (f"dow_named.{E1}", f"dow_listed.{E1}", f"dow_assets.{A1}")
DOW_BROAD_ARTICLE = (
    f"dow_named.{E1}",
    f"dow_named.{E2}",
    f"dow_named.{E3}",
    f"dow_named.{E4}",
    f"dow_listed.{E1}",
    f"dow_listed.{E2}",
    f"dow_assets.{A1}",
    f"dow_assets.{A2}",
)
DOW_SETTING = ("context.dow_system", "context.civilian_nss", "context.sci_system")
DHS_SETTING = ("context.civilian_agency_it_or_procurement", "context.nss_or_sci_system")
DHS_PROVIDED = (
    "dhs.software.provided_by_named_source",
    "dhs.software.provided_by_affiliate_of_named_source",
)
DHS_EXCLUDE_BROAD = (
    *DHS_PROVIDED,
    "dhs.software.developed_by_named_source",
    "dhs.software.developed_by_affiliate_of_named_source",
    "dhs.software.is_third_party_implementation_of_named_source_model",
    "context.used_to_provide_to_civilian_agencies",
)
DHS_REMOVE_NARROW = (
    *DHS_PROVIDED,
    "dhs.software.incorporates_named_source_model",
    "dhs.software.incorporates_model_derived_from_named_source_model",
    "dhs.software.incorporates_named_source_software",
)
DHS_REMOVE_BROAD = (
    *DHS_REMOVE_NARROW,
    "dhs.software.lineage_to_named_source_includes_distillation",
    "dhs.software.lineage_to_named_source_includes_training_on_outputs",
    "dhs.software.lineage_to_named_source_includes_tool_use",
    "dhs.software.lineage_to_named_source_includes_code_use",
    "dhs.software.lineage_to_named_source_includes_dataset_training",
)

# Rule id -> interpretation id (None for a single trigger) -> the leaves in order.
PINNED_READS: dict[str, dict[str | None, tuple[str, ...]]] = {
    H_APPLIES: {None: DHS_SETTING},
    H_EXCLUDE: {"narrow": DHS_PROVIDED, "broad": DHS_EXCLUDE_BROAD},
    H_REMOVE: {"narrow": DHS_REMOVE_NARROW, "broad": DHS_REMOVE_BROAD},
    S_SYSTEMS: {None: ("context.dod_system_or_device",)},
    S_CONTRACTS: {None: ("context.dod_contract_performance_use",)},
    S_REMOVE: {"narrow": S1532_NARROW_READS, "broad": S1532_BROAD_READS},
    S_CONTRACTOR: {"narrow": S1532_NARROW_READS, "broad": S1532_BROAD_READS},
    D_SYSTEMS: {None: DOW_SETTING},
    D_CONTRACTS: {None: ("context.federal_contract_performance",)},
    D_PROCUREMENT: {"narrow": DOW_NARROW_ARTICLE, "broad": DOW_BROAD_ARTICLE},
    D_CONTRACTOR: {"narrow": DOW_NARROW_ARTICLE + DOW_SETTING, "broad": DOW_BROAD_ARTICLE},
}

# Second part of the rule id -> regime.
REGIMES = {"DHS": "US-DHS", "NDAA": "US-NDAA-1532", "DOW": "US-DOW"}

# ---- Approved texts (the DS4c-1 brief, sections 3, 4, 6 and 7; the DS4c-2a brief, A to D) --

TITLES = {
    H_APPLIES: "DHS Exclusion and Removal Order #2026-01, Applies To: federal civilian executive"
    " branch agencies, other than their national security systems and compartmented information"
    " systems (setting)",
    H_EXCLUDE: "DHS Exclusion and Removal Order #2026-01, Required Action 1: exclusion from"
    " civilian agency procurements (products only)",
    H_REMOVE: "DHS Exclusion and Removal Order #2026-01, Required Action 2: removal from civilian"
    " agency information technology systems",
    S_SYSTEMS: "P.L. 119-60 s. 1532(a)(1): systems and devices of the Department of Defense"
    " (setting)",
    S_REMOVE: "P.L. 119-60 s. 1532(a)(1): exclusion and removal of covered artificial"
    " intelligence from the systems and devices of the Department of Defense",
    S_CONTRACTS: "P.L. 119-60 s. 1532(a)(3)(A): contractor use with respect to the performance"
    " of a Department of Defense contract (setting)",
    S_CONTRACTOR: "P.L. 119-60 s. 1532(a)(3)(A): prohibition on contractor use of covered"
    " artificial intelligence",
    D_SYSTEMS: "DoW FASCSA order (SAM.gov record): procurements for DoW systems and federal"
    " civilian national security systems, other than SCI systems (setting)",
    D_PROCUREMENT: "DoW FASCSA order (SAM.gov record): prohibition on procuring covered"
    " articles and on issuing contracts whose performance may involve their use",
    D_CONTRACTS: "DoW FASCSA order (SAM.gov record): provision or use in the performance of a"
    " federal contract (setting)",
    D_CONTRACTOR: "DoW FASCSA order (SAM.gov record): prohibition on contractors providing or"
    " using covered articles in the performance of a federal contract",
}

EFFECTS = {
    H_APPLIES: "WITHIN_APPLIES_TO",
    H_EXCLUDE: "EXCLUDE_FROM_CIVILIAN_PROCUREMENT",
    H_REMOVE: "REMOVE_FROM_CIVILIAN_IT",
    S_SYSTEMS: "WITHIN_DOD_SYSTEMS_OR_DEVICES",
    S_REMOVE: "EXCLUDE_AND_REMOVE_FROM_DOD_SYSTEMS_AND_DEVICES",
    S_CONTRACTS: "WITHIN_DOD_CONTRACT_PERFORMANCE",
    S_CONTRACTOR: "PROHIBIT_DOD_CONTRACTOR_USE",
    D_SYSTEMS: "WITHIN_PROCUREMENT_SCOPE",
    D_PROCUREMENT: "PROHIBIT_PROCUREMENT_OR_CONTRACT_ISSUANCE",
    D_CONTRACTS: "WITHIN_FEDERAL_CONTRACT_PERFORMANCE",
    D_CONTRACTOR: "PROHIBIT_CONTRACTOR_PROVISION_OR_USE",
}

BINDINGS = {
    H_APPLIES: None,
    H_EXCLUDE: H_APPLIES,
    H_REMOVE: H_APPLIES,
    S_SYSTEMS: None,
    S_REMOVE: S_SYSTEMS,
    S_CONTRACTS: None,
    S_CONTRACTOR: S_CONTRACTS,
    D_SYSTEMS: None,
    D_PROCUREMENT: D_SYSTEMS,
    D_CONTRACTS: None,
    D_CONTRACTOR: D_CONTRACTS,
}

S1532_NARROW = (
    "'Owned by' adds nothing to the 20 percent stake limb, and only an equity interest is a"
    " 'stake'. Funding or support falls within clause (B) only if recorded from the clause (B)"
    " named source to the developer, directly or through a named intermediary. A derived model"
    " is artificial intelligence developed only by the party that derived it, not by the"
    " developer of the original model."
)
S1532_BROAD = (
    "'Owned by' covers any ownership interest that the clause (B) named source holds directly"
    " in the developer, and an interest on any recorded basis (equity, voting or unknown) is a"
    " 'stake'. A chain of separately recorded funding or support relationships from the clause"
    " (B) named source to the developer is also funding or support by that source. A product"
    " that incorporates a derived model also contains artificial intelligence developed by the"
    " developer of the original model."
)
PROCUREMENT_NARROW = (
    "The rule covers both the procurement of covered articles and the issuance of contracts"
    " whose performance may involve their use. The record's 'and variants' refers only to"
    " variants that the named source developed or provided. An unlisted entity is within the"
    " definition only if recorded, with evidence, as a subordinate, subsidiary or affiliated"
    " entity."
)
PROCUREMENT_BROAD = (
    "The rule covers both the procurement of covered articles and the issuance of contracts"
    " whose performance may involve their use. The record's 'and variants' also covers a model"
    " that another party derived from a listed model or from a model the named source developed"
    " or provided. An unlisted entity linked to the named source by a chain of control is also"
    " within the definition."
)
CONTRACTOR_NARROW = (
    "The record's 'and variants' refers only to variants that the named source developed or"
    " provided. An unlisted entity is within the definition only if recorded, with evidence, as"
    " a subordinate, subsidiary or affiliated entity. The contractor prohibition reaches only"
    " contracts for procurements to which the order applies (DoW systems and federal civilian"
    " national security systems, other than SCI systems)."
)
CONTRACTOR_BROAD = (
    "The record's 'and variants' also covers a model that another party derived from a listed"
    " model or from a model the named source developed or provided. An unlisted entity linked"
    " to the named source by a chain of control is also within the definition. The contractor"
    " prohibition reaches the performance of any federal contract."
)
EXCLUDE_NARROW = (
    "'Their products' are products that the named source or an affiliate provides. Footnote 13"
    " does not extend the exclusion to third-party implementations of the named source."
)
EXCLUDE_BROAD = (
    "'Their products' are also products that the named source or an affiliate developed."
    " Footnote 13 extends the exclusion to a third-party implementation of a model that the named"
    " source developed, or of a model derived from one, if the implementation is used to provide"
    " products and services to civilian agencies."
)
REMOVE_PROVIDED = (
    "Products 'provided by' the named source or an affiliate include software that incorporates"
    " other software that the named source provided or developed."
)
REMOVE_NARROW = (
    f"{REMOVE_PROVIDED} A third-party product is 'developed using' implementations of the named"
    " source only if it incorporates a model the named source developed, or a model derived from"
    " one."
)
REMOVE_BROAD = (
    f"{REMOVE_PROVIDED} A third-party product is 'developed using' implementations of the named"
    " source if it incorporates a model the named source developed, or a model derived from one."
    " It is also so developed if its recorded lineage leads to a model, dataset or software that"
    " the named source developed, through distillation, training on outputs, training on a"
    " dataset, use of code or use of a development tool."
)
SUMMARIES = {
    H_EXCLUDE: {"narrow": EXCLUDE_NARROW, "broad": EXCLUDE_BROAD},
    H_REMOVE: {"narrow": REMOVE_NARROW, "broad": REMOVE_BROAD},
    S_REMOVE: {"narrow": S1532_NARROW, "broad": S1532_BROAD},
    S_CONTRACTOR: {"narrow": S1532_NARROW, "broad": S1532_BROAD},
    D_PROCUREMENT: {"narrow": PROCUREMENT_NARROW, "broad": PROCUREMENT_BROAD},
    D_CONTRACTOR: {"narrow": CONTRACTOR_NARROW, "broad": CONTRACTOR_BROAD},
}

FLAG_TEXTS = {
    "secure_vs_sensitive": (
        "The order's Applies To line covers Federal Civilian Executive Branch Agencies \"except for"
        ' their national security systems and secure compartmented information systems". Footnote'
        " 8, which describes the exclusion and removal authority of the Secretary of Defense and"
        ' the Director of National Intelligence, refers instead to "sensitive compartmented'
        ' information systems". v0 relies on the recorded statement of whether the system is a'
        " national security system or a compartmented information system, and expresses no view"
        " on whether the two phrases describe the same systems."
    ),
    "ict_definition": (
        "Footnotes 11 and 14, which the order attaches to the removal limb of its Scope paragraph"
        " and to Required Action 2, state that orders issued by the Secretary of Homeland Security"
        ' would apply to civilian "information and communications technology" as defined by 41'
        " U.S.C. § 1321(5). v0 does not assess, and expresses no view on, whether the software"
        " falls within that definition."
    ),
    "bundled_interpretations": (
        "Required Action 1 directs the exclusion of [the named source], its affiliated entities"
        ' "and their products" from civilian agency procurements, and footnote 13 adds "To include'
        ' third party implementations" of [the named source] "used to provide products and'
        ' services to civilian agencies". The order does not state whether "their products" covers'
        " products that [the named source] or an affiliate developed but did not provide, or what"
        ' footnote 13 adds to the exclusion. Under the narrow interpretation, v0 treats "their'
        ' products" as products that [the named source] or an affiliate provides, and gives'
        " footnote 13 no separate effect. Under the broad interpretation, v0 also treats products"
        " that [the named source] or an affiliate developed, and third-party implementations so"
        " used, as within the exclusion. Each interpretation takes the same position on both"
        ' questions. v0 expresses no view on what "their products" covers or on whether footnote'
        " 13 extends the exclusion."
    ),
    "entity_limb": (
        "Required Action 1 directs the exclusion of [the named source] and its affiliated entities"
        " themselves, as well as their products, from civilian agency procurements. v0 assesses"
        " software only, does not assess the exclusion of entities, and expresses no view on"
        " whether the exclusion applies to a given entity."
    ),
    "anchor_name": (
        "The Federal Register notice, the order's body and footnotes 9 and 12 print the name of"
        " [the named source] in three different forms. Footnotes 9 and 12 define an affiliate by"
        " reference to the form they print. v0 treats an entity matched on any of these forms as"
        " the named source, and expresses no view on which form identifies the entity to which the"
        " affiliate definition refers."
    ),
    "exceptions": (
        "The order's Exceptions section permits an executive agency to request an exception from"
        ' the DHS issuing official, "such as asking that the order not apply to the agency,'
        ' certain actions, or for a delay in compliance", in writing within 60 days of the'
        " order's issuance. v0's results take no account of any exception, including a delay in"
        " compliance. v0 does not assess, and expresses no view on, whether an exception has been"
        " or could be granted."
    ),
    "developed_using": (
        'Required Action 2 directs the removal of third-party products and services "developed'
        ' using" implementations of [the named source], and the order defines neither "developed'
        ' using" nor "implementations". Under the narrow interpretation, v0 treats a product as so'
        " developed only if it incorporates a model that [the named source] developed, or a model"
        " derived from one. Under the broad interpretation, v0 also treats a product as so"
        " developed if its recorded lineage leads to a model, dataset or software that [the named"
        " source] developed, through distillation, training on outputs, training on a dataset, use"
        ' of code or use of a development tool. v0 expresses no view on what "developed using"'
        " implementations of [the named source] covers."
    ),
    "scope_limb_wording": (
        'The removal limb of the order\'s Scope paragraph omits the word "affiliated" that the'
        " exclusion limb and Required Action 2 use to describe the entities whose products are"
        " covered. Footnotes 9 and 12, which the order attaches to the exclusion limb and to"
        ' Required Action 1, define "affiliated entity" and "affiliate". v0 treats the removal'
        " rule as covering products provided by an affiliate, as Required Action 2's wording does,"
        " and applies the definition in footnotes 9 and 12 to it. This is an interpretation, not a"
        " conclusion."
    ),
    "clause_a_entity": (
        'Section 1532(c)(2)(A) covers artificial intelligence "developed by" [the named source]'
        " and prints no legal name for [the named source]. Clause (A) refers to no entity other"
        ' than [the named source]; clause (B) extends to an entity "owned by, funded by, or'
        ' supported by" the source it names. v0 treats artificial intelligence as within clause'
        " (A) only if its recorded developer is an entity matched to the record of [the named"
        " source]. v0 expresses no view on which entity clause (A) denotes, or on whether it"
        " reaches an entity that [the named source] owns, controls, funds or supports."
    ),
    "ai_definition_convention": (
        'Section 1532(c)(1) defines "artificial intelligence" by reference to 15 U.S.C. 9401'
        " and section 238(g) of the John S. McCain National Defense Authorization Act for Fiscal"
        " Year 2019. v0 treats a model as artificial intelligence, and software as artificial"
        " intelligence if it incorporates a model. v0 does not assess whether a given model or"
        " product meets the definition. This is a modelling convention, not a conclusion."
    ),
    "successor_ai": (
        'Section 1532(c)(2) does not define "successor artificial intelligence". v0 treats'
        ' "developed by" as qualifying both "any artificial intelligence" and "successor'
        ' artificial intelligence". On that basis, successor artificial intelligence is covered'
        " only if a source that section 1532(c)(2) names, or an entity described in clause (B),"
        " developed it, and the term has no separate effect. This is an interpretation, not a"
        " conclusion."
    ),
    "developed_by_not_using": (
        'Section 1532(c)(2) encompasses artificial intelligence "developed by" a source that it'
        " names, or by an entity described in clause (B), and does not refer to artificial"
        " intelligence developed using the models, outputs, code, tools or datasets of that"
        " source or entity. v0 therefore does not treat a model so developed by another party as"
        " developed by that source or entity. This is an interpretation, not a conclusion."
    ),
    "discretionary_limb": (
        "Section 1532(a)(2) requires the Secretary of Defense to consider issuing guidance to"
        ' exclude and remove artificial intelligence developed by a "covered artificial'
        ' intelligence company" that the Secretary determines poses a risk to national security.'
        " Section 1532(a)(3)(B) bars contractor use of that artificial intelligence only if the"
        " Secretary issues that guidance. A search of public sources on 1 December 2026 found no"
        " guidance under section 1532(a)(2). v0 does not assess this limb and expresses no view"
        " on whether it applies."
    ),
    "s1532_waiver": (
        "Section 1532(b) permits the Secretary of Defense to waive a prohibition under"
        " subsection (a) on a case-by-case basis if the Secretary determines that the waiver is"
        " necessary for one of four stated purposes, and requires the Secretary to take steps to"
        " mitigate the resulting risks. v0 does not assess, and expresses no view on, whether the"
        " Secretary has granted or could grant a waiver."
    ),
    "removal_direction": (
        'Section 1532(a)(1) directs the Secretary of Defense to "require the exclusion and'
        " removal of covered artificial intelligence from the systems and devices of the"
        ' Department of Defense". v0 treats covered artificial intelligence in a system or device'
        " of the Department as within that requirement and expresses no view on how the"
        " requirement is implemented."
    ),
    "contract_performance_use": (
        "Section 1532(a)(3)(A) bars a contractor, during its period of performance under a"
        " contract with the Department of Defense, from using covered artificial intelligence"
        ' "with respect to the performance of a contract with the Department", and does not'
        ' define "with respect to". v0 relies on the recorded statement that the product is so'
        " used and expresses no view on whether a given use falls within the provision."
    ),
    "implement": (
        'The record covers applications or services that "implement" one or more artificial'
        " intelligence models developed or provided by [the named source], and does not define"
        ' "implement". v0 treats software as implementing a model if the software incorporates'
        " that model, directly or through other incorporated software at any level. This is an"
        " interpretation, not a conclusion."
    ),
    "distillation_not_variant": (
        'The record lists covered models "and variants" but does not define "variants". v0 does'
        " not treat a model that another party developed through distillation, training on"
        " outputs, or use of the named source's code, tools or datasets as a variant of a listed"
        " model. v0 treats a model that the named source itself developed by distillation as"
        " developed by the named source. This is an interpretation, not a conclusion."
    ),
    "defined_term_affiliates": (
        'The record defines the named source to include its "subordinate, subsidiary, or'
        ' affiliated offices or entities", including those it lists. v0 treats a listed entity'
        " as within that definition and reports whether each fact rests on the named source or"
        " on a listed entity."
    ),
    "unlisted_affiliates": (
        "The record's list of affiliated entities is non-exhaustive and states no test for a"
        ' "subordinate, subsidiary, or affiliated" entity. Under both interpretations, v0 treats'
        " an unlisted entity as within the definition if it is recorded, with evidence, as a"
        " subordinate, subsidiary or affiliated entity. Under the broad interpretation, v0 also"
        " treats an entity linked to the named source by a chain of control as within it. v0"
        " expresses no view on whether a link by control alone brings an entity within the"
        " definition."
    ),
    "may_involve_use": (
        'The record states that the order prohibits procurement of covered articles "or the'
        ' issuance of contracts whose performance may involve the use of covered articles", and'
        ' does not define "may involve". v0 relies on the recorded statement that the'
        " procurement is for a system of a class to which the order applies, and does not test"
        " separately whether a contract's performance may involve the use of the software. v0"
        " expresses no view on whether a given contract falls within that limb."
    ),
    "contractor_scope": (
        'The record states that the order "applies to executive agency procurements for" two'
        ' classes of systems, and separately that it "prohibits prime contractors and'
        " subcontractors at any tier from providing or using in the performance of a federal"
        ' contract any covered articles". The record does not state whether the contractor'
        " prohibition is limited to contracts for those procurements. Under the narrow"
        " interpretation, v0 treats only contracts for those procurements as within the"
        " prohibition; under the broad interpretation, it treats the performance of any federal"
        " contract as within it. v0 expresses no view on the scope of the contractor"
        " prohibition."
    ),
    "record_not_order": (
        "The text applied is the Additional Comments field of the SAM.gov exclusion record, not"
        " the signed order; the record gives no title, date or number for the order. The record"
        ' names the issuing official as the "Under Secretary of War for Acquisition and'
        ' Sustainment", lists the excluding agency as "DEPT OF DEFENSE", and cites the authority'
        ' as "41 U.S.C. section 1323(c)(S)(A)(ii)". v0 applies the record\'s text as printed and'
        " expresses no view on whether it reproduces the signed order."
    ),
    "termination_1328": (
        '41 U.S.C. § 1328 provides that the subchapter containing § 1323 "shall terminate on'
        ' December 31, 2033", and does not state the effect of that termination on orders issued'
        " under § 1323. v0 sets no end date and expresses no view on that effect."
    ),
}

# Flag ids per rule, in the brief's table row order (section 5).
S1532_FLAGS = (
    "clause_a_entity",
    "ai_definition_convention",
    "successor_ai",
    "developed_by_not_using",
    "discretionary_limb",
    "s1532_waiver",
)
DOW_TAIL = ("record_not_order", "termination_1328")
DOW_ARTICLE_FLAGS = (
    "implement",
    "distillation_not_variant",
    "defined_term_affiliates",
    "unlisted_affiliates",
)
DHS_TAIL = ("anchor_name", "exceptions", "termination_1328")
FLAG_IDS = {
    H_APPLIES: ("termination_1328",),
    H_EXCLUDE: ("secure_vs_sensitive", "bundled_interpretations", "entity_limb", *DHS_TAIL),
    H_REMOVE: (
        "secure_vs_sensitive",
        "ict_definition",
        "scope_limb_wording",
        "developed_using",
        *DHS_TAIL,
    ),
    S_SYSTEMS: (),
    S_REMOVE: (*S1532_FLAGS, "removal_direction"),
    S_CONTRACTS: (),
    S_CONTRACTOR: (*S1532_FLAGS, "contract_performance_use"),
    D_SYSTEMS: DOW_TAIL,
    D_PROCUREMENT: (*DOW_ARTICLE_FLAGS, "may_involve_use", *DOW_TAIL),
    D_CONTRACTS: DOW_TAIL,
    D_CONTRACTOR: (*DOW_ARTICLE_FLAGS, "contractor_scope", *DOW_TAIL),
}

DHS_BASIS = (
    'The order prints an Original Release Date of "July 24, 2026" and no date of issuance,'
    ' signature or end. It states that Required Actions 1 and 2 take effect "immediately after"'
    " its issuance. v0 applies the rules from 24 July 2026 on the interpretation that the order"
    " was issued on its Original Release Date, which is not a conclusion. v0 treats the order's"
    " Federal Register date, 20 October 2026, as its publication date, and sets no end date."
)
S1532_BASIS = (
    'Section 1532(a)(1) and (a)(3)(A) set a deadline of "not later than 30 days after the date'
    ' of the enactment of this Act"; that deadline is 17 January 2026 given that P.L. 119-60 was'
    " enacted on 18 December 2025. v0 applies the rules from 17 January 2026 and does not assess"
    " whether they took effect earlier. Section 1532 sets no end date, and v0 sets none."
)
DOW_BASIS = (
    'The record gives no date for the order; its Active Date field reads "Sep 8, 2026", its'
    ' Create Date field reads "Oct 16, 2026", and its Termination Date field reads "Indefinite".'
    " v0 applies the rules from 8 September 2026 on the interpretation that the order took"
    " effect on the Active Date, which is not a conclusion. v0 treats the Create Date, 16"
    " October 2026, as the date the record's text became public, and sets no end date."
)

FR_URL = "https://www.govinfo.gov/content/pkg/FR-2026-10-20/pdf/2026-21447.pdf"
PL_URL = "https://www.congress.gov/119/plaws/publ60/PLAW-119publ60.pdf"
SAM_URL = "https://sam.gov/exclusion/7933c63b-b9ff-41d3-b0a6-6ca982e43c14/view"
A1_HEADING = "P.L. 119-60 s. 1532(a)(1)"
A3A_HEADING = "P.L. 119-60 s. 1532(a)(3)(A)"
DOW_HEADING = "DoW FASCSA record (SAM.gov), Additional Comments (record text)"
# The raw house-style hash of the Additional Comments entry recorded in D93.
DOW_D93_HASH = "sha256:02bd7a6c606f5069541da82d754cf303482dcd23df8c60ae8255a50ff0792427"

S1532_A1 = ("P.L. 119-60 s. 1532(a)(1), 139 Stat. 1157", "pl-119-60", PL_URL, A1_HEADING)
S1532_A3A = ("P.L. 119-60 s. 1532(a)(3)(A), 139 Stat. 1157", "pl-119-60", PL_URL, A3A_HEADING)
DOW_CITATION = (
    "SAM.gov exclusion record (DoW FASCSA order), Additional Comments",
    "sam-dow-exclusion-2026-11-27",
    SAM_URL,
    DOW_HEADING,
)
DHS_ORDER = "DHS Exclusion and Removal Order #2026-01"
CITATIONS = {
    H_APPLIES: (
        f"{DHS_ORDER}, Applies To (91 FR 66347)",
        "fr-2026-21447",
        FR_URL,
        "Order, Applies To",
    ),
    H_EXCLUDE: (
        f"{DHS_ORDER}, Required Action 1 (91 FR 66349)",
        "fr-2026-21447",
        FR_URL,
        "Order, Required Actions 1-2",
    ),
    H_REMOVE: (
        f"{DHS_ORDER}, Required Action 2 (91 FR 66349)",
        "fr-2026-21447",
        FR_URL,
        "Order, Required Actions 1-2",
    ),
    S_SYSTEMS: S1532_A1,
    S_REMOVE: S1532_A1,
    S_CONTRACTS: S1532_A3A,
    S_CONTRACTOR: S1532_A3A,
    **dict.fromkeys(DOW_IDS, DOW_CITATION),
}


# ---- Helpers ---------------------------------------------------------------------------------


def load_pack() -> RulePack:
    """The rule pack in rules/, checked against sources/, as of RULES_TODAY."""
    return load_rule_pack(REPO / "rules", REPO / "sources", RULES_TODAY)


def rules_by_id() -> dict[str, Rule]:
    """The pack's rules by id."""
    return {rule.id: rule for rule in load_pack().rules}


def real_records() -> list[ExcludedSource]:
    """The real excluded-source records."""
    return list(
        load_excluded_sources(
            REPO / "data" / "excluded-sources", REPO / "sources", RECORDS_TODAY
        ).records
    )


def leaves(expr: AllExpr | AnyExpr | NotExpr | FactExpr) -> list[FactExpr]:
    """Every leaf of the expression, in order."""
    if isinstance(expr, FactExpr):
        return [expr]
    if isinstance(expr, NotExpr):
        return leaves(expr.not_)
    children = expr.all if isinstance(expr, AllExpr) else expr.any
    return [leaf for child in children for leaf in leaves(child)]


def reads(rule: Rule) -> dict[str | None, tuple[str, ...]]:
    """Interpretation id (None for a single trigger) -> the facts its leaves read, in order."""
    if rule.trigger is not None:
        return {None: tuple(leaf.fact for leaf in leaves(rule.trigger))}
    return {
        item.id: tuple(leaf.fact for leaf in leaves(item.trigger))
        for item in rule.interpretations or ()
    }


def all_reads(pack: RulePack) -> set[tuple[str, str]]:
    """(rule id, fact) for every fact any rule reads."""
    return {
        (rule.id, fact) for rule in pack.rules for facts in reads(rule).values() for fact in facts
    }


def role_regimes() -> dict[str, str]:
    """Role -> the regime of its real record (from RECORD_ROLES and the records)."""
    return {RECORD_ROLES[record.id]: record.regime for record in real_records()}


def unprefixed(fact: str) -> str:
    """fact without a leading role prefix, if it has one."""
    head, _, rest = fact.partition(".")
    return rest if head in RECORD_ROLES.values() else fact


def register_rows() -> set[str]:
    """Every backticked first-column fact string in any table of the register."""
    text = REGISTER.read_text(encoding="utf-8")
    return set(re.findall(r"^\| `([a-z][a-z0-9_.]*)` \|", text, flags=re.MULTILINE))


# ---- The pack --------------------------------------------------------------------------------


def test_pack_loads_twelve_rules_with_dow_warnings_only() -> None:
    """Exactly the twelve rule ids; the only warnings are NOT_VERIFIED for the DoW rules."""
    pack = load_pack()
    assert sorted(rule.id for rule in pack.rules) == sorted(PACK_IDS)
    assert sorted((w.rule_id, w.code) for w in pack.warnings) == sorted(
        (rule_id, "NOT_VERIFIED") for rule_id in DOW_IDS
    )


def test_every_effective_basis_ends_in_full_stop() -> None:
    """Every rule has an effective-date basis ending in a full stop, so the memo's date line
    prints it as it is (DS6b, W8)."""
    pack = load_pack()
    assert [r.id for r in pack.rules if not (r.effective.basis or "").endswith(".")] == []


def test_every_read_fact_is_specified_and_registered() -> None:
    """D88, extended: each fact a rule reads, any role prefix removed, is in ALL_FACT_SPECS
    and is a row of the facts register."""
    facts = {unprefixed(fact) for _, fact in all_reads(load_pack())}
    assert facts
    assert sorted(facts - {spec.fact for spec in ALL_FACT_SPECS}) == []
    assert sorted(facts - register_rows()) == []


def test_reads_are_supplied_or_prefixed_by_a_role_of_the_rules_regime() -> None:
    """Each fact a rule reads is a supplied context fact or '<role>.<fact>' with a role of
    the rule's own regime (DS4c-2a). One exception: a rule of regime EU-AIA may read
    'model.' facts (DS5b-rule)."""
    regimes = role_regimes()
    rules = rules_by_id()
    problems = []
    for rule_id, fact in sorted(all_reads(load_pack())):
        if fact in SUPPLIED_FACTS:
            continue
        if rules[rule_id].regime == "EU-AIA" and fact.startswith("model."):
            continue
        role = fact.partition(".")[0]
        if regimes.get(role) != rules[rule_id].regime:
            problems.append((rule_id, fact))
    assert problems == []


def test_no_rule_outside_eu_aia_reads_a_model_fact() -> None:
    """Only a rule of regime EU-AIA reads 'model.' facts."""
    rules = rules_by_id()
    readers = {rule_id for rule_id, fact in all_reads(load_pack()) if fact.startswith("model.")}
    assert readers == {EU_ID}
    assert {rules[rule_id].regime for rule_id in readers} == {"EU-AIA"}


def test_eu_rule_reads_only_model_facts() -> None:
    """The EU-AIA rule reads 'model.' facts and nothing else."""
    read = {fact for rule_id, fact in all_reads(load_pack()) if rule_id == EU_ID}
    assert read
    assert {fact for fact in read if not fact.startswith("model.")} == set()


def test_eu_mapping_emits_what_the_rule_reads() -> None:
    """The model facts the EU mapping emits (EU_FACT_SPECS) equal those the rule reads."""
    read = {fact for rule_id, fact in all_reads(load_pack()) if rule_id == EU_ID}
    assert {spec.fact for spec in EU_FACT_SPECS} == read


def test_role_regimes_are_derived_not_typed() -> None:
    """Every role has a real record, and the two s. 1532 and three DoW roles land in the
    regimes of the rules that read them."""
    regimes = role_regimes()
    assert set(regimes) == set(RECORD_ROLES.values())
    assert {regimes["c2a"], regimes["c2b"]} == {"US-NDAA-1532"}
    assert {regimes["dow_named"], regimes["dow_listed"], regimes["dow_assets"]} == {"US-DOW"}


@pytest.mark.parametrize("role", ["dhs", "c2a", "c2b", "dow_named", "dow_listed", "dow_assets"])
def test_emitted_equals_read(role: str) -> None:
    """The '<role>.<fact>' a run emits (its table, minus supplied and omitted facts) equal
    the '<role>.<fact>' the rules read."""
    record = next(r for r in real_records() if RECORD_ROLES[r.id] == role)
    omitted = ROLE_OMITTED_FACTS.get(role, frozenset())
    emitted = {
        f"{role}.{spec.fact}"
        for spec in FACT_TABLES[(record.regime, record.listed_kind)]
        if spec.fact not in SUPPLIED_FACTS and spec.fact not in omitted
    }
    read = {fact for _, fact in all_reads(load_pack()) if fact.startswith(f"{role}.")}
    assert sorted(emitted - read) == []
    assert sorted(read - emitted) == []


def test_only_operative_rules_are_top_level() -> None:
    """assess_subject reports the two DHS operative rules and the four new operative rules,
    never a binding rule."""
    result = assess_subject("sw", "software", load_pack(), {}, as_of=RULES_TODAY)
    reported = sorted(r.rule_id for regime in result.regimes for r in regime.rules)
    assert reported == sorted(
        ("US-DHS-2026-01-EXCLUDE", "US-DHS-2026-01-REMOVE", S_REMOVE, S_CONTRACTOR)
        + (D_PROCUREMENT, D_CONTRACTOR)
    )


# ---- The eleven rules, field by field --------------------------------------------------------


@pytest.mark.parametrize("rule_id", list(PINNED_READS))
def test_pinned_reads(rule_id: str) -> None:
    """The exact facts each trigger or interpretation reads, in order (brief section 2)."""
    assert reads(rules_by_id()[rule_id]) == PINNED_READS[rule_id]


def test_dow_listed_never_reads_control_affiliate_facts() -> None:
    """dow_listed reads E1 and E2 only; c2a reads only its two 'developed by' facts."""
    read = {fact for _, fact in all_reads(load_pack())}
    assert {f for f in read if f.startswith("dow_listed.")} == {
        f"dow_listed.{E1}",
        f"dow_listed.{E2}",
    }
    assert {f for f in read if f.startswith("c2a.")} == {
        f"c2a.{IS}named_source",
        f"c2a.{DER}named_source",
    }


def test_dow_applies_systems_trigger_shape() -> None:
    """all [any [dow_system, civilian_nss], not sci_system]: sci_system is read once."""
    trigger = rules_by_id()[D_SYSTEMS].trigger
    assert isinstance(trigger, AllExpr)
    first, second = trigger.all
    assert isinstance(first, AnyExpr)
    assert [leaf.fact for leaf in leaves(first)] == ["context.dow_system", "context.civilian_nss"]
    assert isinstance(second, NotExpr)
    assert second.not_ == FactExpr(fact="context.sci_system")


def test_dow_contractor_narrow_shape() -> None:
    """CONTRACTOR narrow: all [any [three article facts], any [dow_system, civilian_nss],
    not sci_system]; broad is the PROCUREMENT broad list alone."""
    rules = rules_by_id()
    contractor = {i.id: i.trigger for i in rules[D_CONTRACTOR].interpretations or ()}
    procurement = {i.id: i.trigger for i in rules[D_PROCUREMENT].interpretations or ()}
    narrow = contractor["narrow"]
    assert isinstance(narrow, AllExpr)
    article, setting, sci = narrow.all
    assert article == procurement["narrow"]
    assert setting == rules[D_SYSTEMS].trigger.all[0]  # type: ignore[union-attr]
    assert sci == rules[D_SYSTEMS].trigger.all[1]  # type: ignore[union-attr]
    assert contractor["broad"] == procurement["broad"]


@pytest.mark.parametrize("rule_id", ALL_IDS)
def test_common_fields(rule_id: str) -> None:
    """version, regime, law_status, applies_to, unless, clock; no min_grade on any leaf."""
    rule = rules_by_id()[rule_id]
    assert rule.version == ("2.0.0" if rule_id in DHS_IDS else "1.0.0")
    assert rule.regime == REGIMES[rule_id.split("-")[1]]
    assert rule.law_status == "in_force"
    assert rule.applies_to == "software"
    assert rule.unless == ()
    assert rule.clock is None
    triggers = [rule.trigger] if rule.trigger else [i.trigger for i in rule.interpretations or ()]
    assert all(leaf.min_grade is None for t in triggers for leaf in leaves(t))


@pytest.mark.parametrize("rule_id", ALL_IDS)
def test_title_effect_binding(rule_id: str) -> None:
    """Title (exact), effect and binding."""
    rule = rules_by_id()[rule_id]
    assert rule.title == TITLES[rule_id]
    assert rule.effect == EFFECTS[rule_id]
    assert rule.binding == BINDINGS[rule_id]


@pytest.mark.parametrize("rule_id", ALL_IDS)
def test_interpretations_and_summaries(rule_id: str) -> None:
    """Binding rules have a single trigger; operative rules narrow then broad, summaries exact."""
    rule = rules_by_id()[rule_id]
    if rule_id not in SUMMARIES:
        assert rule.interpretations is None
        return
    assert [(i.id, i.summary) for i in rule.interpretations or ()] == list(
        SUMMARIES[rule_id].items()
    )


@pytest.mark.parametrize("rule_id", ALL_IDS)
def test_counsel_flags(rule_id: str) -> None:
    """Flag ids in the brief's row order, and every text character for character."""
    rule = rules_by_id()[rule_id]
    assert tuple(flag.id for flag in rule.counsel_flags) == FLAG_IDS[rule_id]
    for flag in rule.counsel_flags:
        assert flag.text == FLAG_TEXTS[flag.id], (rule_id, flag.id)


def test_flag_texts_use_straight_quotes_and_the_literal_slot() -> None:
    """No curly quotes in any flag text; '[the named source]' is literal text."""
    for text in FLAG_TEXTS.values():
        assert not set(text) & set("‘’“”")
    assert "[the named source]" in FLAG_TEXTS["clause_a_entity"]


@pytest.mark.parametrize("rule_id", ALL_IDS)
def test_effective(rule_id: str) -> None:
    """Dates and basis; each binding rule has its operative rule's dates (D11)."""
    effective = rules_by_id()[rule_id].effective
    if rule_id.startswith("US-DHS"):
        expected = (date(2026, 7, 24), None, date(2026, 10, 20), DHS_BASIS)
    elif rule_id.startswith("US-NDAA"):
        expected = (date(2026, 1, 17), None, date(2025, 12, 18), S1532_BASIS)
    else:
        expected = (date(2026, 9, 8), None, date(2026, 10, 16), DOW_BASIS)
    assert (effective.from_, effective.to, effective.published, effective.basis) == expected


@pytest.mark.parametrize("rule_id", PACK_IDS)
def test_verification(rule_id: str) -> None:
    """DHS, s. 1532 and EU verified, DoW secondary; by AM; last_verified is the DHS date for
    the DHS rules, the EU date for the EU rule and the DS4c-1 date for the s. 1532 and DoW
    rules."""
    verification = rules_by_id()[rule_id].verification
    status = "secondary" if rule_id.startswith("US-DOW") else "verified"
    assert (verification.status, verification.verified_by) == (status, "AM")
    if rule_id in DHS_IDS:
        expected = DHS_RULES_VERIFIED
    elif rule_id == EU_ID:
        expected = EU_RULES_VERIFIED
    else:
        expected = S1532_DOW_RULES_VERIFIED
    assert verification.last_verified == expected


@pytest.mark.parametrize("rule_id", ALL_IDS)
def test_citation(rule_id: str) -> None:
    """primary, source_id, source_url and extract_heading; the hash recomputes from the
    extract (D87)."""
    citation = rules_by_id()[rule_id].citation
    found = (citation.primary, citation.source_id, citation.source_url, citation.extract_heading)
    assert found == CITATIONS[rule_id]
    assert citation.pinpoint_quote_hash == quote_hash(CITATIONS[rule_id][3])


def test_dow_hash_equals_d93() -> None:
    """The DoW rules' hash is the raw house-style hash recorded in D93."""
    rules = rules_by_id()
    assert {rules[i].citation.pinpoint_quote_hash for i in DOW_IDS} == {DOW_D93_HASH}
