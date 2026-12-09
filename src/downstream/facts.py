"""Graph-to-facts mapping (DS3b, D75-D83).

derive_facts turns a graph, a match file, one excluded-source record and a loaded setting
into the evaluator's facts for one software subject, with a derivation record for each
fact and a list of unassessed paths. It decides no legal outcome; rules do (DS3c).

The fact-spec tables are data only: each entry names a fact, one of ten pattern types
with its parameters, a memo label and the fact-level counsel flags. FACT_SPECS is the DHS
table; S1532_FACT_SPECS is the P.L. 119-60 s. 1532 table (DS4b-mapping-1, D123);
DOW_ENTITY_FACT_SPECS and DOW_ASSET_FACT_SPECS are the DoW tables (DS4b-mapping-2).
derive_facts picks the table by the record's regime and listed_kind (FACT_TABLES).
EU_FACT_SPECS is the EU table (DS5b-rule). It is in ALL_FACT_SPECS but not in FACT_TABLES,
because the EU regime has no excluded-source record: downstream.eu_facts derives it, and
derive_facts refuses its three pattern types (ModelSupplied, ComputeComparison,
DeveloperDistinct).

Fail closed (D33, D76): a derived fact is TRUE when a qualifying path exists, graded at
the weakest link of the strongest path (the match counts as the last link). It is FALSE
only when no path exists and the completeness evidence for its pattern (attestations and
the record's screening) is present, graded at the weakest piece used. Otherwise UNKNOWN.
A legal gap (D126) or a fact gap also makes a fact UNKNOWN, never FALSE. Each fact gap is a
code with named slots (FactGap, DS6c2); downstream.labels holds the approved label of each code.

Pure: no I/O, no clock, and inputs are never changed. This module names no source.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated, Any, Final, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

from core.evaluator import GRADE_RANK, Fact, TriValue
from core.graph import (
    LINEAGE_SCOPE_KINDS,
    Attestation,
    Edge,
    EvidenceGrade,
    Graph,
    OwnsEdge,
)
from core.rules import CounselFlag
from downstream.excluded_sources import (
    AssetBasis,
    AssetMatch,
    ExcludedSource,
    Match,
    MatchBasisName,
    MatchFile,
    Screening,
)
from downstream.settings import LoadedSetting

Party = Literal["provided_by", "developed_by"]

_SUBJECT_KIND: Final[str] = "software"
_PARTY_SCOPE: Final[Mapping[str, str]] = {"provided_by": "providers", "developed_by": "developers"}
_PRINTED_NAME: Final[str] = "printed_name"
_ASSET_SCREENING_BASES: Final[frozenset[str]] = frozenset({"declared_name", "published_hash"})
MAX_UNASSESSED_PATHS: Final[int] = 20


class FactsError(Exception):
    """Raised when facts cannot be derived as asked. problems lists every reason."""

    def __init__(self, problems: Iterable[str]) -> None:
        self.problems: tuple[str, ...] = tuple(problems)
        super().__init__("\n".join(self.problems))


class _Frozen(BaseModel):
    """Base for every model here: unknown fields are rejected, instances are immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)


# ---- Pattern types (data only) ---------------------------------------------------------


class Segment(_Frozen):
    """One step of a lineage walk: a set of edge kinds, taken min_count or more times."""

    kinds: frozenset[str]
    min_count: Literal[0, 1]


class DirectParty(_Frozen):
    """TRUE if the subject has a party edge (provided_by or developed_by) to a named source."""

    type: Literal["direct_party"] = "direct_party"
    party: Party


class AffiliateParty(_Frozen):
    """TRUE if an entity the subject's party edges reach is linked to a named source by
    chains of controls edges (either way, or through a common controller)."""

    type: Literal["affiliate_party"] = "affiliate_party"
    party: Party


class LineageWalk(_Frozen):
    """TRUE if ordered segments lead from the subject to an end node, then an end edge
    (one of end_parties) leads to a named source. contains, if set, is an edge kind the
    segments must use at least once."""

    type: Literal["lineage_walk"] = "lineage_walk"
    segments: tuple[Segment, ...]
    contains: str | None = None
    end_kinds: frozenset[str]
    end_parties: frozenset[Party]


class AffiliateLineage(_Frozen):
    """TRUE if ordered segments lead from the subject to an end node whose end edge (one of
    end_parties) reaches an entity V not matched to the record, and V is linked by chains of
    controls edges (either way, or through a common controller) to an anchor: an entity
    matched to the record on one of anchor_bases."""

    type: Literal["affiliate_lineage"] = "affiliate_lineage"
    segments: tuple[Segment, ...]
    end_kinds: frozenset[str]
    end_parties: frozenset[Party]
    anchor_bases: frozenset[MatchBasisName]


class AssetWalk(_Frozen):
    """TRUE if ordered segments lead from the subject (which may itself be the end) to an
    end node with an asset match to the record."""

    type: Literal["asset_walk"] = "asset_walk"
    segments: tuple[Segment, ...]
    end_kinds: frozenset[str]


class Supplied(_Frozen):
    """Taken from the setting file; UNKNOWN when the setting leaves it out."""

    type: Literal["supplied"] = "supplied"


class ModelSupplied(_Frozen):
    """Taken from the model-facts file (D199); UNKNOWN when the file leaves it out.

    Derived by downstream.eu_facts only; derive_facts refuses it.
    """

    type: Literal["model_supplied"] = "model_supplied"


Comparison = Literal["original", "high_impact_threshold", "general_purpose_threshold"]


class ComputeComparison(_Frozen):
    """TRUE if the modification's compute is greater than a third of a figure: the original
    model's training compute, HIGH_IMPACT_THRESHOLD or GENERAL_PURPOSE_THRESHOLD (against).

    Derived by downstream.eu_facts only; derive_facts refuses it.
    """

    type: Literal["compute_comparison"] = "compute_comparison"
    against: Comparison


class DeveloperDistinct(_Frozen):
    """TRUE if the modified model's single developer and the original model's single
    developer are different entities, and, if reads_control, not linked by recorded control
    (DS5c).

    Derived by downstream.eu_facts only; derive_facts refuses it.
    """

    type: Literal["developer_distinct"] = "developer_distinct"
    reads_control: bool


Reach = Literal["is_or_incorporates", "incorporates_derived"]
Limb = Literal[
    "developed_by",
    "owned_by",
    "stake_equity",
    "stake_any_basis",
    "funded_by",
    "funded_through_chain",
    "supported_by",
    "supported_through_chain",
]
_STAKE_LIMBS: Final[frozenset[str]] = frozenset({"stake_equity", "stake_any_basis"})


class DeveloperLimb(_Frozen):
    """TRUE if the reach leads from the subject to an end node whose developer D is linked
    to a named source by the limb (D125). threshold is used by the two stake limbs only."""

    type: Literal["developer_limb"] = "developer_limb"
    reach: Reach
    limb: Limb
    threshold: Decimal | None = None

    @model_validator(mode="after")
    def _threshold_for_stake_limbs_only(self) -> DeveloperLimb:
        """A stake limb needs a threshold; every other limb refuses one."""
        if (self.limb in _STAKE_LIMBS) != (self.threshold is not None):
            raise ValueError(
                f"limb {self.limb}: a threshold is required for the stake limbs and refused"
                " for every other limb"
            )
        return self


Pattern = Annotated[
    DirectParty
    | AffiliateParty
    | LineageWalk
    | DeveloperLimb
    | AffiliateLineage
    | AssetWalk
    | Supplied
    | ModelSupplied
    | ComputeComparison
    | DeveloperDistinct,
    Field(discriminator="type"),
]


class CitedThreshold(_Frozen):
    """A threshold held as data (D29): its value, citation, extract heading and the words
    the source prints."""

    value: Decimal
    citation: str
    extract_heading: str
    printed: str


# The only place the s. 1532 stake figure is written (D129); everything else reads it here.
STAKE_THRESHOLD: Final = CitedThreshold(
    value=Decimal("20"),
    citation="P.L. 119-60 s. 1532(c)(2)(B), 139 Stat. 1158",
    extract_heading="P.L. 119-60 s. 1532(c)(2)",
    printed="at least a 20 percent stake",
)
_T: Final[Decimal] = STAKE_THRESHOLD.value

# The only places the para 60 and para 61 figures are written (D129); everything else reads
# them here. ONE_THIRD_DIVISOR multiplies the modification's figure: no division is made.
ONE_THIRD_DIVISOR: Final = CitedThreshold(
    value=Decimal("3"),
    citation="Commission GPAI guidelines, C(2025) 7719 final, paras 60 and 61",
    extract_heading="Guidelines para 60",
    printed="greater than a third of the training compute of the original model",
)
HIGH_IMPACT_THRESHOLD: Final = CitedThreshold(
    value=Decimal("1E+25"),
    citation=(
        "Regulation (EU) 2024/1689, Art. 51(2), as referred to in Commission GPAI guidelines,"
        " para 61"
    ),
    extract_heading="AI Act Art. 51(2)",
    printed="greater than 10^25",
)
GENERAL_PURPOSE_THRESHOLD: Final = CitedThreshold(
    value=Decimal("1E+23"),
    citation="Commission GPAI guidelines, C(2025) 7719 final, para 17, as referred to in para 61",
    extract_heading="Guidelines para 17",
    printed="greater than 10^23 FLOP",
)


class FactSpec(_Frozen):
    """One fact: its string, pattern, memo label and fact-level counsel flags."""

    fact: str
    pattern: Pattern
    memo_label: str
    flags: tuple[CounselFlag, ...] = ()


# ---- Counsel flags (D80) ----------------------------------------------------------------

