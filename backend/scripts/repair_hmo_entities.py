"""Repair four known defect kinds on all HMO Wikibase entities (Rule W-448).

Checks (each fix is exact; nothing needs a judgment):

* ``description`` — a description that starts with ``Linked to N manuscripts (…). ``.
  The BFS scope of W-48 reached unrelated manuscripts through shared hubs (an
  evidence chain of one manuscript said "Linked to 4 manuscripts"). The prefix
  is removed; the rest of the description stays.
* ``mazal`` — a Mazal / NLI number (987…) in P272 (VIAF ID) or in a P290 VIAF
  URL (W-404). Both claims are removed, and the number becomes P296 (Mazal / NLI
  authority ID) when the item does not have it. A number that the 2026-12-02
  audit disproved for that person is only removed (see
  ``repair_hmo_j9u_viaf_claims``).
* ``boolean`` — P204 or P142 with ``True``/``False`` next to the same value in
  lower case. The capitalized twin is removed.
* ``year`` — P77 or P219 with a plain year next to ``+YYYY-00-00T00:00:00Z``.
  The plain twin is removed.

Plan (read only, no credentials):
    python -m scripts.repair_hmo_entities --out plan.json [--checks description,mazal] [--only Q1,Q2]

Write (on Heroku, where the server OAuth credentials are):
    python -m scripts.repair_hmo_entities --execute --plan plan.json --out receipts.json [--limit 50]

The write mode sends one edit per item with the planned base revision. It stops
an item when the live item no longer gives the same plan, records an API
refusal (for example a label and description conflict) and continues, and
stops the run on any other error.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
import time
import unicodedata
from typing import Any, Iterable, Mapping

import requests

from app.pipeline.wikidata_person_authority_proof import _REJECTED_MAZAL_MATCHES

_BASE = "https://mhm-hmo.wikibase.cloud"
_API = f"{_BASE}/w/api.php"
_SPARQL = f"{_BASE}/query/sparql"
_USER_AGENT = "MHMPipeline/1.0 (HMO entity repair, Rule W-448)"
CHECKS = ("description", "mazal", "boolean", "year", "label")
# Property ID → the English label it must have on the live Wikibase (fail closed).
PROPERTIES = {
    "P272": "VIAF ID",
    "P290": "same as",
    "P296": "Mazal / NLI authority ID",
    "P204": "is factual",
    "P142": "has production date certain",
    "P77": "earliest possible date",
    "P219": "latest possible date",
}
_PREFIX = re.compile(r"^Linked to \d+ manuscripts \([^)]*\)\.\s*")
_MAZAL = re.compile(r"987\d{10,}")
_VIAF_URL = re.compile(r"^https?://(?:www\.)?viaf\.org/viaf/(987\d{10,})/?$", re.IGNORECASE)
_PLAIN_YEAR = re.compile(r"-?\d{1,4}")
_DISPROVED = {(hmo, number) for _, hmo, number in _REJECTED_MAZAL_MATCHES}
_PER_ITEM_ERRORS = {"modification-failed", "failed-save", "editconflict", "no-such-claim", "invalid-guid"}
_CANDIDATES = {
    "description": 'SELECT DISTINCT ?i WHERE { ?i schema:description ?d . FILTER(STRSTARTS(?d, "Linked to ")) }',
    "mazal": """SELECT DISTINCT ?i WHERE {
        { ?i wdt:P272 ?v . FILTER(STRSTARTS(STR(?v), "987")) }
        UNION { ?i wdt:P290 ?v . FILTER(REGEX(STR(?v), "viaf\\\\.org/viaf/987")) } }""",
    # A second VALUES block made the query service return millions of rows; FILTER keeps it small.
    "boolean": """SELECT DISTINCT ?i WHERE { VALUES ?p { wdt:P204 wdt:P142 } ?i ?p ?v . FILTER(STR(?v) IN ("True", "False")) }""",
    "year": """SELECT DISTINCT ?i WHERE { VALUES ?p { wdt:P77 wdt:P219 } ?i ?p ?v . FILTER(REGEX(?v, "^-?[0-9]{1,4}$")) }""",
    "label": """SELECT DISTINCT ?i WHERE { ?i rdfs:label ?l . FILTER(REGEX(?l, " — 99[0-9]{16}")) }""",
}
_PREFIXES = f"""PREFIX schema: <http://schema.org/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX wdt: <{_BASE}/prop/direct/>
"""


def _value(claim: Mapping[str, Any]) -> object:
    return ((claim.get("mainsnak") or {}).get("datavalue") or {}).get("value")


def _string_claims(entity: Mapping[str, Any], pid: str) -> list[tuple[str, str]]:
    return [
        (claim["id"], value) for claim in (entity.get("claims") or {}).get(pid, [])
        if isinstance(value := _value(claim), str)
    ]


def description_fixes(entity: Mapping[str, Any]) -> dict[str, str]:
    """Language → the description without the `Linked to N manuscripts` prefix.

    A rest that equals the label is no description (Wikibase refuses it), so the
    fix removes the description (an empty value).
    """
    fixes = {}
    labels = entity.get("labels") or {}
    for lang, row in (entity.get("descriptions") or {}).items():
        text = (row or {}).get("value") or ""
        if _PREFIX.match(text):
            rest = _PREFIX.sub("", text, count=1).strip()
            label = ((labels.get(lang) or {}).get("value") or "").strip()
            fixes[lang] = "" if _same(rest, label) else rest
    return fixes


def _same(a: str, b: str) -> bool:
    """Equal after NFC and case folding, without separators at the end (`נתן ·` is `נתן`)."""
    def norm(text: str) -> str:
        return unicodedata.normalize("NFC", text).casefold().rstrip(" ·.,;:|-–—")
    return norm(a) == norm(b)


def mazal_fixes(entity: Mapping[str, Any]) -> tuple[list[str], list[str]]:
    """Return (claim IDs to remove, Mazal numbers to add as P296)."""
    qid = entity.get("id")
    remove, numbers = [], []
    for claim_id, value in _string_claims(entity, "P272"):
        if _MAZAL.fullmatch(value.strip()):
            remove.append(claim_id)
            numbers.append(value.strip())
    for claim_id, value in _string_claims(entity, "P290"):
        if match := _VIAF_URL.match(value.strip()):
            remove.append(claim_id)
            numbers.append(match.group(1))
    present = {value for _, value in _string_claims(entity, "P296")}
    add = [
        number for number in dict.fromkeys(numbers)
        if number not in present and (qid, number) not in _DISPROVED
    ]
    return remove, add


def twin_fixes(entity: Mapping[str, Any], check: str) -> list[str]:
    """Return the claim IDs of the duplicate form (`boolean` or `year`)."""
    remove = []
    pids = ("P204", "P142") if check == "boolean" else ("P77", "P219")
    for pid in pids:
        claims = _string_claims(entity, pid)
        values = {value for _, value in claims}
        for claim_id, value in claims:
            if check == "boolean" and value in ("True", "False") and value.lower() in values:
                remove.append(claim_id)
            if (check == "year" and _PLAIN_YEAR.fullmatch(value)
                    and f"+{int(value):04d}-00-00T00:00:00Z" in values):
                remove.append(claim_id)
    return remove


_LABEL_SUFFIX = re.compile(r"^(?P<base>.*?) — (?P<cn>99\d{16})(?: \(\d+\))?$")
_RECORD_NUMBER = re.compile(r"99\d{16}")


def own_record_number(entity: Mapping[str, Any]) -> str:
    """The one record number in the item's own source URI (P293), or ""."""
    found = {cn for _, uri in _string_claims(entity, "P293") for cn in _RECORD_NUMBER.findall(uri)}
    return found.pop() if len(found) == 1 else ""


