"""Final states must have evidence and can never hide an open case (Rule W-411)."""

import asyncio
import json

import httpx
import pytest

from app.pipeline.wikidata_gila_final_states import (
    apply_final_states,
    case_final_state,
    load_final_decisions,
    passage_final_states,
    point_status,
    superseded_receipts,
)
from app.pipeline.wikidata_reference_reader import ReferenceItemReader

_NONE = {"deletion_requests": {}, "decisions": {}}


def _packet(cases, passages=(), receipts=()):
    counts: dict[int, dict[str, int]] = {point: {} for point in range(1, 10)}
    totals: dict[str, int] = {}
    for row in cases:
        for point in row["points"]:
            counts[point][row["disposition"]] = counts[point].get(row["disposition"], 0) + 1
        totals[row["disposition"]] = totals.get(row["disposition"], 0) + 1
    for row in passages:
        counts[9][row["disposition"]] = counts[9].get(row["disposition"], 0) + 1
    for _ in receipts:
        counts[9]["not_checked"] = counts[9].get("not_checked", 0) + 1
    return {
        "cases": list(cases),
        "source_passages": list(passages),
        "receipts_requiring_verification": list(receipts),
        "checked_manuscripts": [{"control_number": "cn1", "qid": "Q1"}],
        "disposition_counts": totals,
        "requirement_coverage": {},
        "email_points": [
            {"point": point, "title": str(point), "status": "", "counts": counts[point]}
            for point in range(1, 10)
        ],
    }


def _case(case_id="source:cn1:1", disposition="manual_review", **changes):
    return {"case_id": case_id, "control_number": "cn1", "qid": "Q1", "points": [5],
            "disposition": disposition, "reason": "person_role_needs_evidence", **changes}


def _passage(key="700:1", tag="700", disposition="not_checked"):
    return {"passage_id": key, "control_number": "cn1", "source_field": tag, "source_key": key,
            "disposition": disposition, "points": [5]}


def test_a_case_on_an_item_of_another_account_is_outside_the_write_scope() -> None:
    row = _case(repair_target_qid="Q9", disposition="repair_required")
    assert case_final_state(row, foreign=frozenset({"Q9"}), deletion={}, decisions={}) == (
        "outside_scope", "item_has_other_creator",
    )


def test_a_case_on_an_item_in_a_deletion_request_is_outside_the_write_scope() -> None:
    row = _case(source_repair={"qid": "Q7"}, disposition="repair_required")
    assert case_final_state(row, foreign=frozenset(), deletion={"Q7": "works"}, decisions={}) == (
        "outside_scope", "item_in_deletion_request",
    )


def test_a_builder_rejection_closes_a_review_case_but_never_a_repair() -> None:
    review = _case(reason="cross_reference_note")
    repair = _case(reason="cross_reference_note", disposition="repair_required")
    assert case_final_state(review, foreign=frozenset(), deletion={}, decisions={}) == (
        "closed", "closed_by_source_W-410",
    )
    assert case_final_state(repair, foreign=frozenset(), deletion={}, decisions={}) is None


def test_a_source_gap_is_closed_by_source() -> None:
    row = _case(classification="absent_in_source", reason="no_physical_extent_in_source")
    assert case_final_state(row, foreign=frozenset(), deletion={}, decisions={}) == (
        "closed", "source_has_no_value",
    )


def test_a_decision_is_void_when_the_item_revision_changes() -> None:
    decision = {"case_id": "source:cn1:1", "state": "closed", "reason": "reviewed",
                "reviewer": "admin", "date": "2026-12-10", "live_revision": 5}
    current = _case(live_revision=5)
    changed = _case(live_revision=6)
    reviewed = {"source:cn1:1": decision}
    assert case_final_state(current, foreign=frozenset(), deletion={}, decisions=reviewed) == (
        "closed", "closed_by_decision:reviewed",
    )
    assert case_final_state(changed, foreign=frozenset(), deletion={}, decisions=reviewed) is None


