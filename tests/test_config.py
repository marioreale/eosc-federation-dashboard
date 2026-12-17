from pathlib import Path

import pytest

from federation_dashboard import config

ROOT = Path(__file__).resolve().parents[1]


def test_nodes_yaml_is_valid():
    nodes = config.load_nodes(ROOT / "config/nodes.yaml")
    assert len(nodes) == 28
    fams = [n["family"] for n in nodes]
    assert (fams.count("infra"), fams.count("einfra"), fams.count("thematic"), fams.count("national")) == (1, 4, 9, 14)
    states = [n["production_status"] for n in nodes]
    assert (states.count("production"), states.count("acceptance")) == (15, 13)


def _write(tmp_path, body):
    p = tmp_path / "nodes.yaml"
    p.write_text(body)
    return p


NODE = "{id: %s, name: N, label: N, map_name: N, family: %s, eosc_page: '', landing_page: ''}"


def test_unknown_family_rejected(tmp_path):
    with pytest.raises(ValueError, match="unknown family"):
        config.load_nodes(_write(tmp_path, "nodes:\n  - " + NODE % ("a", "galactic")))


def test_duplicate_id_rejected(tmp_path):
    with pytest.raises(ValueError, match="duplicate"):
        config.load_nodes(_write(tmp_path, "nodes:\n  - " + NODE % ("a", "national") + "\n  - " + NODE % ("a", "national")))


def test_missing_field_rejected(tmp_path):
    with pytest.raises(ValueError, match="missing"):
        config.load_nodes(_write(tmp_path, "nodes:\n  - {id: a, name: N}"))


def test_untested_catalogues_yaml_is_valid():
    nodes = config.load_nodes(ROOT / "config/nodes.yaml")
    items = config.load_untested(ROOT / "config/untested_catalogues.yaml", nodes)
    assert {(c["node"], c["name"]) for c in items} == {("eosc-fi", "Metax"), ("eosc-pl", "ODIS")}


def test_untested_unknown_node_rejected(tmp_path):
    nodes = config.load_nodes(ROOT / "config/nodes.yaml")
    p = tmp_path / "u.yaml"
    p.write_text("catalogues:\n  - {node: eosc-atlantis, name: X, type: service-catalogue, endpoint: https://x, reason: r}\n")
    with pytest.raises(ValueError, match="unknown node"):
        config.load_untested(p, nodes)


def test_untested_file_is_optional(tmp_path):
    assert config.load_untested(tmp_path / "absent.yaml", []) == []


def test_unknown_production_status_rejected(tmp_path):
    body = NODE.replace("family: %s,", "family: %s, production_status: pilot,") % ("a", "national")
    with pytest.raises(ValueError, match="production_status"):
        config.load_nodes(_write(tmp_path, "nodes:\n  - " + body))
