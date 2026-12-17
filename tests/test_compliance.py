import json
from pathlib import Path

from federation_dashboard import compliance, config
from federation_dashboard.build import build

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/compliance-results.json"


def _summary():
    nodes = config.load_nodes(ROOT / "config/nodes.yaml")
    return compliance.summarise(json.loads(FIXTURE.read_text()), nodes)


def test_nodes_join_on_their_id_and_others_are_none():
    s = _summary()
    assert s["nodes"]["eosc-ch"]["url"] == "https://eosc.ch/"
    assert s["nodes"]["eu-node"] is None  # not checked by eosc-basic-compliance
    assert s["unmatched_nodes"] == []


def test_every_point_is_kept_with_its_verdict_and_the_tally_adds_up():
    ch = _summary()["nodes"]["eosc-ch"]
    assert [p["point_id"] for p in ch["points"]] == ["1", "1R", "2", "3", "4", "5a", "5b", "5c", "6", "7"]
    assert sum(ch["tally"].values()) == 10
    assert next(p for p in ch["points"] if p["point_id"] == "4")["verdict"] == "FAIL"


def test_a_node_behind_a_bot_challenge_is_all_firewall():
    assert _summary()["nodes"]["geant"]["tally"]["FIREWALL"] == 10


def test_run_metadata():
    run = _summary()["run"]
    assert run["run_id"] and run["checklist_version"] == "3.2" and run["depth"] == 2


def test_build_carries_compliance_and_still_builds_without_it(tmp_path):
    cat = str(ROOT / "tests/fixtures/results.json")
    data = json.loads((build(cat, tmp_path / "a", compliance_location=str(FIXTURE)) / "data/dashboard.json").read_text())
    assert data["suites"]["compliance"]["run"]["run_id"]
    assert next(n for n in data["nodes"] if n["id"] == "eosc-ch")["compliance"]["tally"]["FAIL"] == 1
    data = json.loads((build(cat, tmp_path / "b", compliance_location=str(tmp_path / "missing.json")) / "data/dashboard.json").read_text())
    assert "compliance" not in data["suites"] and all(n["compliance"] is None for n in data["nodes"])


def test_a_maintainer_determination_is_carried_with_the_automated_verdict():
    data = json.loads(FIXTURE.read_text())
    ch = next(n for n in data["nodes"] if n["id"] == "eosc-ch")
    cell = next(r for r in ch["results"] if r["point_id"] == "4")
    cell.update(verdict="PASS", automated_verdict="FAIL", review={
        "date": "2026-12-17", "reviewer": "A Person", "note": "Linked elsewhere.",
        "evidence": ["the page", "the link"]})
    s = compliance.summarise(data, config.load_nodes(ROOT / "config/nodes.yaml"))
    p = next(p for p in s["nodes"]["eosc-ch"]["points"] if p["point_id"] == "4")
    assert p["verdict"] == "PASS" and p["automated_verdict"] == "FAIL"
    # A name in the suite's data (older format) is never carried over.
    assert p["review"] == {"date": "2026-12-17",
                           "note": "Linked elsewhere.", "evidence": ["the page", "the link"]}
    other = next(p for p in s["nodes"]["eosc-ch"]["points"] if p["point_id"] == "1")
    assert "review" not in other and "automated_verdict" not in other
