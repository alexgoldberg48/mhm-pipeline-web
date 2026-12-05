"""Remove the catalogue record number from work and person labels (Rule W-407).

Audit 2026-12-04, fix step 5. The new label comes from the builder function
``_strip_ms_scope_suffix``, so the live items get the same name as a new build.

For each item the plan also changes:

* a description that would equal the new label (Wikibase refuses that): a work gets
  "חיבור בכתב יד <record>" in Hebrew or "Work in manuscript <record>" in English,
* an alias that would equal the new label: the edit removes it.

Plan mode reads public Wikidata only. It holds an item when the account did not make
the first revision, another account edited the item, the new name is empty or still
has a record number, a person needs a new description, or another item already has
the new label with the same description.

Execute mode needs the live Publication credential (Heroku only). One revision-bound
``wbeditentity`` per item; the script reads the item before and after the edit and
requires the exact planned result (Rule W-307).

Usage::

    python -m scripts.fix_record_number_labels --plan-out ../docs/audits/.../label_plan.json
    python -m scripts.fix_record_number_labels --site live --plan PLAN --qid Q1 --out r.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections.abc import Callable, Iterable, Mapping
from copy import deepcopy
from pathlib import Path
from typing import Any

from app.pipeline.hmo_canonical_wikidata import _strip_ms_scope_suffix
from app.pipeline.wikidata_gila_execution import WriteRejectedError, semantic_entity
from scripts.plan_wrong_authority_removals import Reader, history
from scripts.redirect_own_duplicates import (
    CREATOR,
    SITES,
    _edited_revision,
    _gateway,
    _with_rejection_retry,
)

SUMMARY = "Remove a catalogue record number from the label (MHM Pipeline audit 2026-12-04)"
_MARKER = "Remove a catalogue record number from the label"
RECORD_NUMBER = re.compile(r"(?<!\d)99\d{8,}(?!\d)")
AUDIT = Path(__file__).resolve().parents[2] / "docs/audits/created-items-audit-2026-12-04"
_KINDS = {"Q5": "person", "Q47461344": "work"}
_WORK_DESCRIPTION = {"he": "חיבור בכתב יד {record}", "en": "Work in manuscript {record}"}
# Review 2026-12-05: the other account removed a wrong J9U ID and did not touch the label.
APPROVED_OTHER_EDITORS = {"Q141953226": frozenset({"אביעדר"})}


def _kind(entity: Mapping[str, Any]) -> str | None:
    values = {
        ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value", {}).get("id")
        for c in (entity.get("claims") or {}).get("P31", [])
    }
    kinds = {_KINDS[v] for v in values if v in _KINDS}
    return kinds.pop() if len(kinds) == 1 else None


def label_change(entity: Mapping[str, Any]) -> dict[str, Any]:
    """The labels, descriptions and aliases that change, and the reasons to hold."""
    kind = _kind(entity)
    labels, descriptions, remove_aliases, reasons = {}, {}, {}, []
    for lang, row in (entity.get("labels") or {}).items():
        old = str(row["value"])
        match = RECORD_NUMBER.search(old)
        if not match:
            continue
        new = _strip_ms_scope_suffix(old)
        if not new or RECORD_NUMBER.search(new):
            reasons.append(f"the {lang} label {old!r} has no clean name")
            continue
        labels[lang] = new
        description = str(((entity.get("descriptions") or {}).get(lang) or {}).get("value") or "")
        if description == new:
            if kind == "work" and lang in _WORK_DESCRIPTION:
                descriptions[lang] = _WORK_DESCRIPTION[lang].format(record=match.group())
            else:
                reasons.append(f"the {lang} description would equal the label")
        same = [
            a["value"] for a in (entity.get("aliases") or {}).get(lang, []) if a["value"] == new
        ]
        if same:
            remove_aliases[lang] = same
    if kind is None:
        reasons.append("the item is not one work or one person")
    return {
        "kind": kind,
        "labels": labels,
        "descriptions": descriptions,
        "remove_aliases": remove_aliases,
        "reasons": reasons,
    }


def edit_data(change: Mapping[str, Any]) -> dict[str, Any]:
    data: dict[str, Any] = {}
    if change["labels"]:
        data["labels"] = {
            lang: {"language": lang, "value": v} for lang, v in change["labels"].items()
        }
    if change["descriptions"]:
        data["descriptions"] = {
            lang: {"language": lang, "value": v} for lang, v in change["descriptions"].items()
        }
    if change["remove_aliases"]:
        data["aliases"] = {
            lang: [{"language": lang, "value": v, "remove": ""} for v in values]
            for lang, values in change["remove_aliases"].items()
        }
    return data


def expected_after(entity: Mapping[str, Any], change: Mapping[str, Any]) -> dict[str, Any]:
    after = deepcopy(dict(entity))
    for lang, value in change["labels"].items():
        after["labels"][lang] = {"language": lang, "value": value}
    for lang, value in change["descriptions"].items():
        after.setdefault("descriptions", {})[lang] = {"language": lang, "value": value}
    for lang, values in change["remove_aliases"].items():
        kept = [a for a in after["aliases"][lang] if a["value"] not in values]
        if kept:
            after["aliases"][lang] = kept
        else:
            del after["aliases"][lang]
    if not after.get("aliases"):
        after["aliases"] = {}
    return after


def collisions(
    reader: Reader, qid: str, entity: Mapping[str, Any], change: Mapping[str, Any]
) -> list[str]:
    """Other items with the same new label and the same description in one language."""
    found = []
    for lang, label in change["labels"].items():
        description = change["descriptions"].get(lang) or str(
            ((entity.get("descriptions") or {}).get(lang) or {}).get("value") or ""
        )
        if not description:
            continue
        data = reader.wiki(
            action="query",
            list="search",
            srsearch=f'inlabel:"{label}"@{lang}',
            srnamespace="0",
            srlimit="500",
            srinfo="totalhits",
        )
        if data["query"]["searchinfo"]["totalhits"] > 500:
            found.append(f"too many items have the {lang} label {label!r}")
            continue
        others = [row["title"] for row in data["query"]["search"] if row["title"] != qid]
        for start in range(0, len(others), 50):
            batch = reader.wiki(
                action="wbgetentities",
                ids="|".join(others[start : start + 50]),
                props="labels|descriptions",
                languages=lang,
            )
            for other, row in batch["entities"].items():
                if (
                    row.get("labels", {}).get(lang, {}).get("value") == label
                    and row.get("descriptions", {}).get(lang, {}).get("value") == description
                ):
                    found.append(f"{other} has the same {lang} label and description")
        time.sleep(0.5)
    return found


def build_plan(qids: list[str]) -> list[dict[str, Any]]:
    reader = Reader()
    plan = []
    for start in range(0, len(qids), 50):
        data = reader.wiki(
            action="wbgetentities",
            ids="|".join(qids[start : start + 50]),
            props="info|labels|descriptions|aliases|claims",
        )
        for qid, entity in data["entities"].items():
            if "missing" in entity or entity.get("id") != qid:
                continue
            if not any(
                RECORD_NUMBER.search(r["value"]) for r in (entity.get("labels") or {}).values()
            ):
                continue
            if _kind(entity) is None and any(
                ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value", {}).get("id")
                == "Q87167"
                for c in (entity.get("claims") or {}).get("P31", [])
            ):
                continue  # A manuscript designation may cite its record (W-269).
            change = label_change(entity)
            revisions = history(reader, qid)
            reasons = list(change["reasons"])
            if not revisions or revisions[0].get("user") != CREATOR:
                reasons.append("the account did not make the first revision")
            others = sorted({str(r.get("user")) for r in revisions if r.get("user") != CREATOR})
            if others and set(others) != APPROVED_OTHER_EDITORS.get(qid):
                reasons.append(f"other accounts edited the item: {', '.join(others)}")
            if not reasons:
                reasons += collisions(reader, qid, entity, change)
            plan.append(
                {
                    "qid": qid,
                    "lastrevid": entity.get("lastrevid"),
                    "status": "held" if reasons else "ready",
                    "reasons": reasons,
                    "before": {
                        k: entity.get(k) or {} for k in ("labels", "descriptions", "aliases")
                    },
                    **{k: change[k] for k in ("kind", "labels", "descriptions", "remove_aliases")},
                }
            )
            time.sleep(0.3)
        time.sleep(0.5)
    return sorted(plan, key=lambda row: int(row["qid"][1:]))


def markdown(plan: list[Mapping[str, Any]]) -> str:
    ready = [row for row in plan if row["status"] == "ready"]
    lines = [
        "# Step 5 plan: labels with a record number (dry run)",
        "",
        f"Items: {len(plan)}. Ready: {len(ready)}. Held: {len(plan) - len(ready)}.",
        "",
        "| Item | Kind | Status | Label before → after | Description change "
        "| Alias removed | Reasons |",
        "|---|---|---|---|---|---|---|",
    ]
    for row in plan:
        before = row["before"]["labels"]
        labels = "; ".join(
            f"{lang}: {before[lang]['value']} → {v}" for lang, v in row["labels"].items()
        )
        descriptions = "; ".join(f"{lang}: {v}" for lang, v in row["descriptions"].items())
        aliases = "; ".join(f"{lang}: {', '.join(v)}" for lang, v in row["remove_aliases"].items())
        lines.append(
            f"| {row['qid']} | {row['kind']} | {row['status']} | {labels} | {descriptions} "
            f"| {aliases} | {'; '.join(row['reasons'])} |"
        )
    return "\n".join(lines) + "\n"


def _names(entity: Mapping[str, Any]) -> dict[str, Any]:
    return {k: entity.get(k) or {} for k in ("labels", "descriptions", "aliases")}


def _send(gateway: Any, qid: str, base: int, change: Mapping[str, Any], sleep) -> int:
    result = _with_rejection_retry(
        lambda: gateway.post(
            {
                "action": "wbeditentity",
                "id": qid,
                "baserevid": base,
                "data": json.dumps(edit_data(change), ensure_ascii=False),
                "summary": SUMMARY,
            }
        ),
        sleep,
    )
    return _edited_revision(result, qid)


def fix_item(
    gateway: Any, item: Mapping[str, Any], sleep: Callable[[float], None] = time.sleep
) -> dict[str, Any]:
    """One edit, or two when a description or alias must change before the label.

    Wikibase checks each part of an edit against the item before the edit, so a new
    label that equals the current description fails even when the same edit changes
    the description (``modification-failed``, Q141755081, 2026-12-05).
    """
    qid = item["qid"]
    receipt: dict[str, Any] = {"qid": qid, "status": "blocked"}
    first = {
        "labels": {},
        "descriptions": item["descriptions"],
        "remove_aliases": item["remove_aliases"],
    }
    second = {"labels": item["labels"], "descriptions": {}, "remove_aliases": {}}
    two_steps = bool(item["descriptions"] or item["remove_aliases"])
    started = False
    try:
        fresh = gateway.fetch(qid)

        def ours() -> bool:
            latest = gateway.latest_revision(qid)
            return latest.get("user") == CREATOR and _MARKER in str(latest.get("comment"))

        labels = {lang: row["value"] for lang, row in (fresh.get("labels") or {}).items()}
        if all(labels.get(lang) == value for lang, value in item["labels"].items()) and ours():
            return {**receipt, "status": "already_done", "revision": fresh.get("lastrevid")}
        after_first = _names(expected_after(dict(item["before"]), first))
        resumed = (
            two_steps and semantic_entity(_names(fresh)) == semantic_entity(after_first) and ours()
        )
        if resumed:
            if label_change(fresh)["labels"] != item["labels"]:
                raise ValueError(f"{qid}: the builder now gives another result than the plan.")
        else:
            if fresh.get("lastrevid") != item["lastrevid"]:
                raise ValueError(f"{qid}: the item changed after the plan.")
            if semantic_entity(_names(fresh)) != semantic_entity(item["before"]):
                raise ValueError(f"{qid}: the names are not as planned.")
            change = label_change(fresh)
            if change["reasons"] or any(
                change[k] != item[k] for k in ("labels", "descriptions", "remove_aliases")
            ):
                raise ValueError(f"{qid}: the builder now gives another result than the plan.")
        gateway.assert_allowed(qid)
        base = fresh["lastrevid"]
        current = fresh
        if two_steps and not resumed:
            started = True
            base = _send(gateway, qid, base, first, sleep)
            current = gateway.fetch(qid)
            if current.get("lastrevid") != base or semantic_entity(current) != semantic_entity(
                expected_after(fresh, first)
            ):
                raise RuntimeError(f"{qid}: the first edit does not match the plan.")
        started = True
        revision = _send(gateway, qid, base, second if two_steps else {**first, **second}, sleep)
        check = gateway.fetch(qid)
        if check.get("lastrevid") != revision or semantic_entity(check) != semantic_entity(
            expected_after(current, second)
        ):
            raise RuntimeError(f"{qid}: the live item does not match the planned result.")
        return {**receipt, "status": "verified", "revision": revision}
    except (ValueError, WriteRejectedError) as error:
        status = "uncertain" if started and isinstance(error, ValueError) else "blocked"
        return {**receipt, "status": status, "reason": str(error)}
    except Exception as error:  # noqa: BLE001 — every outcome becomes a receipt
        return {**receipt, "status": "uncertain", "reason": f"{type(error).__name__}: {error}"}


def run(gateway: Any, items: Iterable[Mapping[str, Any]], out: Path) -> list[dict[str, Any]]:
    receipts: list[dict[str, Any]] = []
    for item in items:
        receipt = fix_item(gateway, item)
        receipts.append(receipt)
        out.write_text(json.dumps(receipts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(receipt, ensure_ascii=False), flush=True)
        if receipt["status"] == "uncertain":
            break
    return receipts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--created", type=Path, default=AUDIT / "created_qids_standalone.txt")
    parser.add_argument("--plan-out", type=Path, help="Write a new plan (read-only).")
    parser.add_argument("--plan", type=Path, help="Run this plan.")
    parser.add_argument("--qid", action="append", help="Run only the plan for this item.")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--site", choices=["live"])
    args = parser.parse_args()
    if args.plan_out:
        qids = [
            line.strip()
            for line in args.created.read_text(encoding="utf-8").split()
            if line.strip()
        ]
        plan = build_plan(qids)
        args.plan_out.write_text(
            json.dumps(plan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        args.plan_out.with_suffix(".md").write_text(markdown(plan), encoding="utf-8")
        print(markdown(plan).split("\n\n")[1])
        return
    if not (args.plan and args.out and args.site):
        raise SystemExit("Give --plan-out, or --site, --plan and --out.")
    items = [
        row for row in json.loads(args.plan.read_text(encoding="utf-8")) if row["status"] == "ready"
    ]
    if args.qid:
        items = [row for row in items if row["qid"] in set(args.qid)]
        if len(items) != len(set(args.qid)):
            raise SystemExit("Each --qid must name one ready item of the plan.")
    receipts = run(_gateway(SITES[args.site]), items, args.out)
    if len(receipts) != len(items) or any(
        r["status"] not in {"verified", "already_done"} for r in receipts
    ):
        sys.exit(1)


if __name__ == "__main__":
    main()
