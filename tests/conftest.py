import pytest

from federation_dashboard import build


@pytest.fixture(autouse=True)
def no_network_compliance(monkeypatch):
    """Tests never read the live eosc-basic-compliance results.

    A build without an explicit compliance location is built without them.
    """
    real = build._compliance
    monkeypatch.setattr(build, "_compliance",
                        lambda cfg, location, nodes, out, expect=None:
                        real(cfg, location, nodes, out, expect) if location else None)
