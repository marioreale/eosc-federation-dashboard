"""Draw the map of Europe of the Geomap view: writes config/europe_map.json.

Run once, only when the map itself has to change (the build reads the result):

    curl -LO https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_0_countries_deu.geojson
    uv run --with shapely python scripts/europe_map.py ne_10m_admin_0_countries_deu.geojson

Borders: Natural Earth 1:10m, public domain, in the version drawn from the point
of view of an EU Member State (Germany): Crimea in Ukraine, Cyprus undivided.
The countries are projected (federation_dashboard.geomap), cut to the frame,
simplified and written as SVG paths, each with the point the national Node goes on.
"""
import json
import sys
from pathlib import Path

from shapely import make_valid, segmentize
from shapely.geometry import MultiPolygon, Polygon, box, shape
from shapely.ops import polylabel, unary_union

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from federation_dashboard import geomap  # noqa: E402

TOLERANCE = 0.55  # drawing units
MIN_AREA = 2.5


def polygons(g):
    if g.geom_type == "Polygon":
        return [g]
    return [p for x in getattr(g, "geoms", []) for p in polygons(x)]


def path(polys):
    out = []
    for p in polys:
        for ring in (p.exterior, *p.interiors):
            pts = [f"{x:.1f} {y:.1f}" for x, y in list(ring.coords)[:-1]]
            out.append("M" + "L".join(pts) + "Z")
    return "".join(out)


def main(src):
    frame = box(-4, -4, geomap.W + 4, geomap.H + 4)
    region = box(-32, 25, 85, 80)
    out = []
    for f in json.loads(Path(src).read_text())["features"]:
        g = shape(f["geometry"]).intersection(region)
        polys = [Polygon([geomap.project(y, x) for x, y in p.exterior.coords],
                         [[geomap.project(y, x) for x, y in r.coords] for r in p.interiors])
                 for p in polygons(segmentize(g, 0.5))]
        if not polys:
            continue
        whole = unary_union([make_valid(p) for p in polys])
        seen = [p for p in polygons(whole.intersection(frame).simplify(TOLERANCE)) if p.area >= MIN_AREA]
        if not seen:
            continue
        main_land = max(polygons(whole), key=lambda p: p.area)
        c = main_land.centroid
        if not main_land.buffer(-3).contains(c):  # a curved country, such as Croatia: its widest point instead
            c = polylabel(main_land, 0.5)
        pr = f["properties"]
        iso = pr["ISO_A2_EH"] if pr["ISO_A2_EH"] != "-99" else pr["ADM0_A3"]
        out.append({"id": iso, "name": pr["NAME_EN"], "x": round(c.x, 1), "y": round(c.y, 1),
                    "d": path(sorted(seen, key=lambda p: -p.area))})
    out.sort(key=lambda c: c["id"])
    data = {"source": "Natural Earth 1:10m, public domain (naturalearthdata.com)",
            "w": geomap.W, "h": geomap.H, "countries": out}
    text = json.dumps({**data, "countries": []}, ensure_ascii=False)[:-2]
    text += "\n" + ",\n".join(json.dumps(c, ensure_ascii=False) for c in out) + "\n]}\n"
    (ROOT / "config" / "europe_map.json").write_text(text)
    print(len(out), "countries,", len(text) // 1024, "KB")


if __name__ == "__main__":
    main(sys.argv[1])
