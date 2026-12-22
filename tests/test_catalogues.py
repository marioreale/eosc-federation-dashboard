import json
from pathlib import Path

from federation_dashboard import catalogues, config

ROOT = Path(__file__).resolve().parents[1]
RESULTS = json.loads((ROOT / "tests/fixtures/results.json").read_text())
NODES = config.load_nodes(ROOT / "config/nodes.yaml")


def by_id(cid):
    return next(c for c in RESULTS["catalogues"] if c["id"] == cid)


def test_status_rules():
    assert catalogues.catalogue_status(by_id("egi-svc")) == ("pass", [])
    st, why = catalogues.catalogue_status(by_id("dto-rpc"))
    assert st == "fail" and "No answer within 20 s" in why[0]
    st, why = catalogues.catalogue_status(by_id("eudat-rpc"))
    assert st == "warn" and why[0].startswith("Observation:")
    # Comments copied from the production sheet do not change the outcome.
    assert catalogues.catalogue_status(by_id("bbmri-rpc")) == ("pass", [])
    st, why = catalogues.catalogue_status(by_id("dto-svc"))
    assert st == "warn" and why == ["Check failed: Licence declared"]


def test_node_rollup_and_counts():
    s = catalogues.summarise(RESULTS, NODES)
    n = s["nodes"]
    assert n["egi"]["status"] == "pass" and n["egi"]["counts"]["services"] == 2
    assert n["eosc-dto"]["status"] == "fail"          # worst of fail + warn
    assert n["eudat"]["counts"]["data_providers"] == 2
    assert n["eudat"]["counts"]["hosting_repositories"] == 1
    assert n["surf"] == {"status": "none", "catalogues": [], "untested": [], "counts": {
        "service_catalogues": 0, "research_product_catalogues": 0, "services": 0,
        "data_providers": 0, "hosting_repositories": 0, "untested_catalogues": 0}}
    t = s["totals"]
    assert t["nodes_with_catalogues"] == 4 and t["catalogues"] == 6
    assert t["unique_data_providers"] == 2 and t["unique_hosting_repositories"] == 1
    assert s["run"]["commit"] == "059f9c4abc"


def test_unmatched_nodes_are_reported():
    assert catalogues.summarise(RESULTS, NODES)["unmatched_nodes"] == ["eosc-atlantis"]


UNTESTED = [{"node": "eosc-fi", "name": "Metax", "type": "research-product-catalogue",
             "endpoint": "https://metax.example/", "reason": "web page", "listed": "Improvement requested"}]


def test_untested_catalogues_listed_without_changing_status():
    s = catalogues.summarise(RESULTS, NODES, UNTESTED)
    fi = s["nodes"]["eosc-fi"]
    assert fi["status"] == "none" and fi["counts"]["untested_catalogues"] == 1
    assert fi["untested"][0]["name"] == "Metax" and fi["untested"][0]["source"] == ""
    assert "listed" not in fi["untested"][0]
    assert s["totals"]["untested_catalogues"] == 1 and s["totals"]["nodes_with_untested"] == 1


def test_federation_lists_join_providers_to_nodes():
    results = {"catalogues": [{"id": "b2find", "node": "eudat", "name": "B2FIND", "type": "research-product-catalogue",
                               "protocol": "oai-pmh", "endpoint": "https://b2find.example/oai", "probe": {"outcome": "pass"}}],
               "repository_summary": {"total": {"count": 1, "repositories": [
                   {"name": "PANGAEA", "url": "https://pangaea.example/", "records": 5,
                    "found_by": [{"catalogue": "B2FIND"}, {"catalogue": "Unknown"}]}]}},
               "hosting_summary": {"total": {"count": 0, "repositories": [], "notes": ["n"]}}}
    nodes = [{"id": "eudat"}]
    out = catalogues.summarise(results, nodes)
    dp = out["lists"]["data_providers"]
    assert dp == [{"name": "PANGAEA", "url": "https://pangaea.example/", "id": "", "id_url": "",
                   "records": 5, "nodes": ["eudat"], "catalogues": ["B2FIND", "Unknown"]}]
    assert out["lists"]["hosting_repositories"] == [] and out["lists"]["hosting_notes"] == ["n"]


