from app.pipeline.wikidata_gila_final_states import passage_final_states
from app.pipeline.wikidata_gila_reviewed_links import (
    approved_title,
    closed_holder,
    holder_patches,
    reviewed_holder,
    title_link_patches,
    uniform_title_case_state,
    uniform_title_key,
)

CN = "990000559760205171"
REF = [{"snaks": {"P3959": [{"property": "P3959", "snaktype": "value", "datavalue": {"value": CN}}]}}]


def _field(tag, occurrence, *subfields, indicator="1"):
    return {"tag": tag, "occurrence": occurrence, "indicators": [indicator, " "],
            "subfields": [{"code": code, "value": value} for code, value in subfields]}


def _snak(pid, value):
    data = {"entity-type": "item", "id": value} if str(value).startswith("Q") else value
    return {"property": pid, "snaktype": "value", "datavalue": {"value": data}}


def _claim(pid, value, refs=REF, claim_id="Q1$1"):
    return {"id": claim_id, "rank": "normal", "mainsnak": _snak(pid, value), "references": refs, "qualifiers": {}}


def _entity(**claims):
    return {"id": "Q1", "lastrevid": 7, "claims": {"P3959": [_claim("P3959", CN)], **claims}}


PSALMS = _field("730", 1, ("a", 'תנ"ך.'), ("p", "תהלים."), ("k", "כתב יד"), ("9", "heb"),
                ("8", "PreferredLanguageHeading"))
LAMENTATIONS = _field("730", 1, ("a", 'תנ"ך.'), ("p", "איכה."), ("l", "ערבית-יהודית."))


def test_a_uniform_title_key_omits_the_form_and_the_heading_marker():
    assert uniform_title_key('תנ"ך. תהלים. כתב יד heb PreferredLanguageHeading') == uniform_title_key('תנ"ך. תהלים.')
    assert approved_title(PSALMS, CN, "730")["qid"] == "Q41064"
    assert approved_title(LAMENTATIONS, CN, "730")["action"] == "close"


def test_a_uniform_title_case_verifies_with_the_cited_link_and_closes_without_a_work():
    linked = _entity(P1574=[_claim("P1574", "Q41064", claim_id="Q1$9")])
    state = uniform_title_case_state(CN, [PSALMS], linked)
    assert state["verified"] is True and state["verified_matches"] == [{"statement_id": "Q1$9", "value": "Q41064"}]
    assert uniform_title_case_state(CN, [PSALMS], _entity())["reason"] == "approved_uniform_title_waits_for_write"
    uncited = _entity(P1574=[_claim("P1574", "Q41064", refs=[])])
    assert "verified" not in uniform_title_case_state(CN, [PSALMS], uncited)
    assert uniform_title_case_state(CN, [LAMENTATIONS], _entity())["reason"] == "uniform_title_closed_by_reviewed_table"
    unknown = _field("730", 1, ("a", "כותרת שלא נבדקה."))
    assert uniform_title_case_state(CN, [PSALMS, unknown], linked) == {}


def test_the_planner_links_an_approved_title_once_and_never_a_closed_one():
    record = {"001": CN, "marc_occurrences": [PSALMS, {**LAMENTATIONS, "occurrence": 2}]}
    patches = title_link_patches(record, _entity(), CN, lambda statement: statement)
    assert [(patch.property_id, patch.value) for patch in patches] == [("P1574", "Q41064")]
    assert title_link_patches(record, _entity(P1574=[_claim("P1574", "Q41064")]), CN, lambda s: s) == []


def test_a_reviewed_holder_gets_its_property_with_the_current_shelfmark():
    record = {"001": CN, "marc_occurrences": [
        _field("942", 1, ("a", "The Ben Zvi Institute"), ("z", "Ms. 1100")),
        _field("942", 2, ("a", "The Ben Zvi Institute"), ("z", "Acc. 4"), indicator="4"),
        _field("710", 1, ("a", "The Ben Zvi Institute"), ("e", "current owner")),
    ]}
    assert reviewed_holder("The Ben Zvi Institute")["qid"] == "Q99770351"
    [patch] = holder_patches(record, _entity(), CN, lambda statement: statement)
    assert (patch.property_id, patch.value) == ("P195", "Q99770351")
    assert patch.qualifiers == [{"property": "P217", "value": "Ms. 1100", "type": "string"}]
    assert holder_patches(record, _entity(P195=[_claim("P195", "Q99770351")]), CN, lambda s: s) == []


