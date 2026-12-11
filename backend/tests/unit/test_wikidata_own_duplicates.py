"""A public CREATE never makes a second copy of an existing item (Rule W-406)."""

from unittest.mock import Mock

import pytest

from app.pipeline import wikidata_own_duplicates as own
from app.pipeline.wikidata_creation_safety import reconcile_creation_identity
from app.publication.wikidata_gateway import MutationConfirmation, _SafeWikidataGatewaySession
from converter.wikidata.item_models import WikidataItem, WikidataStatement
from converter.wikidata.reconciler import (
    PersonIdentityUncertainError,
    ReconciliationUnavailableError,
)

_BASSANI_HMO = "https://mhm-hmo.wikibase.cloud/wiki/Item:Q1198"


def _bassani() -> WikidataItem:
    return WikidataItem(
        local_id="QDraft_Person_bassani",
        entity_type="person",
        labels={"he": "חזקיה מרדכי בן שמואל חיים בסן"},
        descriptions={"en": "Italian rabbi"},
        statements=[
            WikidataStatement("P31", "Q5", "item"),
            WikidataStatement("P214", "61512894", "external-id"),
        ],
    )


def _work() -> WikidataItem:
    return WikidataItem(
        local_id="work:תפלות",
        entity_type="work",
        labels={"he": "תפלות"},
        descriptions={
            "en": "Work preserved in a Hebrew manuscript, attested in NLI record 990000739440205171"
        },
        statements=[
            WikidataStatement("P31", "Q47461344", "item"),
            WikidataStatement("P2093", "Unknown author", "string"),
        ],
    )


def _entity(qid: str, label: str, *, en_description: str = "", human: bool = True) -> dict:
    claims = (
        {"P31": [{"mainsnak": {"datavalue": {"value": {"entity-type": "item", "id": "Q5"}}}}]}
        if human
        else {}
    )
    return {
        "id": qid,
        "labels": {"he": {"language": "he", "value": label}},
        "aliases": {},
        "descriptions": {"en": {"language": "en", "value": en_description}}
        if en_description
        else {},
        "claims": claims,
    }


class _FakeApi:
    def __init__(self, hits: dict[str, list[str]], entities: dict[str, dict]) -> None:
        self.hits = hits
        self.entities = entities
        self.queries: list[str] = []

    def __call__(self, params):
        if params.get("list") == "search":
            query = params["srsearch"]
            self.queries.append(query)
            found = next((qids for needle, qids in self.hits.items() if needle in query), [])
            return {
                "query": {
                    "search": [{"title": qid} for qid in found],
                    "searchinfo": {"totalhits": len(found)},
                }
            }
        ids = params["ids"].split("|")
        return {
            "entities": {qid: self.entities.get(qid, {"id": qid, "missing": True}) for qid in ids}
        }


def _quiet_reconciler() -> Mock:
    reconciler = Mock()
    reconciler.reconcile_person_by_identifiers.return_value = None
    reconciler.person_creation_name_candidates.return_value = ()
    reconciler.reconcile_by_exact_match_uri.return_value = None
    reconciler.reconcile_work_item.return_value = None
    return reconciler


def test_an_inverted_nli_heading_has_the_same_name_key() -> None:
    assert own.name_key("בסן, חזקיה מרדכי בן שמואל חיים") == own.name_key(
        "חזקיה מרדכי בן שמואל חיים בסן"
    )
    assert "בסן חזקיה מרדכי בן שמואל חיים" in own.name_orders("חזקיה מרדכי בן שמואל חיים בסן")
    assert "חזקיה מרדכי בן שמואל חיים בסן" in own.name_orders("בסן, חזקיה מרדכי בן שמואל חיים")


