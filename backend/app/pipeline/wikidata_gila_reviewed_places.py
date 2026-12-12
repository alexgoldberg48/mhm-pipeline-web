"""The reviewed place table: an exact MARC 751 heading and its place item (Rule W-423)."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

_DATA = Path(__file__).resolve().parents[1] / "data" / "gila_reviewed_places.json"
_QID = re.compile(r"Q[1-9][0-9]*\Z")


@lru_cache(maxsize=1)
def reviewed_places() -> dict[str, str]:
    data = json.loads(_DATA.read_text(encoding="utf-8"))
    places: dict[str, str] = {}
    for row in data["places"]:
        heading, qid = str(row["heading"]).strip(), str(row["qid"])
        if not heading or heading in places or not _QID.fullmatch(qid):
            raise ValueError("Each reviewed place needs one exact heading and one QID.")
        places[heading] = qid
    return places


_HEADINGS = Path(__file__).resolve().parents[1] / "data" / "gila_reviewed_headings.json"


@lru_cache(maxsize=1)
def reviewed_headings() -> dict[tuple[str, str], str]:
    """Return the reviewed item for an exact MARC 650 or 655 heading (Rule W-426)."""
    data = json.loads(_HEADINGS.read_text(encoding="utf-8"))
    headings: dict[tuple[str, str], str] = {}
    for row in data["headings"]:
        key, qid = (str(row["tag"]), str(row["heading"]).strip()), str(row["qid"])
        if key[0] not in {"650", "655"} or not key[1] or key in headings or not _QID.fullmatch(qid):
            raise ValueError("Each reviewed heading needs a tag, one exact heading and one QID.")
        headings[key] = qid
    return headings