def test_a_reviewed_closure_closes_the_holder_and_the_title_passages():
    holder = {"passage_id": "942:1", "control_number": CN, "source_field": "942", "source_key": "942:1",
              "disposition": "not_checked", "points": [1], "qid": "Q1",
              "source_occurrence": _field("942", 1, ("a", "Berlin."))}
    title = {"passage_id": "730:1", "control_number": CN, "source_field": "730", "source_key": "730:1",
             "disposition": "not_checked", "points": [3], "qid": "Q1", "source_occurrence": LAMENTATIONS,
             "source_text": 'תנ"ך. איכה. ערבית-יהודית.'}
    psalms = {**title, "passage_id": "730:2", "source_key": "730:2", "source_occurrence": PSALMS,
              "source_text": 'תנ"ך. תהלים. כתב יד heb PreferredLanguageHeading'}
    assert closed_holder(holder["source_occurrence"])["action"] == "close"
    entities = {"Q1": _entity(P1574=[_claim("P1574", "Q41064", claim_id="Q1$5")])}
    passage_final_states([holder, title, psalms], [], entities=entities)
    assert holder["disposition"] == "closed" and holder["reason"].startswith("holder_closed_by_reviewed_table")
    assert title["disposition"] == "closed" and title["reason"].startswith("title_closed_by_reviewed_table")
    assert psalms["disposition"] == "verified" and psalms["proof_statement_ids"] == ["Q1$5"]


def test_a_reviewed_sender_fills_the_named_unknown_claim_or_adds_one(monkeypatch):
    from app.pipeline import wikidata_gila_reviewed_links as links
    from app.pipeline.wikidata_gila_corpus_repair import preserves_claim_evidence
    from app.pipeline.wikidata_gila_people_batch import PlannedEdit, repair_claim_builder
    from app.pipeline.wikidata_reviewed_person_roles import ReviewedPersonRole

    proof = ReviewedPersonRole(
        field="700:1", name="בשירי, יחיא", field_digest="x", note_field="700:1", note_digest="x",
        property_id="P3342", person_qid="Q22935567", role_qid="Q10359183",
        urls=("https://www.nli.org.il/he/a-topic/987007",), authority_id="987007",
    )
    monkeypatch.setattr(links, "reviewed_roles", lambda cn, record: (proof,))
    monkeypatch.setattr(links, "approved_person_links", lambda: frozenset({(CN, "700:1", "Q22935567")}))
    unknown = {"id": "Q1$7", "rank": "normal", "references": REF,
               "mainsnak": {"property": "P3342", "snaktype": "somevalue"},
               "qualifiers": {"P1932": [_snak("P1932", "בשירי, יחיא")], "P3831": [_snak("P3831", "Q10359183")]}}
    manuscript = _entity(P3342=[unknown])
    [patch] = links.person_role_patches({}, manuscript, CN, repair_claim_builder())
    assert patch["id"] == "Q1$7" and patch["mainsnak"]["datavalue"]["value"]["id"] == "Q22935567"
    assert len(patch["references"]) == 2
    assert preserves_claim_evidence(PlannedEdit(manuscript, [patch], [], {"Q1": 7}))
    [new] = links.person_role_patches({}, _entity(), CN, repair_claim_builder())
    assert "id" not in new and new["mainsnak"]["datavalue"]["value"]["id"] == "Q22935567"
    done = _entity(P3342=[{**unknown, "mainsnak": _snak("P3342", "Q22935567")}])
    assert links.person_role_patches({}, done, CN, repair_claim_builder()) == []


