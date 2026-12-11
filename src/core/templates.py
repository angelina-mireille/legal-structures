"""Every fixed sentence of the renderers (C6, D22), as constants.

The memo is built only from these constants plus rule and fact data. Placeholders in
braces are filled by core.render with str.format. Wording was approved in C6; change it
only with a decision, and tests/test_render.py checks it word for word.
"""

from __future__ import annotations

from typing import Final

# ---- Boilerplate (no rule id) ----------------------------------------------------------

TITLE: Final[str] = "# Assessment of {subject_id} ({subject_kind}) as of {as_of}"
DISCLAIMER: Final[str] = (
    "Prototype analysis, not legal advice. Each line follows from the rules and facts"
    " supplied. Where the interpretations of a rule differ, v0 prefers none of them."
)
NO_AGGREGATION: Final[str] = (
    "Regimes are shown side by side. This memo draws no conclusion across regimes."
)
REGIME_HEADING: Final[str] = "## Regime {regime}"
RULE_HEADING: Final[str] = "### [{id}] {title}"
NOT_IN_EFFECT_HEADING: Final[str] = "## Not in effect on {as_of}"
PROPOSED_HEADING: Final[str] = "## Proposed law not assessed"

# ---- Headings of a rule section's groups (DS6c3), in the order they print ---------------------

HEADING_WARNINGS: Final[str] = "#### Warnings"
HEADING_RESULT: Final[str] = "#### Result"
HEADING_DECISIVE: Final[str] = "#### Decisive facts"
HEADING_OPEN_POINTS: Final[str] = "#### Open points"
HEADING_EXEMPTIONS: Final[str] = "#### Exemptions"
HEADING_NOTES: Final[str] = "#### Notes on the facts"
HEADING_ROUTES: Final[str] = "#### Routes that no fact found true explains"
HEADING_COUNSEL_FLAGS: Final[str] = "#### Counsel flags"
HEADING_SOURCE: Final[str] = "#### Source and dates"

# ---- Result line and the eight outcome labels and sentences -----------------------------

RESULT: Final[str] = "- [{id}] Result: {label}. {sentence}"

LABEL_APPLIES: Final[str] = "APPLIES"
SENTENCE_APPLIES: Final[str] = "On the facts supplied, the conditions of this rule are met."

LABEL_TEST_NOT_MET: Final[str] = "DOES_NOT_APPLY (TEST_NOT_MET)"
SENTENCE_TEST_NOT_MET: Final[str] = (
    "On the facts supplied, the conditions of this rule are not met."
)

LABEL_NOT_BOUND: Final[str] = "DOES_NOT_APPLY (NOT_BOUND)"
SENTENCE_NOT_BOUND: Final[str] = (
    "On the facts supplied, the binding condition in [{binding_id}] is not met, so v0"
    " does not assess the other conditions of this rule."
)

LABEL_EXEMPT: Final[str] = "DOES_NOT_APPLY (EXEMPT)"
SENTENCE_EXEMPT: Final[str] = (
    "On the facts supplied, an exemption applies ({exempted_by}), so this rule does not apply."
)

LABEL_APPLIES_IF_CONFIRMED: Final[str] = "CONDITIONAL (APPLIES_IF_CONFIRMED)"
SENTENCE_APPLIES_IF_CONFIRMED: Final[str] = (
    "The result rests on facts graded only as suspected. If they are confirmed,"
    " the conditions of this rule are met."
)

LABEL_DOES_NOT_APPLY_IF_CONFIRMED: Final[str] = "CONDITIONAL (DOES_NOT_APPLY_IF_CONFIRMED)"
SENTENCE_DOES_NOT_APPLY_IF_CONFIRMED: Final[str] = (
    "The result rests on facts graded only as suspected. If they are confirmed,"
    " the conditions of this rule are not met."
)

LABEL_INSUFFICIENT_FACTS: Final[str] = "INSUFFICIENT_FACTS"
SENTENCE_INSUFFICIENT_FACTS: Final[str] = (
    "The facts supplied are insufficient to assess this rule. The open points are listed below."
)