FLAG_LINEAGE_DEPTH: Final = CounselFlag(
    id="lineage_depth",
    text=(
        "The order states no limit on how many steps of incorporation, derivation or development"
        " may separate a product from [the named source]. v0 treats a recorded path of any length"
        " as linking the product to [the named source]. This is an interpretation, not a"
        " conclusion."
    ),
)
FLAG_INDIRECT_CONTROL: Final = CounselFlag(
    id="indirect_control",
    text=(
        "Footnotes 9 and 12 treat an individual or business as an affiliate of [the named source]"
        ' if, "directly or indirectly, either one controls or can control the other; or a third'
        ' party controls or can control both", and refer to 48 C.F.R. § 2.101. The footnotes'
        " themselves state no test of control or of the capacity to control. v0 treats an entity"
        " as an affiliate if a recorded control relationship, or a chain of them, links it to [the"
        " named source], or if recorded control links a third entity to both. v0 relies on each"
        " recorded relationship, whether it is recorded as control or as the capacity to control."
        ' v0 expresses no view on what "controls or can control" requires.'
    ),
)
FLAG_OWNS_NOT_CONTROL: Final = CounselFlag(
    id="owns_not_control",
    text=(
        'Footnotes 9 and 12 define an affiliate by control ("controls or can control") and do not'
        " refer to ownership. v0 links an entity to [the named source] only through recorded"
        " control, does not treat ownership of any size as control, and expresses no view on"
        " whether ownership alone can amount to control or to the capacity to control. v0 relies"
        " on the recorded statement that the controllers of each entity concerned are fully"
        " recorded, including control that arises through ownership. v0 reports routes to [the"
        " named source] through ownership that no fact found true explains. The report is not"
        " exhaustive."
    ),
)
FLAG_IMPLEMENTATION_PATTERN: Final = CounselFlag(
    id="implementation_pattern",
    text=(
        'Footnotes 10 and 13 refer to "third party implementations" of [the named source] and do'
        ' not define "implementations". v0 treats software as a third-party implementation of'
        " [the named source] if it incorporates a model that [the named source] developed, or a"
        " model derived from one. v0 does not treat distillation, training on outputs, or use of"
        " code, tools or datasets as implementation. This is an interpretation, not a conclusion."
    ),
)
FLAG_COMPONENT_AS_PROVIDED: Final = CounselFlag(
    id="component_as_provided",
    text=(
        'Required Action 2 directs the removal of "products provided by" [the named source] and'
        " does not state whether a product that incorporates other software from [the named"
        " source] is itself so provided. v0 treats software that incorporates, at any level, other"
        " software that [the named source] provided or only developed as a product provided by"
        " [the named source]. This is an interpretation, not a conclusion."
    ),
)
FLAG_CODE_FIRST: Final = CounselFlag(
    id="code_first",
    text=(
        'Required Action 2 directs the removal of third-party products "developed using"'
        ' implementations of [the named source] and does not define "implementations". v0 treats'
        " a product whose development used code that [the named source] developed as within that"
        " phrase under the broad interpretation only. v0 expresses no view on whether"
        ' "implementations" refers to code.'
    ),
)

# s. 1532 flags (D128). Situational: listed only with their legal-gap code.
FLAG_INDIRECT_STAKE: Final = CounselFlag(
    id="indirect_stake",
    text=(
        'Section 1532(c)(2)(B) reaches a stake that [the named source] "directly or indirectly'
        ' owns" but states no method for measuring an indirect stake. v0 computes no indirect'
        " stake, records this limb as unknown, and expresses no view on whether it is met."
    ),
)
FLAG_STAKE_AGGREGATION: Final = CounselFlag(
    id="stake_aggregation",
    text=(
        "Two or more entities matched to the record of [the named source] each hold a direct"
        f" stake below {_T} percent in the developer. Section 1532(c)(2)(B) does not state"
        " whether separate stakes are aggregated. v0 does not aggregate them, records this limb"
        " as unknown, and expresses no view on whether it is met."
    ),
)
# Static: on every derivation of the facts that carry them.
FLAG_FUNDED_BY_UNDEFINED: Final = CounselFlag(
    id="funded_by_undefined",
    text=(
        'Section 1532(c)(2)(B) defines neither "funded by" nor any threshold for it. v0 treats'
        " any funding recorded from [the named source] to the developer, including funding"
        " recorded as passing through a named intermediary, as within the term, and expresses"
        " no view on whether funding of a given amount or kind falls within it."
    ),
)
FLAG_SUPPORTED_BY_UNDEFINED: Final = CounselFlag(
    id="supported_by_undefined",
    text=(
        'Section 1532(c)(2)(B) defines neither "supported by" nor any threshold for it. v0'
        " treats any support recorded from [the named source] to the developer, including"
        " support recorded as passing through a named intermediary, as within the term, prints"
        " the recorded means of support, and expresses no view on whether the recorded support"
        " falls within it."
    ),
)
FLAG_FUNDING_CHAIN: Final = CounselFlag(
    id="funding_chain",
    text=(
        'Section 1532(c)(2)(B) says "directly or indirectly" of a stake but not of funding.'
        " Under the broad interpretation, v0 treats a chain of separately recorded funding"
        " relationships from [the named source] to the developer as funding by [the named"
        " source]; the narrow interpretation does not. v0 expresses no view on whether the"
        " provision reaches indirect funding."
    ),
)
FLAG_SUPPORT_CHAIN: Final = CounselFlag(
    id="support_chain",
    text=(
        'Section 1532(c)(2)(B) says "directly or indirectly" of a stake but not of support.'
        " Under the broad interpretation, v0 treats a chain of separately recorded support"
        " relationships from [the named source] to the developer as support by [the named"
        " source], and prints the recorded means of support at each link; the narrow"
        " interpretation does not. v0 expresses no view on whether the provision reaches"
        " indirect support."
    ),
)

# DoW flags (DS4b-mapping-2). "{matched}" is the role slot (roles.resolve_text); these are
# plain strings, never f-strings. Static: on every derivation of the facts that carry them.
FLAG_OTHERWISE_PROVIDED: Final = CounselFlag(
    id="otherwise_provided",
    text=(
        'The record covers models "developed or otherwise provided by" the named source and'
        ' does not define "otherwise provided". v0 treats a model or application recorded as'
        " provided by {matched} as within the term and expresses no view on whether other forms"
        " of provision fall within it."
    ),
)
FLAG_OWNERSHIP_NOT_CONTROL: Final = CounselFlag(
    id="ownership_not_control",
    text=(
        'The record states no test for a "subordinate, subsidiary, or affiliated" entity. Under'
        " the broad interpretation, v0 links an entity to [the named source] only through"
        " recorded control, does not treat ownership of any size as control, and expresses no"
        " view on whether ownership alone brings an entity within the definition. v0 reports"
        " routes to [the named source] through ownership that no fact found true explains. The"
        " report is not exhaustive."
    ),
)
# Situational: listed only on a TRUE derivation whose reported path's match has the basis.
FLAG_SUCCESSOR_MATCH: Final = CounselFlag(
    id="successor_match",
    text=(
        'The record extends to "any successor entity" and does not define the term. This fact'
        " rests on an entity recorded as a successor of {matched} on the evidence cited in the"
        " match, not on a name the record prints. v0 does not assess that evidence and"
        " expresses no view on succession."
    ),
)
FLAG_DOCUMENTED_AFFILIATE_MATCH: Final = CounselFlag(
    id="documented_affiliate_match",
    text=(
        "This fact rests on an entity recorded, on the evidence cited in the match, as a"
        " subordinate, subsidiary or affiliated entity of the named source; the record does not"
        " list that entity. v0 does not assess that evidence and expresses no view on"
        " affiliation."
    ),
)
FLAG_DOCUMENTED_ALIAS_MATCH: Final = CounselFlag(
    id="documented_alias_match",
    text=(
        'The record refers to entities "doing business under various names". This fact rests'
        " on a name that the record does not print, recorded as used by {matched} on the"
        " evidence cited in the match. v0 does not assess that evidence and expresses no view"
        " on whether that name is so used."
    ),
)
FLAG_LISTED_ASSET_MATCH: Final = CounselFlag(
    id="listed_asset_match",
    text=(
        "This fact rests on a model or application matched to an entry in the record's list,"
        " on the basis cited in the match (a declared name or a hash stated by the publisher)."
        " The list is non-exhaustive. v0 does not assess the match evidence beyond its recorded"
        " grade."
    ),
)
# Match basis -> its situational flag (an asset match always brings listed_asset_match).
_BASIS_FLAGS: Final[Mapping[str, CounselFlag]] = {
    "successor": FLAG_SUCCESSOR_MATCH,
    "documented_affiliate": FLAG_DOCUMENTED_AFFILIATE_MATCH,
    "documented_alias": FLAG_DOCUMENTED_ALIAS_MATCH,
}

# Legal-gap codes (D126) and the situational flag each one brings.
LegalGap = Literal["indirect_stake_method_not_stated", "stake_aggregation_not_stated"]
INDIRECT_STAKE_GAP: Final = "indirect_stake_method_not_stated"
STAKE_AGGREGATION_GAP: Final = "stake_aggregation_not_stated"
_GAP_FLAGS: Final[Mapping[str, CounselFlag]] = {
    INDIRECT_STAKE_GAP: FLAG_INDIRECT_STAKE,
    STAKE_AGGREGATION_GAP: FLAG_STAKE_AGGREGATION,
}

# ---- The fact-spec table (D79) ------------------------------------------------------------

_INCORPORATES_1 = Segment(kinds=frozenset({"incorporates"}), min_count=1)
_DERIVED_1 = Segment(kinds=frozenset({"derived_from"}), min_count=1)
_DERIVED_0 = Segment(kinds=frozenset({"derived_from"}), min_count=0)
_INCORPORATES_0 = Segment(kinds=frozenset({"incorporates"}), min_count=0)
_LINEAGE_1 = Segment(kinds=LINEAGE_SCOPE_KINDS, min_count=1)
_MODEL = frozenset({"model"})
_ANY_END = frozenset({"model", "dataset", "software"})
_DEVELOPED = frozenset({"developed_by"})
_PARTIES: Final[frozenset[Party]] = frozenset({"developed_by", "provided_by"})


def _broad_lineage(kind: str) -> LineageWalk:
    """A broad-interpretation lineage walk: any lineage-scope steps, containing one edge of kind."""
    return LineageWalk(
        segments=(_LINEAGE_1,), contains=kind, end_kinds=_ANY_END, end_parties=_DEVELOPED
    )