def test_a_person_with_an_inverted_heading_is_held_for_review() -> None:
    api = _FakeApi(
        {'inlabel:"בסן חזקיה מרדכי בן שמואל חיים"': ["Q118924043"]},
        {"Q118924043": _entity("Q118924043", "בסן, חזקיה מרדכי בן שמואל חיים")},
    )
    found = own.find_existing_identity(_bassani(), api_get=api)
    assert found.candidates == ("Q118924043",)
    assert found.qid is None


def test_the_creation_check_refuses_a_person_whose_name_exists(monkeypatch) -> None:
    api = _FakeApi(
        {'inlabel:"בסן חזקיה מרדכי בן שמואל חיים"': ["Q118924043"]},
        {"Q118924043": _entity("Q118924043", "בסן, חזקיה מרדכי בן שמואל חיים")},
    )
    monkeypatch.setattr(own, "_api_get", api)
    with pytest.raises(PersonIdentityUncertainError, match="Q118924043"):
        reconcile_creation_identity(_quiet_reconciler(), _bassani())


def test_a_different_person_with_shared_words_is_not_a_candidate() -> None:
    api = _FakeApi(
        {'inlabel:"חזקיה מרדכי בן שמואל חיים בסן"': ["Q77"]},
        {"Q77": _entity("Q77", "חזקיה מרדכי בן שמואל חיים בסן הלוי")},
    )
    assert own.find_existing_identity(_bassani(), api_get=api) == own.ExistingIdentity()


def test_a_hmo_link_on_an_existing_item_proves_the_identity(monkeypatch) -> None:
    person = _bassani()
    person.statements.append(WikidataStatement("P2888", _BASSANI_HMO, "url"))
    api = _FakeApi({f'haswbstatement:"P2888={_BASSANI_HMO}"': ["Q141757106"]}, {})
    monkeypatch.setattr(own, "_api_get", api)
    assert reconcile_creation_identity(_quiet_reconciler(), person) == (
        "Q141757106",
        "search_p2888",
    )


def test_a_work_with_the_same_title_and_record_description_is_the_same_item() -> None:
    work = _work()
    description = work.descriptions["en"]
    api = _FakeApi(
        {'inlabel:"תפלות"': ["Q141992015", "Q1777205"]},
        {
            "Q141992015": _entity("Q141992015", "תפלות", en_description=description, human=False),
            "Q1777205": _entity("Q1777205", "תפלות", en_description="other record", human=False),
        },
    )
    found = own.find_existing_identity(work, api_get=api)
    assert found.qid == "Q141992015"
    assert api.queries == [f'inlabel:"תפלות" "{description}"']


def test_a_create_in_this_process_blocks_the_same_identity_without_a_search() -> None:
    work = _work()
    own.remember_created(work, "Q142034014")

    def no_search(params):
        raise AssertionError("The memory of CREATE writes must answer first")

    found = own.find_existing_identity(_work(), api_get=no_search)
    assert found == own.ExistingIdentity(qid="Q142034014", method="recent_create")


def _without_viaf(person: WikidataItem) -> WikidataItem:
    person.statements = [row for row in person.statements if row.property_id != "P214"]
    return person


def test_a_remembered_person_name_needs_review() -> None:
    own.remember_created(_without_viaf(_bassani()), "Q141748478")
    found = own.find_existing_identity(_without_viaf(_bassani()), api_get=lambda params: {})
    assert found.candidates == ("Q141748478",)
    assert found.qid is None


def test_a_remembered_authority_id_proves_the_person() -> None:
    own.remember_created(_bassani(), "Q141748478")
    other_name = _bassani()
    other_name.labels = {"he": "שם אחר"}
    found = own.find_existing_identity(other_name, api_get=lambda params: {})
    assert found == own.ExistingIdentity(qid="Q141748478", method="recent_create")


def test_an_authority_id_on_an_existing_person_proves_the_identity() -> None:
    api = _FakeApi({'haswbstatement:"P214=61512894"': ["Q118924043"]}, {})
    found = own.find_existing_identity(_bassani(), api_get=api)
    assert found == own.ExistingIdentity(qid="Q118924043", method="search_p214")


