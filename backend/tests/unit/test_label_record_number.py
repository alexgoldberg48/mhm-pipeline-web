"""Rule W-407 — a work or person name never carries a catalogue record number."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

import converter.wikidata.item_builder  # noqa: F401  (import order)
from app.pipeline import hmo_canonical_wikidata as canonical
from app.pipeline.wikidata_creation_safety import creation_errors
from app.pipeline.wikidata_export_quality_gate import _label_record_number_errors
from converter.wikidata.item_models import WikidataItem


def _entity(entity_type: str, label: str) -> SimpleNamespace:
    return SimpleNamespace(
        labels={"he": label},
        aliases={"he": [label]},
        local_id="QDraft_X",
        control_numbers=["990000403660205171"],
        entity_type=entity_type,
        source_uri="",
        properties={},
        claims=[],
        record_control_numbers=[],
    )


@pytest.mark.parametrize(
    ("entity_type", "label", "expected"),
    [
        ("work", "תכלאל (MS 990000403660205171)", "תכלאל"),
        ("work", "סוד שם המפורש — 990000672460205171", "סוד שם המפורש"),
        ("work", "דרושים — 990001123390205171 (2)", "דרושים"),
        ("person", "יוסף יצחק עמר — 990001089360205171", "יוסף יצחק עמר"),
        ("work", "ספר 1990 - 2000", "ספר 1990 - 2000"),
    ],
)
def test_the_builder_removes_a_record_number_from_names(entity_type, label, expected) -> None:
    labels, aliases = canonical._wikidata_labels_and_aliases(
        _entity(entity_type, label), entity_type
    )
    assert labels == {"he": expected}
    assert not any(
        "99" in value for values in aliases.values() for value in values if value != expected
    )


def test_the_gate_blocks_a_record_number_in_a_work_or_person_name() -> None:
    work = WikidataItem(
        local_id="W1", entity_type="work", labels={"he": "תכלאל (MS 990000403660205171)"}
    )
    person = WikidataItem(
        local_id="P1",
        entity_type="person",
        labels={"he": "יוסף"},
        aliases={"he": ["יוסף — 990001089360205171"]},
    )
    errors = _label_record_number_errors([work, person])
    assert [e.split(" ", 2)[:2] for e in errors] == [
        ["LABEL_RECORD_NUMBER", "W1:"],
        ["LABEL_RECORD_NUMBER", "P1:"],
    ]


def test_a_manuscript_designation_may_cite_its_record() -> None:
    manuscript = WikidataItem(
        local_id="M1",
        entity_type="manuscript",
        labels={"he": "כתב יד עברי, 990001191370205171"},
    )
    assert _label_record_number_errors([manuscript]) == []


def test_create_refuses_a_work_with_a_record_number_label() -> None:
    work = WikidataItem(
        local_id="W1",
        entity_type="work",
        labels={"he": "תורה (MS 990000539310205171)"},
        descriptions={"en": "Work preserved in a Hebrew manuscript"},
    )
    assert any(error.startswith("LABEL_RECORD_NUMBER") for error in creation_errors(work))
