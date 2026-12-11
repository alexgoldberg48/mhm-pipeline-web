"""Find an item with the same identity before a public CREATE (Rule W-406).

The SPARQL checks read WDQS, which can lag behind Wikidata by hours. A second
CREATE in the same upload then did not see the first item: the account created
136 copies of its own items (audit 2026-12-04). This check reads the Wikidata
search API, which updates within about a minute, and a memory of the CREATE
writes of this process, which updates at once.
"""

from __future__ import annotations

import re
import threading
import time
import unicodedata
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass

import requests

from app.pipeline.wikidata_reference_reader import WIKIDATA_PUBLIC_USER_AGENT
from converter.wikidata.item_models import WikidataItem
from converter.wikidata.reconciler import ReconciliationUnavailableError

_API = "https://www.wikidata.org/w/api.php"
_SEARCH_LIMIT = 500
_MAX_NAME_SEARCHES = 12
_ATTEMPTS = 3
_TIMEOUT_S = 15
_QID = re.compile(r"Q[1-9][0-9]*\Z")
_NAME_PUNCTUATION = re.compile(r"[,;:.()\[\]{}!?־–—-]+")
_SEARCH_UNSAFE = re.compile(r'["\\]')

# Each value of these properties names one entity, for every item type (Rule W-415).
IDENTIFIER_PIDS = ("P3959", "P214", "P8189", "P244", "P227", "P213", "P268")

ApiGet = Callable[[Mapping[str, str]], Mapping[str, object]]


@dataclass(frozen=True)
class ExistingIdentity:
    """The result of the search: one proved item, or candidates for review."""

    qid: str | None = None
    candidates: tuple[str, ...] = ()
    method: str = ""


_recent_lock = threading.Lock()
_recent: dict[tuple[str, ...], str] = {}


def _nfc(text: object) -> str:
    return unicodedata.normalize("NFC", str(text or "")).strip()


def _words(text: object) -> list[str]:
    return _NAME_PUNCTUATION.sub(" ", _nfc(text)).casefold().split()


def name_key(text: object) -> frozenset[str]:
    """Return the word set of a name, so that "בסן, חזקיה" equals "חזקיה בסן"."""
    return frozenset(_words(text))


def name_orders(text: object) -> tuple[str, ...]:
    """Return the search phrases for a name in its order and in the heading order."""
    clean = _nfc(text)
    words = _words(clean)
    if not words:
        return ()
    orders = [words]
    if "," in clean:
        surname, _, rest = clean.partition(",")
        orders.append(_words(rest) + _words(surname))
    if len(words) > 1:
        orders.append(words[-1:] + words[:-1])
        orders.append(words[1:] + words[:1])
    phrases: list[str] = []
    for order in orders:
        phrase = " ".join(order)
        if phrase and phrase not in phrases:
            phrases.append(phrase)
    return tuple(phrases)


def _active_values(item: WikidataItem, pid: str) -> list[str]:
    return [
        _nfc(statement.value)
        for statement in item.statements
        if statement.property_id == pid and statement.rank != "deprecated" and statement.value
    ]


def _collections(item: WikidataItem) -> set[str]:
    """Return each holder that the item names: P195, and P195 on a shelfmark."""
    found = set(_active_values(item, "P195"))
    for statement in item.statements:
        if statement.property_id == "P217" and statement.rank != "deprecated":
            found.update(
                _nfc(row.get("value")) for row in statement.qualifiers or ()
                if row.get("property") == "P195" and row.get("value")
            )
    return found


def _names(item: WikidataItem) -> list[str]:
    names = [label for label in item.labels.values() if _nfc(label)]
    names.extend(alias for aliases in item.aliases.values() for alias in aliases if _nfc(alias))
    return names


def _work_key(item: WikidataItem) -> tuple[str, ...] | None:
    label = _nfc(item.labels.get("he") or item.labels.get("en"))
    description = _nfc(item.descriptions.get("en"))
    if not label or not description:
        return None
    return ("work", label.casefold(), description.casefold())