def test_an_open_review_case_stays_open() -> None:
    assert case_final_state(_case(), foreign=frozenset(), deletion={}, decisions={}) is None


def test_a_passage_is_verified_only_when_every_case_of_its_occurrence_is_verified() -> None:
    passages = [_passage("700:1"), _passage("700:2")]
    cases = [
        _case("a", "verified", occurrence="700:1"),
        _case("b", "verified", occurrence="700:2"),
        _case("c", "manual_review", occurrence="700:2"),
    ]
    passage_final_states(passages, cases)
    assert passages[0]["disposition"] == "verified"
    assert passages[0]["proof_case_ids"] == ["a"]
    assert passages[1]["disposition"] == "not_checked"
    assert passages[1]["reason"] == "source_case_open"


def test_a_subfield_occurrence_links_to_its_field_occurrence() -> None:
    passages = [_passage("650:1", "650")]
    passage_final_states(passages, [_case("a", "verified", occurrence="650:1:1")])
    assert passages[0]["disposition"] == "verified"


def test_a_field_level_case_links_only_to_a_single_occurrence_of_the_field() -> None:
    single = [_passage("300:1", "300")]
    repeated = [_passage("650:1", "650"), _passage("650:2", "650")]
    passage_final_states(single, [_case("a", "verified", source_field="300/655")])
    passage_final_states(repeated, [_case("b", "verified", source_field="650")])
    assert single[0]["disposition"] == "verified"
    assert {row["disposition"] for row in repeated} == {"not_checked"}
    assert {row["reason"] for row in repeated} == {"no_case_for_passage"}


def test_a_passage_with_final_cases_is_closed_and_not_verified() -> None:
    passages = [_passage()]
    passage_final_states(passages, [_case("a", "verified", occurrence="700:1"),
                                    _case("b", "outside_scope", occurrence="700:1")])
    assert passages[0]["disposition"] == "closed"


def test_an_evidence_field_without_a_case_is_closed_by_its_field_fate() -> None:
    passages = [_passage("590:1", "590")]
    passage_final_states(passages, [])
    assert passages[0]["disposition"] == "closed"
    assert passages[0]["reason"] == "field_fate_evidence"


def test_only_project_revisions_after_a_receipt_supersede_it() -> None:
    receipts = [{"qid": "Q1"}, {"qid": "Q2"}, {"qid": "Q3"}, {"qid": "Q4"}]
    users = {"Q1": [6935067, 6935067], "Q2": [6935067, 99], "Q3": None, "Q4": [6935067]}
    assert superseded_receipts(receipts, users, 6935067, {"Q4"}) == {"Q1"}


def test_a_point_is_complete_only_when_every_state_is_final() -> None:
    assert point_status({"verified": 3}) == "verified"
    assert point_status({"verified": 3, "closed": 1, "outside_scope": 2}) == "complete"
    assert point_status({"verified": 3, "closed": 1, "manual_review": 1}) == "manual_review"
    assert point_status({"closed": 1, "not_checked": 1, "repair_required": 1}) == "not_checked"


def test_apply_moves_the_counts_of_each_point() -> None:
    cases = [_case("a", reason="cross_reference_note", points=[3, 6]), _case("b")]
    passages = [_passage("700:9"), _passage("700:1", disposition="verified")]
    packet = _packet(cases, passages, receipts=[{"qid": "Q1"}])
    moves = apply_final_states(packet, [], foreign=frozenset(), decisions=_NONE,
                               superseded={"Q1"})
    points = {row["point"]: row for row in packet["email_points"]}
    assert points[3]["counts"] == {"closed": 1}
    assert points[3]["status"] == "complete"
    assert points[5]["counts"] == {"manual_review": 1}
    assert points[9]["counts"] == {"not_checked": 1, "verified": 1, "closed": 1}
    assert packet["disposition_counts"] == {"closed": 1, "manual_review": 1}
    assert packet["requirement_coverage"]["superseded_repair_receipts"] == 1
    assert packet["requirement_coverage"]["repair_receipts_needing_review"] == 0
    assert packet["all_requirements_final"] is False
    assert moves == {"case_closed": 1, "receipt_closed": 1}


