"""Plan the removal of wrong J9U IDs and the authority IDs derived from them (read-only).

The input is the 2026-12-04 audit (``j9u_check.json``). For each person with a J9U ID
whose NLI record names a different person, or matches only in part, or is missing from
the local MAZAL copy, the script reads:

- the live item, its first revision and its history (who added each claim);
- the VIAF cluster of the J9U ID (name headings, dates and the other source IDs).

An authority claim is derived from the J9U ID only when its value is an ID of that
VIAF cluster. A mismatch gets a removal plan. A partial or missing match gets the
evidence for a human decision; the script never decides identity by itself.
The script makes no edit.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import requests

from converter.wikidata.property_mapping import normalize_bnf, normalize_isni, normalize_lccn

API = "https://www.wikidata.org/w/api.php"
VIAF = "https://viaf.org/viaf/sourceID/J9U%7C{aid}?view=json"
CREATOR = "Alexander Goldberg IL"
USER_AGENT = "MHMPipeline/1.0 (https://github.com/alexgoldberg/mhm-pipeline; audit of own items)"
AUDIT = Path(__file__).parents[2] / "docs/audits/created-items-audit-2026-12-04"
# Authority properties that a VIAF cluster can supply.
CLUSTER_PROPERTIES = {
    "P214": "VIAF",
    "P213": "ISNI",
    "P244": "LC",
    "P268": "BNF",
    "P227": "DNB",
    "P691": "NKC",
    "P1006": "NTA",
    "P269": "SUDOC",
    "P950": "BNE",
    "P1015": "BIBSYS",
    "P396": "ICCU",
    "P409": "NLA",
    "P1207": "PLWABN",
    "P7859": "WKP",
    "P10832": "WKP",
}
_NORMALIZERS = {"P244": normalize_lccn, "P213": normalize_isni, "P268": normalize_bnf}
DATE_PROPERTIES = ("P569", "P570", "P1317", "P2031", "P2032")
# Alexander's review of 2026-12-05 for the matches that the local MAZAL copy could not decide.
# "remove": the NLI record names another person; "keep": the full VIAF heading agrees.
DECISIONS = {
    "Q141175595": "remove",  # לוב, יצחק, הכהן: a surname, not a patronymic
    "Q141175599": "remove",  # the record has no מרחב
    "Q141175649": "remove",  # סלימאן, יעקב בן יוסף, d. 1879
    "Q141175696": "remove",  # עמרם בן יוסף, b. 1102
    "Q141175700": "remove",  # יחיא בן אברהם הלוי, not בשירי
    "Q141175711": "remove",  # מוסי בן דאוד לוי, מצרי
    "Q141175715": "remove",  # ברוך אבן ברוך, not אבן חביב
    "Q141384820": "remove",  # טויל ... הלוי is not in our source
    "Q141748467": "remove",  # the heading is only בת שלמה
    "Q141748471": "remove",  # בן שלמה, נחום, b. 1957
    "Q141953253": "remove",  # Isaac ben Judah HaLevi (Q118161349)
    "Q141953262": "remove",  # Abraham Firkovich (Q2390259)
    "Q142258566": "keep",
    "Q142271124": "keep",
    "Q142323836": "keep",
    "Q142323841": "keep",  # Ferrares, Jacob; nothing conflicts
    "Q141748463": "remove",  # Seidman, Shlomo, b. 1950
    "Q141748504": "remove",  # מימרן, אלי, 1950-1991
    "Q141953226": "remove",  # Rabbi Yitzhak Yosef (Q8053935); W-402
    "Q141953228": "keep",  # the current J9U claim is a correction by another editor
    "Q142258526": "keep",
    "Q142258542": "keep",
    "Q142322855": "keep",
    "Q142322865": "keep",
}


class Reader:
    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})

    def get(self, url: str, params: Mapping[str, str] | None = None) -> dict[str, Any]:
        for attempt in range(5):
            response = self.session.get(url, params=params, timeout=60)
            if response.status_code in {429, 503}:
                time.sleep(min(60, 5 * (attempt + 1)))
                continue
            if response.status_code == 404:
                return {}
            response.raise_for_status()
            data = response.json()
            if isinstance(data, dict) and "error" in data and url == API:
                if data["error"].get("code") == "maxlag":
                    time.sleep(10)
                    continue
                raise RuntimeError(f"API error: {data['error']}")
            return data if isinstance(data, dict) else {}
        raise RuntimeError(f"The read kept failing: {url} {dict(params or {})}")

    def wiki(self, **params: str) -> dict[str, Any]:
        time.sleep(0.2)
        return self.get(API, {**params, "format": "json", "maxlag": "5"})


def _value(snak: Mapping[str, Any]) -> str:
    value = (snak.get("datavalue") or {}).get("value")
    if isinstance(value, dict):
        return str(value.get("id") or value.get("time") or value.get("text") or "")
    return "" if value is None else str(value)


def _normal(prop: str, value: str) -> str:
    normalizer = _NORMALIZERS.get(prop)
    return (normalizer(value) or value) if normalizer else value.replace(" ", "")


def viaf_cluster(reader: Reader, aid: str) -> dict[str, Any]:
    """Read the cluster that VIAF gives for the J9U ID, or report it as unavailable."""
    try:
        data = reader.get(VIAF.format(aid=aid))
    except (requests.RequestException, RuntimeError, ValueError) as error:
        return {"status": "unavailable", "reason": f"{type(error).__name__}: {error}"}
    cluster = data.get("ns1:VIAFCluster", data)
    if not isinstance(cluster, Mapping) or not cluster.get("ns1:viafID"):
        return {"status": "no_cluster"}
    raw = (cluster.get("ns1:sources") or {}).get("ns1:source", [])
    sources: dict[str, set[str]] = defaultdict(set)
    for row in raw if isinstance(raw, list) else [raw]:
        text = row.get("content") if isinstance(row, Mapping) else None
        if isinstance(text, str) and "|" in text:
            prefix, value = text.split("|", 1)
            sources[prefix].add(value.strip())
    headings_raw = (cluster.get("ns1:mainHeadings") or {}).get("ns1:data", [])
    headings = []
    for row in headings_raw if isinstance(headings_raw, list) else [headings_raw]:
        if isinstance(row, Mapping) and isinstance(row.get("ns1:text"), str):
            headings.append(row["ns1:text"])
    viaf_id = str(cluster["ns1:viafID"])
    keys = {("P214", viaf_id)}
    for prop, prefix in CLUSTER_PROPERTIES.items():
        for value in sources.get(prefix, ()):
            keys.add((prop, _normal(prop, value)))
    return {
        "status": "ok" if sources.get("J9U") == {aid} else "other_j9u",
        "viaf": viaf_id,
        "name_type": cluster.get("ns1:nameType"),
        "headings": headings,
        "birth": cluster.get("ns1:birthDate"),
        "death": cluster.get("ns1:deathDate"),
        "j9u": sorted(sources.get("J9U", ())),
        "keys": sorted([list(key) for key in keys]),
    }


def history(reader: Reader, qid: str) -> list[dict[str, Any]]:
    revisions: list[dict[str, Any]] = []
    params = {
        "action": "query",
        "prop": "revisions",
        "titles": qid,
        "rvprop": "ids|user|comment|timestamp",
        "rvlimit": "max",
        "rvdir": "newer",
    }
    while True:
        data = reader.wiki(**params)
        page = next(iter(data["query"]["pages"].values()))
        revisions.extend(page.get("revisions", []))
        if "continue" not in data:
            return revisions
        params.update(data["continue"])


def added_by(revisions: list[dict[str, Any]], prop: str, value: str) -> dict[str, Any]:
    """Name the first revision whose summary names the property and value; else the CREATE."""
    for revision in revisions:
        comment = str(revision.get("comment", ""))
        if f"Property:{prop}]]" in comment and value in comment:
            return {k: revision.get(k) for k in ("revid", "user", "timestamp", "comment")}
    if revisions:
        first = revisions[0]
        return {
            **{k: first.get(k) for k in ("revid", "user", "timestamp")},
            "comment": "assumed CREATE",
        }
    return {}


def removed_by_others(revisions: list[dict[str, Any]], prop: str) -> list[dict[str, Any]]:
    return [
        {k: r.get(k) for k in ("revid", "user", "timestamp", "comment")}
        for r in revisions
        if r.get("user") != CREATOR
        and "wbremoveclaims" in str(r.get("comment", ""))
        and f"Property:{prop}]]" in str(r.get("comment", ""))
    ]


def _references(claim: Mapping[str, Any]) -> list[dict[str, list[str]]]:
    return [
        {prop: [_value(snak) for snak in snaks] for prop, snaks in (ref.get("snaks") or {}).items()}
        for ref in claim.get("references", [])
    ]


def _cites_viaf(claim: Mapping[str, Any], viaf_id: str | None) -> bool:
    """A reference that cites the VIAF ID of the cluster shows that the claim came from it."""
    if not viaf_id:
        return False
    return any(viaf_id in values for ref in _references(claim) for values in [ref.get("P214", [])])


def plan_person(reader: Reader, row: list[Any], kind: str) -> dict[str, Any]:
    qid, label, aid = row[0], row[1], row[2]
    entry: dict[str, Any] = {
        "qid": qid,
        "audit_label": label,
        "j9u": aid,
        "kind": kind,
        "record_name": row[3] if len(row) > 3 else None,
        "record_dates": row[4] if len(row) > 4 else None,
    }
    data = reader.wiki(action="wbgetentities", ids=qid, redirects="no")
    entity = data.get("entities", {}).get(qid, {})
    if "missing" in entity or not entity:
        return {**entry, "status": "deleted"}
    if entity.get("redirects"):
        return {**entry, "status": "redirect"}
    revisions = history(reader, qid)
    entry["first_user"] = revisions[0]["user"] if revisions else None
    entry["lastrevid"] = entity["lastrevid"]
    entry["labels"] = {lang: v["value"] for lang, v in entity.get("labels", {}).items()}
    entry["aliases"] = {
        lang: [a["value"] for a in values] for lang, values in entity.get("aliases", {}).items()
    }
    entry["descriptions"] = {lang: v["value"] for lang, v in entity.get("descriptions", {}).items()}
    claims = entity.get("claims", {})
    entry["dates"] = {
        prop: [_value(c["mainsnak"]) for c in claims.get(prop, [])]
        for prop in DATE_PROPERTIES
        if claims.get(prop)
    }
    entry["hmo"] = [_value(c["mainsnak"]) for c in claims.get("P2888", [])]
    entry["viaf_cluster"] = cluster = viaf_cluster(reader, aid)
    cluster_keys = {tuple(key) for key in cluster.get("keys", [])}
    entry["p8189"] = [
        {
            "claim_id": c["id"],
            "value": _value(c["mainsnak"]),
            "rank": c.get("rank"),
            "added": added_by(revisions, "P8189", _value(c["mainsnak"])),
        }
        for c in claims.get("P8189", [])
    ]
    entry["p8189_removed_by_others"] = removed_by_others(revisions, "P8189")
    authority = []
    for prop in CLUSTER_PROPERTIES:
        for claim in claims.get(prop, []):
            value = _value(claim["mainsnak"])
            authority.append(
                {
                    "property": prop,
                    "claim_id": claim["id"],
                    "value": value,
                    "rank": claim.get("rank"),
                    "in_j9u_cluster": (prop, _normal(prop, value)) in cluster_keys
                    or _cites_viaf(claim, cluster.get("viaf")),
                    "added": added_by(revisions, prop, value),
                    "references": _references(claim),
                }
            )
    entry["authority"] = authority
    entry["status"] = "ready" if entry["first_user"] == CREATOR else "not_ours"
    entry["removals"] = removals(entry)
    return entry


def removals(entry: Mapping[str, Any]) -> list[dict[str, Any]]:
    """A mismatch removes the J9U claim and every claim proven to come from its cluster."""
    if entry["kind"] != "mismatch" and DECISIONS.get(entry["qid"]) != "remove":
        return []
    cluster_ok = entry["viaf_cluster"].get("status") == "ok"
    out = [
        {
            "claim_id": c["claim_id"],
            "property": "P8189",
            "value": c["value"],
            "reason": "wrong J9U ID",
        }
        for c in entry["p8189"]
        if c["value"] == entry["j9u"]
    ]
    if cluster_ok:
        out += [
            {
                "claim_id": c["claim_id"],
                "property": c["property"],
                "value": c["value"],
                "reason": f"ID of VIAF cluster {entry['viaf_cluster']['viaf']} of the wrong J9U ID",
            }
            for c in entry["authority"]
            if c["in_j9u_cluster"]
        ]
    return out


def markdown(people: list[dict[str, Any]]) -> str:
    lines = ["# Step 3 plan: wrong J9U IDs (read-only)", ""]
    for kind in ("mismatch", "partial", "not_in_local_mazal"):
        group = [p for p in people if p["kind"] == kind]
        lines += [f"## {kind} ({len(group)})", ""]
        lines += [
            "| Item | Label | J9U record | VIAF headings | Dates on item | Removals / other IDs |",
            "|---|---|---|---|---|---|",
        ]
        for p in group:
            if p["status"] in {"deleted", "redirect"}:
                lines.append(f"| {p['qid']} | {p['audit_label']} | — | — | — | {p['status']} |")
                continue
            cluster = p["viaf_cluster"]
            heads = "; ".join(cluster.get("headings", [])[:3]) or cluster.get("status", "")
            if cluster.get("birth") or cluster.get("death"):
                heads += f" ({cluster.get('birth')}–{cluster.get('death')})"
            record = f"{p.get('record_name') or ''} {p.get('record_dates') or ''}".strip()
            dates = ", ".join(f"{k}={'/'.join(v)}" for k, v in p.get("dates", {}).items())
            if p["removals"]:
                actions = ", ".join(f"{r['property']}={r['value']}" for r in p["removals"])
            else:
                actions = ", ".join(
                    f"{c['property']}={c['value']}{'*' if c['in_j9u_cluster'] else ''}"
                    for c in p["authority"]
                )
            removed = " (P8189 removed by another user)" if p["p8189_removed_by_others"] else ""
            label = p["labels"].get("he") or p["audit_label"]
            lines.append(
                f"| {p['qid']} | {label} | {p['j9u']} {record} | {heads} | {dates} "
                f"| {actions}{removed} |"
            )
        lines.append("")
    lines.append("`*` = the value is an ID of the VIAF cluster of the J9U ID.")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=AUDIT / "authority_plan.json")
    args = parser.parse_args()
    check = json.loads((AUDIT / "j9u_check.json").read_text(encoding="utf-8"))
    reader = Reader()
    people = []
    rows = [
        (kind, row) for kind in ("mismatch", "partial", "not_in_local_mazal") for row in check[kind]
    ]
    for i, (kind, row) in enumerate(rows, 1):
        people.append(plan_person(reader, row, kind))
        print(f"{i}/{len(rows)} {row[0]} {people[-1]['status']}", file=sys.stderr, flush=True)
    args.out.write_text(json.dumps(people, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    args.out.with_suffix(".md").write_text(markdown(people), encoding="utf-8")
    summary = defaultdict(int)
    for p in people:
        summary[f"{p['kind']}:{p['status']}"] += 1
        summary["removals"] += len(p.get("removals", []))
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
