"""Run the approved redirect plan for copies of our own Wikidata items.

The plan comes from ``scripts.plan_own_duplicate_redirects``. Decision 2026-12-04:
only the Bassani copies and the work copies redirect; the copies of persons with
no source go to the deletion request with no edit.

For each copy, in this order, and only on items that the project account created:

1. repoint each planned link on our items (same claim ID, new item value);
2. clear the copy (``wbeditentity`` with ``clear``, bound to the planned revision);
3. ``wbcreateredirect`` from the copy to the target. The target does not change.

Before each edit the step reads the item again, requires the planned revision,
and checks the creator user ID. After each edit it reads the item and verifies
the complete result. A rejection before the edit (maxlag, rate limit) waits and
tries again; an uncertain outcome stops the batch (Rule W-307).
A copy that is already empty after our clear, or already a redirect to the
target, continues from that step.

Usage (Heroku, where the Publication credentials are)::

    python -m scripts.redirect_own_duplicates --site test --self-test --out receipts.json
    python -m scripts.redirect_own_duplicates --site live --plan PLAN --out receipts.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable, Iterable, Mapping
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests

from app.pipeline.wikidata_gila_execution import (
    PRE_WRITE_REJECTIONS,
    WriteRejectedError,
    expected_entity,
    semantic_entity,
)
from converter.wikidata.retry_policy import STUDIO_MAXLAG, retry_after_seconds

CREATOR = "Alexander Goldberg IL"
CLEAR_SUMMARY = (
    "Clear a duplicate item that the project account created, before a redirect to [[{target}]]"
)
REDIRECT_SUMMARY = "Redirect a duplicate item that the project account created to [[{target}]]"
REPOINT_SUMMARY = "Link the item that stays, [[{target}]], instead of its duplicate [[{copy}]]"
_REJECTION_ATTEMPTS = 4
_MAX_WAIT_S = 120.0


@dataclass(frozen=True)
class Site:
    name: str
    api_url: str
    creator_user_id: int


SITES = {
    "live": Site("live", "https://www.wikidata.org/w/api.php", 6935067),
    "test": Site("test", "https://test.wikidata.org/w/api.php", 9241),
}


def selected_steps(plan: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The approved steps: Bassani and work copies, not the persons with an own target."""
    steps: list[dict[str, Any]] = []
    for group in plan["groups"]:
        if group["identity"] == "person" and group["target_is_ours"]:
            continue
        for step in group["steps"]:
            if step["status"] != "ready":
                raise ValueError(f"The plan step for {step['copy']} is not ready.")
            steps.append({**step, "target": group["target"]})
    return steps


def is_empty(entity: Mapping[str, Any]) -> bool:
    return not any(
        entity.get(field) for field in ("labels", "descriptions", "aliases", "claims", "sitelinks")
    )


def repointed_claim(claim: Mapping[str, Any], copy: str, target: str) -> dict[str, Any]:
    value = ((claim.get("mainsnak") or {}).get("datavalue") or {}).get("value")
    if not isinstance(value, Mapping) or value.get("id") != copy:
        raise ValueError("The planned link does not point to the copy.")
    after = deepcopy(dict(claim))
    after["mainsnak"]["datavalue"]["value"] = {
        "entity-type": "item",
        "numeric-id": int(target[1:]),
        "id": target,
    }
    return after


def find_claim(entity: Mapping[str, Any], claim_id: str) -> dict[str, Any] | None:
    for rows in (entity.get("claims") or {}).values():
        for row in rows:
            if row.get("id") == claim_id:
                return row
    return None