def test_the_reviewed_decision_file_is_valid() -> None:
    data = load_final_decisions()
    assert len(data["deletion_requests"]) == 486
    # The Hannover duplicate (decision of 11 December) binds its record.
    assert data["deletion_requests"]["Q141754492"] == "manuscript_duplicate"
    assert data["deletion_controls"] == {"990001680850205171"}
    # Removed from the works request on 10 December: the build links these works.
    assert {"Q141754956", "Q141754966"}.isdisjoint(data["deletion_requests"])


def test_the_decision_file_rejects_a_decision_without_a_reviewer(tmp_path) -> None:
    path = tmp_path / "decisions.json"
    path.write_text(json.dumps({
        "version": 1, "deletion_requests": {"items": []},
        "decisions": [{"case_id": "x", "state": "closed", "reason": "r", "date": "d"}],
    }))
    with pytest.raises(ValueError, match="reviewer"):
        load_final_decisions(path)


def _history_reader(payload):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["rvstartid"] == "10"
        return httpx.Response(200, json=payload)

    return ReferenceItemReader(
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )


def _history(*rows, more=False):
    page = {"title": "Q1", "ns": 0, "pageid": 1, "revisions": list(rows)}
    return {"query": {"pages": [page]}, **({"continue": {"rvcontinue": "x"}} if more else {})}


def test_the_history_read_returns_the_users_after_the_revision() -> None:
    reader = _history_reader(_history({"revid": 10, "userid": 1}, {"revid": 11, "userid": 6935067}))
    assert asyncio.run(reader.later_revision_users("Q1", 10)) == [6935067]


@pytest.mark.parametrize("payload", [
    _history({"revid": 9, "userid": 1}),
    _history({"revid": 10, "userid": 1}, {"revid": 11, "userhidden": True}),
    _history({"revid": 10, "userid": 1}, more=True),
])
def test_the_history_read_fails_closed(payload) -> None:
    assert asyncio.run(_history_reader(payload).later_revision_users("Q1", 10)) is None


def test_a_role_with_a_named_unknown_value_closes_but_a_guessed_person_stays_open() -> None:
    named = _case(reason="person_authority_needs_evidence", role_value="somevalue")
    linked = _case(reason="person_authority_needs_evidence")
    missing = _case(reason="person_role_needs_evidence", role_value="somevalue")
    assert case_final_state(named, foreign=frozenset(), deletion={}, decisions={}) == (
        "closed", "role_published_without_public_person_W-413",
    )
    assert case_final_state(linked, foreign=frozenset(), deletion={}, decisions={}) is None
    assert case_final_state(missing, foreign=frozenset(), deletion={}, decisions={}) is None


def test_a_record_in_a_deletion_request_is_outside_scope_without_a_resolved_qid() -> None:
    row = _case(qid=None, control_number="990001680850205171", disposition="not_checked",
                reason="manuscript_qid_not_resolved")
    assert case_final_state(row, foreign=frozenset(), deletion={}, decisions={},
                            deletion_controls=frozenset({"990001680850205171"})) == (
        "outside_scope", "item_in_deletion_request",
    )
    assert case_final_state(row, foreign=frozenset(), deletion={}, decisions={}) is None


def _fixed(text):
    return {**_passage("008:1", "008"), "source_text": text}


_008 = "060525s1615    xx      r     000 0 heb d"


def test_a_fixed_field_is_verified_by_its_language_and_year_cases() -> None:
    cases = [
        _case("lang", "verified", property="P407", source_value="heb"),
        _case("date", "verified", property="P571", expected_value="+1615-00-00T00:00:00Z"),
    ]
    passages = [_fixed(_008)]
    passage_final_states(passages, cases)
    assert passages[0]["disposition"] == "verified"
    assert passages[0]["proof_case_ids"] == ["date", "lang"]


