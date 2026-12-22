"""The Geomap view: a map of Europe with every Node where its country, or the
headquarters of its lead organisation, is.

config/europe_map.json holds the countries, already projected (made by
scripts/europe_map.py); config/nodes.yaml says where each Node goes.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

W, H = 1430, 1120        # size of the drawing
LAT0, LON0 = 52.0, 10.0  # centre of the projection, as in the European grid ETRS89-LAEA
SCALE = 0.282            # drawing units per km
X0, Y0 = 625.0, 588.0    # where that centre falls in the drawing
RADIUS = 6371.0


def project(lat: float, lon: float) -> tuple[float, float]:
    """Lambert azimuthal equal-area: countries keep their true relative sizes."""
    f, f0, dl = math.radians(lat), math.radians(LAT0), math.radians(lon - LON0)
    k = math.sqrt(2 / (1 + math.sin(f0) * math.sin(f) + math.cos(f0) * math.cos(f) * math.cos(dl)))
    x = RADIUS * k * math.cos(f) * math.sin(dl)
    y = RADIUS * k * (math.cos(f0) * math.sin(f) - math.sin(f0) * math.cos(f) * math.cos(dl))
    return X0 + SCALE * x, Y0 - SCALE * y


def load(path: str | Path) -> dict:
    return json.loads(Path(path).read_text())


def place(nodes: list[dict], europe: dict) -> None:
    """Give every Node its ``geo``: the point of the map it belongs to (x, y).

    A national Node goes to the centre of its country, any other Node to the
    headquarters of its lead organisation.
    """
    countries = {c["id"]: c for c in europe["countries"]}
    for n in nodes:
        if n["family"] == "national":
            c = countries.get(n.get("country"))
            if not c:
                raise ValueError(f"node {n['id']}: country {n.get('country')!r} is not on the map")
            n["geo"] = {"x": c["x"], "y": c["y"], "country": c["name"]}
        else:
            hq = n.get("headquarters") or {}
            missing = [k for k in ("organisation", "city", "lat", "lon", "source") if not hq.get(k)]
            if missing:
                raise ValueError(f"node {n['id']}: headquarters without {missing}")
            x, y = project(hq["lat"], hq["lon"])
            n["geo"] = {"x": round(x, 1), "y": round(y, 1)}
        n["geo"]["shift"] = n.pop("geomap_shift", [0, 0])
