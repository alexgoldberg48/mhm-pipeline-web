"""Plan the work links that the current build has and live manuscripts do not have.

Gila check 2026-12-06. The second upload pass did not write many P1574 links from
project manuscripts to their work items. This script compares the canonical build with
live Wikidata and plans each missing link as a new claim. It changes nothing.

A link goes into the plan only when:

* the project account created the manuscript (Rule W-324) and its P3959 is the record,
* the build target resolves to one QID through the ledger,
* the live manuscript has no P1574 to that QID and no P1574 with the same occurrence
  (same P1932 and P958) to another item,
* the target is a live work (not a redirect, not a manuscript) that the project
  account created, and its title passes the work-candidate checks (W-264, W-408),
* every qualifier has a supported datatype.

Each new claim has the build qualifiers and the NLI reference of the record.

Usage (Heroku, where the database is)::

    python -m scripts.plan_missing_work_links --plan-out /tmp/link_plan.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import time
import uuid
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from unicodedata import normalize

from converter.wikidata.property_mapping import nli_reference
from converter.wikidata.work_candidates import assess_work_candidate
from scripts.plan_wrong_authority_removals import Reader, history
from scripts.redirect_own_duplicates import CREATOR

_WORK_CLASSES = {"Q47461344", "Q7725634", "Q571"}
_MANUSCRIPT = "Q87167"
_STRING_TYPES = {"string": "string", "external-id": "string", "url": "string"}
_GREGORIAN = "http://www.wikidata.org/entity/Q1985727"


def _text(value: object) -> str:
    return " ".join(normalize("NFC", str(value or "")).split())


def snak(prop: str, value: object, kind: str, precision: int | None = None) -> dict[str, Any]:
    """One Wikibase value snak for the datatypes of a work link."""
    if kind == "item":
        qid = str(value)
        datavalue = {
            "value": {"entity-type": "item", "numeric-id": int(qid[1:]), "id": qid},
            "type": "wikibase-entityid",
        }
        datatype = "wikibase-item"
    elif kind in _STRING_TYPES:
        datavalue = {"value": str(value), "type": "string"}
        datatype = kind
    elif kind == "time":
        datavalue = {
            "value": {
                "time": str(value), "timezone": 0, "before": 0, "after": 0,
                "precision": precision or 11, "calendarmodel": _GREGORIAN,
            },
            "type": "time",
        }
        datatype = "time"
    else:
        raise ValueError(f"unsupported datatype {kind} for {prop}")
    return {"snaktype": "value", "property": prop, "datavalue": datavalue, "datatype": datatype}


def _group(snaks: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in snaks:
        grouped.setdefault(row["property"], []).append(row)
    return grouped


def link_claim(target: str, qualifiers: list[Mapping[str, Any]], record: str) -> dict[str, Any]:
    """A new P1574 claim with the build qualifiers and the NLI reference of the record."""
    claim: dict[str, Any] = {
        "type": "statement",
        "rank": "normal",
        "mainsnak": snak("P1574", target, "item"),
    }
    if qualifiers:
        claim["qualifiers"] = _group([
            snak(str(q.get("property") or q.get("property_id")), q["value"], str(q.get("type")))
            for q in qualifiers
        ])
    reference = [
        snak(str(row["property"]), row["value"], str(row["type"]), row.get("precision"))
        for row in nli_reference(record)
    ]
    claim["references"] = [{"snaks": _group(reference)}]
    return claim


def occurrence(qualifiers: Mapping[str, list[Any]] | list[Mapping[str, Any]]) -> tuple:
    """The (P1932, P958) texts of a build qualifier list or a live qualifier map."""
    if isinstance(qualifiers, list):
        values = {
            str(q.get("property") or q.get("property_id")): _text(q.get("value"))
            for q in qualifiers
        }
    else:
        values = {
            pid: _text(rows[0].get("datavalue", {}).get("value")) if rows else ""
            for pid, rows in qualifiers.items()
        }
    return (values.get("P1932", ""), values.get("P958", ""))


def _value_id(mainsnak: Mapping[str, Any]) -> str | None:
    return mainsnak.get("datavalue", {}).get("value", {}).get("id")


def target_reasons(entity: Mapping[str, Any] | None, first_user: str | None) -> list[str]:
    if not entity or "missing" in entity or "redirects" in entity or "claims" not in entity:
        return ["the target is missing or a redirect"]
    claims = entity["claims"]
    classes = {
        c["mainsnak"].get("datavalue", {}).get("value", {}).get("id")
        for c in claims.get("P31", [])
    }
    reasons = []
    if _MANUSCRIPT in classes or not classes & _WORK_CLASSES:
        reasons.append("the target is not a work")
    if first_user != CREATOR:
        reasons.append("another account created the target")
    titles = [
        c["mainsnak"].get("datavalue", {}).get("value", {}).get("text")
        for c in claims.get("P1476", [])
    ] or [(entity.get("labels", {}).get("he") or {}).get("value")]
    decision = assess_work_candidate(titles[0], source_field="500", candidate_kind="named_work")
    if not decision.accepted:
        reasons.append(f"the target title fails the work check ({decision.reason})")
    return reasons


def plan_manuscript(
    qid: str,
    record: str,
    entity: Mapping[str, Any] | None,
    first_user: str | None,
    wanted: list[dict[str, Any]],
    targets: Mapping[str, Mapping[str, Any]],
    target_users: Mapping[str, str | None],
) -> dict[str, Any]:
    item: dict[str, Any] = {"qid": qid, "record": record, "adds": [], "held": [], "reasons": []}
    if not entity or "claims" not in entity:
        item["reasons"].append("the manuscript is missing")
        return item
    item["lastrevid"] = entity.get("lastrevid")
    claims = entity["claims"]
    if first_user != CREATOR:
        item["reasons"].append("another account created the manuscript")
    sources = {c["mainsnak"].get("datavalue", {}).get("value") for c in claims.get("P3959", [])}
    if sources != {record}:
        item["reasons"].append("the manuscript P3959 is not exactly the record")
    live = claims.get("P1574", [])
    linked = {c["mainsnak"].get("datavalue", {}).get("value", {}).get("id") for c in live}
    occupied = {
        occurrence(c.get("qualifiers", {})): _value_id(c["mainsnak"]) for c in live
    }
    planned: set[str] = set()
    for row in wanted:
        target = row["target"]
        if target in linked or target in planned:
            continue
        reasons = list(target_reasons(targets.get(target), target_users.get(target)))
        occ = occurrence(row["qualifiers"])
        if occ != ("", "") and occupied.get(occ) not in (None, target):
            reasons.append(f"the same occurrence links {occupied[occ]}")
        try:
            claim = link_claim(target, row["qualifiers"], record)
        except ValueError as exc:
            reasons.append(str(exc))
            claim = None
        entry = {"target": target, "title": occ[0], "folios": occ[1]}
        if reasons or item["reasons"]:
            item["held"].append({**entry, "reasons": reasons or ["the manuscript is held"]})
            continue
        item["adds"].append({**entry, "claim": claim})
        planned.add(target)
    return item


def _fetch(reader: Any, qids: list[str], props: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for start in range(0, len(qids), 50):
        out.update(reader.wiki(
            action="wbgetentities", ids="|".join(qids[start:start + 50]), props=props,
        )["entities"])
        time.sleep(0.5)
    return out


def _creators(reader: Any, qids: list[str]) -> dict[str, str | None]:
    users = {}
    for qid in qids:
        revisions = history(reader, qid)
        users[qid] = revisions[0].get("user") if revisions else None
        time.sleep(0.2)
    return users


async def _wanted_links() -> tuple[dict[str, tuple[str, list[dict[str, Any]]]], Counter]:
    from app.db import session_scope
    from app.pipeline.wikidata_item_views import fetch_merged_wikidata_items
    from app.pipeline.wikidata_qid_ledger import (
        ledger_key_for_item,
        load_global_ledger,
        lookup_ledger_qid,
    )
    from app.pipeline.wikidata_reference_repair_job import load_seed

    seed, _ = load_seed()
    run_id = uuid.UUID(seed["manifest"]["run_id"])
    async with session_scope() as db:
        items = await fetch_merged_wikidata_items(db, run_id, source="canonical")
        ledger = await load_global_ledger(db, reject_ambiguous=True)
    build = {str(i.get("local_id")): i for i in items}
    counts: Counter = Counter()

    def resolve(value: object) -> str | None:
        text = str(value or "")
        if text.startswith("Q") and text[1:].isdigit():
            return text
        if not text.startswith("__LOCAL:"):
            return None
        work = build.get(text[len("__LOCAL:"):])
        if not work:
            return None
        qid = lookup_ledger_qid(ledger, ledger_key_for_item(work)) or work.get("existing_qid")
        return None if not qid or qid == "AMBIGUOUS" else str(qid)

    wanted: dict[str, tuple[str, list[dict[str, Any]]]] = {}
    for local_id, item in build.items():
        if not local_id.startswith("QDraft_MS_") or not item.get("existing_qid"):
            continue
        record = local_id[len("QDraft_MS_"):]
        rows = []
        for statement in item.get("statements") or []:
            if statement.get("property") != "P1574":
                continue
            target = resolve(statement.get("value"))
            counts["build_links"] += 1
            if not target:
                counts["unresolved"] += 1
                continue
            rows.append({"target": target, "qualifiers": statement.get("qualifiers") or []})
        if rows:
            wanted[str(item["existing_qid"])] = (record, rows)
    return wanted, counts


def build_plan() -> dict[str, Any]:
    wanted, counts = asyncio.run(_wanted_links())
    reader = Reader()
    manuscripts = _fetch(reader, sorted(wanted), "info|claims")
    missing: dict[str, list[dict[str, Any]]] = {}
    for qid, (_, rows) in wanted.items():
        linked = {
            c["mainsnak"].get("datavalue", {}).get("value", {}).get("id")
            for c in manuscripts.get(qid, {}).get("claims", {}).get("P1574", [])
        }
        rest = [row for row in rows if row["target"] not in linked]
        if rest:
            missing[qid] = rest
    counts["manuscripts_with_missing_links"] = len(missing)
    target_ids = sorted({row["target"] for rows in missing.values() for row in rows})
    targets = _fetch(reader, target_ids, "info|claims|labels")
    users = _creators(reader, sorted(set(missing) | set(target_ids)))
    items = [
        plan_manuscript(
            qid, wanted[qid][0], manuscripts.get(qid), users.get(qid), rows, targets, users,
        )
        for qid, rows in sorted(missing.items())
    ]
    counts["links_to_add"] = sum(len(i["adds"]) for i in items)
    counts["links_held"] = sum(len(i["held"]) for i in items)
    counts["manuscripts_with_adds"] = sum(1 for i in items if i["adds"])
    held = Counter(r for i in items for h in i["held"] for r in h["reasons"])
    return {"summary": dict(counts), "held_reasons": dict(held), "items": items}


def markdown(plan: Mapping[str, Any]) -> str:
    s = plan["summary"]
    held = sorted(plan["held_reasons"].items(), key=lambda x: -x[1])
    lines = [
        "# Plan: missing work links on project manuscripts",
        "",
        f"- Links to add: {s.get('links_to_add', 0)}"
        f" on {s.get('manuscripts_with_adds', 0)} manuscripts",
        f"- Links held: {s.get('links_held', 0)}",
        f"- Build links without one QID (not in scope): {s.get('unresolved', 0)}",
        "",
        "## Held reasons",
        "",
        *[f"- {reason}: {n}" for reason, n in held],
        "",
        "## Links to add",
        "",
        "| Manuscript | Work | Title | Folios |",
        "| --- | --- | --- | --- |",
    ]
    for item in plan["items"]:
        for add in item["adds"]:
            title = add["title"][:60]
            lines.append(f"| {item['qid']} | {add['target']} | {title} | {add['folios']} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--plan-out", type=Path, required=True)
    args = parser.parse_args()
    plan = build_plan()
    args.plan_out.write_text(json.dumps(plan, ensure_ascii=False, indent=2))
    args.plan_out.with_suffix(".md").write_text(markdown(plan))
    print(json.dumps({"summary": plan["summary"], "held_reasons": plan["held_reasons"]}))


if __name__ == "__main__":
    main()