def test_an_approved_colophon_text_replaces_the_different_text_or_is_added(monkeypatch):
    from app.pipeline import wikidata_gila_reviewed_links as links
    from app.pipeline.wikidata_gila_corpus_repair import preserves_claim_evidence
    from app.pipeline.wikidata_gila_people_batch import PlannedEdit, repair_claim_builder

    note = 'קולופון: "נשלם שנת אתתקצ"ה [=1683]"'
    fixes = {CN: [
        {"control_number": CN, "qid": "Q1", "source_value": note, "action": "replace", "claim_id": "Q1$c",
         "text": 'נשלם שנת אתתקצ"ה [=1683]'},
    ]}
    monkeypatch.setattr(links, "inscription_fixes", lambda: fixes)
    record = {"001": CN, "marc_occurrences": [_field("957", 1, ("a", note))]}
    old = {"id": "Q1$c", "rank": "normal", "references": REF, "qualifiers": {},
           "mainsnak": {"property": "P1684", "snaktype": "value", "datavalue": {
               "type": "monolingualtext", "value": {"text": 'נשלם שנת אתתקצ"ה [=1684]', "language": "he"}}}}
    manuscript = _entity(P1684=[old])
    [patch] = links.inscription_patches(record, manuscript, CN, repair_claim_builder())
    assert patch["id"] == "Q1$c" and patch["mainsnak"]["datavalue"]["value"]["text"].endswith("[=1683]")
    assert preserves_claim_evidence(PlannedEdit(manuscript, [patch], [], {"Q1": 7}))
    fixes[CN][0].update(action="add", claim_id=None)
    [added] = links.inscription_patches(record, _entity(), CN, repair_claim_builder())
    assert "id" not in added and added["mainsnak"]["datavalue"]["value"]["text"].endswith("[=1683]")
    assert links.inscription_patches(record, _entity(P1684=[patch]), CN, repair_claim_builder()) == []
    changed = {"001": CN, "marc_occurrences": [_field("957", 1, ("a", "קולופון: אחר"))]}
    assert links.inscription_patches(changed, _entity(), CN, repair_claim_builder()) == []


def test_an_approved_access_link_becomes_one_p973_claim(monkeypatch):
    from app.pipeline import wikidata_gila_reviewed_links as links
    from app.pipeline.wikidata_gila_people_batch import repair_claim_builder

    url = "https://search.rsl.ru/ru/record/01009549991"
    monkeypatch.setattr(links, "access_links", lambda: {CN: [{"control_number": CN, "qid": "Q1", "url": url}]})
    record = {"001": CN, "marc_occurrences": [_field("856", 1, ("u", url))]}
    [patch] = links.access_link_patches(record, _entity(), CN, repair_claim_builder())
    assert patch["mainsnak"]["property"] == "P973" and patch["mainsnak"]["datavalue"]["value"] == url
    assert links.access_link_patches(record, _entity(P973=[_claim("P973", url)]), CN, repair_claim_builder()) == []
    assert links.access_link_patches({"001": CN, "marc_occurrences": []}, _entity(), CN, repair_claim_builder()) == []


def test_an_audited_current_owner_gets_p195_with_its_shelfmark():
    record = {"001": CN, "marc_occurrences": [
        _field("942", 1, ("a", "The National Library of Israel"), ("z", "Ms. Heb. 8")),
        _field("710", 1, ("a", "The National Library of Israel"), ("e", "current owner")),
    ]}
    [patch] = holder_patches(record, _entity(), CN, lambda statement: statement)
    assert (patch.property_id, patch.value) == ("P195", "Q188915")
    assert patch.qualifiers == [{"property": "P217", "value": "Ms. Heb. 8", "type": "string"}]


def test_a_catalogue_number_without_a_p528_claim_gets_one():
    from app.pipeline.wikidata_gila_reviewed_links import catalogue_number_patches

    record = {"001": CN, "marc_occurrences": [_field("942", 1, ("a", "Catalogue Brumer"), ("z", "17"), indicator="3")]}
    [patch] = catalogue_number_patches(record, _entity(), CN, lambda statement: statement)
    assert (patch.property_id, patch.value) == ("P528", "17")
    assert catalogue_number_patches(record, _entity(P528=[_claim("P528", "17")]), CN, lambda s: s) == []


def test_an_access_link_with_a_space_is_not_planned(monkeypatch):
    from app.pipeline import wikidata_gila_reviewed_links as links
    from app.pipeline.wikidata_gila_people_batch import repair_claim_builder

    url = "http://merhav.nli.org.il/primo-explore/search?query=any,contains, 997012813174705171"
    monkeypatch.setattr(links, "access_links", lambda: {CN: [{"control_number": CN, "qid": "Q1", "url": url}]})
    record = {"001": CN, "marc_occurrences": [_field("856", 1, ("u", url))]}
    assert links.access_link_patches(record, _entity(), CN, repair_claim_builder()) == []