FACT_SPECS: Final[tuple[FactSpec, ...]] = (
    FactSpec(
        fact="software.provided_by_named_source",
        pattern=DirectParty(party="provided_by"),
        memo_label="Provided by the named source",
    ),
    FactSpec(
        fact="software.developed_by_named_source",
        pattern=DirectParty(party="developed_by"),
        memo_label="Developed by the named source",
    ),
    FactSpec(
        fact="software.provided_by_affiliate_of_named_source",
        pattern=AffiliateParty(party="provided_by"),
        memo_label="Provided by an entity linked to the named source by recorded control",
        flags=(FLAG_INDIRECT_CONTROL, FLAG_OWNS_NOT_CONTROL),
    ),
    FactSpec(
        fact="software.developed_by_affiliate_of_named_source",
        pattern=AffiliateParty(party="developed_by"),
        memo_label="Developed by an entity linked to the named source by recorded control",
        flags=(FLAG_INDIRECT_CONTROL, FLAG_OWNS_NOT_CONTROL),
    ),
    FactSpec(
        fact="software.incorporates_named_source_model",
        pattern=LineageWalk(segments=(_INCORPORATES_1,), end_kinds=_MODEL, end_parties=_DEVELOPED),
        memo_label="Incorporates a model the named source developed",
        flags=(FLAG_LINEAGE_DEPTH,),
    ),
    FactSpec(
        fact="software.incorporates_model_derived_from_named_source_model",
        pattern=LineageWalk(
            segments=(_INCORPORATES_1, _DERIVED_1), end_kinds=_MODEL, end_parties=_DEVELOPED
        ),
        memo_label="Incorporates a model derived from a model the named source developed",
        flags=(FLAG_LINEAGE_DEPTH,),
    ),
    FactSpec(
        fact="software.is_third_party_implementation_of_named_source_model",
        pattern=LineageWalk(
            segments=(_INCORPORATES_1, _DERIVED_0), end_kinds=_MODEL, end_parties=_DEVELOPED
        ),
        memo_label=(
            "Incorporates a model the named source developed, or a model derived from one"
            " (treated as a third-party implementation)"
        ),
        flags=(FLAG_IMPLEMENTATION_PATTERN, FLAG_LINEAGE_DEPTH),
    ),
    FactSpec(
        fact="software.incorporates_named_source_software",
        pattern=LineageWalk(
            segments=(_INCORPORATES_1,),
            end_kinds=frozenset({"software"}),
            end_parties=frozenset({"provided_by", "developed_by"}),
        ),
        memo_label="Incorporates software the named source provided or developed",
        flags=(FLAG_COMPONENT_AS_PROVIDED, FLAG_LINEAGE_DEPTH),
    ),
    FactSpec(
        fact="software.lineage_to_named_source_includes_distillation",
        pattern=_broad_lineage("distilled_from"),
        memo_label=(
            "Recorded lineage to a model, dataset or software the named source developed includes"
            " distillation"
        ),
        flags=(FLAG_LINEAGE_DEPTH,),
    ),
    FactSpec(
        fact="software.lineage_to_named_source_includes_training_on_outputs",
        pattern=_broad_lineage("trained_on_output_of"),
        memo_label=(
            "Recorded lineage to a model, dataset or software the named source developed includes"
            " training on outputs"
        ),
        flags=(FLAG_LINEAGE_DEPTH,),
    ),
    FactSpec(
        fact="software.lineage_to_named_source_includes_tool_use",
        pattern=_broad_lineage("developed_with_tool"),
        memo_label=(
            "Recorded lineage to a model, dataset or software the named source developed includes"
            " use of a development tool"
        ),
        flags=(FLAG_LINEAGE_DEPTH,),
    ),
    FactSpec(
        fact="software.lineage_to_named_source_includes_code_use",
        pattern=_broad_lineage("uses_code_from"),
        memo_label=(
            "Recorded lineage to a model, dataset or software the named source developed includes"
            " use of code"
        ),
        flags=(FLAG_CODE_FIRST, FLAG_LINEAGE_DEPTH),
    ),
    FactSpec(
        fact="software.lineage_to_named_source_includes_dataset_training",
        pattern=_broad_lineage("trained_on"),
        memo_label=(
            "Recorded lineage to a model, dataset or software the named source developed includes"
            " training on a dataset"
        ),
        flags=(FLAG_LINEAGE_DEPTH,),
    ),
    FactSpec(
        fact="context.civilian_agency_it_or_procurement",
        pattern=Supplied(),
        memo_label=(
            "In, or offered for, the information technology systems or procurements of a federal"
            " civilian executive branch agency"
        ),
    ),
    FactSpec(
        fact="context.nss_or_sci_system",
        pattern=Supplied(),
        memo_label=(
            "National security system, or compartmented information system ('secure' in the"
            " order's Applies To; 'sensitive' in footnote 8 and the statute)"
        ),
    ),
    FactSpec(
        fact="context.used_to_provide_to_civilian_agencies",
        pattern=Supplied(),
        memo_label="Used to provide products and services to civilian agencies (footnote 13)",
    ),
)

# ---- The s. 1532 table (D123, D125) -------------------------------------------------------

# (limb, fact-name ending, memo-label ending, static flags), in table order.
_S1532_LIMBS: Final[tuple[tuple[Limb, str, str, tuple[CounselFlag, ...]], ...]] = (
    ("developed_by", "named_source", "the named source", ()),
    (
        "owned_by",
        "entity_owned_by_named_source",
        "an entity in which the named source directly holds an ownership interest of any size",
        (),
    ),
    (
        "stake_equity",
        "entity_with_named_source_stake_equity",
        f"an entity in which the named source holds an equity stake of at least {_T} percent",
        (),
    ),
    (
        "stake_any_basis",
        "entity_with_named_source_stake_any_basis",
        f"an entity in which the named source holds a stake of at least {_T} percent on any"
        " recorded basis (equity, voting or unknown)",
        (),
    ),
    (
        "funded_by",
        "entity_funded_by_named_source",
        "an entity funded by the named source, directly or through a named intermediary",
        (FLAG_FUNDED_BY_UNDEFINED,),
    ),
    (
        "funded_through_chain",
        "entity_funded_through_chain",
        "an entity linked to the named source by a chain of separately recorded funding"
        " relationships",
        (FLAG_FUNDED_BY_UNDEFINED, FLAG_FUNDING_CHAIN),
    ),
    (
        "supported_by",
        "entity_supported_by_named_source",
        "an entity supported by the named source, directly or through a named intermediary",
        (FLAG_SUPPORTED_BY_UNDEFINED,),
    ),
    (
        "supported_through_chain",
        "entity_supported_through_chain",
        "an entity linked to the named source by a chain of separately recorded support"
        " relationships",
        (FLAG_SUPPORTED_BY_UNDEFINED, FLAG_SUPPORT_CHAIN),
    ),
)

# (reach, fact-name beginning, memo-label beginning).
_S1532_REACHES: Final[tuple[tuple[Reach, str, str], ...]] = (
    (
        "is_or_incorporates",
        "software.is_or_incorporates_ai_developed_by_",
        "Is or incorporates artificial intelligence developed by ",
    ),
    (
        "incorporates_derived",
        "software.incorporates_model_derived_from_model_developed_by_",
        "Incorporates a model derived from a model developed by ",
    ),
)

S1532_FACT_SPECS: Final[tuple[FactSpec, ...]] = (
    *(
        FactSpec(
            fact=fact_start + fact_end,
            pattern=DeveloperLimb(
                reach=reach, limb=limb, threshold=_T if limb in _STAKE_LIMBS else None
            ),
            memo_label=label_start + label_end,
            flags=flags,
        )
        for reach, fact_start, label_start in _S1532_REACHES
        for limb, fact_end, label_end, flags in _S1532_LIMBS
    ),
    FactSpec(
        fact="context.dod_system_or_device",
        pattern=Supplied(),
        memo_label="In a system or device of the Department of Defense",
    ),
    FactSpec(
        fact="context.dod_contract_performance_use",
        pattern=Supplied(),
        memo_label=(
            "Used by a contractor, during its period of performance, with respect to the"
            " performance of a Department of Defense contract"
        ),
    ),
)

# ---- The DoW tables (DS4b-mapping-2) ------------------------------------------------------

_DOW_SETTING_SPECS: Final[tuple[FactSpec, ...]] = (
    FactSpec(
        fact="context.dow_system",
        pattern=Supplied(),
        memo_label="For a DoW system (the record's term)",
    ),
    FactSpec(
        fact="context.civilian_nss",
        pattern=Supplied(),
        memo_label="For a national security system of a federal civilian executive branch agency",
    ),
    FactSpec(
        fact="context.sci_system",
        pattern=Supplied(),
        memo_label="A sensitive compartmented information (SCI) system",
    ),
    FactSpec(
        fact="context.federal_contract_performance",
        pattern=Supplied(),
        memo_label=(
            "Provided or used in the performance of a federal contract, as prime contractor or"
            " subcontractor at any tier"
        ),
    ),
)
_ANCHOR_BASES: Final[frozenset[MatchBasisName]] = frozenset({"printed_name", "documented_alias"})
_CONTROL_FLAGS: Final = (FLAG_OTHERWISE_PROVIDED, FLAG_OWNERSHIP_NOT_CONTROL)

DOW_ENTITY_FACT_SPECS: Final[tuple[FactSpec, ...]] = (
    FactSpec(
        fact="software.incorporates_model_developed_or_provided_by_named_source",
        pattern=LineageWalk(segments=(_INCORPORATES_1,), end_kinds=_MODEL, end_parties=_PARTIES),
        memo_label="Incorporates a model developed or provided by {matched}",
        flags=(FLAG_OTHERWISE_PROVIDED,),
    ),
    FactSpec(
        fact="software.incorporates_model_derived_from_model_developed_or_provided_by_named_source",
        pattern=LineageWalk(
            segments=(_INCORPORATES_1, _DERIVED_1), end_kinds=_MODEL, end_parties=_PARTIES
        ),
        memo_label="Incorporates a model derived from a model developed or provided by {matched}",
        flags=(FLAG_OTHERWISE_PROVIDED,),
    ),
    FactSpec(
        fact=(
            "software.incorporates_model_developed_or_provided_by_control_affiliate_of_named_source"
        ),
        pattern=AffiliateLineage(
            segments=(_INCORPORATES_1,),
            end_kinds=_MODEL,
            end_parties=_PARTIES,
            anchor_bases=_ANCHOR_BASES,
        ),
        memo_label=(
            "Incorporates a model developed or provided by an entity linked to the named source"
            " by a chain of control"
        ),
        flags=_CONTROL_FLAGS,
    ),
    FactSpec(
        fact=(
            "software.incorporates_model_derived_from_model_developed_or_provided_by_control"
            "_affiliate_of_named_source"
        ),
        pattern=AffiliateLineage(
            segments=(_INCORPORATES_1, _DERIVED_1),
            end_kinds=_MODEL,
            end_parties=_PARTIES,
            anchor_bases=_ANCHOR_BASES,
        ),
        memo_label=(
            "Incorporates a model derived from a model developed or provided by an entity linked"
            " to the named source by a chain of control"
        ),
        flags=_CONTROL_FLAGS,
    ),
    *_DOW_SETTING_SPECS,
)