def identity_keys(item: WikidataItem) -> list[tuple[str, ...]]:
    """Return the keys that identify the item in the memory of CREATE writes."""
    keys: list[tuple[str, ...]] = [("P2888", uri) for uri in _active_values(item, "P2888")]
    keys.extend((pid, value) for pid in IDENTIFIER_PIDS for value in _active_values(item, pid))
    if item.entity_type == "manuscript" and (collections := _collections(item)):
        keys.extend(
            ("P217", value, *sorted(collections)) for value in _active_values(item, "P217")
        )
    if item.entity_type == "person":
        keys.extend(("person", *sorted(key)) for name in _names(item) if (key := name_key(name)))
    if item.entity_type == "work" and (work_key := _work_key(item)):
        keys.append(work_key)
    return keys


def remember_created(item: WikidataItem, qid: str) -> None:
    """Record a successful CREATE, so a later CREATE in this process sees it at once."""
    if not _QID.fullmatch(str(qid or "")):
        return
    with _recent_lock:
        for key in identity_keys(item):
            _recent.setdefault(key, qid)


def forget_created() -> None:
    """Clear the memory of CREATE writes (tests)."""
    with _recent_lock:
        _recent.clear()


def _api_get(params: Mapping[str, str]) -> Mapping[str, object]:
    last_error: Exception | None = None
    for attempt in range(_ATTEMPTS):
        try:
            response = requests.get(
                _API,
                params={**params, "format": "json", "formatversion": "2", "maxlag": "5"},
                headers={"User-Agent": WIKIDATA_PUBLIC_USER_AGENT},
                timeout=_TIMEOUT_S,
            )
            if response.status_code == 429 or response.status_code >= 500:
                raise requests.HTTPError(f"HTTP {response.status_code}")
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                raise ValueError("The search API did not return an object.")
            error = data.get("error")
            if isinstance(error, dict):
                raise requests.HTTPError(f"API error {error.get('code')}")
            return data
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            time.sleep(2.0 * (attempt + 1))
    raise ReconciliationUnavailableError(
        f"The Wikidata search for an existing identity is unavailable: {last_error}"
    )


def _search(api_get: ApiGet, query: str) -> list[str]:
    data = api_get(
        {
            "action": "query",
            "list": "search",
            "srsearch": query,
            "srlimit": str(_SEARCH_LIMIT),
            "srnamespace": "0",
            "srinfo": "totalhits",
            "srprop": "",
        }
    )
    block = data.get("query")
    hits = block.get("search") if isinstance(block, Mapping) else None
    info = block.get("searchinfo") if isinstance(block, Mapping) else None
    if not isinstance(hits, list) or not isinstance(info, Mapping):
        raise ReconciliationUnavailableError("The search API returned no result list.")
    total = info.get("totalhits")
    if not isinstance(total, int) or total > _SEARCH_LIMIT:
        raise ReconciliationUnavailableError(
            f"The identity search {query!r} has too many results to prove absence."
        )
    qids: list[str] = []
    for hit in hits:
        title = hit.get("title") if isinstance(hit, Mapping) else None
        if not isinstance(title, str) or not _QID.fullmatch(title):
            raise ReconciliationUnavailableError("The search API returned an invalid item ID.")
        qids.append(title)
    return qids


def _entities(api_get: ApiGet, qids: Iterable[str]) -> dict[str, Mapping[str, object]]:
    ordered = sorted(set(qids), key=lambda qid: int(qid[1:]))
    out: dict[str, Mapping[str, object]] = {}
    for start in range(0, len(ordered), 50):
        batch = ordered[start : start + 50]
        data = api_get(
            {
                "action": "wbgetentities",
                "ids": "|".join(batch),
                "props": "labels|aliases|descriptions|claims",
            }
        )
        entities = data.get("entities")
        if not isinstance(entities, Mapping):
            raise ReconciliationUnavailableError("The entity read returned no entities.")
        for qid in batch:
            entity = entities.get(qid)
            if not isinstance(entity, Mapping):
                raise ReconciliationUnavailableError(f"The entity read omitted {qid}.")
            if "missing" not in entity and "redirects" not in entity:
                out[qid] = entity
    return out


