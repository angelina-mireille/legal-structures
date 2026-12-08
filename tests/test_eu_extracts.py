"""DS5a data: the EU extracts in notes/b1-extracts.md (guidelines and AI Act).

The EU entries are the '###' entries from "## EU guidelines (hash only, short quotes)" up
to "## DHS order (fr-2026-21447)". Quote hashes were computed by scripts/quote_hash.py
(D87), never typed. No test reads the PDFs: they are hash-only and not in the repo (A2).
No legal result is computed here.
"""

import re
from pathlib import Path

import yaml
from quote_hash import EXTRACTS_PATH, extract_text, quote_hash

REPO = Path(__file__).resolve().parent.parent
SOURCES = REPO / "sources"
EU_START = "## EU guidelines (hash only, short quotes)"
EU_END = "## DHS order (fr-2026-21447)"
AI_ACT_HEADING = "## EU AI Act (hash only, short quotes)"

GUIDELINES = "ec-gpai-guidelines-en"
OJ_2024 = "eu-oj-l-2024-1689"
OJ_2026 = "eu-oj-l-2026-1744"
CHECKED_SOURCES = (GUIDELINES, OJ_2024, OJ_2026)
COVER = "Guidelines, cover: date and C-number"
ARTICLE_4 = "Regulation (EU) 2026/1744 Art. 4, first sentence"

_FIELD = re.compile(r"^- ([A-Z][A-Za-z ]*): (.*)$")

