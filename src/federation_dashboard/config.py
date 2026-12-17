"""Load config/nodes.yaml and config/sources.yaml."""
from __future__ import annotations

from pathlib import Path

import yaml

FAMILIES = ("infra", "einfra", "thematic", "national")
FAMILY_LABEL = {"infra": "Infrastructure", "einfra": "e-Infrastructure",
                "thematic": "Thematic", "national": "National"}
REQUIRED = ("id", "name", "label", "map_name", "family", "eosc_page", "landing_page")
PRODUCTION_STATUSES = ("production", "acceptance")


def load_nodes(path: str | Path) -> list[dict]:
    nodes = yaml.safe_load(Path(path).read_text())["nodes"]
    ids = set()
    for n in nodes:
        missing = [k for k in REQUIRED if k not in n]
        if missing:
            raise ValueError(f"node {n.get('id')}: missing {missing}")
        if n["family"] not in FAMILIES:
            raise ValueError(f"node {n['id']}: unknown family {n['family']!r}")
        n.setdefault("production_status", "production")
        if n["production_status"] not in PRODUCTION_STATUSES:
            raise ValueError(f"node {n['id']}: unknown production_status {n['production_status']!r}")
        if n["id"] in ids:
            raise ValueError(f"duplicate node id {n['id']}")
        ids.add(n["id"])
    return nodes


UNTESTED_REQUIRED = ("node", "name", "type", "endpoint", "reason")
TYPES = ("service-catalogue", "research-product-catalogue")


def load_untested(path: str | Path, nodes: list[dict]) -> list[dict]:
    """Registered catalogues the catalogue suite does not test; [] if the file is absent."""
    path = Path(path)
    if not path.exists():
        return []
    items = yaml.safe_load(path.read_text()).get("catalogues") or []
    ids = {n["id"] for n in nodes}
    for c in items:
        missing = [k for k in UNTESTED_REQUIRED if not c.get(k)]
        if missing:
            raise ValueError(f"untested catalogue {c.get('name')}: missing {missing}")
        if c["node"] not in ids:
            raise ValueError(f"untested catalogue {c['name']}: unknown node {c['node']!r}")
        if c["type"] not in TYPES:
            raise ValueError(f"untested catalogue {c['name']}: unknown type {c['type']!r}")
    return items


REVIEW_REQUIRED = ("catalogue", "status", "date", "reviewer")
REVIEW_STATUSES = ("pass", "warn")


def load_catalogue_reviews(path: str | Path) -> dict[str, dict]:
    """Reviewer determinations on catalogue outcomes, by catalogue id; {} if the file is absent."""
    path = Path(path)
    if not path.exists():
        return {}
    out = {}
    for r in yaml.safe_load(path.read_text()).get("reviews") or []:
        missing = [k for k in REVIEW_REQUIRED if not r.get(k)]
        if missing:
            raise ValueError(f"catalogue review {r.get('catalogue')}: missing {missing}")
        if r["status"] not in REVIEW_STATUSES:
            raise ValueError(f"catalogue review {r['catalogue']}: unknown status {r['status']!r}")
        if r["catalogue"] in out:
            raise ValueError(f"duplicate catalogue review {r['catalogue']}")
        out[r["catalogue"]] = {**r, "date": str(r["date"]), "note": r.get("note") or ""}
    return out


def load_sources(path: str | Path) -> dict:
    return yaml.safe_load(Path(path).read_text())