class RedirectGateway:
    """Authenticated writes through the normal uploader session and its guards."""

    def __init__(self, uploader: Any, site: Site) -> None:
        self.uploader = uploader
        self.site = site

    def fetch(self, qid: str) -> dict[str, Any]:
        response = self._session().get(
            self.site.api_url,
            params={
                "action": "wbgetentities",
                "ids": qid,
                "redirects": "no",
                "props": "info|labels|descriptions|aliases|claims|sitelinks",
                "format": "json",
            },
            timeout=30,
        )
        response.raise_for_status()
        entity = response.json().get("entities", {}).get(qid)
        if not isinstance(entity, dict) or "missing" in entity:
            raise ValueError(f"The live entity {qid} is unavailable.")
        return entity

    def redirect_target(self, qid: str) -> str | None:
        response = self._session().get(
            self.site.api_url,
            params={"action": "query", "titles": qid, "redirects": "1", "format": "json"},
            timeout=30,
        )
        response.raise_for_status()
        rows = response.json().get("query", {}).get("redirects", [])
        return rows[0]["to"] if rows else None

    def latest_revision(self, qid: str) -> dict[str, Any]:
        response = self._session().get(
            self.site.api_url,
            params={
                "action": "query",
                "prop": "revisions",
                "titles": qid,
                "rvprop": "ids|user|comment",
                "rvlimit": "1",
                "format": "json",
            },
            timeout=30,
        )
        response.raise_for_status()
        page = next(iter(response.json()["query"]["pages"].values()))
        return (page.get("revisions") or [{}])[0]

    def assert_allowed(self, qid: str) -> None:
        if self.site.name == "live":
            self.uploader._check_moratorium_for_live()
        self.uploader.ensure_authenticated()
        self.uploader._is_our_item_cache.pop(qid, None)
        self.uploader._creator_cache.pop(qid, None)
        self.uploader._foreign_accept_qids.clear()
        self.uploader._assert_modifiable(
            qid, stage="own_duplicate_redirect", raise_creator_timeout=True
        )
        if not self.uploader._creator_identity_matches(
            qid,
            CREATOR,
            required_user_id=self.site.creator_user_id,
            raise_on_timeout=True,
        ):
            raise ValueError(
                f"{qid}: the first revision is not by creator user ID {self.site.creator_user_id}."
            )

    def _session(self) -> requests.Session:
        if self.uploader._login is None:
            self.uploader.ensure_authenticated()
        login = self.uploader._login
        if login is None or login.mediawiki_api_url != self.site.api_url:
            raise ValueError("The session is not for the selected site.")
        session = login.get_session()
        if not isinstance(session, requests.Session):
            raise ValueError("The authenticated session is unavailable.")
        return session

    def post(self, parameters: Mapping[str, Any]) -> dict[str, Any]:
        session = self._session()
        if session.get_adapter(self.site.api_url).max_retries.total != 0:
            raise ValueError("The write transport must not retry writes.")
        token = self.uploader._login.get_edit_token()
        if not token:
            raise ValueError("The edit token is unavailable.")
        self.uploader._rate_limit()
        response = session.post(
            self.site.api_url,
            data={**parameters, "token": token, "format": "json", "maxlag": STUDIO_MAXLAG},
            allow_redirects=False,
            timeout=30,
        )
        result = response.json()
        if not isinstance(result, dict):
            raise RuntimeError("The write response is unavailable.")
        error = result.get("error")
        if isinstance(error, dict):
            code = str(error.get("code"))
            if code in PRE_WRITE_REJECTIONS | {"ratelimited"}:
                delay = retry_after_seconds(response.headers.get("Retry-After"))
                raise WriteRejectedError(
                    f"The API rejected the edit before it applied ({code}).",
                    code=code,
                    retry_after_seconds=delay,
                )
            if _is_captcha(error):
                raise WriteRejectedError(
                    "The wiki asks for a CAPTCHA; the edit did not save. A person must edit.",
                    code="captcha",
                )
            detail = "; ".join(
                str(m.get("name")) for m in error.get("messages") or [] if isinstance(m, dict)
            )
            raise RuntimeError(
                f"The API returned an uncertain outcome ({code}): {error.get('info')} [{detail}]"
            )
        response.raise_for_status()
        return result


def _is_captcha(error: Mapping[str, Any]) -> bool:
    if error.get("captcha"):
        return True
    names = [str(message.get("name", "")) for message in error.get("messages") or []]
    return any("captcha" in name for name in names)


def _with_rejection_retry(
    send: Callable[[], dict[str, Any]], sleep: Callable[[float], None]
) -> dict[str, Any]:
    for attempt in range(_REJECTION_ATTEMPTS):
        try:
            return send()
        except WriteRejectedError as error:
            if attempt == _REJECTION_ATTEMPTS - 1 or error.code not in {
                "maxlag",
                "ratelimited",
                "readonly",
            }:
                raise
            sleep(min(_MAX_WAIT_S, error.retry_after_seconds or 10.0 * (attempt + 1)))
    raise AssertionError("unreachable")


def _edited_revision(result: Mapping[str, Any], qid: str) -> int:
    entity = result.get("entity")
    if result.get("success") != 1 or not isinstance(entity, Mapping) or entity.get("id") != qid:
        raise RuntimeError("The edit did not return the confirmed entity.")
    revision = entity.get("lastrevid")
    if type(revision) is not int:
        raise RuntimeError("The edit did not return a revision.")
    return revision