LABEL_UNSETTLED: Final[str] = "UNSETTLED"
# One UNSETTLED sentence per unsettled_basis class (D238); core.render picks it.
SENTENCE_UNSETTLED_DECIDED_DIFFER: Final[str] = (
    "On the facts supplied, the interpretations of this rule do not all give the same result. The"
    " result and summary of each interpretation are listed below, followed by any decisive facts"
    " and open points for each. v0 expresses no view on the questions of interpretation on which"
    " the summaries differ."
)
SENTENCE_UNSETTLED_PARTLY_OPEN: Final[str] = (
    "The facts supplied show, under at least one interpretation of this rule, whether its"
    " conditions are met. Under at least one other, they are insufficient to assess the rule, or"
    " the result under that interpretation rests on facts graded only as suspected. The result and"
    " summary of each interpretation are listed below, followed by any decisive facts and open"
    " points for each. If the open points are resolved, the interpretations could give the same"
    " result or different results. If they give different results, v0 expresses no view on the"
    " questions of interpretation on which the summaries differ."
)
SENTENCE_UNSETTLED_ALL_OPEN: Final[str] = (
    "The facts supplied do not show, under any interpretation of this rule, whether its conditions"
    " are met: under each, they are insufficient to assess the rule, or the result rests on facts"
    " graded only as suspected. The interpretations' results are not all the same. The result and"
    " summary of each interpretation are listed below, followed by any decisive facts and open"
    " points for each. If the open points are resolved, the interpretations could give the same"
    " result or different results. If they give different results, v0 expresses no view on the"
    " questions of interpretation on which the summaries differ."
)

# ---- Detail lines --------------------------------------------------------------------------

BASE_UNDER_EXEMPTION: Final[str] = (
    "- [{id}] Without the exemption, the result would be {base_label}: {base_sentence}"
)
BINDING_UNRESOLVED: Final[str] = (
    "- [{id}] The facts supplied do not show whether [{binding_id}] binds the subject."
    " Either way, the conditions of this rule are not met."
)
INTERPRETATIONS_AGREE: Final[str] = "- [{id}] Every interpretation of this rule gives this result."
DECISIVE: Final[str] = (
    "- [{id}] Decisive facts (removing any one would change the result): {facts}."
)
NO_DECISIVE: Final[str] = (
    "- [{id}] No single fact is decisive: removing any one fact alone would not change the result."
)
DECISIVE_NONE_ALL_INTERPRETATIONS: Final[str] = (
    "- [{id}] No single fact is decisive under every interpretation."
)
RELEVANCE_CAPPED: Final[str] = (
    "- [{id}] v0 did not narrow this list: it shows every unknown fact the rule reads,"
    " not only those that could change the result."
)
FACTS_TO_CONFIRM: Final[str] = "- [{id}] Facts to confirm: {facts}."
QUESTION_MISSING: Final[str] = "- [{id}] Missing fact: {fact}."
QUESTION_STRONGER: Final[str] = (
    "- [{id}] Stronger evidence needed for {fact}: this rule requires at least {required}."
)

# ---- Interpretations: {name} is the id with underscores as spaces; {Name} capitalised -----

INTERPRETATION: Final[str] = "- [{id}] {Name} interpretation: {label}."
INTERPRETATION_SUMMARY: Final[str] = "- [{id}] Summary of the {name} interpretation: {summary}"
INTERPRETATION_DECISIVE: Final[str] = (
    "- [{id}] Decisive facts under the {name} interpretation (removing any one would"
    " change its result): {facts}."
)
INTERPRETATION_NO_DECISIVE: Final[str] = (
    "- [{id}] No single fact is decisive under the {name} interpretation: removing any"
    " one fact alone would not change its result."
)
INTERPRETATION_RELEVANCE_CAPPED: Final[str] = (
    "- [{id}] Under the {name} interpretation, v0 did not narrow this list: it shows"
    " every unknown fact the interpretation reads, not only those that could change its"
    " result."
)
INTERPRETATION_FACTS_TO_CONFIRM: Final[str] = (
    "- [{id}] Facts to confirm under the {name} interpretation: {facts}."
)
INTERPRETATION_QUESTION_MISSING: Final[str] = (
    "- [{id}] Missing fact under the {name} interpretation: {fact}."
)
INTERPRETATION_QUESTION_STRONGER: Final[str] = (
    "- [{id}] Stronger evidence needed under the {name} interpretation for {fact}: the"
    " interpretation requires at least {required}."
)

# ---- Exemptions ------------------------------------------------------------------------------

EXEMPTION_APPLIED: Final[str] = "- [{id}] Exemption [{ex_id}] applies on the facts supplied."
EXEMPTION_NOT_APPLYING: Final[str] = (
    "- [{id}] Exemption [{ex_id}] does not apply on the facts supplied."
)
EXEMPTION_UNRESOLVED: Final[str] = (
    "- [{id}] Exemption [{ex_id}] is not resolved on the facts supplied ({ex_label}),"
    " so it is not treated as applying."
)
EXEMPTION_D6A_LABEL: Final[str] = "APPLIES, but an exemption to it is open"
EXEMPTION_LABEL_CONDITIONAL: Final[str] = "CONDITIONAL"
EXEMPTION_RELEVANCE_CAPPED: Final[str] = (
    "- [{id}] For exemption [{ex_id}], v0 did not narrow this list: it shows every unknown"
    " fact the exemption reads, not only those that could change its result."
)
EXEMPTION_OPEN_MISSING: Final[str] = (
    "- [{id}] Open point for exemption [{ex_id}]: missing fact {fact}."
)
EXEMPTION_OPEN_STRONGER: Final[str] = (
    "- [{id}] Open point for exemption [{ex_id}]: stronger evidence needed for {fact};"
    " at least {required} is required."
)
EXEMPTION_OPEN_CONFIRM: Final[str] = "- [{id}] Open point for exemption [{ex_id}]: confirm {fact}."