DOW_ASSET_FACT_SPECS: Final[tuple[FactSpec, ...]] = (
    FactSpec(
        fact="software.is_or_incorporates_listed_model_or_application",
        pattern=AssetWalk(segments=(_INCORPORATES_0,), end_kinds=frozenset({"model", "software"})),
        memo_label="Is or incorporates a listed model or application",
    ),
    FactSpec(
        fact="software.incorporates_model_derived_from_listed_model",
        pattern=AssetWalk(segments=(_INCORPORATES_1, _DERIVED_1), end_kinds=_MODEL),
        memo_label="Incorporates a model derived from a listed model",
    ),
    *_DOW_SETTING_SPECS,
)

# The EU table (DS5b-rule; the seventh and eighth facts DS5c): one model subject, its
# model-facts file and its single derived_from edge. Not in FACT_TABLES: downstream.eu_facts
# derives it. No fact-level flags.
EU_FACT_SPECS: Final[tuple[FactSpec, ...]] = (
    FactSpec(
        fact="model.original_compute_communicated_or_published",
        pattern=ModelSupplied(),
        memo_label="Original model's training compute communicated to the modifier or published",
    ),
    FactSpec(
        fact="model.original_compute_estimated_by_modifier",
        pattern=ModelSupplied(),
        memo_label=(
            "Modifier holds an estimate of the original model's training compute (Annex to the"
            " guidelines, Sections A.1 and A.2)"
        ),
    ),
    FactSpec(
        fact="model.original_has_systemic_risk",
        pattern=ModelSupplied(),
        memo_label=(
            "Original model designated by the Commission under Article 52, or considered a"
            " general-purpose AI model with systemic risk under Article 52(3) (proxy)"
        ),
    ),
    FactSpec(
        fact="model.modification_compute_over_one_third_original",
        pattern=ComputeComparison(against="original"),
        memo_label="Modification's training compute over a third of the original model's",
    ),
    FactSpec(
        fact="model.modification_compute_over_one_third_high_impact_threshold",
        pattern=ComputeComparison(against="high_impact_threshold"),
        memo_label=(
            "Modification's training compute over a third of 10^25 FLOP (replacement threshold,"
            " original model with systemic risk)"
        ),
    ),
    FactSpec(
        fact="model.modification_compute_over_one_third_general_purpose_threshold",
        pattern=ComputeComparison(against="general_purpose_threshold"),
        memo_label=(
            "Modification's training compute over a third of 10^23 FLOP (replacement threshold,"
            " original model without systemic risk)"
        ),
    ),
    FactSpec(
        fact="model.developer_distinct_from_original_developer",
        pattern=DeveloperDistinct(reads_control=True),
        memo_label=(
            "Developer of the modified model distinct from the original model's developer, with"
            " no recorded control relationship (proxy)"
        ),
    ),
    FactSpec(
        fact="model.developer_different_entity_from_original_developer",
        pattern=DeveloperDistinct(reads_control=False),
        memo_label=(
            "Developer of the modified model a different entity from the original model's"
            " developer (proxy)"
        ),
    ),
)

# (regime, listed_kind) -> its fact table (D123, DS4b-mapping-2). A plain dict: tests add
# a synthetic ("TEST", "entity") entry.
FACT_TABLES: Final[dict[tuple[str, str], tuple[FactSpec, ...]]] = {
    ("US-DHS", "entity"): FACT_SPECS,
    ("US-NDAA-1532", "entity"): S1532_FACT_SPECS,
    ("US-DOW", "entity"): DOW_ENTITY_FACT_SPECS,
    ("US-DOW", "asset"): DOW_ASSET_FACT_SPECS,
}
# Every distinct spec once, in table order (the DoW setting specs sit in both DoW tables).
ALL_FACT_SPECS: Final[tuple[FactSpec, ...]] = tuple(
    {
        spec.fact: spec
        for table in (
            FACT_SPECS,
            S1532_FACT_SPECS,
            DOW_ENTITY_FACT_SPECS,
            DOW_ASSET_FACT_SPECS,
            EU_FACT_SPECS,
        )
        for spec in table
    }.values()
)
# The tables whose facts read match bases other than printed_name (D117 as amended).
MATCH_BASIS_TABLES: Final[frozenset[tuple[str, str]]] = frozenset({("US-DOW", "entity")})
# (fact, other): fact TRUE requires other not FALSE; checked only when both are present.
SETTING_IMPLICATIONS: Final[tuple[tuple[str, str], ...]] = (
    ("context.civilian_nss", "context.nss_or_sci_system"),
    ("context.sci_system", "context.nss_or_sci_system"),
)

SUPPLIED_FACTS: Final[frozenset[str]] = frozenset(
    spec.fact for spec in ALL_FACT_SPECS if isinstance(spec.pattern, Supplied)
)
# The facts a model-facts file may record: the allowed set for load_model_facts_file.
MODEL_SUPPLIED_FACTS: Final[frozenset[str]] = frozenset(
    spec.fact for spec in ALL_FACT_SPECS if isinstance(spec.pattern, ModelSupplied)
)


# ---- Fact gaps (DS6c2) ----------------------------------------------------------------------

# Why a derived or supplied fact is UNKNOWN when the recorded facts, not the source, are short.
FactGapCode = Literal[
    "not_attested",
    "not_attested_upstream",
    "no_screening",
    "screening_basis_not_checked",
    "ownership_basis_unknown",
    "ownership_interests_reach_threshold_only_if",
    "not_in_setting",
]
SlotValue = str | tuple[str, ...]

# Code -> (printed slots, in the order the label prints them; unprinted slots). The EU codes
# have no slots; downstream.labels adds them (ALL_FACT_GAP_SLOTS).
FACT_GAP_SLOTS: Final[Mapping[str, tuple[tuple[str, ...], tuple[str, ...]]]] = {
    "not_attested": (("node", "scope"), ()),
    "not_attested_upstream": (("node", "scope"), ()),
    "no_screening": (("record_id",), ()),
    "screening_basis_not_checked": (("screening_id", "basis"), ()),
    "ownership_basis_unknown": (("holder", "percent", "developer"), ("edge",)),
    "ownership_interests_reach_threshold_only_if": (
        ("holders", "developer", "threshold", "basis"),
        ("edges",),
    ),
    "not_in_setting": (("setting_id",), ()),
}
# The slots that hold a tuple of strings; every other slot holds a string.
LIST_SLOTS: Final[frozenset[str]] = frozenset({"holders", "edges"})


class FactGap(_Frozen):
    """A fact gap: a code and its slots (DS6c2).

    slots holds (name, value) pairs sorted by name, so a fact gap is hashable; a value is a
    non-empty string, or for holders and edges a non-empty tuple of non-empty strings. It
    accepts a mapping (a list value becomes a tuple) and serializes as a JSON object with
    sorted keys, so a dump reloads to the same fact gap. Fact gaps sort by sort_key: the code,
    then the slots.
    """

    code: FactGapCode
    slots: tuple[tuple[str, SlotValue], ...]

    @field_validator("slots", mode="before")
    @classmethod
    def _slot_pairs(cls, value: Any) -> Any:
        """A mapping or pairs, as pairs sorted by name with list values as tuples."""
        pairs = list(value.items()) if isinstance(value, Mapping) else list(value)
        names = [name for name, _ in pairs]
        if len(names) != len(set(names)):
            raise ValueError(f"a slot is given twice: {', '.join(sorted(names))}")
        return tuple(
            sorted(
                ((name, tuple(v) if isinstance(v, list) else v) for name, v in pairs),
                key=lambda pair: pair[0],
            )
        )

    @model_validator(mode="after")
    def _slots_of_code(self) -> FactGap:
        """Exactly the code's slots, each a non-empty value of its type."""
        printed, unprinted = FACT_GAP_SLOTS[self.code]
        expected = set(printed) | set(unprinted)
        names = {name for name, _ in self.slots}
        problems: list[str] = []
        if missing := sorted(expected - names):
            problems.append(f"missing slot(s) {', '.join(missing)}")
        if unknown := sorted(names - expected):
            problems.append(f"unknown slot(s) {', '.join(unknown)}")
        for name, value in self.slots:
            if name in LIST_SLOTS:
                if not (
                    isinstance(value, tuple)
                    and value
                    and all(isinstance(v, str) and v for v in value)
                ):
                    problems.append(f"slot {name} must be a non-empty tuple of non-empty strings")
            elif not (isinstance(value, str) and value):
                problems.append(f"slot {name} must be a non-empty string")
        if problems:
            raise ValueError(f"fact gap {self.code}: {'; '.join(problems)}")
        return self

    @field_serializer("slots")
    def _slots_as_object(self, slots: tuple[tuple[str, SlotValue], ...]) -> dict[str, SlotValue]:
        """The slots as a mapping, keys sorted."""
        return dict(slots)

    def sort_key(self) -> tuple[str, tuple[tuple[str, tuple[str, ...]], ...]]:
        """The code, then each slot as (name, values), a string value as a 1-tuple."""
        return (
            self.code,
            tuple((name, (v,) if isinstance(v, str) else v) for name, v in self.slots),
        )

    def __lt__(self, other: object) -> bool:
        """Order by sort_key."""
        if not isinstance(other, FactGap):
            return NotImplemented
        return self.sort_key() < other.sort_key()


# ---- Results ------------------------------------------------------------------------------


