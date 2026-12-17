"""Build the static dashboard.

    python -m federation_dashboard build [--catalogues URL_OR_PATH] [--out dist]

Writes:
  dist/index.html, app.js, style.css, logos/   the site (reads data/dashboard.json)
  dist/data/dashboard.json                     everything the page shows
  dist/data/sources/                           copies of the suite results + SHA-256
  dist/dashboard-standalone.html               one self-contained file (data, styles,
                                               script and logos inlined) that opens
                                               from disk, e.g. from a CI artifact
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import shutil
from pathlib import Path

from . import __version__, catalogues, config, sources

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "web"


def build(catalogues_location: str | None, out: Path) -> Path:
    nodes = config.load_nodes(ROOT / "config" / "nodes.yaml")
    src = config.load_sources(ROOT / "config" / "sources.yaml")
    cat_src = src["catalogues"]
    results, meta = sources.fetch(catalogues_location or cat_src["results_url"],
                                  out / "data" / "sources", "catalogues-results")
    untested = config.load_untested(ROOT / "config" / "untested_catalogues.yaml", nodes)
    cat = catalogues.summarise(results, nodes, untested)
    logos = {p.stem for p in (WEB / "logos").glob("*.png")}
    data = {
        "built": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "version": __version__,
        "families": config.FAMILY_LABEL,
        "nodes": [dict(n, logo=f"logos/{n['id']}.png" if n["id"] in logos else None,
                       catalogues=cat["nodes"][n["id"]]) for n in nodes],
        "suites": {"catalogues": {**{k: cat_src[k] for k in ("suite", "report_url", "repository")},
                                  "source": meta, "run": cat["run"], "totals": cat["totals"],
                                  "lists": cat["lists"],
                                  "unmatched_nodes": cat["unmatched_nodes"]}},
    }
    if out.exists():
        for p in out.iterdir():
            if p.name != "data":
                shutil.rmtree(p) if p.is_dir() else p.unlink()
    shutil.copytree(WEB, out, dirs_exist_ok=True)
    (out / "data" / "dashboard.json").write_text(json.dumps(data, indent=1, ensure_ascii=False))
    standalone(out, data)
    return out


def standalone(out: Path, data: dict) -> Path:
    html = (WEB / "index.html").read_text()
    css = (WEB / "style.css").read_text()
    js = (WEB / "app.js").read_text()
    embedded = {}
    for n in data["nodes"]:
        if n["logo"]:
            embedded[n["logo"]] = "data:image/png;base64," + base64.b64encode((WEB / n["logo"]).read_bytes()).decode()
    fed = "data:image/png;base64," + base64.b64encode((WEB / "eosc-federation-logo.png").read_bytes()).decode()
    html = html.replace('<link rel="stylesheet" href="style.css?v=dev">', f"<style>{css}</style>")
    html = html.replace('src="eosc-federation-logo.png"', f'src="{fed}"')
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = html.replace('<script src="app.js?v=dev"></script>',
                        f"<script>window.DASHBOARD_DATA={payload};window.EMBEDDED_LOGOS="
                        f"{json.dumps(embedded)};</script>\n<script>{js}</script>")
    p = out / "dashboard-standalone.html"
    p.write_text(html)
    return p


def main() -> None:
    ap = argparse.ArgumentParser(prog="federation_dashboard")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--catalogues", help="results.json of eosc-catalogues-test (URL or path); default from config/sources.yaml")
    b.add_argument("--out", default="dist")
    a = ap.parse_args()
    out = build(a.catalogues, Path(a.out))
    print(f"built {out}/index.html and {out}/dashboard-standalone.html")


if __name__ == "__main__":
    main()