def test_a_fixed_field_stays_open_without_both_exact_cases() -> None:
    lang = _case("lang", "verified", property="P407", source_value="heb")
    other_year = _case("date", "verified", property="P571", expected_value="+1616-00-00T00:00:00Z")
    year = "+1615-00-00T00:00:00Z"
    open_date = _case("date", "manual_review", property="P571", expected_value=year)
    for cases, text in (
        ([lang, other_year], _008),
        ([lang], _008),
        ([lang, open_date], _008),
        ([lang, other_year], _008.replace("s1615", "q1615")),
        ([lang, other_year], _008.replace("s1615", "s16uu")),
    ):
        passages = [_fixed(text)]
        passage_final_states(passages, cases)
        assert passages[0]["disposition"] == "not_checked"


def test_the_reviewed_decision_closes_the_removed_claims_of_q141747170() -> None:
    data = load_final_decisions()
    row = _case("source:990000885680205171:evidence:650:1:1", "repair_required",
                control_number="990000885680205171", source_value="Jewish sermons, Hebrew",
                qid="Q141747170", reason="source_statement_missing")
    state = case_final_state(row, foreign=frozenset(), deletion=data["deletion_requests"],
                             decisions=data["decisions"])
    reason = "closed_by_decision:claim_removed_in_november_2026_stays_removed_W-402"
    assert state == ("closed", reason)
    changed = {**row, "source_value": "Another heading"}
    assert case_final_state(changed, foreign=frozenset(), deletion=data["deletion_requests"],
                            decisions=data["decisions"]) is None


def _ref(cn="cn1"):
    return [{"snaks": {"P3959": [{"snaktype": "value", "datavalue": {"value": cn}}]}}]


def _snak(value):
    data = {"id": value} if str(value).startswith("Q") else value
    return {"snaktype": "value", "datavalue": {"value": data}}


def _holding(holder, mark=None):
    subfields = [{"code": "a", "value": holder}]
    if mark:
        subfields.append({"code": "z", "value": mark})
    return {"tag": "942", "occurrence": 2, "subfields": subfields}


def _owner_claim(target, mark, *, name=None, cn="cn1"):
    qualifiers = {"P217": [_snak(mark)]}
    if name:
        qualifiers["P1932"] = [_snak(name)]
    return {"id": "Q1$owner", "mainsnak": _snak(target), "qualifiers": qualifiers,
            "references": _ref(cn)}


def test_a_former_holding_is_proved_by_a_cited_claim_with_its_shelfmark_and_holder() -> None:
    from app.pipeline.wikidata_gila_final_states import holding_passage_proof

    people = {"Q7": {"labels": {"en": {"value": "Nehemia Allony"}}, "aliases": {}}}
    entity = {"claims": {"P3342": [_owner_claim("Q7", "Ms. 161")]}}
    field = _holding("Allony, Nehemia", "Ms. 161")
    assert holding_passage_proof(field, entity, "cn1", people) == ["Q1$owner"]
    named = {"claims": {"P3342": [_owner_claim("Q9", "Ms. 161", name="Allony, Nehemia")]}}
    assert holding_passage_proof(field, named, "cn1", {}) == ["Q1$owner"]


def test_a_holding_with_another_shelfmark_holder_or_record_is_not_proved() -> None:
    from app.pipeline.wikidata_gila_final_states import holding_passage_proof

    people = {"Q7": {"labels": {"en": {"value": "Nehemia Allony"}}, "aliases": {}}}
    field = _holding("Allony, Nehemia", "Ms. 161")
    for claim in (
        _owner_claim("Q7", "Ms. 162"),
        _owner_claim("Q8", "Ms. 161"),
        _owner_claim("Q7", "Ms. 161", cn="other"),
    ):
        assert holding_passage_proof(field, {"claims": {"P3342": [claim]}}, "cn1", people) is None