def label_fixes(entity: Mapping[str, Any]) -> dict[str, str]:
    """Language → the label with its own record number in the ` — <number>` suffix (Rule W-449).

    The suffix named the first manuscript of the W-48 BFS scope, often another
    manuscript. An item without its own record number is left for review.
    """
    own = own_record_number(entity)
    if not own:
        return {}
    fixes = {}
    for lang, row in (entity.get("labels") or {}).items():
        match = _LABEL_SUFFIX.match((row or {}).get("value") or "")
        if match and match["cn"] != own:
            fixes[lang] = f"{match['base']} — {own}"
    return fixes


def plan_item(entity: Mapping[str, Any], checks: Iterable[str]) -> dict[str, Any]:
    checks = set(checks)
    row: dict[str, Any] = {
        "qid": entity.get("id"), "base_revid": entity.get("lastrevid"),
        "descriptions": {}, "remove": [], "add_p296": [], "refused": [],
    }
    if "missing" in entity or type(entity.get("lastrevid")) is not int:
        row["refused"].append("the item is missing or has no revision")
        return row
    if "description" in checks:
        row["descriptions"] = description_fixes(entity)
    if "mazal" in checks:
        remove, add = mazal_fixes(entity)
        row["remove"] += remove
        row["add_p296"] = add
    for check in ("boolean", "year"):
        if check in checks:
            row["remove"] += twin_fixes(entity, check)
    if "label" in checks:
        row["labels"] = label_fixes(entity)
        # A collision counter is set over the whole plan, so the row is bound to the revision.
        row["override"] = bool(row["labels"])
    return row