def test_total_records_adds_each_provider_once_and_names_what_is_missing():
    def rpc(name, note=""):
        return {"id": name.lower(), "node": "eudat", "name": name, "type": "research-product-catalogue", "note": note,
                "protocol": "oai-pmh", "endpoint": "https://x.example/oai", "probe": {"outcome": "pass"}}
    results = {"catalogues": [rpc("A", "all of A"), rpc("B"), rpc("C")],
               "repository_summary": {"total": {"count": 3, "repositories": [
                   {"name": "P", "records": 100, "records_from": "A",
                    "found_by": [{"catalogue": "A", "records": 100}, {"catalogue": "B", "records": 7}]},
                   {"name": "Q", "records": 5, "records_from": "B", "found_by": [{"catalogue": "B", "records": 5}]},
                   {"name": "R", "records": None, "found_by": [{"catalogue": "C"}]}]}}}
    out = catalogues.summarise(results, [{"id": "eudat"}])
    assert out["totals"]["records"] == 105
    assert out["lists"]["records_note"] == "all of A" and out["lists"]["records_missing"] == ["C"]
    empty = catalogues.summarise({"catalogues": []}, [{"id": "eudat"}])
    assert empty["lists"]["records_per_node"] == []
    assert empty["totals"]["records"] is None and empty["lists"]["records_missing"] == []


REVIEW = {"eudat-rpc": {"catalogue": "eudat-rpc", "status": "pass", "date": "2026-12-17",
                        "note": "baseURL is fine"},
          "dto-svc": {"catalogue": "dto-svc", "status": "pass", "date": "2026-12-17",
                      "note": "not applied: a check failed"},
          "dto-rpc": {"catalogue": "dto-rpc", "status": "pass", "date": "2026-12-17",
                      "note": "not applied: no answer"}}


def test_maintainer_determination_only_over_observations():
    s = catalogues.summarise(RESULTS, NODES, reviews=REVIEW)
    cats = {c["id"]: c for n in s["nodes"].values() for c in n["catalogues"]}
    e = cats["eudat-rpc"]
    assert e["status"] == "pass" and e["reasons"][0].startswith("Observation:")
    assert e["review"] == {"date": "2026-12-17", "note": "baseURL is fine",
                           "automated_status": "warn"}
    assert s["nodes"]["eudat"]["status"] == "pass"
    assert cats["dto-svc"]["status"] == "warn" and "review" not in cats["dto-svc"]
    assert cats["dto-rpc"]["status"] == "fail" and "review" not in cats["dto-rpc"]


def test_catalogue_reviews_config():
    r = config.load_catalogue_reviews(ROOT / "config/catalogue_reviews.yaml")
    assert r["eudat-b2find-oai"]["status"] == "pass" and r["eudat-b2find-oai"]["date"] == "2026-12-17"
    assert config.load_catalogue_reviews(ROOT / "config/absent.yaml") == {}


def test_records_per_node_add_up_to_the_total_once_shared_providers_are_taken_off():
    from federation_dashboard.catalogues import RPC, _records_per_node, _total_records
    cats = [{"name": n, "node": node, "type": RPC} for n, node in
            (("A", "n1"), ("A2", "n1"), ("B", "n2"), ("C", "n3"), ("D", "n4"))]
    cats.append({"name": "S", "node": "n5", "type": "service-catalogue"})
    reps = [
        {"name": "P", "records": 100, "found_by": [{"catalogue": "A", "records": 90}, {"catalogue": "B", "records": 100}]},
        {"name": "Q", "records": 5, "found_by": [{"catalogue": "A", "records": 5}, {"catalogue": "A2", "records": 5}]},
        {"name": "R", "records": 1, "found_by": [{"catalogue": "C", "records": 1}]},
        {"name": "X", "records": None, "found_by": [{"catalogue": "D"}]},
    ]
    out = _records_per_node(reps, cats)
    assert [(r["node"], r["records"]) for r in out["records_per_node"]] == [("n2", 100), ("n1", 95), ("n3", 1), ("n4", None)]
    assert out["records_per_node"][1]["catalogues"] == ["A", "A2"]
    assert out["records_shared"] == [{"name": "P", "nodes": ["n1", "n2"], "records": 90}]
    assert sum(r["records"] or 0 for r in out["records_per_node"]) - 90 == _total_records(reps)