class Derivation(_Frozen):
    """How one fact was reached.

    TRUE: path (ordered edge ids), match_id, match_basis (the basis of the match or asset
    match ending the path) and path_length (edges). FALSE: evidence_ids
    (attestations and screening used). UNKNOWN: fact_gaps (FactGap codes with their slots,
    sorted by FactGap.sort_key) where the recorded facts are short, and legal_gaps (sorted
    codes, D126) where the source leaves the question open. Always flag_ids.
    """

    fact: str
    value: TriValue
    grade: EvidenceGrade | None
    path: tuple[str, ...] = ()
    match_id: str | None = None
    match_basis: MatchBasisName | AssetBasis | None = None
    path_length: int | None = None
    evidence_ids: tuple[str, ...] = ()
    fact_gaps: tuple[FactGap, ...] = ()
    legal_gaps: tuple[LegalGap, ...] = ()
    flag_ids: tuple[str, ...] = ()


class UnassessedEdge(_Frozen):
    """One edge on an unassessed path."""

    id: str
    kind: str


class UnassessedPath(_Frozen):
    """A route from the subject to a named source that no TRUE fact explains (D81)."""

    edges: tuple[UnassessedEdge, ...]


class FactSet(_Frozen):
    """Every table fact, its derivation, and the unassessed paths."""

    facts: dict[str, Fact]
    derivations: dict[str, Derivation]
    unassessed_paths: tuple[UnassessedPath, ...]
    unassessed_truncated: bool


# ---- Context --------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Context:
    """What every pattern reads: the graph indexes, the named sources and the coverage."""

    subject: str
    record_id: str
    kind_of: Mapping[str, str]
    out_edges: Mapping[str, tuple[Edge, ...]]
    in_edges: Mapping[str, tuple[Edge, ...]]
    named: Mapping[str, Match]  # S: entity id -> its match (entity records only)
    asset_named: Mapping[str, AssetMatch]  # node id -> its asset match (asset records only)
    required_bases: frozenset[str]  # bases the screening must have checked (D116)
    targets: frozenset[str]  # where unassessed paths end (D81)
    screening: Screening | None
    coverage: Mapping[str, Mapping[str, Attestation]]  # scope -> node -> strongest
    upstream_coverage: Mapping[str, Mapping[str, Attestation]]  # same, upstream ones only


@dataclass(frozen=True)
class _Candidate:
    """A qualifying path: its edges in walk order and the match (or asset match) at its end."""

    edges: tuple[Edge, ...]
    match: Match | AssetMatch


def _rank(grade: EvidenceGrade) -> int:
    """The grade's rank, weakest first (D2)."""
    return GRADE_RANK[grade]


def _weakest(grades: Iterable[EvidenceGrade]) -> EvidenceGrade:
    """The weakest of the grades."""
    return min(grades, key=_rank)


def _candidate_grade(candidate: _Candidate) -> EvidenceGrade:
    """A path's grade: the weakest of its edges and its match (D76)."""
    return _weakest(
        [*(edge.evidence.grade for edge in candidate.edges), candidate.match.evidence.grade]
    )


def _best(candidates: Iterable[_Candidate]) -> _Candidate | None:
    """The strongest path, then a printed_name match, then fewest edges, then smallest sorted
    edge ids."""
    return min(
        candidates,
        key=lambda c: (
            -_rank(_candidate_grade(c)),
            c.match.basis != _PRINTED_NAME,
            len(c.edges),
            tuple(sorted(edge.id for edge in c.edges)),
        ),
        default=None,
    )


def _reach(start: str, out_edges: Mapping[str, tuple[Edge, ...]], kinds: frozenset[str]) -> set:
    """Every node reached from start over edges of kinds, in stored direction (not start)."""
    seen: set[str] = set()
    todo = [start]
    while todo:
        for edge in out_edges.get(todo.pop(), ()):
            if edge.kind in kinds and edge.to not in seen and edge.to != start:
                seen.add(edge.to)
                todo.append(edge.to)
    return seen


def _controllers_above(entity: str, in_edges: Mapping[str, tuple[Edge, ...]]) -> set[str]:
    """Every entity with a chain of controls edges leading to entity (not entity itself)."""
    seen: set[str] = set()
    todo = [entity]
    while todo:
        for edge in in_edges.get(todo.pop(), ()):
            if edge.kind == "controls" and edge.from_ not in seen and edge.from_ != entity:
                seen.add(edge.from_)
                todo.append(edge.from_)
    return seen


def _closure(entity: str, ctx: _Context) -> set[str]:
    """C(x): x plus every entity with a controls chain to x. Owns edges are never read."""
    return {entity} | _controllers_above(entity, ctx.in_edges)


# Entity scope -> the one edge kind its upstream coverage walks backwards (D77, D104).
_ENTITY_SCOPE_EDGE: Final[Mapping[str, str]] = {
    "controllers": "controls",
    "owners": "owns",
    "funders": "funds",
    "supporters": "supports",
}


def _entities_above(entity: str, in_edges: Mapping[str, tuple[Edge, ...]], kind: str) -> set:
    """Every entity with a chain of edges of kind leading to entity (not entity itself).

    Only edge endpoints are read; through lists are never walked (D104).
    """
    seen: set[str] = set()
    todo = [entity]
    while todo:
        for edge in in_edges.get(todo.pop(), ()):
            if edge.kind == kind and edge.from_ not in seen and edge.from_ != entity:
                seen.add(edge.from_)
                todo.append(edge.from_)
    return seen


def _coverage(
    attestations: Iterable[Attestation],
    out_edges: Mapping[str, tuple[Edge, ...]],
    in_edges: Mapping[str, tuple[Edge, ...]],
) -> dict[str, dict[str, Attestation]]:
    """For each scope, each node the attestations cover mapped to the strongest (D77, D105).

    Ties keep the attestation with the smallest id.
    """
    coverage: dict[str, dict[str, Attestation]] = {
        scope: {}
        for scope in (
            "lineage",
            "developers",
            "providers",
            "controllers",
            "owners",
            "funders",
            "supporters",
        )
    }
    for att in sorted(attestations, key=lambda a: a.id):
        nodes = {att.subject}
        if att.coverage == "upstream":
            if att.scope in _ENTITY_SCOPE_EDGE:
                nodes |= _entities_above(att.subject, in_edges, _ENTITY_SCOPE_EDGE[att.scope])
            else:
                nodes |= _reach(att.subject, out_edges, LINEAGE_SCOPE_KINDS)
        by_node = coverage[att.scope]
        for node in nodes:
            held = by_node.get(node)
            if held is None or _rank(att.evidence.grade) > _rank(held.evidence.grade):
                by_node[node] = att
    return coverage


def _context(graph: Graph, subject_id: str, matches: MatchFile, record: ExcludedSource) -> _Context:
    """Index the graph and select the record's matches (entity record) or asset matches
    (asset record), its screening, the bases it must check and the unassessed targets."""
    out_edges: dict[str, list[Edge]] = {}
    in_edges: dict[str, list[Edge]] = {}
    for edge in graph.edges:
        out_edges.setdefault(edge.from_, []).append(edge)
        in_edges.setdefault(edge.to, []).append(edge)
    out_t = {node: tuple(edges) for node, edges in out_edges.items()}
    in_t = {node: tuple(edges) for node, edges in in_edges.items()}
    asset = record.listed_kind == "asset"
    named = (
        {} if asset else {m.entity: m for m in matches.matches if m.excluded_source == record.id}
    )
    asset_named = (
        {a.node: a for a in matches.asset_matches if a.excluded_source == record.id}
        if asset
        else {}
    )
    return _Context(
        subject=subject_id,
        record_id=record.id,
        kind_of={node.id: node.kind for node in graph.nodes},
        out_edges=out_t,
        in_edges=in_t,
        named=named,
        asset_named=asset_named,
        required_bases=(
            _ASSET_SCREENING_BASES
            if asset
            else frozenset({_PRINTED_NAME}) | record.declared_bases()
        ),
        targets=frozenset(asset_named) - {subject_id} if asset else frozenset(named),
        screening=next((s for s in matches.screenings if s.excluded_source == record.id), None),
        coverage=_coverage(graph.attestations, out_t, in_t),
        upstream_coverage=_coverage(
            [att for att in graph.attestations if att.coverage == "upstream"], out_t, in_t
        ),
    )


def scope_coverage(graph: Graph) -> dict[str, dict[str, Attestation]]:
    """Scope -> covered node -> its strongest attestation, for every scope (D77, D105)."""
    out_edges: dict[str, list[Edge]] = {}
    in_edges: dict[str, list[Edge]] = {}
    for edge in graph.edges:
        out_edges.setdefault(edge.from_, []).append(edge)
        in_edges.setdefault(edge.to, []).append(edge)
    return _coverage(
        graph.attestations,
        {node: tuple(edges) for node, edges in out_edges.items()},
        {node: tuple(edges) for node, edges in in_edges.items()},
    )


# ---- Completeness and derivations -----------------------------------------------------------


# A completeness need: (node, scope), or (node, scope, "upstream") when only an attestation
# with coverage upstream meets it (D127).
Need = tuple[str, str] | tuple[str, str, str]


def _completeness(
    ctx: _Context, needs: Iterable[Need]
) -> tuple[list[EvidenceGrade], set[str], set[FactGap]]:
    """Check each need and the screening, including every basis it must have checked
    (D116): grades used, ids used, fact gaps."""
    grades: list[EvidenceGrade] = []
    ids: set[str] = set()
    gaps: set[FactGap] = set()
    for need in needs:
        node, scope = need[0], need[1]
        upstream = len(need) == 3
        att = (ctx.upstream_coverage if upstream else ctx.coverage)[scope].get(node)
        if att is None:
            code = "not_attested_upstream" if upstream else "not_attested"
            gaps.add(FactGap(code=code, slots={"node": node, "scope": scope}))  # type: ignore[arg-type]
        else:
            grades.append(att.evidence.grade)
            ids.add(att.id)
    if ctx.screening is None:
        gaps.add(FactGap(code="no_screening", slots={"record_id": ctx.record_id}))  # type: ignore[arg-type]
    else:
        grades.append(ctx.screening.evidence.grade)
        ids.add(ctx.screening.id)
        checked = set(ctx.screening.bases_checked) or {_PRINTED_NAME}
        for basis in sorted(ctx.required_bases - checked):
            slots = {"screening_id": ctx.screening.id, "basis": basis}
            gaps.add(FactGap(code="screening_basis_not_checked", slots=slots))  # type: ignore[arg-type]
    return grades, ids, gaps