# Every EU entry, in file order, with its quote hash (scripts/quote_hash.py). The first 14
# are the entries that existed before DS5a; their hashes did not change (D186).
PINNED: tuple[tuple[str, str], ...] = (
    (
        "Guidelines, cover: date and C-number",
        "sha256:5a6571bfb37031db970c41c6e29e2c8b35ce1cf3dc9d83c15298de43a27c73b2",
    ),
    (
        "Communication, cover: date and C-number",
        "sha256:2ddfbe9ff2597526e9ec03fa743621715b3e3ea510dc350ebe56f12006b4f515",
    ),
    (
        "Communication, last paragraph, first sentence",
        "sha256:605f08769e584d5f36c78df283a52fa879f8e7ac3ba221e1924e98b68026a4d0",
    ),
    (
        "Guidelines para 9, first sentence",
        "sha256:f01ae901349683f3b0d8e0f1fc92757659e6efefae61a59675250dda104d0c40",
    ),
    (
        "Guidelines para 59",
        "sha256:6b6038cf54cff9e59d5a3550398c26c4e7891ab46f687390177ee580665172ff",
    ),
    (
        "Guidelines para 60",
        "sha256:418dbb6f0d0fcab414b9cecd83dc29eb9f821a5b4d41cd4e3762820ef322be15",
    ),
    (
        "Guidelines para 61, condition",
        "sha256:34523bf85343f7ff5016dbb8945300e8129deacbee9602617ae5689c0efd6e18",
    ),
    (
        "Guidelines para 61, first replacement",
        "sha256:bbc376303718c0855323abf1d3bc830ebe343cd1e9bbb6b08aa48d17fd2dc064",
    ),
    (
        "Guidelines para 61, second replacement",
        "sha256:f3fdfa0614e22d1081289d8901c790e5174602225e41166d254b1a26376845f6",
    ),
    (
        "Guidelines para 64, first clause",
        "sha256:237b432140338374f7851c50014604611fdf8d37facf78dfb44f78c082f2f56a",
    ),
    (
        'Guidelines para 65, "That is" sentence, first clause',
        "sha256:393d23238f2de1926e0b4af8785d8fd5805a6b336b9412e1b98a8c559a6c82bd",
    ),
    (
        "Guidelines para 67, first sentence",
        "sha256:fbb6b09b0f5255c61e45ea99c67e8b158fea54eb3b4243b75579e7bbf95f772e",
    ),
    (
        "Guidelines para 68, first sentence",
        "sha256:a12d901ada90f5a47b46aa84d6f1453698c4af362830f73228ba951e4999088e",
    ),
    (
        "Guidelines footnote 13, first sentence",
        "sha256:48c6cd41c857bf5c1e9c62c29b25361afd8e08cb74350c035882e2116e27afd3",
    ),
    (
        "Guidelines footnote 13, second sentence",
        "sha256:ec6f567a13df61cb0b3b0d5b4e79611668d6ff5d1df6e5d62f9bf3819636a60f",
    ),
    (
        "Guidelines para 7, first sentence",
        "sha256:b162d247877ba5839d82df16744f23bf3d98402920c7e25ae433eac821cfafe4",
    ),
    (
        "Guidelines para 17",
        "sha256:07e519d6acbf5162a11235c90e220375c892b8f5f2276537ae90d352458e0e82",
    ),
    (
        "Guidelines para 57, second sentence",
        "sha256:9bbd409a3a3f8f20bf2c6d24f3c9dd4faf9a91305a59729379bdd44c76508ee0",
    ),
    (
        "Guidelines para 57, third sentence",
        "sha256:235794239f61e61d87cb395e0ecea0d77afeab43cf7adfff9a354dc8f51b064b",
    ),
    (
        "Guidelines footnote 12",
        "sha256:2f7c244fbe013c5fe41073039246a5e928c80b858e4153a4e784a7fa2c0d0867",
    ),
    (
        "Guidelines para 115",
        "sha256:d8daed86f26d2c36f53b9dbdf8280ce6a0fb944cb33ad2fe511a5a2312202cfd",
    ),
    (
        "Guidelines para 120, first sentence",
        "sha256:603c3b74b482ae981b0630a341dae7b63653429c7bf6aebd2240ac9ad99e3ce3",
    ),
    (
        "Guidelines, Annex heading A.1",
        "sha256:b93f3dd04e004e389bf4a35648920a13ee814d6c2ebb6d1d447d87365ccdb907",
    ),
    (
        "Guidelines, Annex heading A.2",
        "sha256:a854a8940c46131dfc100ad94854afe106973b68abd120b9c3a56aa4a8a2f297",
    ),
    (
        "AI Act Art. 3(63)",
        "sha256:fed25cf0bc96d14f0c6d7ecb4044675ccd7c8cd1e4dd146a395a916ee894ad3d",
    ),
    (
        "AI Act Chapter V heading",
        "sha256:d1ec34149f94eee060065abe602a31c957406cc2d95c4ff6463502f878682cb6",
    ),
    (
        "AI Act Art. 51(1)",
        "sha256:238cdc7f1ff40de56139b0f45e4063c17f952c32feee9b4a5b7498e3995e40c2",
    ),
    (
        "AI Act Art. 51(2)",
        "sha256:fc1e64e8f9f51f53d748265c5efffd8d2fee396f88b425cb106dc78d948f2e9f",
    ),
    (
        "AI Act Art. 51(3)",
        "sha256:b7bcfd4515d35d1ade963851a2b81d50b6663bd6dc73e11a4f78850ae6a708cc",
    ),
    (
        "AI Act Art. 52(1), first sentence",
        "sha256:d1b8f2af2f65dc9f97cb9853d2f346c708efaeb2f344bac1b7345b772d88d90e",
    ),
    (
        "AI Act Art. 52(1), third sentence",
        "sha256:bdf6820cd2d874f646589efe09bc59c76d15c782e9ffa1d832c88da18f0e0cab",
    ),
    (
        "AI Act Art. 52(2)",
        "sha256:f5b0fb6bf967fa4c221f433fe7c33c8f31a788ec17a6fc8525009491d6556356",
    ),
    (
        "AI Act Art. 52(3)",
        "sha256:ca1343ed2e17f7dda32a1924597b5838228fe11833e88540cc5ff9afc05f006b",
    ),
    (
        "AI Act Art. 52(4), first sentence",
        "sha256:fcd83ff40f196c199dda7ba38766c98005131252b55562b4cf9702111c1b13af",
    ),
    (
        "AI Act Art. 52(5), first sentence",
        "sha256:c655d57433a05beb411f58ef73c77aa63d0ba5ab7748fb541a6d80cb5236663a",
    ),
    (
        "AI Act Art. 52(6)",
        "sha256:5f40cff0c4f6f80e54441b9d8d53f9352f5f3bc53ec54d5fdfa18816356bfdb9",
    ),
    (
        "AI Act Art. 96(1), opening words",
        "sha256:a9cd9fd2c59fe8937c9fa37b6b12aa6b445fe8f8e3be6e5f1bd6f95db17ad076",
    ),
    (
        "AI Act Art. 111(3)",
        "sha256:d1a242213e61f58a7c4dbfd74226e1943ff0e5daafb9745c9dffce181889b208",
    ),
    (
        "AI Act Art. 113, third paragraph, point (b)",
        "sha256:88cf7fcc257455aab06f0ed6f6650c788d82b585047345d061a16614428e0679",
    ),
    (
        "Regulation (EU) 2026/1744 Art. 4, first sentence",
        "sha256:1683e019da62d143a5ba9b6e8362e502b484a28631725e9f00de172384d3a7ed",
    ),
)


