"""Turn eosc-catalogues-test results.json into per-Node catalogue summaries.

Status of a catalogue (worst first):
  fail    the endpoint did not answer as expected (probe outcome is not "pass")
  warn    it answered, but a configuration check failed, the probe made an
          observation (e.g. OAI-PMH baseURL differs from the endpoint), or
          EOSC-A asked for an improvement
  pass    answered, all checks passed, nothing observed
Status of a Node: the worst status of its catalogues; "none" if it has none.
Registered catalogues that the suite does not test are listed per Node under
"untested"; they do not change the Node status.
"""
from __future__ import annotations

from collections import Counter

ORDER = ["fail", "warn", "pass", "none"]
SVC, RPC = "service-catalogue", "research-product-catalogue"


def catalogue_status(c: dict) -> tuple[str, list[str]]:
    reasons = []
    probe = c.get("probe") or {}
    if probe.get("outcome") != "pass":
        reasons.append(f"Endpoint: {probe.get('summary') or probe.get('outcome') or 'not probed'}")
        return "fail", reasons
    failed = [ch["label"] for ch in c.get("checks", []) if ch.get("passed") is False]
    reasons += [f"Check failed: {x}" for x in failed]
    reasons += [f"Observation: {o}" for o in probe.get("observations", [])]
    for v in (c.get("listed") or {}).values():
        if isinstance(v, str) and "improvement" in v.lower():
            reasons.append(f"EOSC-A: {v}")
    return ("warn" if reasons else "pass"), reasons


def _services(c: dict) -> dict | None:
    inv = c.get("inventory")
    if not inv:
        return None
    return {
        "listed": inv.get("listed"),
        "declared": inv.get("total_declared"),
        "complete": inv.get("complete"),
        "items": [{"name": s.get("name"), "webpage": s.get("webpage"),
                   "domains": s.get("domains", [])} for s in inv.get("services", [])],
    }


def _research(c: dict) -> dict | None:
    rep = c.get("repositories")
    if c["type"] != RPC:
        return None
    facts = (c.get("probe") or {}).get("facts", {})
    out = {"repository_name": facts.get("repositoryName"),
           "earliest_datestamp": facts.get("earliestDatestamp"),
           "declared_base_url": facts.get("baseURL")}
    if rep:
        hosting = rep.get("hosting") or {}
        out.update(
            data_providers=rep.get("count"),
            records_read=rep.get("records_read"),
            providers=[{"name": r.get("name"), "url": r.get("url"), "records": r.get("records")}
                       for r in rep.get("repositories", [])],
            hosting_repositories=hosting.get("count"),
            notes=rep.get("notes", []) + hosting.get("notes", []),
        )
    return out


def summarise(results: dict, nodes: list[dict], untested: list[dict] | None = None) -> dict:
    known = {n["id"] for n in nodes}
    per_node: dict[str, list[dict]] = {n["id"]: [] for n in nodes}
    unmatched = []
    for c in results.get("catalogues", []):
        status, reasons = catalogue_status(c)
        probe = c.get("probe") or {}
        item = {
            "id": c["id"], "name": c["name"], "type": c["type"], "protocol": c["protocol"],
            "endpoint": c.get("display_endpoint") or c["endpoint"], "website": c.get("website") or "",
            "source": c.get("source"), "status": status, "reasons": reasons,
            "http_status": probe.get("http_status"), "seconds": probe.get("seconds"),
            "probe_summary": probe.get("summary"),
            "checks_passed": sum(1 for ch in c.get("checks", []) if ch.get("passed")),
            "checks_total": len(c.get("checks", [])),
            "eosc_a_notes": [v for v in (c.get("listed") or {}).values() if isinstance(v, str) and v],
            "services": _services(c), "research": _research(c),
        }
        if c["node"] in known:
            per_node[c["node"]].append(item)
        else:
            unmatched.append(c["node"])
    pending: dict[str, list[dict]] = {n["id"]: [] for n in nodes}
    for u in untested or []:
        pending[u["node"]].append({k: u.get(k) or "" for k in ("name", "type", "endpoint", "reason", "listed", "source")})
    summaries = {}
    for nid, cats in per_node.items():
        status = min((c["status"] for c in cats), key=ORDER.index, default="none")
        summaries[nid] = {
            "status": status,
            "catalogues": cats,
            "untested": pending[nid],
            "counts": {
                "service_catalogues": sum(c["type"] == SVC for c in cats),
                "research_product_catalogues": sum(c["type"] == RPC for c in cats),
                "services": sum((c["services"] or {}).get("listed") or 0 for c in cats),
                "data_providers": sum((c["research"] or {}).get("data_providers") or 0 for c in cats),
                "hosting_repositories": sum((c["research"] or {}).get("hosting_repositories") or 0 for c in cats),
                "untested_catalogues": len(pending[nid]),
            },
        }
    rs, hs = results.get("repository_summary", {}).get("total", {}), results.get("hosting_summary", {}).get("total", {})
    totals = {
        "nodes_with_catalogues": sum(1 for s in summaries.values() if s["catalogues"]),
        "catalogues": len(results.get("catalogues", [])),
        "service_catalogues": sum(s["counts"]["service_catalogues"] for s in summaries.values()),
        "research_product_catalogues": sum(s["counts"]["research_product_catalogues"] for s in summaries.values()),
        "services": sum(s["counts"]["services"] for s in summaries.values()),
        "unique_data_providers": rs.get("count"),
        "unique_hosting_repositories": hs.get("count"),
        "status": dict(Counter(s["status"] for s in summaries.values())),
        "untested_catalogues": sum(len(v) for v in pending.values()),
        "nodes_with_untested": sum(1 for v in pending.values() if v),
    }
    run = {"generated": results.get("generated"), "commit": results.get("commit"),
           "run_url": results.get("run_url"), "version": results.get("version"),
           "tests": {k: results.get("tests", {}).get(k) for k in ("total", "passed", "failed", "skipped")}}
    return {"nodes": summaries, "totals": totals, "run": run, "unmatched_nodes": sorted(set(unmatched))}
