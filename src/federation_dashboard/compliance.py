"""Turn eosc-basic-compliance results.json into per-Node landing page summaries.

Shown in the Node information pop-up box of the Map view. The checker reports one
verdict per point of the Node Landing Page Verification Checklist: PASS, FAIL,
MANUAL_REVIEW (a person has to judge), FIREWALL (the page answered with a bot
challenge) or ERROR. Nodes are joined on their id, which is the same in both
repositories. The results the dashboard shows are those of the deepest crawl
the run made (``results``); the depth-1 verdicts are kept for comparison.
"""
from __future__ import annotations

from collections import Counter

VERDICTS = ("PASS", "FAIL", "MANUAL_REVIEW", "FIREWALL", "ERROR")
MAX_EVIDENCE = 8  # evidence lines kept per point; the full list is in the report


def _point(r: dict) -> dict:
    ev = r.get("evidence") or []
    return {
        "point_id": r.get("point_id"),
        "title": r.get("title"),
        "verdict": r.get("verdict"),
        "message": r.get("message") or "",
        "reviewer_action": r.get("reviewer_action") or "",
        "evidence": ev[:MAX_EVIDENCE],
        "evidence_more": max(0, len(ev) - MAX_EVIDENCE),
        # A maintainer determination of the suite (its reviews.yaml): the verdict
        # above is the maintainers', and the tool's own is kept here. It names no
        # person: the published data carry no personal data.
        **(_review(r) if r.get("review") else {}),
    }


def _review(r: dict) -> dict:
    rv = r["review"]
    return {
        "automated_verdict": r.get("automated_verdict"),
        "review": {k: rv.get(k) for k in ("date", "note")}
        | {"evidence": (rv.get("evidence") or [])[:MAX_EVIDENCE]},
    }


def summarise(results: dict, nodes: list[dict]) -> dict:
    by_id = {n.get("id"): n for n in results.get("nodes", [])}
    fetch_depths = [((n.get("fetch") or {}).get("crawl_depth")) for n in by_id.values()]
    checklist = results.get("checklist") or {}
    run = {
        "run_id": results.get("run_id"),
        "generated": results.get("generated_at"),
        "checklist_version": checklist.get("checklist_version"),
        "checklist_date": checklist.get("checklist_date"),
        "depth": max([d for d in fetch_depths if isinstance(d, int)], default=None),
        "nodes": len(by_id),
    }
    out = {}
    for n in nodes:
        r = by_id.get(n["id"])
        if not r:
            out[n["id"]] = None
            continue
        f = r.get("fetch") or {}
        points = [_point(x) for x in r.get("results", [])]
        depth1 = {x.get("point_id"): x.get("verdict") for x in r.get("results_depth_1") or []}
        for p in points:
            if depth1 and depth1.get(p["point_id"]) not in (None, p["verdict"]):
                p["verdict_depth_1"] = depth1[p["point_id"]]
        tally = Counter(p["verdict"] for p in points)
        out[n["id"]] = {
            "name": r.get("name"),
            "url": r.get("url"),
            "http_status": f.get("http_status"),
            "final_url": f.get("final_url"),
            "fetched_at": f.get("fetched_at"),
            "error": f.get("error") or "",
            "screenshot": f.get("screenshot") or None,
            "crawl_note": f.get("crawl_note") or "",
            "pages_followed": len(f.get("children") or []),
            "tally": {v: tally.get(v, 0) for v in VERDICTS},
            "points": points,
        }
    return {"run": run, "nodes": out,
            "unmatched_nodes": sorted(set(by_id) - {n["id"] for n in nodes})}