def test_a_repeated_reference_block_is_dropped_before_the_write():
    from app.pipeline.wikidata_gila_people_batch import unique_reference_patches

    live = {"hash": "abc", "snaks-order": ["P248", "P3959"], "snaks": {
        "P248": [{"property": "P248", "snaktype": "value", "datatype": "wikibase-item",
                  "datavalue": {"type": "wikibase-entityid", "value": {"id": "Q118384267"}}}],
        "P3959": [{"property": "P3959", "snaktype": "value", "datatype": "external-id",
                   "datavalue": {"type": "string", "value": CN}}]}}
    copy = {"snaks": {
        "P3959": [{"property": "P3959", "snaktype": "value", "datavalue": {"type": "string", "value": CN}}],
        "P248": [{"property": "P248", "snaktype": "value", "datavalue": {"type": "wikibase-entityid", "value": {"id": "Q118384267"}}}]}}
    other = {"snaks": {"P3959": [{"property": "P3959", "snaktype": "value", "datavalue": {"type": "string", "value": "990"}}]}}
    [patch] = unique_reference_patches([{"id": "Q1$1", "references": [live, copy, other]}])
    assert patch["references"] == [live, other]


def test_patches_are_normalized_to_nfc_before_the_write():
    import unicodedata

    from app.pipeline.wikidata_gila_people_batch import nfc_patches

    nfd = unicodedata.normalize("NFD", "Berlin-Tübingen 42")
    [patch] = nfc_patches([{"mainsnak": {"property": "P528", "datavalue": {"type": "string", "value": nfd}}}])
    value = patch["mainsnak"]["datavalue"]["value"]
    assert value == "Berlin-Tübingen 42" and unicodedata.is_normalized("NFC", value)


def test_an_older_reviewed_role_is_never_planned_without_the_approval(monkeypatch):
    from app.pipeline import wikidata_gila_reviewed_links as links
    from app.pipeline.wikidata_gila_people_batch import repair_claim_builder
    from app.pipeline.wikidata_reviewed_person_roles import ReviewedPersonRole

    old = ReviewedPersonRole(
        field="700:3", name="אשנבי, יוסף בן שמואל", field_digest="x", note_field="561:1", note_digest="x",
        property_id="P3342", person_qid="Q141953248", role_qid="Q136357543",
    )
    monkeypatch.setattr(links, "reviewed_roles", lambda cn, record: (old,))
    assert links.person_role_patches({}, _entity(), CN, repair_claim_builder()) == []


def test_a_patch_that_equals_its_live_claim_is_not_written():
    from app.pipeline.wikidata_gila_people_batch import changed_patches

    live = _claim("P3342", "Q9", claim_id="Q1$x")
    entity = _entity(P3342=[live])
    assert changed_patches(entity, [dict(live)]) == []
    changed = {**live, "rank": "preferred"}
    assert changed_patches(entity, [changed]) == [changed]


def test_an_approved_041_language_gets_a_cited_p407_and_then_verifies_the_passage():
    from app.pipeline.wikidata_gila_final_states import language_passage_proof
    from app.pipeline.wikidata_gila_people_batch import repair_claim_builder
    from app.pipeline.wikidata_gila_reviewed_links import language_patches

    cn = "990000000000205171"
    record = {"marc_occurrences": [
        {"tag": "041", "occurrence": 1, "indicators": ["0", " "],
         "subfields": [{"code": "a", "value": "heb"}, {"code": "a", "value": "jrb"}]},
    ]}
    reference = [{"snaks": {"P3959": [{"property": "P3959", "snaktype": "value",
                                       "datavalue": {"value": cn, "type": "string"}}]}}]
    item = {"id": "Q1", "lastrevid": 3, "claims": {
        "P3959": [{"id": "Q1$cn", "rank": "normal", "references": [],
                   "mainsnak": {"property": "P3959", "snaktype": "value", "datavalue": {"value": cn, "type": "string"}}}],
        "P407": [{"id": "Q1$heb", "rank": "normal", "references": reference,
                  "mainsnak": {"property": "P407", "snaktype": "value",
                               "datavalue": {"value": {"entity-type": "item", "id": "Q9288"}, "type": "wikibase-entityid"}}}],
    }}
    patches = language_patches(record, item, cn, repair_claim_builder())
    assert [patch["mainsnak"]["datavalue"]["value"]["id"] for patch in patches] == ["Q37733"]
    assert language_passage_proof("jrb", item, cn) is None
    item["claims"]["P407"].append({**patches[0], "id": "Q1$jrb", "rank": "normal", "references": reference})
    assert language_passage_proof("jrb", item, cn) == ["Q1$jrb"]
    assert language_patches(record, item, cn, repair_claim_builder()) == []
    record["marc_occurrences"][0]["subfields"].append({"code": "a", "value": "lad"})
    assert language_patches(record, item, cn, repair_claim_builder()) == []