# ---- Clock (the note itself is results.CLOCK_NOTE) -----------------------------------------

CLOCK: Final[str] = "- [{id}] Clock: {amount} {unit} after {trigger}. {note}"
CLOCK_IF_CONFIRMED: Final[str] = (
    " Shown because the conditions of this rule are met if the facts to confirm are confirmed."
)
CLOCK_UNDER_INTERPRETATIONS: Final[str] = (
    " Shown because this rule's conditions are met, or would be met if confirmed, under"
    " these interpretations: {interpretations}."
)

# ---- Status, source and dates ---------------------------------------------------------------

IN_FORCE_UNPUBLISHED: Final[str] = (
    "- [{id}] In force on {as_of} but not published until {published}."
)
# ---- Counsel flags (D72): rule-level, in rule-file order ------------------------------------

COUNSEL_FLAG: Final[str] = "- [{id}] Counsel flag {flag_id}: {text}"

PROPOSED_ASSESSED: Final[str] = (
    "- [{id}] Proposed law, not in force; assessed because proposed rules were included."
)
GUIDANCE_NOT_BINDING: Final[str] = (
    "- [{id}] This rule is based on guidance that describes itself as not binding."
    " v0 expresses no view on the legal effect of that guidance."
)
SOURCE: Final[str] = (
    "- [{id}] Source: {primary}, {source_url} (source record `{source_id}`). Verification:"
    " {status}, last checked {last_verified}."
)
# The renderer adds a final full stop unless the basis already ends with one (W8).
EFFECTIVE: Final[str] = "- [{id}] In effect from {from}. Basis for the dates: {basis}"
EFFECTIVE_UNTIL: Final[str] = (
    "- [{id}] In effect from {from} until, but not including, {to}. Basis for the dates: {basis}"
)
EFFECTIVE_NONE: Final[str] = "- [{id}] No effective date recorded (proposed law)."

# ---- Warnings ----------------------------------------------------------------------------------

WARNING: Final[str] = "- [{id}] Warning {code}: {message}"
HELPER_WARNING: Final[str] = (
    "- [{id}] Warning {code} on [{helper_id}], which this rule relies on: {message}"
)

# ---- List sections -----------------------------------------------------------------------------

NOT_IN_EFFECT: Final[str] = "- [{id}] Not in effect on {as_of}; not assessed."
EXCLUDED_PROPOSED: Final[str] = (
    "- [{id}] Proposed law; not assessed (proposed rules were not included)."
)

# ---- Fact and list formats (D21) -----------------------------------------------------------------

FACT_STATED: Final[str] = "{name} ({value}, {grade})"
FACT_UNKNOWN: Final[str] = "{name} (UNKNOWN)"
FACT_NOT_SUPPLIED: Final[str] = "{name} (not supplied)"
ID_REF: Final[str] = "[{id}]"
LIST_SEPARATOR: Final[str] = ", "

# ---- Presented facts, notes and route reports (DS6c1): used only with a presentation ---------
# {n} is the fact's memo-wide number (DS6c3) and {label} its label from the presentation. In the
# line templates below, {fact} is a fact in one of these forms or its number alone.

PRESENTED_FACT_STATED: Final[str] = "F{n} {label} ({value}, {grade})"
PRESENTED_FACT_UNKNOWN: Final[str] = "F{n} {label} (UNKNOWN)"
PRESENTED_FACT_NOT_SUPPLIED: Final[str] = "F{n} {label} (not supplied)"

# One fact per line, in place of DECISIVE, INTERPRETATION_DECISIVE, FACTS_TO_CONFIRM and
# INTERPRETATION_FACTS_TO_CONFIRM.
DECISIVE_ITEM: Final[str] = "- [{id}] Decisive fact (removing it would change the result): {fact}."
INTERPRETATION_DECISIVE_ITEM: Final[str] = (
    "- [{id}] Decisive fact under the {name} interpretation (removing it would change its"
    " result): {fact}."
)
FACT_TO_CONFIRM_ITEM: Final[str] = "- [{id}] Fact to confirm: {fact}."
INTERPRETATION_FACT_TO_CONFIRM_ITEM: Final[str] = (
    "- [{id}] Fact to confirm under the {name} interpretation: {fact}."
)