def _match_flag_ids(match: Match | AssetMatch) -> tuple[str, ...]:
    """The situational flag a TRUE path's match brings: listed_asset_match for an asset
    match; the basis flag for a match on a basis other than printed_name; else none."""
    if isinstance(match, AssetMatch):
        return (FLAG_LISTED_ASSET_MATCH.id,)
    flag = _BASIS_FLAGS.get(match.basis)
    return (flag.id,) if flag is not None else ()


def _derive(
    spec: FactSpec,
    ctx: _Context,
    candidates: Iterable[_Candidate],
    needs: Iterable[Need],
    *,
    legal_gaps: Iterable[str] = (),
    fact_gaps: Iterable[FactGap] = (),
) -> tuple[Derivation, _Candidate | None]:
    """TRUE from the best candidate; else UNKNOWN on any legal gap, fact gap (fact_gaps, or an
    unmet need); else FALSE (D126). Situational flags come only with their legal-gap code, or,
    on TRUE, with the basis of the reported path's match."""
    flag_ids = tuple(flag.id for flag in spec.flags)
    best = _best(candidates)
    if best is not None:
        derivation = Derivation(
            fact=spec.fact,
            value=TriValue.TRUE,
            grade=_candidate_grade(best),
            path=tuple(edge.id for edge in best.edges),
            match_id=best.match.id,
            match_basis=best.match.basis,
            path_length=len(best.edges),
            flag_ids=flag_ids + _match_flag_ids(best.match),
        )
        return derivation, best
    grades, ids, found = _completeness(ctx, needs)
    found |= set(fact_gaps)
    gaps = tuple(sorted(set(legal_gaps)))
    if found or gaps:
        derivation = Derivation(
            fact=spec.fact,
            value=TriValue.UNKNOWN,
            grade=None,
            fact_gaps=tuple(sorted(found, key=FactGap.sort_key)),
            legal_gaps=gaps,  # type: ignore[arg-type]
            flag_ids=flag_ids + tuple(_GAP_FLAGS[gap].id for gap in gaps),
        )
    else:
        derivation = Derivation(
            fact=spec.fact,
            value=TriValue.FALSE,
            grade=_weakest(grades),
            evidence_ids=tuple(sorted(ids)),
            flag_ids=flag_ids,
        )
    return derivation, None


# ---- DIRECT_PARTY and AFFILIATE_PARTY ---------------------------------------------------------


def _party_edges(ctx: _Context, party: str) -> list[Edge]:
    """The subject's edges of the party kind."""
    return [edge for edge in ctx.out_edges.get(ctx.subject, ()) if edge.kind == party]


def _direct_party(spec: FactSpec, pattern: DirectParty, ctx: _Context) -> tuple:
    """E16: a party edge from the subject to S."""
    candidates = [
        _Candidate(edges=(edge,), match=ctx.named[edge.to])
        for edge in _party_edges(ctx, pattern.party)
        if edge.to in ctx.named
    ]
    needs = [(ctx.subject, _PARTY_SCOPE[pattern.party])]
    return _derive(spec, ctx, candidates, needs)


def _chains(start: str, end: str, ctx: _Context) -> list[tuple[Edge, ...]]:
    """Every simple chain of controls edges from start to end, in stored direction."""
    found: list[tuple[Edge, ...]] = []

    def walk(node: str, edges: tuple[Edge, ...], visited: frozenset[str]) -> None:
        for edge in ctx.out_edges.get(node, ()):
            if edge.kind != "controls" or edge.to in visited:
                continue
            if edge.to == end:
                found.append((*edges, edge))
            else:
                walk(edge.to, (*edges, edge), visited | {edge.to})

    if start != end:
        walk(start, (), frozenset({start}))
    return found


def _walk_nodes(start: str, edges: Sequence[Edge]) -> list[str]:
    """The nodes visited walking edges (taken either way) from start."""
    nodes = [start]
    for edge in edges:
        nodes.append(edge.to if edge.from_ == nodes[-1] else edge.from_)
    return nodes


def _affiliate_walks(v: str, s: str, ctx: _Context) -> Iterator[tuple[Edge, ...]]:
    """Controls walks from V to s: s controls V, V controls s, or a third entity both."""
    for chain in _chains(s, v, ctx):
        yield tuple(reversed(chain))
    yield from _chains(v, s, ctx)
    for third in sorted(ctx.kind_of):
        if third in (v, s) or ctx.kind_of[third] != "entity":
            continue
        for up in _chains(third, v, ctx):
            for down in _chains(third, s, ctx):
                walk = (*reversed(up), *down)
                nodes = _walk_nodes(v, walk)
                if len(nodes) == len(set(nodes)):
                    yield walk


def _affiliate_party(spec: FactSpec, pattern: AffiliateParty, ctx: _Context) -> tuple:
    """E17: a party edge to V outside S, with V and some s in S affiliated by control."""
    party_edges = [edge for edge in _party_edges(ctx, pattern.party) if edge.to not in ctx.named]
    candidates = [
        _Candidate(edges=(edge, *walk), match=ctx.named[s])
        for edge in party_edges
        for s in sorted(ctx.named)
        for walk in _affiliate_walks(edge.to, s, ctx)
    ]
    needs: list[tuple[str, str]] = [(ctx.subject, _PARTY_SCOPE[pattern.party])]
    for entity in [edge.to for edge in party_edges] + sorted(ctx.named):
        needs += [(member, "controllers") for member in sorted(_closure(entity, ctx))]
    return _derive(spec, ctx, candidates, needs)


# ---- LINEAGE_WALK ------------------------------------------------------------------------------


def _steps(pattern: LineageWalk, seg: int, count: int, kind: str) -> Iterator[tuple[int, int]]:
    """Segment states an edge of kind can move to from (seg, count)."""
    segments = pattern.segments
    if kind in segments[seg].kinds:
        yield seg, min(count + 1, 1)
    if count < segments[seg].min_count:
        return
    for nxt in range(seg + 1, len(segments)):
        if kind in segments[nxt].kinds:
            yield nxt, 1
        if segments[nxt].min_count > 0:
            return


def _can_end(pattern: LineageWalk, seg: int, count: int) -> bool:
    """The segments are satisfied at (seg, count): this and every later minimum is met."""
    segments = pattern.segments
    return count >= segments[seg].min_count and all(
        later.min_count == 0 for later in segments[seg + 1 :]
    )


def _segment_walks(pattern: LineageWalk, ctx: _Context) -> list[tuple[str, tuple[Edge, ...]]]:
    """Every simple path from the subject matching the segments (and containing the kind),
    ending at a node of an end kind: (end node, edges)."""
    found: list[tuple[str, tuple[Edge, ...]]] = []

    def walk(
        node: str, seg: int, count: int, seen_kind: bool, edges: tuple, visited: frozenset
    ) -> None:
        if _can_end(pattern, seg, count) and seen_kind and ctx.kind_of[node] in pattern.end_kinds:
            found.append((node, edges))
        for edge in ctx.out_edges.get(node, ()):
            if edge.to in visited:
                continue
            for nxt_seg, nxt_count in _steps(pattern, seg, count, edge.kind):
                walk(
                    edge.to,
                    nxt_seg,
                    nxt_count,
                    seen_kind or edge.kind == pattern.contains,
                    (*edges, edge),
                    visited | {edge.to},
                )

    walk(ctx.subject, 0, 0, pattern.contains is None, (), frozenset({ctx.subject}))
    return found


def _lineage_candidates(pattern: LineageWalk, ctx: _Context) -> list[_Candidate]:
    """Every simple path matching the segments, then an end edge to S."""
    found = [
        _Candidate(edges=(*edges, edge), match=ctx.named[edge.to])
        for node, edges in _segment_walks(pattern, ctx)
        for edge in ctx.out_edges.get(node, ())
        if edge.kind in pattern.end_parties and edge.to in ctx.named
    ]
    unique = {tuple(e.id for e in c.edges): c for c in found}
    return list(unique.values())


def _walk_set(pattern: LineageWalk, ctx: _Context) -> set[str]:
    """W: the subject plus every node reachable by a prefix of the segments."""
    start = (ctx.subject, 0, 0)
    seen = {start}
    todo = [start]
    while todo:
        node, seg, count = todo.pop()
        for edge in ctx.out_edges.get(node, ()):
            for nxt_seg, nxt_count in _steps(pattern, seg, count, edge.kind):
                state = (edge.to, nxt_seg, nxt_count)
                if state not in seen:
                    seen.add(state)
                    todo.append(state)
    return {node for node, _, _ in seen}


def _lineage_walk(spec: FactSpec, pattern: LineageWalk, ctx: _Context) -> tuple:
    """E18: a segment path to a named-source node; FALSE needs W's coverage and screening."""
    walk_set = _walk_set(pattern, ctx)
    skip_subject = pattern.segments[0].min_count >= 1
    ends = sorted(
        node
        for node in walk_set
        if ctx.kind_of[node] in pattern.end_kinds and not (skip_subject and node == ctx.subject)
    )
    needs = [(node, "lineage") for node in sorted(walk_set)]
    for party in sorted(pattern.end_parties):
        needs += [(node, _PARTY_SCOPE[party]) for node in ends]
    return _derive(spec, ctx, _lineage_candidates(pattern, ctx), needs)


# ---- AFFILIATE_LINEAGE and ASSET_WALK (DS4b-mapping-2) --------------------------------------


def _walker(
    segments: tuple[Segment, ...],
    end_kinds: frozenset[str],
    end_parties: frozenset[Party] = frozenset(),
) -> LineageWalk:
    """A LineageWalk with these segments and end, so the segment-walk helpers can be reused."""
    return LineageWalk(segments=segments, end_kinds=end_kinds, end_parties=end_parties)


def _end_kind_nodes(walker: LineageWalk, walk_set: set[str], ctx: _Context) -> list[str]:
    """End-kind nodes of the walk set; the subject only when the first segment allows zero."""
    skip_subject = walker.segments[0].min_count >= 1
    return sorted(
        node
        for node in walk_set
        if ctx.kind_of[node] in walker.end_kinds and not (skip_subject and node == ctx.subject)
    )


