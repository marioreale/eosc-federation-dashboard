import json
from pathlib import Path

import pytest

from federation_dashboard import sources
from federation_dashboard.build import build

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/results.json"


def test_a_build_started_by_the_suite_waits_for_that_commit(tmp_path, monkeypatch):
    # The first two reads still hold the previous run; the third holds the expected one.
    new = FIXTURE.read_bytes()
    old = json.dumps(dict(json.loads(new), commit="1111111aaaa")).encode()
    reads = iter([old, old, new])
    monkeypatch.setattr(sources, "read", lambda location: next(reads))
    monkeypatch.setattr(sources.time, "sleep", lambda s: None)
    out = build("https://example.org/results.json", tmp_path / "dist", expect_commit="059f9c4")
    data = json.loads((out / "data/dashboard.json").read_text())
    assert data["suites"]["catalogues"]["run"]["commit"].startswith("059f9c4")
    with pytest.raises(StopIteration):
        next(reads)


def test_a_build_gives_up_on_results_that_stay_stale(tmp_path, monkeypatch):
    monkeypatch.setattr(sources.time, "sleep", lambda s: None)
    with pytest.raises(sources.StaleResults, match="not abcdef0"):
        build(str(FIXTURE), tmp_path / "dist", expect_commit="abcdef0", wait=0)


def test_check_rebuilds_only_when_the_results_changed(tmp_path):
    out = build(str(FIXTURE), tmp_path / "dist")
    published = str(out / "data/dashboard.json")
    assert sources.needs_rebuild(str(FIXTURE), published)[0] is False
    changed = tmp_path / "changed.json"
    changed.write_text(json.dumps(dict(json.loads(FIXTURE.read_text()), generated="2026-12-18T05:00:00Z")))
    assert sources.needs_rebuild(str(changed), published)[0] is True
    assert sources.needs_rebuild(str(FIXTURE), str(tmp_path / "missing.json"))[0] is True
