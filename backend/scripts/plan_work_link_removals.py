"""Plan the removal of wrong P1574 work links on project manuscripts (read-only).

Gila check 2026-12-07. Two kinds of P1574 claims are wrong:

* a link to a mentioned work: its P1932 ends with ``(מוזכר)`` or ``(נזכר)``. The catalogue
  says only that the manuscript mentions the work (Rule W-409);
* a duplicate link: a second P1574 claim to the same work with a subset of the
  qualifiers of another claim. The claim with fewer qualifiers goes.

The plan is in the format of ``scripts.remove_wrong_authority_ids``, which runs it.
An item is held when the project account did not create it (Rule W-324).

Usage::

    python -m scripts.plan_work_link_removals --qids Q1 Q2 --plan-out plan.json
"""

from __future__ import annotations

import argparse
import json
import re
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from scripts.plan_wrong_authority_removals import Reader, history
from scripts.redirect_own_duplicates import CREATOR

MENTIONED_SUMMARY = (
    "Remove a link to a work that the NLI catalogue record only mentions "
    "(MHM Pipeline audit 2026-12-07)"
)
DUPLICATE_SUMMARY = (
    "Remove a duplicate link to the same work with fewer qualifiers "
    "(MHM Pipeline audit 2026-12-07)"
)
_MENTIONED = re.compile(r"\((?:מוזכר|נזכר)\)\s*$")


def _target(claim: Mapping[str, Any]) -> str | None:
    return ((claim.get("mainsnak") or {}).get("datavalue") or {}).get("value", {}).get("id")


def _qualifier_set(claim: Mapping[str, Any]) -> set[tuple[str, str]]:
    out = set()
    for pid, snaks in (claim.get("qualifiers") or {}).items():
        for snak in snaks:
            value = (snak.get("datavalue") or {}).get("value")
            out.add((pid, json.dumps(value, sort_keys=True, ensure_ascii=False)))
    return out


def mentioned_claims(entity: Mapping[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for claim in (entity.get("claims") or {}).get("P1574", []):
        names = [
            (s.get("datavalue") or {}).get("value", "")
            for s in (claim.get("qualifiers") or {}).get("P1932", [])
        ]
        if any(_MENTIONED.search(str(name)) for name in names):
            rows.append({"claim_id": claim["id"], "value": _target(claim), "kind": "mentioned"})
    return rows


def duplicate_claims(entity: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Each claim whose target and qualifiers another claim to the same target covers."""
    claims = (entity.get("claims") or {}).get("P1574", [])
    rows = []
    for claim in claims:
        mine = _qualifier_set(claim)
        for other in claims:
            if other is claim or _target(other) != _target(claim):
                continue
            theirs = _qualifier_set(other)
            if mine < theirs or (mine == theirs and other["id"] < claim["id"]):
                rows.append(
                    {"claim_id": claim["id"], "value": _target(claim), "kind": "duplicate"}
                )
                break
    return rows


def plan_item(qid: str, entity: Mapping[str, Any], first_user: str | None) -> list[dict[str, Any]]:
    """One plan item per kind, because each kind has its own edit summary."""
    items = []
    for kind, rows, summary in (
        ("mentioned", mentioned_claims(entity), MENTIONED_SUMMARY),
        ("duplicate", duplicate_claims(entity), DUPLICATE_SUMMARY),
    ):
        if not rows:
            continue
        status, reasons = "ready", []
        if first_user != CREATOR:
            status, reasons = "held", ["the project account did not create the item"]
        items.append({
            "qid": qid, "kind": kind, "lastrevid": entity.get("lastrevid"),
            "status": status, "reasons": reasons, "removals": rows,
            "summary": summary, "summary_marker": summary.split(" (MHM")[0],
        })
    return items


def build_plan(qids: list[str]) -> list[dict[str, Any]]:
    reader = Reader()
    items = []
    for qid in qids:
        entity = reader.wiki(action="wbgetentities", ids=qid, props="info|claims")["entities"][qid]
        revisions = history(reader, qid)
        items.extend(plan_item(qid, entity, revisions[0].get("user") if revisions else None))
        time.sleep(0.3)
    return items


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--qids", nargs="+", required=True)
    parser.add_argument("--plan-out", type=Path, required=True)
    args = parser.parse_args()
    plan = build_plan(args.qids)
    args.plan_out.write_text(json.dumps(plan, ensure_ascii=False, indent=1) + "\n")
    for item in plan:
        print(item["qid"], item["kind"], item["status"], [r["value"] for r in item["removals"]])


if __name__ == "__main__":
    main()
