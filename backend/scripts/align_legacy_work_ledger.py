"""Add the source-scoped ledger key to a work that has only the old key.

Gila check 2026-12-06. The upload of 3–4 November 2026 recorded work items with the
old ledger key ``wikidata:work:work:<title>:author:<author>``. The current builder names
the same source-scoped work ``work:<title>:source:<record>``. Thus the build and the
upload cannot find the QID, and a manuscript link stays ``__LOCAL:``.

An old key has no record, so the same old key can name different works. This script
adds the new key only after a live check. It holds a work when:

* the old key maps to no QID or to more than one QID,
* another record's source key already uses the QID,
* the live item is missing, a redirect, a manuscript, or not a work,
* its P1476 title differs from the build title,
* the P1476 references do not cite exactly this one record,
* the project account did not make the first revision (Rule W-324).

The script changes only the project ledger (``wikibase_entity_mappings``). It never
writes to Wikidata. Plan mode is the default; ``--apply`` needs a plan and checks
each row again before it writes.

Usage (Heroku, where the database is)::

    python -m scripts.align_legacy_work_ledger --plan-out /tmp/ledger_plan.json
    python -m scripts.align_legacy_work_ledger --apply --plan /tmp/ledger_plan.json \
        --out /tmp/r.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import time
import uuid
from collections import defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any
from unicodedata import normalize

from scripts.plan_wrong_authority_removals import Reader, history
from scripts.redirect_own_duplicates import CREATOR

_SOURCE_LOCAL_ID = re.compile(r"^(work:.+):source:(\d{8,24})$")
_SOURCE_KEY = re.compile(r":source:(\d{8,24})(?::author:.*)?$")
_WORK_CLASSES = {"Q47461344", "Q7725634", "Q571"}
_MANUSCRIPT = "Q87167"


def _text(value: object) -> str:
    return " ".join(normalize("NFC", str(value or "")).split())


def _statement_texts(item: Mapping[str, Any], prop: str) -> set[str]:
    out = set()
    for statement in item.get("statements") or []:
        if statement.get("property") != prop:
            continue
        value = statement.get("value")
        out.add(_text(value.get("text") if isinstance(value, dict) else value))
    return out - {""}


def legacy_qids(ledger: Mapping[str, str], ns: str, base: str) -> set[str]:
    """QIDs of the old keys ``{ns}:work:{base}`` and ``{ns}:work:{base}:author:…``."""
    exact = f"{ns}:work:{base}"
    return {
        qid for key, qid in ledger.items()
        if key == exact or key.startswith(f"{exact}:author:")
    }


def source_records_by_qid(ledger: Mapping[str, str]) -> dict[str, set[str]]:
    records: dict[str, set[str]] = defaultdict(set)
    for key, qid in ledger.items():
        match = _SOURCE_KEY.search(key)
        if match and ":work:" in key:
            records[qid].add(match.group(1))
    return records


def candidate_rows(
    items: Iterable[Mapping[str, Any]],
    ledger: Mapping[str, str],
    ns: str,
    key_for: Any,
    lookup: Any,
) -> list[dict[str, Any]]:
    """Build works whose current key is not in the ledger.

    A source-scoped work must cite exactly its record. Another work must cite only
    records of the build work (``record_ids``).
    """
    used = source_records_by_qid(ledger)
    rows = []
    for item in items:
        local_id = str(item.get("local_id") or "")
        if item.get("entity_type") != "work" or not local_id.startswith("work:"):
            continue
        new_key = key_for(item, ns)
        if lookup(ledger, new_key):
            continue
        match = _SOURCE_LOCAL_ID.match(local_id)
        exact = bool(match)
        records = (
            [match.group(2)] if match
            else sorted({str(r) for r in item.get("record_ids") or []})
        )
        qids = sorted(legacy_qids(ledger, ns, _base(local_id)) - {""})
        row = {
            "local_id": local_id, "records": records, "exact": exact, "new_key": new_key,
            "titles": sorted(_statement_texts(item, "P1476")), "qids": qids,
            "status": "ready", "reasons": [],
        }
        if not qids:
            row.update(status="no_old_key")
        elif not records:
            row.update(status="held", reasons=["the build work has no record"])
        elif len(qids) > 1:
            row.update(status="held", reasons=["the old key maps to more than one QID"])
        elif used.get(qids[0], set()) - set(records):
            row.update(status="held", reasons=["another record's source key uses the QID"])
        rows.append(row)
    return rows


def live_reasons(
    entity: Mapping[str, Any] | None,
    first_user: str | None,
    titles: Iterable[str],
    records: Iterable[str],
    exact: bool = True,
) -> list[str]:
    """Reasons that stop the new key; an empty list means the work passes."""
    if not entity or "missing" in entity or "redirects" in entity or "claims" not in entity:
        return ["the item is missing or a redirect"]
    claims = entity["claims"]
    classes = {
        c["mainsnak"].get("datavalue", {}).get("value", {}).get("id")
        for c in claims.get("P31", [])
    }
    reasons = []
    if _MANUSCRIPT in classes or not classes & _WORK_CLASSES:
        reasons.append("the item is not a work")
    wanted = {_text(t) for t in titles}
    title_claims = [
        c for c in claims.get("P1476", [])
        if _text(c["mainsnak"].get("datavalue", {}).get("value", {}).get("text")) in wanted
    ]
    if not wanted or not title_claims:
        reasons.append("the P1476 title differs from the build title")
    cited = {
        snak.get("datavalue", {}).get("value")
        for c in claims.get("P1476", [])
        for ref in c.get("references", [])
        for snak in ref.get("snaks", {}).get("P3959", [])
    } - {None}
    allowed = set(records)
    if exact and cited != allowed:
        reasons.append("the P1476 references do not cite exactly this record")
    if not exact and (not cited or not cited <= allowed):
        reasons.append("the P1476 references cite a record outside the build work")
    if first_user != CREATOR:
        reasons.append("the project account did not make the first revision")
    return reasons


def check_live(rows: list[dict[str, Any]], reader: Any) -> None:
    targets = sorted({row["qids"][0] for row in rows if row["status"] == "ready"})
    entities: dict[str, Any] = {}
    for start in range(0, len(targets), 50):
        data = reader.wiki(
            action="wbgetentities", ids="|".join(targets[start:start + 50]), props="info|claims",
        )
        entities.update(data["entities"])
        time.sleep(0.5)
    creators = {}
    for qid in targets:
        revisions = history(reader, qid)
        creators[qid] = revisions[0].get("user") if revisions else None
        time.sleep(0.2)
    for row in rows:
        if row["status"] != "ready":
            continue
        qid = row["qids"][0]
        entity = entities.get(qid)
        row["lastrevid"] = (entity or {}).get("lastrevid")
        reasons = live_reasons(
            entity, creators.get(qid), row["titles"], row["records"], row["exact"],
        )
        if reasons:
            row.update(status="held", reasons=reasons)


def _base(local_id: str) -> str:
    """The local ID without its record, as the old keys have it."""
    match = _SOURCE_LOCAL_ID.match(local_id)
    return match.group(1) if match else local_id


def summary(rows: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for row in rows:
        counts[row["status"]] += 1
    return dict(counts)


async def _load(run_id: uuid.UUID) -> tuple[list[dict[str, Any]], dict[str, str]]:
    from app.db import session_scope
    from app.pipeline.wikidata_item_views import fetch_merged_wikidata_items
    from app.pipeline.wikidata_qid_ledger import load_global_ledger

    async with session_scope() as db:
        items = await fetch_merged_wikidata_items(db, run_id, source="canonical")
        ledger = await load_global_ledger(db, reject_ambiguous=True)
    return items, ledger


def build_plan() -> dict[str, Any]:
    from app.pipeline.wikidata_qid_ledger import (
        ledger_key_for_item,
        ledger_namespace,
        lookup_ledger_qid,
    )
    from app.pipeline.wikidata_reference_repair_job import load_seed

    seed, _ = load_seed()
    run_id = uuid.UUID(seed["manifest"]["run_id"])
    items, ledger = asyncio.run(_load(run_id))
    ns = ledger_namespace()
    rows = candidate_rows(items, ledger, ns, ledger_key_for_item, lookup_ledger_qid)
    check_live(rows, Reader())
    return {"run_id": str(run_id), "namespace": ns, "summary": summary(rows), "rows": rows}


async def _apply(plan: Mapping[str, Any], out: Path) -> list[dict[str, Any]]:
    from app.db import session_scope
    from app.pipeline.wikidata_qid_ledger import (
        load_global_ledger,
        lookup_ledger_qid,
        record_ledger_mapping,
    )

    ready = [row for row in plan["rows"] if row["status"] == "ready"]
    reader = Reader()
    probe = [dict(row) for row in ready]
    check_live(probe, reader)
    receipts = []
    async with session_scope() as db:
        ledger = await load_global_ledger(db, reject_ambiguous=True)
        for row, fresh in zip(ready, probe, strict=True):
            qid = row["qids"][0]
            receipt = {"local_id": row["local_id"], "new_key": row["new_key"], "qid": qid}
            if lookup_ledger_qid(ledger, row["new_key"]):
                receipt["status"] = "already_done"
            elif sorted(legacy_qids(ledger, plan["namespace"], _base(row["local_id"]))) != [qid]:
                receipt.update(status="blocked", reason="the old key changed after the plan")
            elif fresh["status"] != "ready":
                receipt.update(status="blocked", reason="; ".join(fresh["reasons"]))
            else:
                await record_ledger_mapping(
                    db, row["new_key"], qid, local_key=row["local_id"], label=row["titles"][0],
                )
                ledger[row["new_key"]] = qid
                receipt["status"] = "recorded"
            receipts.append(receipt)
            await asyncio.to_thread(
                out.write_text, json.dumps(receipts, ensure_ascii=False, indent=2)
            )
    return receipts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--plan-out", type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.apply:
        if not args.plan or not args.out:
            parser.error("--apply needs --plan and --out")
        receipts = asyncio.run(_apply(json.loads(args.plan.read_text()), args.out))
        print(json.dumps(summary([{"status": r["status"]} for r in receipts])))
        return
    if not args.plan_out:
        parser.error("plan mode needs --plan-out")
    plan = build_plan()
    args.plan_out.write_text(json.dumps(plan, ensure_ascii=False, indent=2))
    print(json.dumps(plan["summary"]))


if __name__ == "__main__":
    main()