def _texts(entity: Mapping[str, object], field: str) -> list[str]:
    block = entity.get(field)
    if not isinstance(block, Mapping):
        return []
    values: list[str] = []
    for entry in block.values():
        rows = entry if isinstance(entry, list) else [entry]
        values.extend(
            str(row["value"]) for row in rows if isinstance(row, Mapping) and row.get("value")
        )
    return values


def _is_human_or_untyped(entity: Mapping[str, object]) -> bool:
    claims = entity.get("claims")
    rows = claims.get("P31") if isinstance(claims, Mapping) else None
    if not rows:
        return True
    return any(
        isinstance(row, Mapping)
        and isinstance(snak := row.get("mainsnak"), Mapping)
        and isinstance(value := (snak.get("datavalue") or {}).get("value"), Mapping)
        and value.get("id") == "Q5"
        for row in rows
    )


def _statement_search(api_get: ApiGet, pid: str, values: list[str]) -> ExistingIdentity | None:
    for value in values:
        if _SEARCH_UNSAFE.search(value):
            raise ReconciliationUnavailableError(f"The {pid} value cannot be searched safely.")
        hits = _search(api_get, f'haswbstatement:"{pid}={value}"')
        if len(hits) == 1:
            return ExistingIdentity(qid=hits[0], method=f"search_{pid.lower()}")
        if hits:
            return ExistingIdentity(candidates=tuple(hits), method=f"search_{pid.lower()}")
    return None


def _identifier_search(api_get: ApiGet, item: WikidataItem) -> ExistingIdentity | None:
    """Search each identifier of the item. Several items with its identifiers need a review."""
    hits: dict[str, str] = {}
    for pid in IDENTIFIER_PIDS:
        for value in _active_values(item, pid):
            if _SEARCH_UNSAFE.search(value):
                raise ReconciliationUnavailableError(f"The {pid} value cannot be searched safely.")
            for qid in _search(api_get, f'haswbstatement:"{pid}={value}"'):
                hits.setdefault(qid, f"search_{pid.lower()}")
    if not hits:
        return None
    qids = tuple(sorted(hits, key=lambda qid: int(qid[1:])))
    if len(qids) == 1:
        return ExistingIdentity(qid=qids[0], method=hits[qids[0]])
    return ExistingIdentity(candidates=qids, method=hits[qids[0]])


def _entity_collections(entity: Mapping[str, object]) -> set[str]:
    claims = entity.get("claims")
    if not isinstance(claims, Mapping):
        return set()

    def item_id(snak: object) -> str:
        value = (snak.get("datavalue") or {}).get("value") if isinstance(snak, Mapping) else None
        return str(value.get("id") or "") if isinstance(value, Mapping) else ""

    found = {item_id(row.get("mainsnak")) for row in claims.get("P195") or ()}
    for row in claims.get("P217") or ():
        qualifiers = row.get("qualifiers") if isinstance(row, Mapping) else None
        if isinstance(qualifiers, Mapping):
            found.update(item_id(snak) for snak in qualifiers.get("P195") or ())
    return found - {""}


def _shelfmark_search(api_get: ApiGet, item: WikidataItem) -> ExistingIdentity | None:
    """An item with the same shelfmark in the same collection needs a review.

    A shelfmark is not a global identifier, so a match never adopts the item. When
    one side does not name its collection, the match is also held (fail closed).
    """
    ours = _collections(item)
    hits: set[str] = set()
    for value in _active_values(item, "P217"):
        if _SEARCH_UNSAFE.search(value):
            raise ReconciliationUnavailableError("The shelfmark cannot be searched safely.")
        hits.update(_search(api_get, f'haswbstatement:"P217={value}"'))
    if not hits:
        return None
    candidates = tuple(
        qid
        for qid, entity in sorted(_entities(api_get, hits).items(), key=lambda row: int(row[0][1:]))
        if not ours or not (theirs := _entity_collections(entity)) or ours & theirs
    )
    if not candidates:
        return None
    return ExistingIdentity(candidates=candidates, method="search_shelfmark")


