"""Exact wrong claims of the project account that a reviewed list removes or corrects (Rule W-450).

The corpus repair never removes a claim on its own (`preserves_claim_evidence`). This list
names each claim by its ID, its property and its exact value. The project account added
each claim (checked in the item history on 2026-12-17). A row removes the claim, or
changes only the language of a monolingual text. A claim with another value is left.
"""

from __future__ import annotations

from copy import deepcopy

from app.pipeline.wikidata_gila_people_batch import PlannedEdit, _load_items
from app.pipeline.wikidata_reference_reader import ReferenceItemReader

_REPAIRS = "approved 2026-12-17; added by Alexander Goldberg IL"
REVIEWED_CLAIM_FIXES: dict[str, dict] = {
    # W-447: a placeholder number from MARC 942 indicator 4, written by batch 12.
    "Q141747252$F9F57552-7A50-4563-9BC2-75FCC3EA4A18": {
        "property": "P217", "value": "Ms. EMC ----", "action": "remove", "note": _REPAIRS,
    },
    # The same Mirador URL is a P973 claim with the record reference (W-441, W-425).
    "Q141746907$5FA5DB6C-EFFF-4D3A-8B6A-8B73F36DF26F": {
        "property": "P6108",
        "value": "https://bvmm.irht.cnrs.fr/mirador/index.php?manifest=https://bvmm.irht.cnrs.fr/iiif/32069/manifest",
        "action": "remove", "note": _REPAIRS,
    },
    # A second P528 claim with the same catalogue number and the same reference (W-442).
    "Q141746900$542F0CF7-3494-4495-AA78-8E17B98399B4": {
        "property": "P528", "value": "Berlin-Tübingen 42", "action": "remove", "note": _REPAIRS,
    },
    # Doubled quote marks; claim 83AD9509 has the same note with single quote marks.
    "Q141747683$97A7406C-2107-41B7-9CBC-D5F75C8CDC1B": {
        "property": "P1684", "action": "remove", "note": _REPAIRS,
        "value": {"language": "he", "text": (
            "שני מעתיקים. הראשון העתיק את החלק על חמשה חומשי תורה והשני החלק לנביאים וכתובים. | "
            "גדולי עולם ובשם הראשם מרנא ורבנא מהר\"\"ר לוויא בצלאל יזיי\"\"א. וזה הגדול הנ\"\"ל אשר איזן "
            "וחיקר ותיקן ספר ניצחון הזה היה בשנת ובעת רבי מרדכי נתן בעל הקורקודנציוש ומהר\"\"ר ישראל ברון, | "
            "וחבר ספר הזה בשנת רי\"\"ט לאלף השישי, ואחריו היה רבינו ישראל איסרלינש, רבי יעקב וויילא רבי "
            "אייזק טירנא י\"\"א שנה שזה היה אחריו. לכן אכתוב…"
        )},
    },
    # Doubled quote marks; claim 82951592 has the same note with single quote marks.
    "Q141747774$8AFA33D0-6E2A-4A34-9609-A1195BDD5D92": {
        "property": "P1684", "action": "remove", "note": _REPAIRS,
        "value": {"language": "en", "text": (
            "On t.p.: \"\"Trasladado del Original com grande Cuidado por Ordem de Ishack de Matatia Aboab, "
            "por mano desu sobrino Semuel de David Curiel en el anno de la Criacion del mundo 5435 [=1675] "
            "en Amsterdam\"\"."
        )},
    },
    # The note is an English catalogue note with a Spanish quotation, not Hebrew text.
    "Q141747774$82951592-CF6C-45E2-9DDD-6FFC3752FD71": {
        "property": "P1684", "action": "language", "language": "en", "note": _REPAIRS,
        "value": {"language": "he", "text": (
            "On t.p.: \"Trasladado del Original com grande Cuidado por Ordem de Ishack de Matatia Aboab, "
            "por mano desu sobrino Semuel de David Curiel en el anno de la Criacion del mundo 5435 [=1675] "
            "en Amsterdam\"."
        )},
    },
}


def _value(claim):
    return ((claim.get("mainsnak") or {}).get("datavalue") or {}).get("value")


def _listed(claim) -> dict | None:
    row = REVIEWED_CLAIM_FIXES.get((claim or {}).get("id"))
    if not row or claim["mainsnak"].get("property") != row["property"] or _value(claim) != row["value"]:
        return None
    return row


def fix_patch(claim) -> dict | None:
    """The reviewed patch for one live claim, else None."""
    row = _listed(claim)
    if row is None:
        return None
    if row["action"] == "remove":
        return {"id": claim["id"], "remove": ""}
    patch = deepcopy(claim)
    patch["mainsnak"]["datavalue"]["value"]["language"] = row["language"]
    return patch


def approved_claim_fix(original, patch) -> bool:
    """True when the patch is the reviewed fix of this exact live claim."""
    return original is not None and fix_patch(original) == patch


async def plan_reviewed_claim_fixes(rows, *, check, reader=None):
    """Plan the reviewed fixes for the items of the audit rows (cases and passages)."""
    scope = {row.get("qid") for row in rows}
    qids = {claim_id.split("$")[0] for claim_id in REVIEWED_CLAIM_FIXES} & scope
    if not qids:
        return []
    reader = reader or ReferenceItemReader()
    entities: dict[str, dict] = {}
    await _load_items(reader, qids, entities, check)
    plans = []
    for qid in sorted(qids):
        entity = entities.get(qid)
        if not entity:
            continue
        patches = [
            patch for claims in (entity.get("claims") or {}).values() for claim in claims
            if (patch := fix_patch(claim)) is not None
        ]
        if patches:
            plans.append(PlannedEdit(entity, patches, [], {qid: entity["lastrevid"]}))
    return plans