def _affiliate_lineage(spec: FactSpec, pattern: AffiliateLineage, ctx: _Context) -> tuple:
    """A segment path to an end node, its end edge to V outside S, and a controls walk from V
    to an anchor (an S entity matched on an anchor basis). FALSE needs W's lineage, the end
    nodes' developers and providers, controllers on C(V) for every such V and on C(a) for
    every anchor, and the screening."""
    walker = _walker(pattern.segments, pattern.end_kinds, pattern.end_parties)
    walk_set = _walk_set(walker, ctx)
    ends = _end_kind_nodes(walker, walk_set, ctx)
    anchors = sorted(s for s, m in ctx.named.items() if m.basis in pattern.anchor_bases)
    candidates: list[_Candidate] = []
    for node, edges in _segment_walks(walker, ctx):
        for edge in ctx.out_edges.get(node, ()):
            if edge.kind not in pattern.end_parties or edge.to in ctx.named:
                continue
            for anchor in anchors:
                for walk in _affiliate_walks(edge.to, anchor, ctx):
                    path = (*edges, edge, *walk)
                    nodes = _walk_nodes(ctx.subject, path)
                    if len(nodes) == len(set(nodes)):
                        candidates.append(_Candidate(edges=path, match=ctx.named[anchor]))
    unique = list({tuple(e.id for e in c.edges): c for c in candidates}.values())
    needs: list[Need] = [(node, "lineage") for node in sorted(walk_set)]
    for party in sorted(pattern.end_parties):
        needs += [(node, _PARTY_SCOPE[party]) for node in ends]
    outside = sorted(
        {
            edge.to
            for node in ends
            for edge in ctx.out_edges.get(node, ())
            if edge.kind in pattern.end_parties and edge.to not in ctx.named
        }
    )
    for entity in outside + anchors:
        needs += [(member, "controllers") for member in sorted(_closure(entity, ctx))]
    return _derive(spec, ctx, unique, needs)


def _asset_walk(spec: FactSpec, pattern: AssetWalk, ctx: _Context) -> tuple:
    """A segment path (possibly empty) to a node with an asset match to the record. FALSE
    needs W's lineage and the screening."""
    walker = _walker(pattern.segments, pattern.end_kinds)
    candidates = [
        _Candidate(edges=edges, match=ctx.asset_named[node])
        for node, edges in _segment_walks(walker, ctx)
        if node in ctx.asset_named
    ]
    unique = list({tuple(e.id for e in c.edges): c for c in candidates}.values())
    needs: list[Need] = [(node, "lineage") for node in sorted(_walk_set(walker, ctx))]
    return _derive(spec, ctx, unique, needs)


# ---- DEVELOPER_LIMB (D125-D127) -------------------------------------------------------------

_INC_DERIVED_WALK: Final = LineageWalk(
    segments=(_INCORPORATES_1, _DERIVED_1), end_kinds=_MODEL, end_parties=_DEVELOPED
)
_INCORPORATES: Final[frozenset[str]] = frozenset({"incorporates"})

# Limb -> (edge kind its limb edges use, or None; the scope covering D, or None; whether
# that coverage must be upstream) (D127).
_LIMB_EDGES: Final[Mapping[str, tuple[str | None, str | None, bool]]] = {
    "developed_by": (None, None, False),
    "owned_by": ("owns", "owners", False),
    "stake_equity": ("owns", "owners", True),
    "stake_any_basis": ("owns", "owners", True),
    "funded_by": ("funds", "funders", False),
    "funded_through_chain": ("funds", "funders", True),
    "supported_by": ("supports", "supporters", False),
    "supported_through_chain": ("supports", "supporters", True),
}


def _model_tails(node: str, visited: frozenset[str], ctx: _Context) -> list[tuple[Edge, ...]]:
    """Every simple incorporates path from node to a model, avoiding visited nodes."""
    tails: list[tuple[Edge, ...]] = []
    for edge in ctx.out_edges.get(node, ()):
        if edge.kind != "incorporates" or edge.to in visited:
            continue
        if ctx.kind_of[edge.to] == "model":
            tails.append((edge,))
        elif ctx.kind_of[edge.to] == "software":
            for tail in _model_tails(edge.to, visited | {edge.to}, ctx):
                tails.append((edge, *tail))
    return tails


def _is_or_incorporates_walks(ctx: _Context) -> list[tuple[str, tuple[Edge, ...]]]:
    """(end node, edges) for reach is_or_incorporates: walks over incorporates edges to a
    model (one or more steps), or to a software node (zero or more) followed by an
    incorporates path to a model. The whole path is simple."""
    found: list[tuple[str, tuple[Edge, ...]]] = []

    def walk(node: str, edges: tuple[Edge, ...], visited: frozenset[str]) -> None:
        kind = ctx.kind_of[node]
        if kind == "model" and edges:
            found.append((node, edges))
        elif kind == "software":
            for tail in _model_tails(node, visited, ctx):
                found.append((node, (*edges, *tail)))
        for edge in ctx.out_edges.get(node, ()):
            if edge.kind == "incorporates" and edge.to not in visited:
                walk(edge.to, (*edges, edge), visited | {edge.to})

    walk(ctx.subject, (), frozenset({ctx.subject}))
    return found


def _reach_parts(
    reach: str, ctx: _Context
) -> tuple[set[str], set[str], list[tuple[str, tuple[Edge, ...]]]]:
    """The walk set, the end nodes and the candidate walks (end node, edges) of a reach.

    End nodes pass the reach's end test (D125). For is_or_incorporates a software node in
    the walk set is an end node when any incorporates path from it reaches a model.
    """
    if reach == "incorporates_derived":
        walks = _segment_walks(_INC_DERIVED_WALK, ctx)
        return _walk_set(_INC_DERIVED_WALK, ctx), {node for node, _ in walks}, walks
    walk_set = {ctx.subject} | _reach(ctx.subject, ctx.out_edges, _INCORPORATES)
    ends = {
        node
        for node in walk_set
        if ctx.kind_of[node] == "model"
        or (
            ctx.kind_of[node] == "software"
            and any(ctx.kind_of[n] == "model" for n in _reach(node, ctx.out_edges, _INCORPORATES))
        )
    }
    return walk_set, ends, _is_or_incorporates_walks(ctx)


def _developed_by(node: str, ctx: _Context) -> list[Edge]:
    """The node's developed_by edges."""
    return [edge for edge in ctx.out_edges.get(node, ()) if edge.kind == "developed_by"]


def _backer_chains(
    target: str, kind: str, ctx: _Context, keep: Callable[[Edge], bool] = lambda _: True
) -> list[tuple[Edge, ...]]:
    """Every simple path of two or more edges of kind (each passing keep) from an entity in
    S to target, listed from the edge into target outward."""
    found: list[tuple[Edge, ...]] = []

    def walk(node: str, edges: tuple[Edge, ...], visited: frozenset[str]) -> None:
        for edge in ctx.in_edges.get(node, ()):
            if edge.kind != kind or edge.from_ in visited or not keep(edge):
                continue
            chain = (*edges, edge)
            if len(chain) >= 2 and edge.from_ in ctx.named:
                found.append(chain)
            walk(edge.from_, chain, visited | {edge.from_})

    walk(target, (), frozenset({target}))
    return found


def _stake_ok(pattern: DeveloperLimb, edge: Edge) -> bool:
    """An owns edge that meets the limb: any for owned_by; at the threshold for a stake."""
    if not isinstance(edge, OwnsEdge):
        return False
    if pattern.limb == "owned_by":
        return True
    assert pattern.threshold is not None  # the validator requires it for stake limbs
    at_threshold = edge.percent >= pattern.threshold
    return at_threshold and (pattern.limb == "stake_any_basis" or edge.basis == "equity")


def _limb_links(pattern: DeveloperLimb, developer: str, ctx: _Context) -> list[tuple]:
    """(limb edges, match) for each way the limb links developer to S."""
    if pattern.limb == "developed_by":
        return [((), ctx.named[developer])] if developer in ctx.named else []
    kind = _LIMB_EDGES[pattern.limb][0]
    assert kind is not None
    if pattern.limb.endswith("_through_chain"):
        return [
            (chain, ctx.named[chain[-1].from_]) for chain in _backer_chains(developer, kind, ctx)
        ]
    return [
        ((edge,), ctx.named[edge.from_])
        for edge in ctx.in_edges.get(developer, ())
        if edge.kind == kind
        and edge.from_ in ctx.named
        and (kind != "owns" or _stake_ok(pattern, edge))
    ]


def _direct_stakes(developer: str, ctx: _Context) -> list[OwnsEdge]:
    """The owns edges into developer from entities in S."""
    return [
        edge
        for edge in ctx.in_edges.get(developer, ())
        if isinstance(edge, OwnsEdge) and edge.from_ in ctx.named
    ]


def _stake_gaps(
    pattern: DeveloperLimb, developers: Iterable[str], ctx: _Context
) -> tuple[set[str], set[FactGap]]:
    """Legal-gap codes and fact gaps of a stake limb over the developers (D126).

    An unknown basis is a missing fact, not a basis of its own: for each developer for which
    no legal-gap code fires, unknown-basis stakes below the threshold that could bring a
    known basis the limb counts up to the threshold make the fact UNKNOWN (a fact gap, no
    legal-gap code).
    """
    assert pattern.threshold is not None
    threshold = pattern.threshold
    equity_only = pattern.limb == "stake_equity"
    bases = ("equity",) if equity_only else ("equity", "voting")
    codes: set[str] = set()
    found: set[FactGap] = set()

    def chain_link(edge: Edge) -> bool:
        return not equity_only or (isinstance(edge, OwnsEdge) and edge.basis != "voting")

    for developer in sorted(developers):
        developer_codes: set[str] = set()
        if _backer_chains(developer, "owns", ctx, chain_link):
            developer_codes.add(INDIRECT_STAKE_GAP)
        direct = _direct_stakes(developer, ctx)
        below = [edge for edge in direct if edge.percent < threshold]
        for basis in bases:
            same = [edge for edge in below if edge.basis == basis]
            if len(same) >= 2 and sum(edge.percent for edge in same) >= threshold:
                developer_codes.add(STAKE_AGGREGATION_GAP)
        codes |= developer_codes
        if equity_only:
            for edge in direct:
                if edge.basis == "unknown" and edge.percent >= threshold:
                    slots = {
                        "holder": edge.from_,
                        "percent": str(edge.percent),
                        "developer": developer,
                        "edge": edge.id,
                    }
                    found.add(FactGap(code="ownership_basis_unknown", slots=slots))  # type: ignore[arg-type]
        unknown = [edge for edge in below if edge.basis == "unknown"]
        if developer_codes or not unknown:
            continue
        for basis in bases:
            counted = [edge for edge in below if edge.basis == basis] + unknown
            if sum(edge.percent for edge in counted) >= threshold:
                slots = {
                    "holders": tuple(sorted({edge.from_ for edge in counted})),
                    "developer": developer,
                    "threshold": str(threshold),
                    "basis": basis,
                    "edges": tuple(sorted(edge.id for edge in counted)),
                }
                code = "ownership_interests_reach_threshold_only_if"
                found.add(FactGap(code=code, slots=slots))  # type: ignore[arg-type]
    return codes, found