def test_a_shelfmark_with_a_terminal_period_is_proved_by_its_published_form() -> None:
    # Q141746870: MARC writes `Ms. B 73 Sup.`; the ingest removes the terminal period, so
    # the item has `Ms. B 73 Sup`.
    from app.pipeline.wikidata_gila_final_states import holding_passage_proof

    people = {"Q7": {"labels": {"en": {"value": "Nehemia Allony"}}, "aliases": {}}}
    entity = {"claims": {"P3342": [_owner_claim("Q7", "Ms. B 73 Sup")]}}
    assert holding_passage_proof(_holding("Allony, Nehemia", "Ms. B 73 Sup."), entity, "cn1", people) == ["Q1$owner"]
    assert holding_passage_proof(_holding("Allony, Nehemia", "Ms. B 74 Sup."), entity, "cn1", people) is None
    assert holding_passage_proof(_holding("Allony, Nehemia", "."), entity, "cn1", people) is None


def test_a_proved_holding_passage_is_never_better_than_its_record_cases() -> None:
    people = {"Q7": {"labels": {"en": {"value": "Nehemia Allony"}}, "aliases": {}}}
    entities = {"Q1": {"claims": {"P3342": [_owner_claim("Q7", "Ms. 161")]}}, **people}

    def passages():
        return [
            {**_passage("942:1", "942"), "qid": "Q1", "source_occurrence": _holding("Other", "X")},
            {**_passage("942:2", "942"), "qid": "Q1",
             "source_occurrence": _holding("Allony, Nehemia", "Ms. 161")},
        ]

    rows = passages()
    passage_final_states(rows, [], entities=entities)
    assert [row["disposition"] for row in rows] == ["not_checked", "verified"]
    assert rows[1]["proof_statement_ids"] == ["Q1$owner"]

    rows = passages()
    open_case = _case("label", "manual_review", source_field="100/245/942")
    passage_final_states(rows, [open_case], entities=entities)
    assert rows[1]["disposition"] == "not_checked" and rows[1]["reason"] == "source_case_open"


def test_a_holder_field_is_proved_only_by_a_claim_for_its_role() -> None:
    collection = {"id": "Q1$c", "mainsnak": _snak("Q188915"), "references": _ref()}
    entities = {"Q1": {"claims": {"P195": [collection]}},
                "Q188915": {"labels": {"en": {"value": "National Library of Israel"}},
                            "aliases": {}}}

    def field(role):
        return {**_passage("710:1", "710"), "qid": "Q1", "source_occurrence": {
            "tag": "710", "occurrence": 1, "subfields": [
                {"code": "a", "value": "National Library of Israel"}, {"code": "e", "value": role},
            ]}}

    rows = [field("current owner")]
    passage_final_states(rows, [], entities=entities)
    assert rows[0]["disposition"] == "verified" and rows[0]["proof_statement_ids"] == ["Q1$c"]
    for role in ("former owner", "author"):
        rows = [field(role)]
        passage_final_states(rows, [], entities=entities)
        assert rows[0]["disposition"] == "not_checked"


def test_the_decisions_of_11_december_close_roles_without_a_claim_and_bibliography_notes() -> None:
    def state(**changes):
        return case_final_state(_case(**changes), foreign=frozenset(), deletion={}, decisions={})

    assert state(person_role="unassigned") == ("closed", "no_role_in_source_decision_2026-12-11")
    subject = state(person_role="subject")
    assert subject == ("closed", "subject_person_without_proved_item_decision_2026-12-11")
    assert state(person_role="sender") is None
    assert state(person_role="unassigned", reason="person_authority_needs_evidence") is None
    note = state(reason="bibliographic_source_identity_unresolved")
    assert note == ("closed", "closed_by_source_bibliography_note_evidence")
    assert state(reason="bibliographic_source_identity_unresolved",
                 disposition="repair_required") is None


