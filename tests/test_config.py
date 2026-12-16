from pathlib import Path

import pytest

from federation_dashboard import config

ROOT = Path(__file__).resolve().parents[1]


def test_nodes_yaml_is_valid():
    nodes = config.load_nodes(ROOT / "config/nodes.yaml")
    assert len(nodes) == 28
    fams = [n["family"] for n in nodes]
    assert (fams.count("infra"), fams.count("einfra"), fams.count("thematic"), fams.count("national")) == (1, 4, 9, 14)


def _write(tmp_path, body):
    p = tmp_path / "nodes.yaml"
    p.write_text(body)
    return p


NODE = "{id: %s, name: N, label: N, short: N, family: %s, eosc_page: '', landing_page: ''}"


def test_unknown_family_rejected(tmp_path):
    with pytest.raises(ValueError, match="unknown family"):
        config.load_nodes(_write(tmp_path, "nodes:\n  - " + NODE % ("a", "galactic")))


def test_duplicate_id_rejected(tmp_path):
    with pytest.raises(ValueError, match="duplicate"):
        config.load_nodes(_write(tmp_path, "nodes:\n  - " + NODE % ("a", "national") + "\n  - " + NODE % ("a", "national")))


def test_missing_field_rejected(tmp_path):
    with pytest.raises(ValueError, match="missing"):
        config.load_nodes(_write(tmp_path, "nodes:\n  - {id: a, name: N}"))
