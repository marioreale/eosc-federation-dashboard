"""Catalogue history: the status of every catalogue in each run of eosc-catalogues-test.

Each build reads the history published with the previous build
(data/history.json), adds the run it is built from (once: a run already in it,
by its ``generated`` time, is replaced), drops runs older than ``days`` before
the newest one, and publishes the result again. From it every catalogue gets:

  runs       runs in the window in which the catalogue was tested
  up         runs in which its endpoint answered (status pass or warn)
  pct        up / runs, in per cent, rounded down to one decimal
  last_down  the newest run in which it did not answer (status fail), or None
  recent     its statuses in the last RECENT runs, oldest first

The statuses are those the dashboard shows (catalogues.summarise), maintainer
determinations included. A catalogue that failed in a run and answered when it
was tested again later counts twice: the failure at the time of the run, and
the answer at the time of the retest. A missing history (the first build) starts a new one;
any other error reading it stops the build, so that a passing network error
cannot publish a history that has lost its earlier runs.
"""
from __future__ import annotations

import datetime as dt
import json

import httpx

from . import sources

DAYS = 30
RECENT = 30


def _t(value: str) -> dt.datetime:
    t = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def load(location: str | None) -> dict | None:
    """The published history, or None when there is none yet (HTTP 404, no file)."""
    if not location:
        return None
    try:
        return json.loads(sources.read(location))
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            return None
        raise
    except FileNotFoundError:
        return None


def entry(run: dict, nodes: dict) -> dict | None:
    """One run of the suite: when, which commit, the status of each catalogue."""
    if not run.get("generated"):
        return None
    status = {c["id"]: c["status"] for s in nodes.values() for c in s["catalogues"]}
    # A retest follows a failure: that is what the run itself found.
    status.update({c["id"]: "fail" for c in _retested(nodes)})
    return {"generated": run["generated"], "commit": run.get("commit") or "", "status": status}


def _retested(nodes: dict) -> list[dict]:
    return [c for s in nodes.values() for c in s["catalogues"] if c.get("retest")]


def retests(run: dict, nodes: dict) -> list[dict]:
    """One entry per time at which a failed catalogue was tested again and
    answered, with the status of that catalogue only."""
    found: dict[str, dict] = {}
    for c in _retested(nodes):
        if c["status"] != "fail":
            at = c["retest"]["at"]
            found.setdefault(at, {"generated": at, "commit": run.get("commit") or "",
                                  "status": {}})["status"][c["id"]] = c["status"]
    return list(found.values())


def merge(previous: dict | None, seed: dict | None) -> dict | None:
    """``previous`` plus the runs of ``seed`` it does not have yet (by ``generated``).

    The seed (config/history-seed.json) holds runs from before the history was
    published, rebuilt from the suite's earlier results; runs already published
    are kept as they are.
    """
    if not seed:
        return previous
    have = {r["generated"] for r in (previous or {}).get("runs", [])}
    extra = [r for r in seed.get("runs", []) if r["generated"] not in have]
    return dict(previous or {}, runs=(previous or {}).get("runs", []) + extra)


def update(previous: dict | None, new: dict | None, days: int = DAYS) -> dict:
    """``previous`` with ``new`` added (or replaced) and runs older than ``days`` dropped."""
    runs = {r["generated"]: r for r in (previous or {}).get("runs", [])}
    if new:
        runs[new["generated"]] = new
    ordered = sorted(runs.values(), key=lambda r: _t(r["generated"]))
    if ordered:
        start = _t(ordered[-1]["generated"]) - dt.timedelta(days=days)
        ordered = [r for r in ordered if _t(r["generated"]) >= start]
    return {"days": days, "runs": ordered}


def stats(history: dict, catalogue_id: str) -> dict:
    """Availability of one catalogue over the history (see the module docstring)."""
    seen = [(r["generated"], r["status"][catalogue_id]) for r in history.get("runs", [])
            if catalogue_id in r.get("status", {})]
    up = sum(1 for _, s in seen if s != "fail")
    down = [g for g, s in seen if s == "fail"]
    return {
        "runs": len(seen),
        "up": up,
        "pct": (int(up * 1000 / len(seen)) / 10) if seen else None,
        "last_down": down[-1] if down else None,
        "recent": [{"generated": g, "status": s} for g, s in seen[-RECENT:]],
    }


def summary(history: dict) -> dict:
    """The window the history covers, for the page."""
    runs = history.get("runs", [])
    return {"days": history.get("days", DAYS), "runs": len(runs),
            "first": runs[0]["generated"] if runs else None,
            "last": runs[-1]["generated"] if runs else None}