def has_work(row: Mapping[str, Any]) -> bool:
    return bool(row["descriptions"] or row["remove"] or row["add_p296"] or row.get("labels"))


def number_label_collisions(plan: list[dict[str, Any]], entities: Mapping[str, Mapping[str, Any]]) -> None:
    """Give a new label a ` (n)` counter when another item in the plan gets the same label and description."""
    seen: set[tuple[str, str, str]] = set()
    for row in plan:
        entity = entities.get(row["qid"]) or {}
        for lang, label in sorted((row.get("labels") or {}).items()):
            desc = row["descriptions"].get(lang)
            if desc is None:
                desc = (((entity.get("descriptions") or {}).get(lang)) or {}).get("value") or ""
            candidate, n = label, 2
            while (lang, candidate, desc) in seen:
                candidate, n = f"{label} ({n})", n + 1
            row["labels"][lang] = candidate
            seen.add((lang, candidate, desc))


def refuse_label_conflicts(plan: list[dict[str, Any]], entities: Mapping[str, Mapping[str, Any]]) -> None:
    """Refuse items whose new label + description would equal another item's in the plan."""
    seen: dict[tuple[str, str, str], str] = {}
    for row in plan:
        entity = entities.get(row["qid"]) or {}
        for lang, text in row["descriptions"].items():
            label = (((entity.get("labels") or {}).get(lang)) or {}).get("value") or ""
            if not label or not text:
                continue
            key = (lang, label, text)
            if key in seen:
                row["refused"].append(f"{lang} label and description would equal {seen[key]}")
            else:
                seen[key] = row["qid"]


def edit_data(row: Mapping[str, Any]) -> dict[str, Any]:
    data: dict[str, Any] = {}
    if row.get("labels"):
        data["labels"] = {lang: {"language": lang, "value": text} for lang, text in row["labels"].items()}
    if row["descriptions"]:
        data["descriptions"] = {lang: {"language": lang, "value": text} for lang, text in row["descriptions"].items()}
    claims: list[dict[str, Any]] = [{"id": claim_id, "remove": ""} for claim_id in row["remove"]]
    claims += [{
        "type": "statement", "rank": "normal",
        "mainsnak": {"snaktype": "value", "property": "P296",
                     "datavalue": {"value": number, "type": "string"}},
    } for number in row["add_p296"]]
    if claims:
        data["claims"] = claims
    return data


def summary(row: Mapping[str, Any]) -> str:
    parts = []
    if row.get("labels"):
        parts.append("use the item's own record number in the label suffix (Rule W-449)")
    if row["descriptions"]:
        parts.append("remove the wrong 'Linked to N manuscripts' description prefix")
    if row["add_p296"]:
        parts.append("move the Mazal number from VIAF to P296")
    if row["remove"]:
        parts.append(f"remove {len(row['remove'])} wrong or duplicate claims")
    return "; ".join(parts) + " (Rule W-448)"


def _get(params: Mapping[str, str]) -> Mapping[str, Any]:
    for attempt in range(4):
        response = requests.get(_API, params={**params, "format": "json"},
                                headers={"User-Agent": _USER_AGENT}, timeout=60)
        if response.status_code < 500 and response.status_code != 429:
            response.raise_for_status()
            payload = response.json()
            if payload.get("error"):
                raise RuntimeError(f"{params.get('action')} failed: {payload['error']}")
            return payload
        time.sleep(5 * (attempt + 1))
    response.raise_for_status()
    raise RuntimeError("unreachable")


def read_entities(qids: list[str]) -> dict[str, Mapping[str, Any]]:
    out: dict[str, Mapping[str, Any]] = {}
    for start in range(0, len(qids), 50):
        payload = _get({"action": "wbgetentities", "ids": "|".join(qids[start:start + 50]),
                        "props": "info|claims|labels|descriptions"})
        out.update(payload["entities"])
        time.sleep(0.5)
    return out


def check_properties() -> None:
    entities = read_entities(list(PROPERTIES))
    for pid, label in PROPERTIES.items():
        live = (((entities.get(pid) or {}).get("labels") or {}).get("en") or {}).get("value")
        if live != label:
            raise RuntimeError(f"{pid} has the label {live!r}, expected {label!r}; stop")