# ---- Helpers ------------------------------------------------------------------------


def eu_lines() -> list[str]:
    """The lines of the EU sections of the extracts file."""
    lines = EXTRACTS_PATH.read_text(encoding="utf-8").split("\n")
    return lines[lines.index(EU_START) : lines.index(EU_END)]


def eu_entries() -> list[tuple[str, list[tuple[str, str]], bool]]:
    """(heading, fields in order, in the AI Act section) for every EU entry.

    A field is a '- Name: value' line; continuation lines are not fields.
    """
    found: list[tuple[str, list[tuple[str, str]], bool]] = []
    in_ai_act = False
    for line in eu_lines():
        if line == AI_ACT_HEADING:
            in_ai_act = True
        if line.startswith("### "):
            found.append((line[4:], [], in_ai_act))
        elif found and (field := _FIELD.match(line)):
            found[-1][1].append((field.group(1), field.group(2)))
    return found


def source_id(fields: list[tuple[str, str]]) -> str:
    """The record id of an entry's Source field (before the retrieval note)."""
    return dict(fields)["Source"].split(" ", 1)[0]


# ---- Tests --------------------------------------------------------------------------


def test_eu_headings_in_file_order() -> None:
    """The EU entries are exactly the pinned headings, in order, each heading once."""
    assert [h for h, _, _ in eu_entries()] == [h for h, _ in PINNED]


def test_field_order() -> None:
    """Guidelines and AI Act entries: Source, Page, Capture, Text, an optional Note, For."""
    checked = 0
    for heading, fields, _ in eu_entries():
        if source_id(fields) not in CHECKED_SOURCES:
            continue
        names = [name for name, _ in fields]
        assert names in (
            ["Source", "Page", "Capture", "Text", "For"],
            ["Source", "Page", "Capture", "Text", "Note", "For"],
        ), heading
        checked += 1
    assert checked == 38


def test_page_format() -> None:
    """Guidelines: 'PDF p.1' for the cover, else 'PDF p.<n> / printed p. <m>', m = n - 3.

    AI Act entries: 'PDF p.<n>'.
    """
    for heading, fields, _ in eu_entries():
        sid, page = source_id(fields), dict(fields).get("Page")
        if sid == GUIDELINES:
            if heading == COVER:
                assert page == "PDF p.1"
                continue
            m = re.fullmatch(r"PDF p\.(\d+) / printed p\. (\d+)", page or "")
            assert m, f"{heading}: {page!r}"
            assert int(m.group(2)) == int(m.group(1)) - 3, heading
        elif sid in (OJ_2024, OJ_2026):
            assert re.fullmatch(r"PDF p\.\d+", page or ""), f"{heading}: {page!r}"


def test_quote_hashes_pinned() -> None:
    """Every EU entry's quote hash equals its pinned value."""
    for heading, expected in PINNED:
        assert quote_hash(heading) == expected, heading


def test_ai_act_sources() -> None:
    """Every AI Act entry cites the OJ text of 2024/1689, except Art. 4 of 2026/1744."""
    ai_act = [(h, f) for h, f, in_ai_act in eu_entries() if in_ai_act]
    assert len(ai_act) == 16
    for heading, fields in ai_act:
        assert source_id(fields) == (OJ_2026 if heading == ARTICLE_4 else OJ_2024), heading


def test_every_source_has_a_record() -> None:
    """Every Source id in the EU entries has sources/<id>.yaml with that id."""
    for heading, fields, _ in eu_entries():
        sid = source_id(fields)
        path = SOURCES / f"{sid}.yaml"
        assert path.is_file(), f"{heading}: no record {path.name}"
        assert yaml.safe_load(path.read_text(encoding="utf-8"))["id"] == sid, heading


def test_no_ellipsis_character() -> None:
    """No EU Text contains '…'; '[...]' is the only mark for skipped lines."""
    for heading, _ in PINNED:
        assert "…" not in extract_text(heading), heading