def repoint(
    gateway: Any, link: Mapping[str, Any], sleep: Callable[[float], None]
) -> dict[str, Any]:
    item, copy, target = link["item"], link["from"], link["to"]
    fresh = gateway.fetch(item)
    claim = find_claim(fresh, link["claim_id"])
    if claim is None:
        raise ValueError(f"{item}: the planned claim is absent.")
    value = ((claim.get("mainsnak") or {}).get("datavalue") or {}).get("value") or {}
    if value.get("id") == target:
        return {"item": item, "claim_id": link["claim_id"], "status": "already_done"}
    if fresh.get("lastrevid") != link["base_revision"]:
        raise ValueError(f"{item}: the item changed after the plan.")
    gateway.assert_allowed(item)
    after = repointed_claim(claim, copy, target)
    expected = expected_entity({"changes": [{"claim_id": link["claim_id"], "after": after}]}, fresh)
    result = _with_rejection_retry(
        lambda: gateway.post(
            {
                "action": "wbeditentity",
                "id": item,
                "baserevid": link["base_revision"],
                "data": json.dumps({"claims": [after]}, ensure_ascii=False),
                "summary": REPOINT_SUMMARY.format(target=target, copy=copy),
            }
        ),
        sleep,
    )
    revision = _edited_revision(result, item)
    check = gateway.fetch(item)
    if check.get("lastrevid") != revision or semantic_entity(check) != semantic_entity(expected):
        raise RuntimeError(f"{item}: the live state does not match the repointed claim.")
    return {"item": item, "claim_id": link["claim_id"], "status": "verified", "revision": revision}


def clear_copy(
    gateway: Any, step: Mapping[str, Any], sleep: Callable[[float], None]
) -> dict[str, Any]:
    copy, target = step["copy"], step["target"]
    fresh = gateway.fetch(copy)
    if fresh.get("lastrevid") != step["base_revision"]:
        latest = gateway.latest_revision(copy)
        if (
            is_empty(fresh)
            and latest.get("user") == CREATOR
            and CLEAR_SUMMARY.split(",")[0] in str(latest.get("comment"))
        ):
            return {"status": "already_done", "revision": fresh.get("lastrevid")}
        raise ValueError(f"{copy}: the item changed after the plan.")
    gateway.assert_allowed(copy)
    result = _with_rejection_retry(
        lambda: gateway.post(
            {
                "action": "wbeditentity",
                "id": copy,
                "clear": "1",
                "data": "{}",
                "baserevid": step["base_revision"],
                "summary": CLEAR_SUMMARY.format(target=target),
            }
        ),
        sleep,
    )
    revision = _edited_revision(result, copy)
    check = gateway.fetch(copy)
    if check.get("lastrevid") != revision or not is_empty(check):
        raise RuntimeError(f"{copy}: the copy is not empty after the clear.")
    return {"status": "verified", "revision": revision}


def redirect_copy(
    gateway: Any, step: Mapping[str, Any], sleep: Callable[[float], None]
) -> dict[str, Any]:
    copy, target = step["copy"], step["target"]
    gateway.assert_allowed(copy)
    if not is_empty(gateway.fetch(copy)):
        raise ValueError(f"{copy}: the copy is not empty.")
    target_entity = gateway.fetch(target)
    if is_empty(target_entity) or target_entity.get("id") != target:
        raise ValueError(f"{target}: the target is not a live item.")
    result = _with_rejection_retry(
        lambda: gateway.post(
            {
                "action": "wbcreateredirect",
                "from": copy,
                "to": target,
                "summary": REDIRECT_SUMMARY.format(target=target),
            }
        ),
        sleep,
    )
    if result.get("success") != 1:
        raise RuntimeError(f"{copy}: the redirect was not confirmed.")
    if gateway.redirect_target(copy) != target:
        raise RuntimeError(f"{copy}: the live item is not a redirect to {target}.")
    return {"status": "verified"}


def run_step(
    gateway: Any, step: Mapping[str, Any], sleep: Callable[[float], None] = time.sleep
) -> dict[str, Any]:
    receipt: dict[str, Any] = {
        "copy": step["copy"],
        "target": step["target"],
        "planned_revision": step["base_revision"],
        "status": "blocked",
        "repoints": [],
    }
    stage = "check"
    try:
        if gateway.redirect_target(step["copy"]) == step["target"]:
            return {**receipt, "status": "already_done"}
        stage = "repoint"
        for link in step["repoint_links"]:
            receipt["repoints"].append(repoint(gateway, link, sleep))
        stage = "clear"
        receipt["clear"] = clear_copy(gateway, step, sleep)
        stage = "redirect"
        receipt["redirect"] = redirect_copy(gateway, step, sleep)
        return {**receipt, "status": "verified"}
    except (ValueError, WriteRejectedError) as error:
        # Nothing was sent at this stage, or the API refused it before the edit.
        return {**receipt, "status": "blocked", "stage": stage, "reason": str(error)}
    except Exception as error:  # noqa: BLE001 — every outcome becomes a receipt
        return {
            **receipt,
            "status": "uncertain",
            "stage": stage,
            "reason": f"{type(error).__name__}: {error}",
        }


