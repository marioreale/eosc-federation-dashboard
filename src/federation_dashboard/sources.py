"""Fetch suite results (URL or local file) and keep a traceable copy."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import time
from pathlib import Path

import httpx

USER_AGENT = "EOSC-Federation-Dashboard (+https://github.com/marioreale)"


class StaleResults(RuntimeError):
    """The suite results do not come from the expected run."""


def read(location: str) -> bytes:
    """The raw bytes of ``location``, an http(s) URL or a path."""
    if location.startswith(("http://", "https://")):
        r = httpx.get(location, headers={"User-Agent": USER_AGENT, "Cache-Control": "no-cache"},
                      timeout=60, follow_redirects=True)
        r.raise_for_status()
        return r.content
    return Path(location).read_bytes()


def generated(results: dict) -> dt.datetime | None:
    """When a suite produced ``results`` (eosc-catalogues-test writes
    ``generated``, eosc-basic-compliance ``generated_at``), or None."""
    value = results.get("generated") or results.get("generated_at")
    try:
        t = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def _since(value: str | dt.datetime | None) -> dt.datetime | None:
    if value is None or isinstance(value, dt.datetime):
        return value
    t = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def read_expected(location: str, commit: str | None = None, wait: float = 900, every: float = 20,
                  since: str | dt.datetime | None = None) -> bytes:
    """Read ``location`` until its results come from the expected run.

    A suite pipeline starts the dashboard pipeline as soon as it has built its
    results, and publishing them (and expiring cached copies) can take a few
    minutes more. Waiting keeps the dashboard from rebuilding on the previous
    run. ``commit``: the results must come from that suite commit. ``since``
    (the time the suite pipeline started): they must have been produced after
    it, which tells a scheduled run apart from the previous run of the same
    commit. Raises StaleResults after ``wait`` seconds.
    """
    since_t = _since(since)
    deadline = time.monotonic() + wait
    while True:
        body = read(location)
        results = json.loads(body)
        found = (results.get("commit") or "")
        made = generated(results)
        commit_ok = not commit or bool(found and (found.startswith(commit) or commit.startswith(found)))
        since_ok = since_t is None or bool(made and made >= since_t)
        if commit_ok and since_ok:
            return body
        if not commit_ok:
            why = f"still holds the results of commit {found[:7] or 'unknown'}, not {commit[:7]}"
        else:
            why = (f"still holds results produced at {made.isoformat() if made else 'an unknown time'}, "
                   f"before {since_t.isoformat()}")
        if time.monotonic() >= deadline:
            raise StaleResults(f"{location} {why}, after {wait:.0f} s")
        print(f"waiting for the new results: {location} {why}", flush=True)
        time.sleep(every)


def needs_rebuild(location: str, published: str, suite: str = "catalogues") -> tuple[bool, str]:
    """Whether the results of ``suite`` at ``location`` differ from those the
    published dashboard shows.

    ``published`` is the URL (or path) of the published data/dashboard.json. A
    dashboard that cannot be read, or records no source, is rebuilt.
    """
    current = hashlib.sha256(read(location)).hexdigest()
    try:
        shown = json.loads(read(published))["suites"][suite]["source"]["sha256"]
    except Exception as exc:  # unreadable or older layout: rebuild
        return True, f"published dashboard not readable ({exc.__class__.__name__}); rebuilding"
    if shown == current:
        return False, f"{suite} results unchanged (SHA-256 {current[:12]}); nothing to rebuild"
    return True, f"{suite} results changed (SHA-256 {shown[:12]} -> {current[:12]}); rebuilding"


def fetch(location: str, store: Path, name: str, commit: str | None = None,
          wait: float = 900, since: str | dt.datetime | None = None) -> tuple[dict, dict]:
    """Return (parsed JSON, provenance). ``location`` is an http(s) URL or a path.

    With ``commit`` and/or ``since``, wait until the results come from that
    run (see read_expected).
    """
    body = read_expected(location, commit, wait, since=since) if (commit or since) else read(location)
    store.mkdir(parents=True, exist_ok=True)
    (store / f"{name}.json").write_bytes(body)
    meta = {
        "location": location,
        "sha256": hashlib.sha256(body).hexdigest(),
        "bytes": len(body),
        "fetched": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    }
    (store / f"{name}.meta.json").write_text(json.dumps(meta, indent=2))
    return json.loads(body), meta