def test_an_approved_note_type_closes_a_marc_500_note_without_a_case() -> None:
    def note(text, key="500:1"):
        return {**_passage(key, "500"), "source_text": text}

    rows = [note("נושא נוסף: קבלה", "500:1"), note('בכה"י "ספר הזהר"', "500:2"),
            note("עם ניקוד.", "500:3"), note("בסוף כה\"י שיר", "500:4"),
            note("כולל תפלות", "500:5"), note("בניקוד עליון.", "500:6")]
    passage_final_states(rows, [])
    # Rule W-430 (2026-12-12) adds located notes and contents lists. Rule W-435
    # (decision D1 of 2026-12-13) closes a free note as catalogue evidence.
    assert {row["disposition"] for row in rows} == {"closed"}
    assert rows[3]["reason"] == "catalogue_note_located_note"
    assert rows[0]["reason"] == "catalogue_note_additional_subject"
    assert rows[5]["reason"] == "catalogue_note_free_text_has_no_property"

    linked = [note("עם ניקוד.", "500:1")]
    passage_final_states(linked, [_case("open", "manual_review", occurrence="500:1:1")])
    assert linked[0]["disposition"] == "not_checked"


def test_cases_that_the_sources_cannot_prove_close_with_their_reason() -> None:
    def state(**changes):
        return case_final_state(_case(**changes), foreign=frozenset(), deletion={}, decisions={})

    assert state(reason="descriptive_work_identity_is_source_scoped") == (
        "closed", "closed_by_source_not_provable_title_describes_one_record",
    )
    assert state(reason="person_role_scope_unresolved")[1].endswith("source_has_no_folios")
    assert state(reason="physical_extent_not_numeric")[1].endswith("extent_is_not_a_number")
    data = load_final_decisions()
    reasons = {row["reason"] for row in data["decisions"].values()}
    assert {"not_provable_no_authority_record", "not_provable_homonym_in_authority_file",
            "not_provable_place_role_not_stated"} <= reasons
    # A case without a source value (a stale catalogue edit) says so explicitly.
    assert all((row.get("source_value") or row.get("source_value_absent")) and row.get("control_number")
               for row in data["decisions"].values())


def test_an_unknown_holder_passage_takes_the_state_of_the_record_holding_cases() -> None:
    def holding(name, mark=None):
        subfields = [{"code": "a", "value": name}, *([{"code": "z", "value": mark}] if mark else [])]
        return {**_passage("942:1", "942"), "source_occurrence": {"tag": "942", "subfields": subfields}}

    verified = _case("source:cn1:0", "verified", points=[1],
                     reason="holding_associations_require_original_occurrences")
    open_case = {**verified, "disposition": "manual_review"}
    for name in ("Unknown Library", "Private Collection"):
        passage = holding(name)
        passage_final_states([passage], [verified])
        assert passage["disposition"] == "verified", name
        assert passage["proof_case_ids"] == ["source:cn1:0"]
    for passage, cases in (
        (holding("Unknown Library"), [open_case]),
        (holding("Unknown Library", "Ms. 3"), [verified]),
        (holding("The British Library"), [verified]),
    ):
        passage_final_states([passage], cases)
        assert passage["disposition"] == "not_checked"


@pytest.mark.parametrize("mark,expected", [
    ("Ms. EMC ----", "closed"), ("Ms. ?", "closed"), ("Ms. 3", "not_checked"), ("Ms. 3 (old no.)", "not_checked"),
])
def test_a_942_placeholder_shelfmark_passage_closes(mark, expected) -> None:
    subfields = [{"code": "a", "value": "The British Library"}, {"code": "z", "value": mark}]
    passage = {**_passage("942:1", "942"), "source_occurrence": {"tag": "942", "subfields": subfields}}
    passage_final_states([passage], [])
    assert passage["disposition"] == expected