def run(gateway: Any, steps: Iterable[Mapping[str, Any]], out: Path) -> list[dict[str, Any]]:
    receipts: list[dict[str, Any]] = []
    for step in steps:
        receipt = run_step(gateway, step)
        receipts.append(receipt)
        out.write_text(json.dumps(receipts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(receipt, ensure_ascii=False), flush=True)
        if receipt["status"] == "uncertain":
            break
    return receipts


def _create_test_item(gateway: RedirectGateway, data: Mapping[str, Any]) -> str:
    result = gateway.post(
        {
            "action": "wbeditentity",
            "new": "item",
            "data": json.dumps(data, ensure_ascii=False),
            "summary": "MHM Pipeline test of the duplicate redirect (Rule W-406)",
        }
    )
    return str(result["entity"]["id"])


def self_test_steps(gateway: RedirectGateway) -> list[dict[str, Any]]:
    """Create a target, a copy and a linking item on test.wikidata.org, and plan the redirect."""
    if gateway.site.name != "test":
        raise ValueError("The self-test runs only on test.wikidata.org.")
    stamp = time.strftime("%Y%m%d%H%M%S")
    label = {"he": {"language": "he", "value": f"בדיקת הפניה {stamp}"}}
    target = _create_test_item(
        gateway, {"labels": label, "descriptions": {"en": {"language": "en", "value": "kept"}}}
    )
    copy = _create_test_item(
        gateway, {"labels": label, "descriptions": {"en": {"language": "en", "value": "copy"}}}
    )
    snak = {
        "snaktype": "value",
        "property": "P82",
        "datavalue": {
            "value": {"entity-type": "item", "numeric-id": int(copy[1:]), "id": copy},
            "type": "wikibase-entityid",
        },
    }
    linker = _create_test_item(
        gateway,
        {
            "labels": {"en": {"language": "en", "value": f"redirect test link {stamp}"}},
            "claims": [{"mainsnak": snak, "type": "statement", "rank": "normal"}],
        },
    )
    linker_entity = gateway.fetch(linker)
    claim = next(iter(linker_entity["claims"]["P82"]))
    return [
        {
            "copy": copy,
            "target": target,
            "base_revision": gateway.fetch(copy)["lastrevid"],
            "repoint_links": [
                {
                    "item": linker,
                    "base_revision": linker_entity["lastrevid"],
                    "claim_id": claim["id"],
                    "property": "P82",
                    "from": copy,
                    "to": target,
                }
            ],
        }
    ]


def _gateway(site: Site) -> RedirectGateway:
    from app.settings import get_settings  # noqa: PLC0415
    from converter.wikidata.uploader import WikidataUploader  # noqa: PLC0415

    settings = get_settings()
    token = (
        settings.wikidata_publication_live_token
        if site.name == "live"
        else settings.wikidata_publication_test_token
    ).strip()
    if not token:
        raise SystemExit(f"The {site.name} Publication token is not configured.")
    uploader = WikidataUploader(
        token=token, is_test=site.name == "test", allow_live=site.name == "live", mark_as_bot=False
    )
    del token
    return RedirectGateway(uploader, site)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--site", choices=sorted(SITES), required=True)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--copy", action="append", help="Run only the step of this copy QID.")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    site = SITES[args.site]
    gateway = _gateway(site)
    if args.self_test:
        steps = self_test_steps(gateway)
    else:
        if not args.plan:
            raise SystemExit("--plan is required without --self-test.")
        if site.name != "live":
            raise SystemExit("The plan has live QIDs; run it only with --site live.")
        steps = selected_steps(json.loads(args.plan.read_text(encoding="utf-8")))
    if args.copy:
        steps = [step for step in steps if step["copy"] in set(args.copy)]
        if len(steps) != len(set(args.copy)):
            raise SystemExit("Each --copy must name one approved step of the plan.")
    if args.limit:
        steps = steps[: args.limit]
    receipts = run(gateway, steps, args.out)
    if any(r["status"] not in {"verified", "already_done"} for r in receipts) or len(
        receipts
    ) != len(steps):
        sys.exit(1)


if __name__ == "__main__":
    main()
