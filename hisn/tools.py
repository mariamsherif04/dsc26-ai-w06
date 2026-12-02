"""Hisn's three tools: asset lookup, runbook search, related-alert count."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from hisn.retrieval import search_runbooks  # re-exported: tests import it from here too

__all__ = ["lookup_asset", "related_alerts", "search_runbooks", "TOOLS", "TOOL_SCHEMAS"]

DATA_DIR = Path(__file__).parent / "data"


def _parse_ts(value: str) -> datetime:
    dt = datetime.fromisoformat(value.strip())
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def lookup_asset(host: str) -> dict:
    """Owner, criticality and environment of a host.

    Match ignoring case and surrounding spaces. Known host: the asset's fields (from
    hisn/data/assets.json) plus `"known": True`. Unknown host: `{"host": host, "known": False}`.
    """
    if isinstance(host, str):
        wanted = host.strip().casefold()
        assets = json.loads((DATA_DIR / "assets.json").read_text(encoding="utf-8"))
        for asset in assets:
            if asset["host"].strip().casefold() == wanted:
                return {**asset, "known": True}
    return {"host": host, "known": False}


def related_alerts(rule_id: str, agent: str, around: str, window_minutes: int = 60) -> dict:
    """Count alerts with the same rule on the same agent in the window before a time.

    Alerts from hisn/data/alerts.jsonl with the same `rule.id` and `agent.name` (agent compared
    ignoring case), with `around - window_minutes <= timestamp <= around` (both ends inclusive).
    Returns `{"count": int, "alert_ids": [...]}` in file order.
    `ValueError` unless `1 <= window_minutes <= 1440`.
    """
    if isinstance(window_minutes, bool) or not isinstance(window_minutes, int):
        raise ValueError("window_minutes must be an integer between 1 and 1440")
    if not 1 <= window_minutes <= 1440:
        raise ValueError("window_minutes must be between 1 and 1440")
    end = _parse_ts(around)
    start = end - timedelta(minutes=window_minutes)
    rule, name = str(rule_id), str(agent).strip().casefold()
    ids: list[str] = []
    with (DATA_DIR / "alerts.jsonl").open(encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            a = json.loads(line)
            if str(a["rule"]["id"]) != rule:
                continue
            if str(a["agent"]["name"]).strip().casefold() != name:
                continue
            if start <= _parse_ts(a["timestamp"]) <= end:
                ids.append(a["id"])
    return {"count": len(ids), "alert_ids": ids}


TOOLS: dict = {
    "lookup_asset": lookup_asset,
    "search_runbooks": search_runbooks,
    "related_alerts": related_alerts,
}

TOOL_SCHEMAS: list = [
    {
        "name": "lookup_asset",
        "description": "Look up a host's owner, criticality and environment. "
                       "Unknown hosts return known=false.",
        "input_schema": {
            "type": "object",
            "properties": {"host": {"type": "string", "description": "Host name, e.g. web-01"}},
            "required": ["host"],
            "additionalProperties": False,
        },
    },
    {
        "name": "search_runbooks",
        "description": "Search the SOC runbooks; returns the best matches with id, title, "
                       "snippet and score. Cite only runbook ids returned here.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Free-text search query"},
                "k": {"type": "integer", "description": "Number of results, 1-10 (default 3)"},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "related_alerts",
        "description": "Count alerts with the same rule on the same agent in the window "
                       "ending at a given time.",
        "input_schema": {
            "type": "object",
            "properties": {
                "rule_id": {"type": "string", "description": "Rule id, e.g. 5712"},
                "agent": {"type": "string", "description": "Agent (host) name"},
                "around": {"type": "string", "description": "ISO 8601 end time, e.g. 2026-11-14T02:35:00Z"},
                "window_minutes": {"type": "integer",
                                   "description": "Window length in minutes, 1-1440 (default 60)"},
            },
            "required": ["rule_id", "agent", "around"],
            "additionalProperties": False,
        },
    },
]