# The notes block.
NOTES_FOR: Final[str] = "- [{id}] Notes for {fact}:"
NOTE_RESTS_ON: Final[str] = (
    "- [{id}] Rests on: {role_label} (excluded-source record `{record_id}`)."
)
NOTE_PATH_ONE: Final[str] = "- [{id}] Path (1 link): {route}."
NOTE_PATH_MANY: Final[str] = "- [{id}] Path ({n} links): {route}."
NOTE_MATCH_BASIS: Final[str] = "- [{id}] Match basis for {fact}: {basis}."
NOTE_LEGAL_GAP: Final[str] = "- [{id}] Open question of law (not a gap in the facts). {label}"
NOTE_FACT_GAP: Final[str] = "- [{id}] Gap in the facts (not an open question of law). {label}"
NOTE_FLAG_FACT: Final[str] = "- [{id}] Fact named in a counsel flag below: {fact}."
NOTE_COUNSEL_FLAG: Final[str] = "- [{id}] Counsel flag {flag_id}, for {facts}: {text}"

# The route report; {target} is ROUTE_TARGET filled. A rule section prints one line per role.
ROUTES_NONE: Final[str] = "- [{id}] Routes to {target} that no fact found true explains: none."
ROUTES_LISTED: Final[str] = (
    "- [{id}] Routes to {target} that no fact found true explains: {n}, listed at the end of"
    " regime {regime}."
)
ROUTES_LISTED_TRUNCATED: Final[str] = (
    "- [{id}] Routes to {target} that no fact found true explains: v0 stopped after {max} routes,"
    " which are listed at the end of regime {regime}; others may exist."
)
ROUTE_TARGET: Final[str] = "{role_label} (excluded-source record `{record_id}`)"

# The regime route list (DS6c3), after a regime's last rule section.
REGIME_ROUTES_HEADING: Final[str] = "### Regime {regime}: routes that no fact found true explains"
REGIME_ROUTE: Final[str] = "- Route to {target} that no fact found true explains: {route}."
REGIME_ROUTES_TRUNCATED: Final[str] = (
    "- Routes to {target} that no fact found true explains: v0 stopped after {max} routes; others"
    " may exist."
)

# The regime block of counsel flags that two or more printed rules of the regime carry with the
# same id and text (DS6d1): after the regime's last rule section, before its route list. No
# rule-id prefix. {rules} is the rule ids (ID_REF) in section order, joined by LIST_SEPARATOR
# with AND_SEPARATOR before the last.
REGIME_FLAGS_HEADING: Final[str] = "### Regime {regime}: counsel flags on more than one rule"
REGIME_COUNSEL_FLAG: Final[str] = "- Counsel flag {flag_id}, on {rules}: {text}"
# The last line of a rule section's Counsel flags group when the section has a flag in the
# regime block; {flags} is the section's flag ids in block order, joined by LIST_SEPARATOR.
FLAGS_LISTED: Final[str] = "- [{id}] Counsel flags listed at the end of regime {regime}: {flags}."
AND_SEPARATOR: Final[str] = " and "

# Links in a path or route: {a} the route so far, {b} the node reached. A supports or
# controls link adds its recorded means; a funds or supports link adds its through ids.
LINK_RECORDED: Final[str] = "{a} -[{label}]-> {b}"
LINK_AGAINST: Final[str] = "{a} <-[{label}]- {b}"
LINK_MEANS: Final[str] = '{kind}: "{means}"'
LINK_THROUGH: Final[str] = "{label}; through {ids}"

# A fact's number alone (DS6c3): in NOTE_MATCH_BASIS, in NOTES_FOR when the section printed the
# fact earlier and, joined with LIST_SEPARATOR, in NOTE_COUNSEL_FLAG's {facts}.
FACT_NUMBER: Final[str] = "F{n}"

# The facts list (DS6c3), the last block of a presented memo: one line per number.
FACTS_LIST_HEADING: Final[str] = "## Facts referred to in this memo"
FACTS_LIST_INTRO: Final[str] = (
    "Fact numbers are used only in this memo. The JSON output identifies each fact by the"
    " identifier shown in backticks."
)
FACTS_LIST_STATED: Final[str] = "- F{n} {label} ({value}, {grade}): `{fact}`."
FACTS_LIST_UNKNOWN: Final[str] = "- F{n} {label} (UNKNOWN): `{fact}`."
FACTS_LIST_NOT_SUPPLIED: Final[str] = "- F{n} {label} (not supplied): `{fact}`."
