"""When to run the suites again (the GitLab scheduler).

An hourly pipeline schedule of the dashboard project runs
``federation_dashboard plan``, which reads the published dashboard.json and
decides from what it shows:

- it shows a failure (below), and the newest suite results are at least
  RETRY_AFTER old: run both suites now. With the hourly schedule this re-runs
  them about one hour after the previous run, for as long as a failure is shown;
- it shows no failure, and the oldest suite results are at least DAILY_AFTER
  old: run both suites now, so they run once every 24 hours;
- otherwise: nothing to do.

A failure is a catalogue whose status is FAIL (eosc-catalogues-test), or a
Node Landing Page with an ERROR verdict or a fetch error (eosc-basic-compliance).
Compliance FAIL verdicts are findings about the page itself, which re-running
does not change, and FIREWALL means the site refuses automated requests, so
neither starts the hourly re-run.

Each suite run starts a dashboard rebuild when it ends, as any run does.

The jobs run on a project runner that may be offline for a while; scheduler
pipelines then queue up and start together when it is back. A scheduler
pipeline created more than STALE_AFTER before its plan job runs therefore does
nothing, so a queue of them starts the suites at most once.
"""
from __future__ import annotations

import datetime as dt
import json

RETRY_AFTER = dt.timedelta(minutes=30)
DAILY_AFTER = dt.timedelta(hours=23)
STALE_AFTER = dt.timedelta(minutes=30)

SUITES = {
    "eosc-basic-compliance": {"project": "EOSC-A/eosc-basic-compliance",
                              # Same depth as the published reviewed runs.
                              "variables": {"RUN_COMPLIANCE": "true", "DEPTH": "2"}},
    "eosc-catalogues-test": {"project": "EOSC-A/eosc-catalogues-test", "variables": {}},
}


def failures(dashboard: dict) -> list[str]:
    """What the dashboard shows as failed, one line each (empty if nothing)."""
    out = []
    for n in dashboard.get("nodes", []):
        for c in (n.get("catalogues") or {}).get("catalogues", []):
            if c.get("status") == "fail":
                out.append(f"{n.get('name', n.get('id'))}: catalogue {c.get('name', c.get('id'))} FAIL")
        comp = n.get("compliance") or {}
        errors = (comp.get("tally") or {}).get("ERROR", 0)
        if errors or comp.get("error"):
            out.append(f"{n.get('name', n.get('id'))}: landing page ERROR"
                       + (f" ({errors} point(s))" if errors else ""))
    return out


def _time(value) -> dt.datetime | None:
    if not value:
        return None
    t = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def last_runs(dashboard: dict) -> dict[str, dt.datetime | None]:
    """When each suite produced the results the dashboard shows (None if unknown)."""
    suites = dashboard.get("suites") or {}
    return {key: _time(((suites.get(key) or {}).get("run") or {}).get("generated"))
            for key in ("catalogues", "compliance")}


def decide(dashboard: dict, now: dt.datetime | None = None,
           created: str | dt.datetime | None = None) -> tuple[bool, str]:
    """(run the suites now?, why) — see the module docstring. ``created``: when
    the scheduler pipeline was created."""
    now = now or dt.datetime.now(dt.timezone.utc)
    created_t = _time(created) if not isinstance(created, dt.datetime) else created
    if created_t and now - created_t > STALE_AFTER:
        return False, (f"this scheduler pipeline was created at {created_t.isoformat()}, "
                       f"more than {STALE_AFTER.total_seconds() / 60:.0f} minutes ago (runner offline?): "
                       "leaving the decision to the next one")
    runs = last_runs(dashboard)
    known = [t for t in runs.values() if t]
    if len(known) < len(runs):
        missing = ", ".join(k for k, t in runs.items() if not t)
        return True, f"no run time for {missing} on the dashboard; running both suites"
    newest, oldest = now - max(known), now - min(known)
    failed = failures(dashboard)
    age = lambda d: f"{d.total_seconds() / 3600:.1f} h"
    if failed:
        head = f"{len(failed)} failure(s) shown: " + "; ".join(failed[:5]) + ("; ..." if len(failed) > 5 else "")
        if newest >= RETRY_AFTER:
            return True, f"{head}. Newest results {age(newest)} old: running both suites again"
        return False, f"{head}. Newest results only {age(newest)} old: waiting for the next hour"
    if oldest >= DAILY_AFTER:
        return True, f"no failure shown; oldest results {age(oldest)} old: daily run of both suites"
    return False, f"no failure shown; oldest results {age(oldest)} old: next daily run when 23 h old"


def child_pipeline(run: bool, why: str) -> str:
    """The child pipeline that starts the suites (or says why it does not).

    GitLab YAML is a superset of JSON, so it is written as JSON.
    """
    if not run:
        jobs = {"nothing-to-do": {"image": "alpine:3.20", "script": [f"echo {json.dumps(why)}"]}}
    else:
        jobs = {f"run-{name}": {"inherit": {"variables": False},
                                **({"variables": s["variables"]} if s["variables"] else {}),
                                "trigger": {"project": s["project"], "branch": "main"}}
                for name, s in SUITES.items()}
    return "# Generated by federation_dashboard plan: " + why.replace("\n", " ") + "\n" + json.dumps(jobs, indent=2) + "\n"
