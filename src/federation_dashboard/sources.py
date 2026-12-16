"""Fetch suite results (URL or local file) and keep a traceable copy."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

import httpx

USER_AGENT = "EOSC-Federation-Dashboard (+https://github.com/marioreale)"


def fetch(location: str, store: Path, name: str) -> tuple[dict, dict]:
    """Return (parsed JSON, provenance). ``location`` is an http(s) URL or a path."""
    if location.startswith(("http://", "https://")):
        r = httpx.get(location, headers={"User-Agent": USER_AGENT}, timeout=60, follow_redirects=True)
        r.raise_for_status()
        body = r.content
    else:
        body = Path(location).read_bytes()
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