def _developer_limb(spec: FactSpec, pattern: DeveloperLimb, ctx: _Context) -> tuple:
    """D125-D127: a reach to an end node whose developer the limb links to S."""
    walk_set, ends, walks = _reach_parts(pattern.reach, ctx)
    candidates = [
        _Candidate(edges=(*edges, dev, *links), match=match)
        for node, edges in walks
        for dev in _developed_by(node, ctx)
        for links, match in _limb_links(pattern, dev.to, ctx)
    ]
    unique = list({tuple(e.id for e in c.edges): c for c in candidates}.values())
    developers = {dev.to for node in ends for dev in _developed_by(node, ctx)}
    needs: list[Need] = [(node, "lineage") for node in sorted(walk_set)]
    needs += [(node, "developers") for node in sorted(ends)]
    _, scope, upstream = _LIMB_EDGES[pattern.limb]
    if scope is not None:
        needs += [(d, scope, "upstream") if upstream else (d, scope) for d in sorted(developers)]
    codes: set[str] = set()
    fact_gaps: set[FactGap] = set()
    if pattern.limb in _STAKE_LIMBS:
        codes, fact_gaps = _stake_gaps(pattern, developers, ctx)
    return _derive(spec, ctx, unique, needs, legal_gaps=codes, fact_gaps=fact_gaps)


# ---- SUPPLIED ----------------------------------------------------------------------------------


def _supplied(spec: FactSpec, setting: LoadedSetting) -> Derivation:
    """E19: the setting's value and grade, or UNKNOWN when the setting leaves it out."""
    flag_ids = tuple(flag.id for flag in spec.flags)
    item = setting.facts.get(spec.fact)
    if item is None:
        return Derivation(
            fact=spec.fact,
            value=TriValue.UNKNOWN,
            grade=None,
            fact_gaps=(
                FactGap(code="not_in_setting", slots={"setting_id": setting.setting_id}),  # type: ignore[arg-type]
            ),
            flag_ids=flag_ids,
        )
    return Derivation(
        fact=spec.fact, value=item.fact.value, grade=item.fact.grade, flag_ids=flag_ids
    )


# ---- Unassessed paths (D81) ---------------------------------------------------------------------


def _shortest_route(ctx: _Context, edges: Sequence[Edge]) -> tuple[Edge, ...] | None:
    """The shortest simple undirected route from the subject to a target over edges.

    Ties: fewer edges, then smallest sorted edge ids. None if there is no route.
    """
    adjacent: dict[str, list[tuple[Edge, str]]] = {}
    for edge in edges:
        adjacent.setdefault(edge.from_, []).append((edge, edge.to))
        adjacent.setdefault(edge.to, []).append((edge, edge.from_))
    depth = {ctx.subject: 0}
    frontier = [ctx.subject]
    length = None
    while frontier and length is None:
        nxt: list[str] = []
        for node in frontier:
            for _, other in adjacent.get(node, ()):
                if other not in depth:
                    depth[other] = depth[node] + 1
                    nxt.append(other)
                    if other in ctx.targets and length is None:
                        length = depth[other]
        frontier = nxt
    if length is None:
        return None
    routes: list[tuple[Edge, ...]] = []

    def walk(node: str, route: tuple[Edge, ...], visited: frozenset[str]) -> None:
        if len(route) == length:
            if node in ctx.targets:
                routes.append(route)
            return
        for edge, other in adjacent.get(node, ()):
            if other not in visited:
                walk(other, (*route, edge), visited | {other})

    walk(ctx.subject, (), frozenset({ctx.subject}))
    return min(routes, key=lambda r: tuple(sorted(edge.id for edge in r)))


def _unassessed(
    graph: Graph, ctx: _Context, explained: set[str]
) -> tuple[tuple[UnassessedPath, ...], bool]:
    """Routes to a target (S, or the asset-matched nodes other than the subject) left after
    removing every TRUE fact's path edges; at most 20.

    Each reported route's edges are removed before the next search, so the paths share
    no edges and overlapping routes are not all shown: the list is for visibility, not
    completeness. It changes no fact.
    """
    remaining = [edge for edge in graph.edges if edge.id not in explained]
    paths: list[UnassessedPath] = []
    while True:
        route = _shortest_route(ctx, remaining)
        if route is None:
            return tuple(paths), False
        if len(paths) == MAX_UNASSESSED_PATHS:
            return tuple(paths), True
        paths.append(
            UnassessedPath(edges=tuple(UnassessedEdge(id=e.id, kind=e.kind) for e in route))
        )
        used = {edge.id for edge in route}
        remaining = [edge for edge in remaining if edge.id not in used]


# ---- Entry point -----------------------------------------------------------------------------


def _input_problems(
    graph: Graph, subject_id: str, matches: MatchFile, setting: LoadedSetting
) -> list[str]:
    """A4: subject present and software; match file and setting about this graph and subject."""
    problems: list[str] = []
    kind_of = {node.id: node.kind for node in graph.nodes}
    if subject_id not in kind_of:
        problems.append(f"subject {subject_id} does not exist in the graph")
    elif kind_of[subject_id] != _SUBJECT_KIND:
        problems.append(f"subject {subject_id} has kind {kind_of[subject_id]}, not {_SUBJECT_KIND}")
    if matches.graph_id != graph.graph_id:
        problems.append(f"graph_id {matches.graph_id} does not match the graph ({graph.graph_id})")
    if setting.subject != subject_id:
        problems.append(f"setting subject {setting.subject} is not the subject {subject_id}")
    return sorted(problems)


def _record_problems(record: ExcludedSource, omit: frozenset[str]) -> list[str]:
    """The record's (regime, listed_kind) has a table, and every omit entry is in it."""
    table = FACT_TABLES.get((record.regime, record.listed_kind))
    if table is None:
        return [
            f"record {record.id} (regime {record.regime}, listed_kind {record.listed_kind})"
            " has no fact table"
        ]
    names = {spec.fact for spec in table}
    return [
        f"omit: fact {fact} is not in the fact table for record {record.id}"
        for fact in sorted(omit)
        if fact not in names
    ]


def _basis_problems(matches: MatchFile, record: ExcludedSource) -> list[str]:
    """Fail closed (D117 as amended): only the tables in MATCH_BASIS_TABLES read matches on
    a basis other than printed_name."""
    if (record.regime, record.listed_kind) in MATCH_BASIS_TABLES:
        return []
    return [
        f"record {record.id}: match {m.id} has basis {m.basis}; the record's fact table does"
        " not read match bases"
        for m in matches.matches
        if m.excluded_source == record.id and m.basis != _PRINTED_NAME
    ]


def _setting_problems(setting: LoadedSetting) -> list[str]:
    """Each SETTING_IMPLICATIONS pair present in the setting: fact TRUE, other not FALSE."""
    problems: list[str] = []
    for fact, other in SETTING_IMPLICATIONS:
        first, second = setting.facts.get(fact), setting.facts.get(other)
        if first is None or second is None:
            continue
        if first.fact.value is TriValue.TRUE and second.fact.value is TriValue.FALSE:
            problems.append(f"setting {setting.setting_id}: {fact} is true but {other} is false")
    return problems


def derive_facts(
    graph: Graph,
    subject_id: str,
    matches: MatchFile,
    record: ExcludedSource,
    setting: LoadedSetting,
    *,
    omit: frozenset[str] = frozenset(),
) -> FactSet:
    """Derive every fact of the record's table for the software subject, with derivations
    (D75-D81, D123, DS4b-mapping-2). Facts in omit are not derived and do not appear.

    Only matches (entity record) or asset matches (asset record) and the screening for
    record's id count. Any input problem, including a (regime, listed_kind) with no table,
    an omit entry not in the table, an unread match basis or a setting that breaks a
    SETTING_IMPLICATIONS pair, raises one FactsError listing all problems.
    """
    problems = _input_problems(graph, subject_id, matches, setting)
    problems += _record_problems(record, omit)
    problems += _basis_problems(matches, record)
    problems += _setting_problems(setting)
    if problems:
        raise FactsError(problems)
    ctx = _context(graph, subject_id, matches, record)
    derivations: dict[str, Derivation] = {}
    explained: set[str] = set()
    for spec in FACT_TABLES[(record.regime, record.listed_kind)]:
        if spec.fact in omit:
            continue
        pattern = spec.pattern
        best: _Candidate | None = None
        if isinstance(pattern, Supplied):
            derivation = _supplied(spec, setting)
        elif isinstance(pattern, DirectParty):
            derivation, best = _direct_party(spec, pattern, ctx)
        elif isinstance(pattern, AffiliateParty):
            derivation, best = _affiliate_party(spec, pattern, ctx)
        elif isinstance(pattern, DeveloperLimb):
            derivation, best = _developer_limb(spec, pattern, ctx)
        elif isinstance(pattern, AffiliateLineage):
            derivation, best = _affiliate_lineage(spec, pattern, ctx)
        elif isinstance(pattern, AssetWalk):
            derivation, best = _asset_walk(spec, pattern, ctx)
        elif isinstance(pattern, LineageWalk):
            derivation, best = _lineage_walk(spec, pattern, ctx)
        else:
            raise FactsError(
                [f"{spec.fact}: pattern {pattern.type} is not derived by derive_facts"]
            )
        if best is not None:
            explained |= {edge.id for edge in best.edges}
        derivations[spec.fact] = derivation
    facts = {name: Fact(value=d.value, grade=d.grade) for name, d in derivations.items()}
    paths, truncated = _unassessed(graph, ctx, explained)
    return FactSet(
        facts=facts,
        derivations=derivations,
        unassessed_paths=paths,
        unassessed_truncated=truncated,
    )
