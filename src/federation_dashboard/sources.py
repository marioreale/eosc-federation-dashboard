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
    """The suite results do not come from the expected commit."""


def read(location: str) -> bytes:
    """The raw bytes of ``location``, an http(s) URL or a path."""
    if location.startswith(("http://", "https://")):
        r = httpx.get(location, headers={"User-Agent": USER_AGENT, "Cache-Control": "no-cache"},
                      timeout=60, follow_redirects=True)
        r.raise_for_status()
        return r.content
    return Path(location).read_bytes()


def read_expected(location: str, commit: str, wait: float = 900, every: float = 20) -> bytes:
    """Read ``location`` until its results come from ``commit``.

    A suite pipeline starts the dashboard pipeline as soon as it has built its
    results, and publishing them (and expiring cached copies) can take a few
    minutes more. Waiting for the expected commit keeps the dashboard from
    rebuilding on the previous run. Raises StaleResults after ``wait`` seconds.
    """
    deadline = time.monotonic() + wait
    while True:
        body = read(location)
        found = (json.loads(body).get("commit") or "")
        if found and (found.startswith(commit) or commit.startswith(found)):
            return body
        if time.monotonic() >= deadline:
            raise StaleResults(f"{location} still holds the results of commit {found[:7] or 'unknown'}, "
                               f"not {commit[:7]}, after {wait:.0f} s")
        print(f"waiting for the results of commit {commit[:7]} (found {found[:7] or 'unknown'})", flush=True)
        time.sleep(every)


def needs_rebuild(location: str, published: str) -> tuple[bool, str]:
    """Whether the results at ``location`` differ from those the published dashboard shows.

    ``published`` is the URL (or path) of the published data/dashboard.json. A
    dashboard that cannot be read, or records no source, is rebuilt.
    """
    current = hashlib.sha256(read(location)).hexdigest()
    try:
        shown = json.loads(read(published))["suites"]["catalogues"]["source"]["sha256"]
    except Exception as exc:  # unreadable or older layout: rebuild
        return True, f"published dashboard not readable ({exc.__class__.__name__}); rebuilding"
    if shown == current:
        return False, f"suite results unchanged (SHA-256 {current[:12]}); nothing to rebuild"
    return True, f"suite results changed (SHA-256 {shown[:12]} -> {current[:12]}); rebuilding"


def fetch(location: str, store: Path, name: str, commit: str | None = None,
          wait: float = 900) -> tuple[dict, dict]:
    """Return (parsed JSON, provenance). ``location`` is an http(s) URL or a path.

    With ``commit``, wait until the results come from that suite commit.
    """
    body = read_expected(location, commit, wait) if commit else read(location)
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