def test_the_record_place_closes_when_each_751_case_of_the_record_is_final() -> None:
    record_place = _case("p", reason="production_place_not_resolved", points=[7], source_field="751/260")
    final = _case("a", "verified", points=[7], source_field="751")
    open_place = _case("b", points=[7], source_field="751", control_number="cn2")
    other = {**record_place, "case_id": "q", "control_number": "cn2"}
    packet = _packet([record_place, final, open_place, other])
    apply_final_states(packet, [], foreign=frozenset(), decisions=_NONE)
    assert record_place["disposition"] == "closed"
    assert record_place["completion_reason"] == "record_place_follows_its_final_751_cases_W-437"
    assert other["disposition"] == "manual_review"


def test_a_reviewed_decision_closes_only_a_passage_without_a_case_and_with_its_source() -> None:
    decisions = {"passage:740:1": {
        "case_id": "passage:740:1", "state": "closed", "reason": "not_provable_no_work_item",
        "control_number": "cn1", "source_value": "אגדתא דאסתר",
    }}

    def title(text):
        return {**_passage("740:1", "740"), "source_text": text}

    closed = title("אגדתא דאסתר")
    passage_final_states([closed], [], decisions=decisions)
    assert closed["disposition"] == "closed"
    assert closed["reason"] == "closed_by_decision:not_provable_no_work_item"
    changed = title("אגדתא דאסתר (קטע)")
    passage_final_states([changed], [], decisions=decisions)
    assert changed["disposition"] == "not_checked"
    linked = title("אגדתא דאסתר")
    passage_final_states([linked], [_case("open", occurrence="740:1:1")], decisions=decisions)
    assert linked["disposition"] == "not_checked" and linked["reason"] == "source_case_open"


def test_each_language_code_passage_links_to_the_p407_case_with_its_code() -> None:
    rows = [{**_passage("041:1", "041"), "source_text": "heb"},
            {**_passage("041:2", "041"), "source_text": "jrb"}]
    cases = [_case("heb", "verified", property="P407", source_value="heb", source_field="041"),
             _case("jrb", "manual_review", property="P407", source_value="jrb", source_field="041")]
    passage_final_states(rows, cases)
    assert rows[0]["disposition"] == "verified" and rows[0]["proof_case_ids"] == ["heb"]
    assert rows[1]["disposition"] == "not_checked" and rows[1]["open_case_ids"] == ["jrb"]


def test_approved_561_and_340_note_types_close_and_a_free_note_closes_as_evidence() -> None:
    rows = [
        {**_passage("561:1", "561"), "source_text": "לפנים בספריית ששון, מס' 12."},
        {**_passage("561:2", "561"), "source_text": "ציון בעלים (דף 1א): משה"},
        {**_passage("340:1", "340"), "source_text": "אוטוגרף."},
        {**_passage("340:2", "340"), "source_text": "הכתיבה יפה מאד"},
    ]
    passage_final_states(rows, [])
    assert {row["disposition"] for row in rows} == {"closed"}
    assert rows[0]["reason"] == "catalogue_note_former_owner_note"
    assert rows[3]["reason"] == "catalogue_note_free_text_has_no_property"


def test_a_catalogue_number_closes_only_with_one_cited_p528_claim() -> None:
    def passage(number="1829"):
        return {**_passage("942:2", "942"), "qid": "Q1", "source_occurrence": {"tag": "942", "subfields": [
            {"code": "a", "value": "Catalogue Neubauer"}, {"code": "z", "value": number}]}}

    ref = [{"snaks": {"P3959": [{"property": "P3959", "snaktype": "value", "datavalue": {"value": "cn1"}}]}}]

    def entity(*claims):
        return {"Q1": {"id": "Q1", "claims": {"P528": [
            {"id": f"Q1${i}", "rank": "normal", "references": refs,
             "mainsnak": {"property": "P528", "snaktype": "value", "datavalue": {"value": value}}}
            for i, (value, refs) in enumerate(claims)]}}}

    row = passage()
    passage_final_states([row], [], entities=entity(("1829", ref)))
    assert row["disposition"] == "closed"
    assert row["reason"] == "catalogue_number_published_catalogue_has_no_item"
    for entities in (entity(("1830", ref)), entity(("1829", [])), entity(("1829", ref), ("1829", ref))):
        row = passage()
        passage_final_states([row], [], entities=entities)
        assert row["disposition"] == "not_checked"