def candidates(checks: Iterable[str]) -> list[str]:
    found: set[str] = set()
    for check in checks:
        response = requests.post(_SPARQL, data={"query": _PREFIXES + _CANDIDATES[check]}, timeout=180,
                                 headers={"User-Agent": _USER_AGENT, "Accept": "application/sparql-results+json"})
        response.raise_for_status()
        found.update(row["i"]["value"].rsplit("/", 1)[1] for row in response.json()["results"]["bindings"])
    return sorted(found, key=lambda qid: int(qid[1:]))


def build_plan(checks: list[str], only: list[str] | None = None) -> list[dict[str, Any]]:
    check_properties()
    qids = only or candidates(checks)
    entities = read_entities(qids)
    plan = [plan_item(entities.get(qid) or {"id": qid, "missing": ""}, checks) for qid in qids]
    plan = [row for row in plan if has_work(row) or row["refused"]]
    refuse_label_conflicts(plan, entities)
    number_label_collisions(plan, entities)
    for row in plan:
        row["checks"] = checks
    return plan


def execute(plan: list[dict[str, Any]], limit: int | None = None) -> list[dict[str, Any]]:
    from app.services.wikibase_credentials import build_server_wikibase_writer  # noqa: PLC0415
    from converter.wikibase.cloud_client import wikibase_edit_summary  # noqa: PLC0415

    check_properties()
    rows = [row for row in plan if not row["refused"]][:limit]
    writer = build_server_wikibase_writer()
    writer.ensure_authenticated()
    receipts: list[dict[str, Any]] = []
    for start in range(0, len(rows), 50):
        chunk = rows[start:start + 50]
        live = read_entities([row["qid"] for row in chunk])
        for row in chunk:
            entity = live.get(row["qid"]) or {"id": row["qid"], "missing": ""}
            if row.get("override"):
                # A reviewed row (written by hand): it holds only while the item is unchanged.
                if entity.get("lastrevid") != row["base_revid"]:
                    receipts.append({**row, "status": "stopped", "reason": "the live item changed after the review"})
                    continue
            elif {**plan_item(entity, row["checks"]), "checks": row["checks"]} != row:
                receipts.append({**row, "status": "stopped", "reason": "the live item changed after the plan"})
                continue
            result = writer._post_with_retry({
                "action": "wbeditentity", "id": row["qid"],
                "data": json.dumps(edit_data(row), ensure_ascii=False),
                "baserevid": str(row["base_revid"]),
                "summary": wikibase_edit_summary(summary(row)),
                "bot": "1", "token": writer._get_csrf_token(), "format": "json",
            })
            if result.get("success") == 1:
                receipts.append({**row, "status": "edited",
                                 "new_revid": (result.get("entity") or {}).get("lastrevid")})
                continue
            error = result.get("error") or {}
            receipts.append({**row, "status": "failed", "error": error})
            if error.get("code") not in _PER_ITEM_ERRORS:
                # An unknown answer is not a per-item refusal: stop, never retry blindly.
                return receipts
    return receipts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--execute", action="store_true", help="send the edits in --plan")
    parser.add_argument("--plan", type=Path, help="a plan written by the read-only mode")
    parser.add_argument("--checks", default=",".join(CHECKS), help=f"comma list from {CHECKS}")
    parser.add_argument("--only", default="", help="comma list of QIDs instead of the SPARQL candidates")
    parser.add_argument("--limit", type=int, help="the most items to edit in this run")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    checks = [check for check in args.checks.split(",") if check]
    if unknown := set(checks) - set(CHECKS):
        parser.error(f"unknown checks: {sorted(unknown)}")
    if args.execute:
        if args.plan is None:
            parser.error("--execute requires --plan")
        rows = execute(json.loads(args.plan.read_text()), args.limit)
    else:
        rows = build_plan(checks, [qid for qid in args.only.split(",") if qid] or None)
    args.out.write_text(json.dumps(rows, ensure_ascii=False, indent=2))
    counts: dict[str, int] = {}
    for row in rows:
        status = row.get("status") or ("refused" if row["refused"] else "planned")
        counts[status] = counts.get(status, 0) + 1
    print("items", len(rows), counts)
    print("descriptions", sum(len(row["descriptions"]) for row in rows),
          "claims removed", sum(len(row["remove"]) for row in rows),
          "P296 added", sum(len(row["add_p296"]) for row in rows),
          "labels", sum(len(row.get("labels") or {}) for row in rows))
    return 1 if any(row.get("status") in ("stopped", "failed") for row in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
