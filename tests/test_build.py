import json
from pathlib import Path

from federation_dashboard.build import build

ROOT = Path(__file__).resolve().parents[1]


def test_build_writes_site_and_standalone(tmp_path):
    out = build(str(ROOT / "tests/fixtures/results.json"), tmp_path / "dist",
                compliance_location=str(ROOT / "tests/fixtures/compliance-results.json"))
    data = json.loads((out / "data/dashboard.json").read_text())
    assert len(data["nodes"]) == 28
    assert data["suites"]["catalogues"]["source"]["sha256"]
    assert (out / "index.html").exists() and (out / "app.js").exists()
    assert (out / "data/sources/catalogues-results.json").exists()
    html = (out / "dashboard-standalone.html").read_text()
    assert "window.DASHBOARD_DATA=" in html
    assert 'href="style.css' not in html and 'src="app.js' not in html
    assert "data:image/png;base64," in html


def test_short_logos_for_the_node_boxes(tmp_path):
    """Every Node has its logo without "EOSC Node |" (web/logos-short), with its
    size, and the standalone page inlines it."""
    out = build(str(ROOT / "tests/fixtures/results.json"), tmp_path / "dist",
                compliance_location=str(ROOT / "tests/fixtures/compliance-results.json"))
    data = json.loads((out / "data/dashboard.json").read_text())
    for n in data["nodes"]:
        s = n["logo_short"]
        assert s["src"] == f"logos-short/{n['id']}.png"
        assert (out / s["src"]).exists() and s["w"] > s["h"] > 0
    html = (out / "dashboard-standalone.html").read_text()
    assert '"logos-short/egi.png": "data:image/png;base64,' in html
