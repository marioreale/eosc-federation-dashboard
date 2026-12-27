"""Build the static dashboard.

    python -m federation_dashboard build [--catalogues URL_OR_PATH] [--out dist]
                                         [--suite catalogues|compliance]
                                         [--expect-commit SHA] [--since TIME] [--wait SECONDS]
    python -m federation_dashboard check --published URL_OR_PATH [--catalogues URL_OR_PATH]
    python -m federation_dashboard plan --published URL_OR_PATH --out suites.yml

Writes:
  dist/index.html, app.js, style.css, logos/,  the site (reads data/dashboard.json)
  logos-short/
  dist/data/dashboard.json                     everything the page shows
  dist/data/sources/                           copies of the suite results + SHA-256
  dist/data/history.json                       catalogue status per run, last 30 days
                                               (read back by the next build)
  dist/dashboard-standalone.html               one self-contained file (data, styles,
                                               script and logos inlined) that opens
                                               from disk, e.g. from a CI artifact
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
import shutil
import struct
from pathlib import Path

from . import __version__, catalogues, compliance, config, geomap, history, schedule, sources

ROOT = Path(__file__).resolve().parents[2]
# Runs from before the history was published (scripts/history_seed.py); optional.
HISTORY_SEED = ROOT / "config" / "history-seed.json"
WEB = ROOT / "web"


def build(catalogues_location: str | None, out: Path, expect_commit: str | None = None,
          wait: float = 900, compliance_location: str | None = None,
          suite: str = "catalogues", since: str | None = None,
          history_location: str | None = None) -> Path:
    """Build the dashboard into ``out``.

    ``suite`` names the suite whose pipeline started the build; ``expect_commit``
    and ``since`` then say which run of that suite to wait for (see
    sources.read_expected). The other suite's latest results are read as they are.
    """
    if suite not in ("catalogues", "compliance"):
        raise ValueError(f"unknown suite {suite!r}")
    expect = {"commit": expect_commit, "since": since, "wait": wait}
    nodes = config.load_nodes(ROOT / "config" / "nodes.yaml")
    europe = geomap.load(ROOT / "config" / "europe_map.json")
    geomap.place(nodes, europe)
    src = config.load_sources(ROOT / "config" / "sources.yaml")
    cat_src = src["catalogues"]
    results, meta = sources.fetch(catalogues_location or cat_src["results_url"],
                                  out / "data" / "sources", "catalogues-results",
                                  **(expect if suite == "catalogues" else {}))
    untested = config.load_untested(ROOT / "config" / "untested_catalogues.yaml", nodes)
    reviews = config.load_catalogue_reviews(ROOT / "config" / "catalogue_reviews.yaml")
    cat = catalogues.summarise(results, nodes, untested, reviews)
    # Catalogue history: the previous build's, plus this run (see history.py).
    hist_cfg = src.get("history") or {}
    seed = HISTORY_SEED
    previous = history.merge(history.load(history_location or hist_cfg.get("published_url")),
                             json.loads(seed.read_text()) if seed.exists() else None)
    hist = history.update(previous,
                          history.entry(cat["run"], cat["nodes"]), int(hist_cfg.get("days", history.DAYS)))
    for r in history.retests(cat["run"], cat["nodes"]):
        hist = history.update(hist, r, hist["days"])
    for s in cat["nodes"].values():
        for c in s["catalogues"]:
            c["history"] = history.stats(hist, c["id"])
    comp = _compliance(src.get("compliance"), compliance_location, nodes, out,
                       expect if suite == "compliance" else None)
    logos = {p.stem for p in (WEB / "logos").glob("*.png")}
    data = {
        "built": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "version": __version__,
        "families": config.FAMILY_LABEL,
        "europe": europe,
        "nodes": [dict(n, logo=f"logos/{n['id']}.png" if n["id"] in logos else None,
                       logo_short=short_logo(n["id"]),
                       name_bold=bold_name(n["id"]),
                       catalogues=cat["nodes"][n["id"]],
                       compliance=(comp["nodes"].get(n["id"]) if comp else None)) for n in nodes],
        "suites": {"catalogues": {**{k: cat_src[k] for k in ("suite", "report_url", "repository")},
                                  "source": meta, "run": cat["run"], "totals": cat["totals"],
                                  "lists": cat["lists"],
                                  "unmatched_nodes": cat["unmatched_nodes"],
                                  "history": history.summary(hist)}},
    }
    if comp:
        data["suites"]["compliance"] = comp["suite"]
    if out.exists():
        for p in out.iterdir():
            if p.name != "data":
                shutil.rmtree(p) if p.is_dir() else p.unlink()
    shutil.copytree(WEB, out, dirs_exist_ok=True)
    (out / "data" / "dashboard.json").write_text(json.dumps(data, indent=1, ensure_ascii=False))
    (out / "data" / "history.json").write_text(json.dumps(hist, indent=1, ensure_ascii=False))
    standalone(out, data)
    return out


def _compliance(cfg: dict | None, location: str | None, nodes: list[dict], out: Path,
                expect: dict | None = None) -> dict | None:
    """Landing page compliance from eosc-basic-compliance, or None.

    Optional: when the results cannot be read the dashboard is built without
    them, and the Node Information Explorer says so, rather than failing the build. A build
    started by a compliance run (``expect``) waits for that run's results and
    fails if they do not arrive.
    """
    if not cfg and not location:
        return None
    cfg = cfg or {}
    try:
        results, meta = sources.fetch(location or cfg["results_url"], out / "data" / "sources",
                                      "compliance-results", **(expect or {}))
    except sources.StaleResults:
        raise
    except Exception as exc:  # network, HTTP or JSON error
        print(f"compliance results not read ({exc.__class__.__name__}: {exc}); building without them")
        return None
    s = compliance.summarise(results, nodes)
    suite = {**{k: cfg.get(k) for k in ("suite", "report_url", "repository")},
             "source": meta, "run": s["run"], "unmatched_nodes": s["unmatched_nodes"]}
    return {"suite": suite, "nodes": s["nodes"]}


NAME_BOLD_SCALE = 4  # the images of names-bold are this many times larger than those of logos-short


def short_logo(node_id: str) -> dict | None:
    """The Node's logo without "EOSC Node |" (web/logos-short, made by
    scripts/crop_logos.py), drawn in the Node boxes of the Map and Circles when
    there is no bold_name, with its size in pixels; None when there is none."""
    p = WEB / "logos-short" / f"{node_id}.png"
    if not p.exists():
        return None
    w, h = png_size(p)
    return {"src": f"logos-short/{node_id}.png", "w": w, "h": h}


def bold_name(node_id: str) -> dict | None:
    """The Node's name, slightly heavier than in the logo (web/names-bold, made by scripts/bold_names.py),
    drawn in the Node boxes of the Map and Circles, with its size in the pixels of
    logos-short; None when there is none."""
    p = WEB / "names-bold" / f"{node_id}.png"
    if not p.exists():
        return None
    w, h = png_size(p)
    return {"src": f"names-bold/{node_id}.png", "w": w / NAME_BOLD_SCALE, "h": h / NAME_BOLD_SCALE}


def png_size(p: Path) -> tuple[int, int]:
    head = p.read_bytes()[:24]
    if head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        raise ValueError(f"{p} is not a PNG file")
    return struct.unpack(">II", head[16:24])


def standalone(out: Path, data: dict) -> Path:
    html = (WEB / "index.html").read_text()
    css = (WEB / "style.css").read_text()
    js = (WEB / "app.js").read_text()
    embedded = {}
    for n in data["nodes"]:
        for src in (n["logo"], (n.get("logo_short") or {}).get("src"), (n.get("name_bold") or {}).get("src")):
            if src:
                embedded[src] = "data:image/png;base64," + base64.b64encode((WEB / src).read_bytes()).decode()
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
    b.add_argument("--compliance", help="results.json of eosc-basic-compliance (URL or path); default from config/sources.yaml")
    b.add_argument("--out", default="dist")
    b.add_argument("--expect-commit", default=os.environ.get("SUITE_COMMIT") or None,
                   help="wait until the suite results come from this commit (default: $SUITE_COMMIT, "
                        "set when a suite pipeline starts the build)")
    b.add_argument("--suite", choices=("catalogues", "compliance"), default=os.environ.get("SUITE") or "catalogues",
                   help="suite whose run started the build: --expect-commit and --since apply to its results "
                        "(default: $SUITE, else catalogues)")
    b.add_argument("--since", default=os.environ.get("SUITE_STARTED") or None,
                   help="wait until the suite results were produced after this time, ISO 8601 "
                        "(default: $SUITE_STARTED, set when a suite pipeline starts the build)")
    b.add_argument("--history", help="data/history.json of the previous build (URL or path); "
                   "default: history.published_url in config/sources.yaml")
    b.add_argument("--wait", type=float, default=900,
                   help="seconds to wait for --expect-commit / --since (default 900)")
    c = sub.add_parser("check", help="say whether the suite results differ from those of the published dashboard")
    c.add_argument("--published", required=True, help="data/dashboard.json of the published dashboard (URL or path)")
    c.add_argument("--catalogues", help="results.json of eosc-catalogues-test; default from config/sources.yaml")
    c.add_argument("--compliance", help="results.json of eosc-basic-compliance; default from config/sources.yaml")
    r = sub.add_parser("retests", help="say whether a new build shows a new suite run with failed catalogues, "
                                       "which the suite will test again in the next hours (GitHub)")
    r.add_argument("--built", required=True, help="data/dashboard.json of the new build")
    r.add_argument("--published", required=True, help="data/dashboard.json of the published dashboard (URL or path)")
    p = sub.add_parser("plan", help="decide whether to start the suites now (GitLab scheduler) and "
                                    "write the child pipeline that does it")
    p.add_argument("--published", required=True, help="data/dashboard.json of the published dashboard (URL or path)")
    p.add_argument("--out", default="suites.yml", help="child pipeline to write (default suites.yml)")
    p.add_argument("--created", default=os.environ.get("CI_PIPELINE_CREATED_AT") or None,
                   help="when the scheduler pipeline was created; an old one does nothing "
                        "(default: $CI_PIPELINE_CREATED_AT)")
    p.add_argument("--force", action="store_true", default=os.environ.get("CRONMAN") == "true",
                   help="CRONMAN daily run: both suites, catalogues first, whatever the dashboard "
                        "shows (default: on when $CRONMAN is true)")
    a = ap.parse_args()
    if a.cmd == "plan":
        run, why = schedule.decide(json.loads(sources.read(a.published)), created=a.created, force=a.force)
        Path(a.out).write_text(schedule.child_pipeline(run, why, ordered=a.force))
        print(why)
        print(f"run={'true' if run else 'false'}")
        return
    if a.cmd == "retests":
        try:
            published = json.loads(sources.read(a.published))
        except Exception as exc:
            print(f"published dashboard not readable ({exc.__class__.__name__})")
            published = {}
        expected = schedule.retests_expected(json.loads(sources.read(a.built)), published)
        print(f"retests={'true' if expected else 'false'}")
        return
    if a.cmd == "check":
        src = config.load_sources(ROOT / "config" / "sources.yaml")
        rebuild, why = sources.needs_rebuild(a.catalogues or src["catalogues"]["results_url"], a.published)
        print(why)
        # The compliance results are optional: when they cannot be read, only the
        # catalogue results decide.
        comp = a.compliance or (src.get("compliance") or {}).get("results_url")
        if comp and not rebuild:
            try:
                rebuild, why = sources.needs_rebuild(comp, a.published, "compliance")
                print(why)
            except Exception as exc:
                print(f"compliance results not read ({exc.__class__.__name__}); not considered")
        print(f"rebuild={'true' if rebuild else 'false'}")
        return
    try:
        out = build(a.catalogues, Path(a.out), a.expect_commit, a.wait, a.compliance,
                    suite=a.suite, since=a.since, history_location=a.history)
    except sources.StaleResults as exc:
        raise SystemExit(f"not built: {exc}") from None
    print(f"built {out}/index.html and {out}/dashboard-standalone.html")


if __name__ == "__main__":
    main()
