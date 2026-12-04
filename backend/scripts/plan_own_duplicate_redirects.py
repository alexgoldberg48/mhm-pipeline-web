"""Plan the redirect of each copy of our own Wikidata items (dry run, no writes).

Decision 2026-12-04: each copy becomes a redirect, and only items that the
project account created change. For each copy the plan lists:

1. the claims on our items that link to the copy (repoint them to the target);
2. the clear of the copy (``wbeditentity`` with ``clear``, bound to its revision);
3. ``wbcreateredirect`` from the copy to the target. The target does not change.

A copy is held for review when another user created it, another user edited
it, it has sitelinks, it has claims that the target lacks, or its group is not
one identity (a different HMO link or identifier).

Usage (from backend/):
    python -m scripts.plan_own_duplicate_redirects \
        --report ../docs/audits/created-items-audit-2026-12-04/report.json \
        --cache-dir /tmp/plan-cache --out plan.json --markdown plan.md
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from scripts.audit_created_wikidata_items import (
    CREATOR,
    HUMAN,
    Api,
    _label,
    _name_key,
    _p31,
    _person_sources,
    _snaks,
    _value,
)

# Q141757106 and its copies are Bassani; Q118924043 (another user, 2023) has the
# same VIAF 61512894 and stays. Our copies redirect to it.
EXTERNAL_TARGETS = {"Q141757106": ("Q118924043", "P214", "61512894")}
IDENTIFIER_PIDS = ("P214", "P8189", "P244", "P227", "P213", "P268", "P3959")
IGNORED_DIFF_PIDS = {"P2888"}


def _qnum(qid: str) -> int:
    return int(qid[1:])


def _values(entity: dict[str, Any], pid: str) -> set[str]:
    return {
        value
        for p, claim in _snaks(entity)
        if p == pid and claim.get("rank") != "deprecated" and (value := _value(claim["mainsnak"]))
    }


def _claim_keys(entity: dict[str, Any]) -> set[tuple[str, str]]:
    keys: set[tuple[str, str]] = set()
    for pid, claim in _snaks(entity):
        snak = claim["mainsnak"]
        value = _value(snak)
        if value is None:
            value = json.dumps(
                snak.get("datavalue", {}).get("value"), sort_keys=True, ensure_ascii=False
            )
        keys.add((pid, value))
    return keys


def _first_revision(api: Api, qid: str) -> dict[str, Any]:
    data = api.get(
        {
            "action": "query",
            "prop": "revisions",
            "titles": qid,
            "rvprop": "ids|user|timestamp",
            "rvlimit": "1",
            "rvdir": "newer",
        }
    )
    pages = data.get("query", {}).get("pages", [])
    revisions = pages[0].get("revisions", []) if pages else []
    return revisions[0] if revisions else {}


def _links_here(api: Api, qids: list[str]) -> dict[str, set[str]]:
    links: dict[str, set[str]] = defaultdict(set)
    for start in range(0, len(qids), 50):
        params = {
            "action": "query",
            "prop": "linkshere",
            "titles": "|".join(qids[start : start + 50]),
            "lhnamespace": "0",
            "lhlimit": "max",
            "lhprop": "title",
        }
        while True:
            data = api.get(params)
            for page in data.get("query", {}).get("pages", []):
                links[page["title"]].update(row["title"] for row in page.get("linkshere", []))
            if "continue" not in data:
                break
            params = {**params, **data["continue"]}
    return links


def _identity_key(entity: dict[str, Any]) -> tuple[Any, ...]:
    if HUMAN in _p31(entity):
        return ("person", _name_key(_label(entity)))
    description = ((entity.get("descriptions") or {}).get("en") or {}).get("value", "")
    return ("other", _label(entity).strip().lower(), description.strip().lower())


def build_groups(report: dict[str, Any], entities: dict[str, Any]) -> list[dict[str, Any]]:
    """Regroup the audit groups by identity; split a group with different HMO links or IDs."""
    members: dict[str, set[str]] = defaultdict(set)
    for finding in report["findings"]:
        if finding["kind"] == "duplicate_of_own_item":
            members[finding["keep"]].update({finding["keep"], finding["qid"]})
    for qid in EXTERNAL_TARGETS:
        if qid in entities:
            members.setdefault(qid, {qid})
    # Join the audit groups that are the same identity (the Bassani copies).
    by_identity: dict[tuple[Any, ...], set[str]] = defaultdict(set)
    for qids in members.values():
        live = [q for q in qids if q in entities and "claims" in entities[q]]
        for qid in live:
            by_identity[_identity_key(entities[qid])].add(qid)
    groups: list[dict[str, Any]] = []
    for identity, qids in by_identity.items():
        # A part holds items whose HMO links and identifiers do not conflict.
        parts: list[tuple[dict[str, set[str]], list[str]]] = []
        for qid in sorted(qids, key=_qnum):
            entity = entities[qid]
            values = {pid: _values(entity, pid) for pid in ("P2888", *IDENTIFIER_PIDS)}
            for known, part in parts:
                if all(not v or not known[pid] or v == known[pid] for pid, v in values.items()):
                    for pid, v in values.items():
                        known[pid] |= v
                    part.append(qid)
                    break
            else:
                parts.append(({pid: set(v) for pid, v in values.items()}, [qid]))
        review = len(parts) > 1
        for known, part in parts:
            groups.append(
                {
                    "identity": identity[0],
                    "label": _label(entities[part[0]]),
                    "hmo_links": sorted(known["P2888"]),
                    "identifiers": sorted([pid, v] for pid in IDENTIFIER_PIDS for v in known[pid]),
                    "members": part,
                    "split_from_name_group": review,
                }
            )
    return sorted(groups, key=lambda g: (-len(g["members"]), g["members"][0]))


def plan(report: dict[str, Any], api: Api) -> dict[str, Any]:
    seed = {f["qid"] for f in report["findings"] if f["kind"] == "duplicate_of_own_item"}
    seed |= {f["keep"] for f in report["findings"] if f["kind"] == "duplicate_of_own_item"}
    seed |= set(EXTERNAL_TARGETS) | {target for target, _, _ in EXTERNAL_TARGETS.values()}
    qids = sorted(seed, key=_qnum)
    entities = api.entities(qids, "info|labels|descriptions|aliases|claims|sitelinks")
    contributors = api.contributors(qids)
    groups = build_groups(report, entities)
    links = _links_here(api, qids)
    linkers = sorted({q for qs in links.values() for q in qs}, key=_qnum)
    linker_entities = api.entities(linkers, "info|claims") if linkers else {}
    first_users = {
        q: _first_revision(api, q).get("user") for q in sorted(set(qids) | set(linkers), key=_qnum)
    }

    out_groups: list[dict[str, Any]] = []
    for group in groups:
        members = group["members"]
        external = next((EXTERNAL_TARGETS[q] for q in members if q in EXTERNAL_TARGETS), None)
        if external:
            target, pid, value = external
            target_entity = entities.get(target, {})
            target_ok = value in _values(target_entity, pid)
            copies = members
        else:
            # Keep the item that a foreign item links to, so no foreign link needs a redirect.
            linked = [
                q
                for q in members
                if any(
                    linker not in seed and first_users.get(linker) != CREATOR
                    for linker in links.get(q, set())
                )
            ]
            target = linked[0] if len(linked) == 1 else members[0]
            copies = [q for q in members if q != target]
            target_entity = entities[target]
            target_ok = first_users.get(target) == CREATOR and len(linked) <= 1
        if not copies:
            continue
        target_keys = _claim_keys(target_entity)
        group_review: list[str] = []
        group_notes: list[str] = []
        if group["split_from_name_group"]:
            group_notes.append("items of the same name with another HMO link stay separate")
        if not target_ok:
            group_review.append(f"the target {target} is not proved (creator or identifier)")
        sources = _person_sources(target_entity) if group["identity"] == "person" else None
        steps: list[dict[str, Any]] = []
        for copy in copies:
            entity = entities[copy]
            review: list[str] = []
            if first_users.get(copy) != CREATOR:
                review.append(f"first revision by {first_users.get(copy)!r}")
            notes: list[str] = []
            others = sorted(contributors.get(copy, set()) - {CREATOR})
            if others:
                foreign_edits = [r for r in api.revisions(copy) if r.get("user") != CREATOR]
                if all(
                    str(r.get("comment", "")).startswith("/* wbremoveclaims-remove")
                    for r in foreign_edits
                ):
                    notes.append(
                        f"{', '.join(others)} only removed claims; the redirect keeps them removed"
                    )
                else:
                    review.append(f"also edited by {', '.join(others)}")
            if entity.get("sitelinks"):
                review.append(f"has sitelinks: {', '.join(sorted(entity['sitelinks']))}")
            lost = sorted((_claim_keys(entity) - target_keys), key=str)
            lost = [k for k in lost if k[0] not in IGNORED_DIFF_PIDS]
            target_authors = _values(target_entity, "P50") | _values(target_entity, "P2093")
            name_only = {"P1559"} | ({"P2093"} if target_authors else set())
            if lost and all(pid in name_only for pid, _ in lost):
                notes.append(
                    "loses only a name form: " + "; ".join(f"{pid} {value}" for pid, value in lost)
                )
            elif lost:
                review.append(f"{len(lost)} claims that the target lacks")
            repoint: list[dict[str, Any]] = []
            foreign_links: list[str] = []
            for linker in sorted(links.get(copy, set()), key=_qnum):
                if linker in seed:
                    continue
                if first_users.get(linker) != CREATOR:
                    foreign_links.append(linker)
                    continue
                linker_entity = linker_entities.get(linker, {})
                for pid, claim in _snaks(linker_entity):
                    if _value(claim["mainsnak"]) == copy:
                        repoint.append(
                            {
                                "item": linker,
                                "base_revision": linker_entity.get("lastrevid"),
                                "claim_id": claim["id"],
                                "property": pid,
                                "from": copy,
                                "to": target,
                            }
                        )
            steps.append(
                {
                    "copy": copy,
                    "base_revision": entity.get("lastrevid"),
                    "repoint_links": repoint,
                    "foreign_links": foreign_links,
                    "lost_claims": [list(k) for k in lost],
                    "clear": {"action": "wbeditentity", "id": copy, "clear": True, "data": {}},
                    "redirect": {"action": "wbcreateredirect", "from": copy, "to": target},
                    "status": "review" if review or group_review else "ready",
                    "review_reasons": group_review + review,
                    "notes": group_notes + notes,
                }
            )
        out_groups.append(
            {
                **group,
                "target": target,
                "target_is_ours": not external,
                "target_has_source": bool(
                    sources
                    and (
                        sources["identifiers"]
                        or sources["independent_urls"]
                        or sources["stated_in"]
                    )
                )
                if sources
                else None,
                "steps": steps,
            }
        )
    return {"creator": CREATOR, "groups": out_groups}


def markdown(result: dict[str, Any]) -> str:
    rows = [
        "| Target | Label | Copies | Ready | Review | Links to repoint | Note |",
        "|---|---|---|---|---|---|---|",
    ]
    totals = defaultdict(int)
    for group in result["groups"]:
        ready = sum(s["status"] == "ready" for s in group["steps"])
        review = len(group["steps"]) - ready
        links = sum(len(s["repoint_links"]) for s in group["steps"])
        totals["copies"] += len(group["steps"])
        totals["ready"] += ready
        totals["review"] += review
        totals["links"] += links
        notes = sorted({r for s in group["steps"] for r in s["review_reasons"] + s["notes"]})
        if not group["target_is_ours"]:
            notes.insert(0, "target created by another user; it does not change")
        elif group["identity"] == "person" and not group["target_has_source"]:
            notes.insert(0, "target has no source: deletion request")
        rows.append(
            f"| {group['target']} | {group['label']} | {len(group['steps'])} | {ready} | {review} "
            f"| {links} | {'; '.join(notes)} |"
        )
    head = (
        f"Copies: {totals['copies']}. Ready: {totals['ready']}. Review: {totals['review']}. "
        f"Links on our items to repoint: {totals['links']}.\n\n"
    )
    return head + "\n".join(rows) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--cache-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--markdown", type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_text())
    result = plan(report, Api(args.cache_dir))
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=1))
    if args.markdown:
        args.markdown.write_text(markdown(result))
    print(markdown(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
