import pytest

from federation_dashboard import build, history


@pytest.fixture(autouse=True)
def no_network_compliance(monkeypatch):
    """Tests never read the live eosc-basic-compliance results.

    A build without an explicit compliance location is built without them.
    """
    real = build._compliance
    monkeypatch.setattr(build, "_compliance",
                        lambda cfg, location, nodes, out, expect=None:
                        real(cfg, location, nodes, out, expect) if location else None)


@pytest.fixture(autouse=True)
def no_network_history(monkeypatch, tmp_path):
    """Tests never read the published history (a URL reads as no history yet)
    nor the repository's history seed."""
    monkeypatch.setattr(build, "HISTORY_SEED", tmp_path / "no-history-seed.json")
    real = history.load
    monkeypatch.setattr(history, "load",
                        lambda location: None if not location or location.startswith("http") else real(location))
