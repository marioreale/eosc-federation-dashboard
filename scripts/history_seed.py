"""Rebuild catalogue history runs from earlier eosc-catalogues-test results.

    uv run python scripts/history_seed.py results-1.json results-2.json ... \
        --out config/history-seed.json

Each results.json is classified with the current configuration (nodes,
untested catalogues, maintainer determinations), as the dashboard would show
it today, and becomes one run (history.entry). Runs with the same ``generated``
time are kept once; ``--exclude <generated>`` leaves a run out (e.g. one
where the runner's network, not the catalogues, failed). The build adds the seed's runs to the published history
(history.merge), and the 30-day window drops them in time.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from federation_dashboard import catalogues, config, history

ROOT = Path(__file__).resolve().parents[1]


def seed(files: list[Path], exclude: tuple[str, ...] = ()) -> dict:
    nodes = config.load_nodes(ROOT / "config" / "nodes.yaml")
    untested = config.load_untested(ROOT / "config" / "untested_catalogues.yaml", nodes)
    reviews = config.load_catalogue_reviews(ROOT / "config" / "catalogue_reviews.yaml")
    h: dict = {"days": history.DAYS, "runs": []}
    for f in files:
        cat = catalogues.summarise(json.loads(Path(f).read_text()), nodes, untested, reviews)
        if cat["run"].get("generated") in exclude:
            continue
        h = history.update(h, history.entry(cat["run"], cat["nodes"]), 10_000)
    return {"days": history.DAYS, "runs": h["runs"]}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("results", nargs="+", type=Path)
    p.add_argument("--exclude", action="append", default=[], metavar="GENERATED",
                   help="leave out the run with this generated time (repeatable)")
    p.add_argument("--out", type=Path, default=ROOT / "config" / "history-seed.json")
    a = p.parse_args()
    s = seed(a.results, tuple(a.exclude))
    a.out.write_text(json.dumps(s, indent=1, ensure_ascii=False) + "\n")
    print(f"{a.out}: {len(s['runs'])} runs, {s['runs'][0]['generated']} to {s['runs'][-1]['generated']}")


if __name__ == "__main__":
    main()
