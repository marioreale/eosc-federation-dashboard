"""Turn eosc-catalogues-test results.json into per-Node catalogue summaries.

Status of a catalogue (worst first):
  fail    the endpoint did not answer as expected (probe outcome is not "pass")
  warn    it answered, but a configuration check failed or the probe made an
          observation (e.g. OAI-PMH baseURL differs from the endpoint)
  pass    answered, all checks passed, nothing observed
Status of a Node: the worst status of its catalogues; "none" if it has none.
A maintainer determination (config/catalogue_reviews.yaml) may set the status of
a catalogue whose reasons are all observations; the observations stay listed
and the suite's own status is kept under "review".
Registered catalogues that the suite does not test are listed per Node under
"untested"; they do not change the Node status.
Comments copied from the production sheet (the "listed" field of
results.json) are ignored: only the test outcomes are shown.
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


def apply_review(status: str, reasons: list[str], review: dict | None) -> tuple[str, dict | None]:
    """The maintainer's status, if a determination exists and the suite only made observations."""
    if not review or status == "fail" or not all(r.startswith("Observation:") for r in reasons):
        return status, None
    return review["status"], {"date": review["date"],
                              "note": review["note"], "automated_status": status}


def summarise(results: dict, nodes: list[dict], untested: list[dict] | None = None,
              reviews: dict[str, dict] | None = None) -> dict:
    known = {n["id"] for n in nodes}
    per_node: dict[str, list[dict]] = {n["id"]: [] for n in nodes}
    unmatched = []
    for c in results.get("catalogues", []):
        status, reasons = catalogue_status(c)
        status, review = apply_review(status, reasons, (reviews or {}).get(c["id"]))
        probe = c.get("probe") or {}
        item = {
            "id": c["id"], "name": c["name"], "type": c["type"], "protocol": c["protocol"],
            "endpoint": c.get("display_endpoint") or c["endpoint"], "website": c.get("website") or "",
            "source": c.get("source"), "status": status, "reasons": reasons,
            "http_status": probe.get("http_status"), "seconds": probe.get("seconds"),
            "probe_summary": probe.get("summary"),
            "checks_passed": sum(1 for ch in c.get("checks", []) if ch.get("passed")),
            "checks_total": len(c.get("checks", [])),
            "services": _services(c), "research": _research(c),
            **({"review": review} if review else {}),
            # Tested again after the full run, with a different answer.
            **({"retest": c["retest"]} if c.get("retest") else {}),
        }
        if c["node"] in known:
            per_node[c["node"]].append(item)
        else:
            unmatched.append(c["node"])
    pending: dict[str, list[dict]] = {n["id"]: [] for n in nodes}
    for u in untested or []:
        pending[u["node"]].append({k: u.get(k) or "" for k in ("name", "type", "endpoint", "reason", "source")})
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
        "records": _total_records(rs.get("repositories", [])),
        "status": dict(Counter(s["status"] for s in summaries.values())),
        "untested_catalogues": sum(len(v) for v in pending.values()),
        "nodes_with_untested": sum(1 for v in pending.values() if v),
    }
    run = {"generated": results.get("generated"), "commit": results.get("commit"),
           "run_url": results.get("run_url"), "version": results.get("version"),
           "tests": {k: results.get("tests", {}).get(k) for k in ("total", "passed", "failed", "skipped")}}
    # The federation-wide lists behind the data provider and hosting repository
    # totals, each entry with the Nodes (ids) whose catalogues reported it.
    cat_node = {c["name"]: c["node"] for c in results.get("catalogues", [])}
    lists = {"data_providers": _federation_list(rs.get("repositories", []), cat_node),
             "hosting_repositories": _federation_list(hs.get("repositories", []), cat_node),
             "hosting_notes": list(hs.get("notes", [])),
             **_records_context(rs.get("repositories", []), results.get("catalogues", [])),
             **_records_per_node(rs.get("repositories", []), results.get("catalogues", []))}
    return {"nodes": summaries, "totals": totals, "lists": lists, "run": run,
            "unmatched_nodes": sorted(set(unmatched))}


def _total_records(reps: list[dict]) -> int | None:
    """Sum of the records of the unique data providers; None if no count is known.

    A provider found by several catalogues is one entry of the list, so its
    records are added once.
    """
    counts = [r["records"] for r in reps if r.get("records") is not None]
    return sum(counts) if counts else None


def _records_context(reps: list[dict], catalogues: list[dict]) -> dict:
    """What a reader needs to interpret the total: the suite's own note on the
    catalogue behind the largest count, and the Research Product Catalogues
    that gave no count in this run (their records are missing from the total)."""
    counted = [r for r in reps if r.get("records") is not None]
    top = max(counted, key=lambda r: r["records"], default=None)
    notes = {c["name"]: c.get("note") or "" for c in catalogues}
    found = {f.get("catalogue") for r in counted for f in r.get("found_by", [])}
    return {"records_note": notes.get(top.get("records_from"), "") if top else "",
            "records_missing": sorted(c["name"] for c in catalogues if c["type"] == RPC and c["name"] not in found)}


def _records_per_node(reps: list[dict], catalogues: list[dict]) -> dict:
    """Records of every Node with a Research Product Catalogue, largest first.

    A data provider found by two Nodes counts for both, with the records each
    one reported, but only once in the total: ``records_shared`` lists those
    providers with the records to take off, so that the Nodes' records minus
    the shared ones give the total. A Node whose catalogues gave no count has
    ``records`` None.
    """
    rpc = [c for c in catalogues if c["type"] == RPC]
    node_of = {c["name"]: c["node"] for c in rpc}
    rows = {c["node"]: {"node": c["node"], "records": None,
                        "catalogues": sorted(x["name"] for x in rpc if x["node"] == c["node"])} for c in rpc}
    shared = []
    for r in reps:
        if r.get("records") is None:
            continue
        per: dict[str, int] = {}  # a provider in two catalogues of one Node counts once for it
        for f in r.get("found_by", []):
            node = node_of.get(f.get("catalogue"))
            if node and f.get("records") is not None:
                per[node] = max(per.get(node, 0), f["records"])
        for node, n in per.items():
            rows[node]["records"] = (rows[node]["records"] or 0) + n
        if len(per) > 1:
            shared.append({"name": r.get("name"), "nodes": sorted(per), "records": sum(per.values()) - r["records"]})
    return {"records_per_node": sorted(rows.values(), key=lambda x: (-1 if x["records"] is None else x["records"]), reverse=True),
            "records_shared": shared}


def _federation_list(reps: list[dict], cat_node: dict[str, str]) -> list[dict]:
    out = []
    for r in reps:
        found = r.get("found_by", [])
        out.append({
            "name": r.get("name"), "url": r.get("url") or "",
            "id": r.get("id") or "", "id_url": r.get("id_url") or "",
            "records": r.get("records"),
            "nodes": sorted({cat_node[f["catalogue"]] for f in found if f.get("catalogue") in cat_node}),
            "catalogues": sorted({f["catalogue"] for f in found if f.get("catalogue")}),
        })
    return sorted(out, key=lambda x: (x["name"] or "").lower())