def _manuscript(*, collection: str | None = "Q1549023") -> WikidataItem:
    statements = [
        WikidataStatement("P31", "Q87167", "item"),
        WikidataStatement("P3959", "990001680850205171", "external-id"),
        WikidataStatement("P217", "Ms. Cod. Br. 23", "string"),
    ]
    if collection:
        statements.append(WikidataStatement("P195", collection, "item"))
    return WikidataItem(
        local_id="QDraft_MS_990001680850205171", entity_type="manuscript",
        labels={"en": "Hebrew manuscript"}, descriptions={"en": "Hebrew manuscript"},
        statements=statements,
    )


def _held(qid: str, collection: str | None) -> dict:
    snak = {"datavalue": {"value": {"entity-type": "item", "id": collection}}}
    return {"id": qid, "labels": {}, "aliases": {}, "descriptions": {},
            "claims": {"P195": [{"mainsnak": snak}]} if collection else {}}


def test_two_items_with_the_nli_id_need_a_review() -> None:
    api = _FakeApi({'haswbstatement:"P3959=990001680850205171"': ["Q141754492", "Q134926101"]}, {})
    found = own.find_existing_identity(_manuscript(), api_get=api)
    assert found.qid is None
    assert found.candidates == ("Q134926101", "Q141754492")


def test_a_shelfmark_in_the_same_collection_needs_a_review() -> None:
    api = _FakeApi(
        {'haswbstatement:"P217=Ms. Cod. Br. 23"': ["Q1", "Q2", "Q3"]},
        {"Q1": _held("Q1", "Q1549023"), "Q2": _held("Q2", "Q999"), "Q3": _held("Q3", None)},
    )
    found = own.find_existing_identity(_manuscript(), api_get=api)
    assert found == own.ExistingIdentity(candidates=("Q1", "Q3"), method="search_shelfmark")


def test_a_shelfmark_without_a_named_collection_holds_each_match() -> None:
    api = _FakeApi(
        {'haswbstatement:"P217=Ms. Cod. Br. 23"': ["Q2"]}, {"Q2": _held("Q2", "Q999")},
    )
    found = own.find_existing_identity(_manuscript(collection=None), api_get=api)
    assert found.candidates == ("Q2",)


def test_a_manuscript_with_no_match_can_be_created() -> None:
    api = _FakeApi({}, {})
    assert own.find_existing_identity(_manuscript(), api_get=api) == own.ExistingIdentity()
    assert 'haswbstatement:"P3959=990001680850205171"' in api.queries
    assert 'haswbstatement:"P217=Ms. Cod. Br. 23"' in api.queries


def test_a_search_failure_blocks_the_create() -> None:
    def failure(params):
        raise ReconciliationUnavailableError("The search API is unavailable")

    with pytest.raises(ReconciliationUnavailableError):
        own.find_existing_identity(_bassani(), api_get=failure)


def test_too_many_search_results_cannot_prove_absence() -> None:
    def many(params):
        return {"query": {"search": [], "searchinfo": {"totalhits": 501}}}

    with pytest.raises(ReconciliationUnavailableError, match="too many results"):
        own.find_existing_identity(_bassani(), api_get=many)


def test_a_test_wiki_create_does_not_enter_the_memory() -> None:
    own.remember_created(_work(), "not-a-qid")
    assert own.find_existing_identity(_work(), api_get=_FakeApi({}, {})) == own.ExistingIdentity()


def test_an_invisible_create_is_never_confirmed_as_not_applied() -> None:
    """The 2026-10-17 retry loop: recovery read 'not applied' and sent a new CREATE."""
    outcome = _SafeWikidataGatewaySession._confirmation_outcome(
        MutationConfirmation.not_applied(
            "The strong identity lookup confirms that CREATE did not apply"
        ),
        after_write=False,
    )
    assert outcome.status == "outcome_unknown"
