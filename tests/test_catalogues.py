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