def test_an_added_title_verifies_through_one_cited_work_link_with_that_title() -> None:
    ref = [{"snaks": {"P3959": [{"property": "P3959", "snaktype": "value", "datavalue": {"value": "cn1"}}]}}]

    def passage(title="אגדתא דאסתר"):
        return {**_passage("740:1", "740"), "qid": "Q1",
                "source_occurrence": {"tag": "740", "subfields": [{"code": "a", "value": title}]}}

    def link(target, refs=ref):
        return {"id": f"Q1${target}", "rank": "normal", "references": refs,
                "mainsnak": {"property": "P1574", "snaktype": "value",
                             "datavalue": {"value": {"entity-type": "item", "id": target}}}}

    work = {"id": "Q7", "labels": {"he": {"language": "he", "value": "אגדתא דאסתר."}}, "claims": {}}
    other = {"id": "Q8", "labels": {"he": {"language": "he", "value": "מדרש אחר"}}, "claims": {}}

    def entities(*links):
        return {"Q1": {"id": "Q1", "claims": {"P1574": list(links)}}, "Q7": work, "Q8": other,
                "Q9": {**work, "id": "Q9"}}

    row = passage()
    passage_final_states([row], [], entities=entities(link("Q7"), link("Q8")))
    assert row["disposition"] == "verified" and row["proof_statement_ids"] == ["Q1$Q7"]
    romanized = {**_passage("880:1", "880"), "qid": "Q1", "source_occurrence": {"tag": "880", "subfields": [
        {"code": "6", "value": "245-01/(B"}, {"code": "a", "value": "אגדתא דאסתר :"}]}}
    passage_final_states([romanized], [], entities=entities(link("Q7")))
    assert romanized["disposition"] == "verified"
    other_link = {**romanized, "source_occurrence": {"tag": "880", "subfields": [
        {"code": "6", "value": "100-01/(B"}, {"code": "a", "value": "אגדתא דאסתר"}]}, "disposition": "not_checked"}
    passage_final_states([other_link], [], entities=entities(link("Q7")))
    assert other_link["disposition"] == "not_checked"
    for links, deleted in (
        ((link("Q7", refs=[]),), frozenset()),
        ((link("Q8"),), frozenset()),
        ((link("Q7"), link("Q9")), frozenset()),
        ((link("Q7"),), frozenset({"Q7"})),
    ):
        row = passage()
        passage_final_states([row], [], entities=entities(*links), deleted=deleted)
        assert row["disposition"] == "not_checked", (links, deleted)


def test_a_field_level_place_case_links_to_the_751_passage_with_its_heading() -> None:
    def place(key, heading):
        return {**_passage(key, "751"), "source_occurrence": {"tag": "751", "subfields": [
            {"code": "a", "value": heading}, {"code": "e", "value": "place of writing"}]}}

    case = _case("fact:1", "verified", points=[7], source_field="751", property="P1071",
                 source_value="Istanbul (Turkey)")
    rows = [place("751:1", "Istanbul (Turkey)"), place("751:2", "Gallipoli (Turkey)")]
    passage_final_states(rows, [case])
    assert [row["disposition"] for row in rows] == ["verified", "not_checked"]
    assert rows[0]["proof_case_ids"] == ["fact:1"]

    twice = [place("751:1", "Istanbul (Turkey)"), place("751:2", "Istanbul (Turkey)")]
    passage_final_states(twice, [case])
    assert [row["disposition"] for row in twice] == ["not_checked", "not_checked"]
