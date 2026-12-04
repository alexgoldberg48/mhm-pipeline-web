"""Read-only audit of every Wikidata item that the project account created.

The checks are the same defects that the community reported on the 13 deleted
person items (2026-12-02), applied to the complete corpus:

- W-404: an NLI catalogue record (99…) in an authority property, or a P3959
  value that is not a catalogue record.
- W-397: a J9U ID that is a known wrong match.
- W-405: a person with no external identifier, whose only sources are the
  project site or the catalogue (the profile of the deleted items).
- Links to deleted, missing, or redirected items, and links to such persons.
- W-402: a claim that another editor removed, and that is on the item again.
- Shared identifiers: a person identifier that another item also has.

This script never writes to Wikidata. It caches each API answer under
``--cache-dir`` so that a second run is cheap.

Invoke (from inside ``backend/``)::

    python -m scripts.audit_created_wikidata_items \\
        --qids created_qids_standalone.txt --cache-dir cache --out report.json
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys
import time
from typing import Any, Iterable

import requests

from app.pipeline.wikidata_person_authority_proof import _REJECTED_MAZAL_MATCHES
from converter.authority.evidence import (
    PERSON_AUTHORITY_PROPERTIES,
    authority_value_fits,
    identify_nli_identifier,
)
from converter.wikidata.community_deleted import COMMUNITY_DELETED
from converter.wikidata.property_mapping import HMO_WIKIBASE_BASE_URL
from converter.wikidata.removal_ledger import parse_removal_ledger

API = "https://www.wikidata.org/w/api.php"
CREATOR = "Alexander Goldberg IL"
USER_AGENT = (
    "MHMPipeline-audit/0.1 (https://github.com/alexgoldberg/mhm-pipeline) "
    "read-only audit of own created items"
)
BATCH = 50
PAUSE = 0.2
KTIV = "Q118384267"
HUMAN = "Q5"
PROJECT_HOSTS = (HMO_WIKIBASE_BASE_URL.split("//", 1)[-1].split("/", 1)[0], "mhm-pipeline.org")
REJECTED_IDS = {aid for _, _, aid in _REJECTED_MAZAL_MATCHES}
REJECTED_BY_QID = {qid: aid for qid, _, aid in _REJECTED_MAZAL_MATCHES}


class Api:
    def __init__(self, cache_dir: Path) -> None:
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})

    def get(self, params: dict[str, str]) -> dict[str, Any]:
        params = {**params, "format": "json", "formatversion": "2"}
        key = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()
        path = self.cache_dir / f"{key}.json"
        if path.exists():
            return json.loads(path.read_text())
        for attempt in range(6):
            response = self.session.get(API, params=params, timeout=60)
            if response.status_code == 429 or response.status_code >= 500:
                time.sleep(float(response.headers.get("Retry-After") or 5 * (attempt + 1)))
                continue
            response.raise_for_status()
            data = response.json()
            if "error" in data:
                raise RuntimeError(f"API error: {data['error']}")
            path.write_text(json.dumps(data))
            time.sleep(PAUSE)
            return data
        raise RuntimeError(f"API kept failing for {params.get('action')} {params.get('titles') or params.get('ids')}")

    def entities(self, qids: list[str], props: str) -> dict[str, Any]:
        found: dict[str, Any] = {}
        for start in range(0, len(qids), BATCH):
            chunk = qids[start:start + BATCH]
            data = self.get({"action": "wbgetentities", "ids": "|".join(chunk), "props": props})
            found.update(data.get("entities", {}))
            _progress("entities", start + len(chunk), len(qids))
        return found

    def contributors(self, qids: list[str]) -> dict[str, set[str]]:
        users: dict[str, set[str]] = defaultdict(set)
        for start in range(0, len(qids), BATCH):
            chunk = qids[start:start + BATCH]
            params = {"action": "query", "prop": "contributors", "titles": "|".join(chunk), "pclimit": "max"}
            while True:
                data = self.get(params)
                for page in data.get("query", {}).get("pages", []):
                    title = page.get("title", "")
                    users[title].update(c["name"] for c in page.get("contributors", []))
                    if page.get("anoncontributors"):
                        users[title].add("(anonymous)")
                if "continue" not in data:
                    break
                params = {**params, **data["continue"]}
            _progress("contributors", start + len(chunk), len(qids))
        return users

    def revisions(self, qid: str) -> list[dict[str, Any]]:
        params = {
            "action": "query", "prop": "revisions", "titles": qid,
            "rvprop": "ids|user|comment|timestamp", "rvlimit": "max", "rvdir": "newer",
        }
        revisions: list[dict[str, Any]] = []
        while True:
            data = self.get(params)
            for page in data.get("query", {}).get("pages", []):
                revisions.extend(page.get("revisions", []))
            if "continue" not in data:
                return revisions
            params = {**params, **data["continue"]}

    def shared_by(self, pid: str, value: str) -> list[str]:
        data = self.get({
            "action": "query", "list": "search", "srsearch": f"haswbstatement:{pid}={value}",
            "srnamespace": "0", "srlimit": "10",
        })
        return [hit["title"] for hit in data.get("query", {}).get("search", [])]


def _progress(stage: str, done: int, total: int) -> None:
    if done == total or done % 500 == 0:
        print(f"  {stage}: {done}/{total}", file=sys.stderr, flush=True)


def _snaks(entity: dict[str, Any]) -> Iterable[tuple[str, dict[str, Any]]]:
    for pid, claims in (entity.get("claims") or {}).items():
        for claim in claims:
            yield pid, claim


def _value(snak: dict[str, Any]) -> str | None:
    if snak.get("snaktype") != "value":
        return None
    value = snak.get("datavalue", {}).get("value")
    if isinstance(value, dict) and "id" in value:
        return value["id"]
    if isinstance(value, str):
        return value
    return None


def _p31(entity: dict[str, Any]) -> set[str]:
    return {_value(claim["mainsnak"]) for pid, claim in _snaks(entity) if pid == "P31"} - {None}


def _is_project_url(url: str) -> bool:
    return any(host in url for host in PROJECT_HOSTS)


def _label(entity: dict[str, Any]) -> str:
    labels = entity.get("labels") or {}
    for lang in ("he", "en"):
        if lang in labels:
            return labels[lang]["value"]
    return next((v["value"] for v in labels.values()), "")


def _person_sources(entity: dict[str, Any]) -> dict[str, Any]:
    """External identifiers and the references of a person item."""
    identifiers: list[tuple[str, str]] = []
    independent_urls: set[str] = set()
    stated_in: set[str] = set()
    for pid, claim in _snaks(entity):
        snak = claim["mainsnak"]
        value = _value(snak)
        if snak.get("datatype") == "external-id" and value:
            identifiers.append((pid, value))
        for reference in claim.get("references", []):
            for rpid, rsnaks in reference.get("snaks", {}).items():
                for rsnak in rsnaks:
                    rvalue = _value(rsnak)
                    if not rvalue:
                        continue
                    if rpid == "P248":
                        stated_in.add(rvalue)
                    elif rpid == "P854" and not _is_project_url(rvalue) and "nli.org.il" not in rvalue:
                        independent_urls.add(rvalue)
    return {
        "identifiers": identifiers,
        "independent_urls": sorted(independent_urls),
        "stated_in": sorted(stated_in - {KTIV}),
    }


def _name_key(text: str) -> frozenset[str]:
    """The words of a name, so that "סגל, נתנאל" and "נתנאל סגל" are equal."""
    return frozenset(t for t in re.split(r"[\s,\-־.'\"״׳()]+", text.lower()) if t)


def duplicate_groups(qids: list[str], entities: dict[str, Any]) -> list[list[str]]:
    """Groups of our own items that are the same entity, oldest QID first.

    A person is the same when the words of the label are the same. Another
    item is the same when the label and the English description are the same.
    """
    groups: dict[tuple[bool, frozenset[str], str], list[str]] = defaultdict(list)
    for qid in qids:
        entity = entities.get(qid, {})
        label = _label(entity)
        if not label or "claims" not in entity:
            continue
        is_person = HUMAN in _p31(entity)
        description = "" if is_person else ((entity.get("descriptions") or {}).get("en") or {}).get("value", "")
        groups[(is_person, _name_key(label), description)].append(qid)
    return [sorted(group, key=lambda q: int(q[1:])) for group in groups.values() if len(group) > 1]


def audit(qids: list[str], api: Api, *, check_shared: bool) -> dict[str, Any]:
    entities = api.entities(qids, "info|claims|labels|descriptions|aliases")
    findings: list[dict[str, Any]] = []

    def add(kind: str, qid: str, **detail: Any) -> None:
        findings.append({"kind": kind, "qid": qid, "label": _label(entities.get(qid, {})), **detail})

    kinds: Counter[str] = Counter()
    persons: dict[str, dict[str, Any]] = {}
    targets: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    for qid in qids:
        entity = entities.get(qid, {})
        if "missing" in entity or "claims" not in entity:
            add("created_item_missing", qid)
            continue
        is_person = HUMAN in _p31(entity)
        kinds["person" if is_person else "other"] += 1
        for pid, claim in _snaks(entity):
            snak = claim["mainsnak"]
            value = _value(snak)
            if not value:
                continue
            if snak.get("datatype") == "wikibase-item":
                targets[value].append((qid, pid, claim["id"]))
            if pid in PERSON_AUTHORITY_PROPERTIES and not authority_value_fits(pid, value):
                add("nli_number_in_authority", qid, property=pid, value=value,
                    nli_kind=identify_nli_identifier(value), claim_id=claim["id"])
            if pid == "P3959" and identify_nli_identifier(value) != "catalogue_record":
                add("p3959_not_catalogue_record", qid, value=value, claim_id=claim["id"])
            if pid == "P8189" and (value in REJECTED_IDS or REJECTED_BY_QID.get(qid) == value):
                add("rejected_j9u", qid, value=value, claim_id=claim["id"])
        if is_person:
            sources = _person_sources(entity)
            persons[qid] = sources
            if not sources["identifiers"] and not sources["independent_urls"] and not sources["stated_in"]:
                add("person_without_independent_source", qid,
                    description=(entity.get("descriptions", {}).get("en") or {}).get("value", ""))
        if qid in COMMUNITY_DELETED:
            add("community_deleted_still_live", qid)

    weak_persons = {f["qid"] for f in findings if f["kind"] == "person_without_independent_source"}
    target_entities = api.entities(sorted(targets), "info")
    for target, uses in sorted(targets.items()):
        entity = target_entities.get(target, {})
        state = "missing" if "missing" in entity else ("redirect" if entity.get("redirects") else None)
        if entity.get("id") and entity["id"] != target:
            state = "redirect"
        for qid, pid, claim_id in uses:
            if state:
                add(f"link_to_{state}_item", qid, property=pid, target=target, claim_id=claim_id,
                    redirect_to=entity.get("id") if state == "redirect" else None)
            elif target in weak_persons and pid != "P31":
                add("link_to_person_without_source", qid, property=pid, target=target, claim_id=claim_id)

    contributors = api.contributors([q for q in qids if q in entities and "missing" not in entities[q]])
    edited_by_others = sorted(q for q, users in contributors.items() if users - {CREATOR})
    for index, qid in enumerate(edited_by_others, 1):
        revisions = api.revisions(qid)
        ledger = parse_removal_ledger(revisions, CREATOR)
        others = sorted({str(r.get("user")) for r in revisions} - {CREATOR})
        entity = entities[qid]
        for pid, claim in _snaks(entity):
            value = _value(claim["mainsnak"])
            if value and (pid, value) in ledger.removed_values:
                add("removed_claim_is_back", qid, property=pid, value=value, claim_id=claim["id"], other_editors=others)
        last_other = max((i for i, r in enumerate(revisions) if r.get("user") != CREATOR), default=-1)
        our_later = [r for r in revisions[last_other + 1:] if r.get("user") == CREATOR]
        for pid in sorted(ledger.blocked_properties):
            if our_later and pid in (entity.get("claims") or {}):
                add("changed_property_edited_again", qid, property=pid, other_editors=others,
                    our_edits_after=len(our_later))
        _progress("histories", index, len(edited_by_others))

    for group in duplicate_groups(qids, entities):
        for qid in group[1:]:
            add("duplicate_of_own_item", qid, keep=group[0], group_size=len(group))

    if check_shared:
        checked = 0
        for qid, sources in persons.items():
            for pid, value in sources["identifiers"]:
                others = [hit for hit in api.shared_by(pid, value) if hit != qid]
                if others:
                    add("identifier_shared_with_other_item", qid, property=pid, value=value, other_items=others)
                checked += 1
        print(f"  shared identifiers: {checked} checked", file=sys.stderr)

    return {
        "items": len(qids),
        "item_kinds": dict(kinds),
        "persons": len(persons),
        "persons_with_identifier": sum(1 for s in persons.values() if s["identifiers"]),
        "edited_by_others": len(edited_by_others),
        "finding_counts": dict(Counter(f["kind"] for f in findings)),
        "findings": findings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--qids", required=True, help="File with one QID per line")
    parser.add_argument("--cache-dir", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--no-shared-check", action="store_true", help="Skip the identifier search")
    args = parser.parse_args()

    qids = [line.strip() for line in Path(args.qids).read_text().splitlines() if line.strip()]
    report = audit(qids, Api(Path(args.cache_dir)), check_shared=not args.no_shared_check)
    Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(json.dumps({k: v for k, v in report.items() if k != "findings"}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
