"""Load config/nodes.yaml and config/sources.yaml."""
from __future__ import annotations

from pathlib import Path

import yaml

FAMILIES = ("infra", "einfra", "thematic", "national")
FAMILY_LABEL = {"infra": "Infrastructure", "einfra": "e-Infrastructure",
                "thematic": "Thematic", "national": "National"}
REQUIRED = ("id", "name", "label", "short", "family", "eosc_page", "landing_page")


def load_nodes(path: str | Path) -> list[dict]:
    nodes = yaml.safe_load(Path(path).read_text())["nodes"]
    ids = set()
    for n in nodes:
        missing = [k for k in REQUIRED if k not in n]
        if missing:
            raise ValueError(f"node {n.get('id')}: missing {missing}")
        if n["family"] not in FAMILIES:
            raise ValueError(f"node {n['id']}: unknown family {n['family']!r}")
        if n["id"] in ids:
            raise ValueError(f"duplicate node id {n['id']}")
        ids.add(n["id"])
    return nodes


def load_sources(path: str | Path) -> dict:
    return yaml.safe_load(Path(path).read_text())