def _person_search(api_get: ApiGet, item: WikidataItem) -> ExistingIdentity | None:
    ours = {key for name in _names(item) if (key := name_key(name))}
    if not ours:
        return None
    phrases: list[str] = []
    for name in _names(item):
        for phrase in name_orders(name):
            if phrase not in phrases:
                phrases.append(phrase)
    if len(phrases) > _MAX_NAME_SEARCHES:
        raise ReconciliationUnavailableError(
            "The person has too many names for a bounded duplicate search."
        )
    hits: set[str] = set()
    for phrase in phrases:
        if _SEARCH_UNSAFE.search(phrase):
            raise ReconciliationUnavailableError("A person name cannot be searched safely.")
        hits.update(_search(api_get, f'haswbstatement:P31=Q5 inlabel:"{phrase}"'))
        hits.update(_search(api_get, f'-haswbstatement:P31 inlabel:"{phrase}"'))
    if not hits:
        return None
    candidates = tuple(
        qid
        for qid, entity in sorted(_entities(api_get, hits).items(), key=lambda row: int(row[0][1:]))
        if _is_human_or_untyped(entity)
        and any(
            name_key(name) in ours for name in _texts(entity, "labels") + _texts(entity, "aliases")
        )
    )
    return ExistingIdentity(candidates=candidates, method="search_name") if candidates else None


def _work_search(api_get: ApiGet, item: WikidataItem) -> ExistingIdentity | None:
    key = _work_key(item)
    if key is None:
        return None
    label = _nfc(item.labels.get("he") or item.labels.get("en"))
    description = _nfc(item.descriptions.get("en"))
    if _SEARCH_UNSAFE.search(label) or _SEARCH_UNSAFE.search(description):
        raise ReconciliationUnavailableError("The work title cannot be searched safely.")
    hits = _search(api_get, f'inlabel:"{label}" "{description}"')
    if not hits:
        return None
    same = tuple(
        qid
        for qid, entity in sorted(_entities(api_get, hits).items(), key=lambda row: int(row[0][1:]))
        if any(_nfc(text).casefold() == key[1] for text in _texts(entity, "labels"))
        and _nfc((entity.get("descriptions") or {}).get("en", {}).get("value")).casefold() == key[2]
    )
    if len(same) == 1:
        return ExistingIdentity(qid=same[0], method="search_title_description")
    return ExistingIdentity(candidates=same, method="search_title_description") if same else None


def _remembered(item: WikidataItem) -> ExistingIdentity | None:
    with _recent_lock:
        found = [(key, _recent[key]) for key in identity_keys(item) if key in _recent]
    if not found:
        return None
    qids = tuple(sorted({qid for _, qid in found}, key=lambda qid: int(qid[1:])))
    strong = [qid for key, qid in found if key[0] != "person"]
    if len(qids) == 1 and strong:
        return ExistingIdentity(qid=qids[0], method="recent_create")
    return ExistingIdentity(candidates=qids, method="recent_create")


def find_existing_identity(
    item: WikidataItem, *, api_get: ApiGet | None = None
) -> ExistingIdentity:
    """Search for an item with the same identity. Fail closed when the search fails."""
    get = api_get or _api_get
    if found := _remembered(item):
        return found
    if found := _statement_search(get, "P2888", _active_values(item, "P2888")):
        return found
    if found := _identifier_search(get, item):
        return found
    if item.entity_type == "manuscript":
        found = _shelfmark_search(get, item)
    elif item.entity_type == "person":
        found = _person_search(get, item)
    elif item.entity_type == "work":
        found = _work_search(get, item)
    return found or ExistingIdentity()
