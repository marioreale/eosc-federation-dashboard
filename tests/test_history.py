import json
from pathlib import Path

import httpx
import pytest

from federation_dashboard import history
from federation_dashboard.build import build
from federation_dashboard.history import load as real_load  # before conftest stubs history.load

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/results.json"


def run(generated: str, **status) -> dict:
    return {"generated": generated, "commit": "abc", "status": status}


def test_a_run_is_added_once_and_old_runs_drop_out():
    h = history.update(None, run("2026-11-01T00:00:00Z", a="pass"))
    h = history.update(h, run("2026-12-01T00:00:00Z", a="fail"))
    h = history.update(h, run("2026-12-01T00:00:00Z", a="fail"))  # the same run, built again
    h = history.update(h, run("2026-12-10T00:00:00Z", a="pass"), days=30)
    assert [r["generated"] for r in h["runs"]] == ["2026-12-01T00:00:00Z", "2026-12-10T00:00:00Z"]


def test_stats_count_runs_with_an_answer_as_up():
    h = history.update(None, run("2026-12-01T00:00:00Z", a="pass", b="fail"))
    h = history.update(h, run("2026-12-02T00:00:00Z", a="warn", b="pass"))
    h = history.update(h, run("2026-12-03T00:00:00Z", a="fail"))
    a, b = history.stats(h, "a"), history.stats(h, "b")
    assert (a["runs"], a["up"], a["pct"], a["last_down"]) == (3, 2, 66.6, "2026-12-03T00:00:00Z")
    assert (b["runs"], b["up"], b["pct"]) == (2, 1, 50.0)
    assert [x["status"] for x in a["recent"]] == ["pass", "warn", "fail"]
    assert history.stats(h, "never")["pct"] is None


def test_no_published_history_starts_a_new_one(monkeypatch):
    def not_found(location):
        req = httpx.Request("GET", location)
        raise httpx.HTTPStatusError("404", request=req, response=httpx.Response(404, request=req))
    monkeypatch.setattr(history.sources, "read", not_found)
    assert real_load("https://example.org/history.json") is None


def test_any_other_error_stops_the_build(monkeypatch):
    def boom(location):
        req = httpx.Request("GET", location)
        raise httpx.HTTPStatusError("503", request=req, response=httpx.Response(503, request=req))
    monkeypatch.setattr(history.sources, "read", boom)
    with pytest.raises(httpx.HTTPStatusError):
        real_load("https://example.org/history.json")


def test_build_publishes_the_history_and_reads_it_back(tmp_path):
    out = build(str(FIXTURE), tmp_path / "one")
    h1 = json.loads((out / "data/history.json").read_text())
    assert len(h1["runs"]) == 1
    # A later run of the suite, built on top of the published history.
    later = json.loads(FIXTURE.read_text())
    later["generated"] = "2099-01-01T00:00:00Z"
    later["catalogues"][0]["probe"] = {"outcome": "timeout", "summary": "No answer within 20 s"}
    f = tmp_path / "later.json"
    f.write_text(json.dumps(later))
    out2 = build(str(f), tmp_path / "two", history_location=str(out / "data/history.json"))
    data = json.loads((out2 / "data/dashboard.json").read_text())
    first = later["catalogues"][0]["id"]
    cards = {c["id"]: c for n in data["nodes"] for c in n["catalogues"]["catalogues"]}
    # The fixture run is far older than 30 days before 2099: only the new run is kept.
    assert cards[first]["history"]["runs"] == 1
    assert cards[first]["history"]["last_down"] == "2099-01-01T00:00:00Z"
    assert data["suites"]["catalogues"]["history"]["runs"] == 1



def test_two_runs_within_the_window_are_both_counted(tmp_path):
    out = build(str(FIXTURE), tmp_path / "one")
    later = json.loads(FIXTURE.read_text())
    t = history._t(later["generated"])
    later["generated"] = (t + history.dt.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    later["catalogues"][0]["probe"] = {"outcome": "timeout", "summary": "No answer within 20 s"}
    f = tmp_path / "later.json"
    f.write_text(json.dumps(later))
    out2 = build(str(f), tmp_path / "two", history_location=str(out / "data/history.json"))
    data = json.loads((out2 / "data/dashboard.json").read_text())
    h = {c["id"]: c["history"] for n in data["nodes"] for c in n["catalogues"]["catalogues"]}
    first = later["catalogues"][0]["id"]
    assert h[first]["runs"] == 2 and h[first]["up"] == 1 and h[first]["pct"] == 50.0
    others = [v for k, v in h.items() if k != first]
    assert all(v["runs"] == 2 for v in others)


def test_a_seed_adds_only_the_runs_not_yet_published():
    published = history.update(None, run("2026-12-10T00:00:00Z", a="pass"))
    seed = {"runs": [run("2026-12-01T00:00:00Z", a="fail"), run("2026-12-10T00:00:00Z", a="fail")]}
    h = history.update(history.merge(published, seed), run("2026-12-11T00:00:00Z", a="pass"))
    assert [(r["generated"], r["status"]["a"]) for r in h["runs"]] == [
        ("2026-12-01T00:00:00Z", "fail"), ("2026-12-10T00:00:00Z", "pass"), ("2026-12-11T00:00:00Z", "pass")]
    assert history.merge(published, None) is published


def test_the_build_adds_the_repository_seed(tmp_path, monkeypatch):
    from federation_dashboard import build as build_module
    s = tmp_path / "seed.json"
    later = json.loads(FIXTURE.read_text())
    t = history._t(later["generated"])
    old = (t - history.dt.timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    s.write_text(json.dumps({"runs": [run(old, **{later["catalogues"][0]["id"]: "fail"})]}))
    monkeypatch.setattr(build_module, "HISTORY_SEED", s)
    out = build(str(FIXTURE), tmp_path / "dist")
    h = json.loads((out / "data/history.json").read_text())
    assert [r["generated"] for r in h["runs"]][0] == old and len(h["runs"]) == 2


def test_the_seed_script_rebuilds_runs_from_results(tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("history_seed", ROOT / "scripts/history_seed.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    s = mod.seed([FIXTURE, FIXTURE])
    generated = json.loads(FIXTURE.read_text())["generated"]
    assert len(s["runs"]) == 1 and s["runs"][0]["generated"] == generated
    assert mod.seed([FIXTURE], exclude=(generated,))["runs"] == []


def test_a_catalogue_that_answers_a_retest_keeps_its_failure_in_the_history(tmp_path):
    results = json.loads(FIXTURE.read_text())
    first, at = results["catalogues"][0], "2099-01-01T09:00:00Z"
    results["generated"] = "2099-01-01T07:00:00Z"
    first["probe"] = {**(first["probe"] or {}), "outcome": "pass", "summary": "Answered"}
    first["retest"] = {"at": at, "run_url": "", "full_run": {"outcome": "timeout", "summary": "No answer within 20 s"}}
    f = tmp_path / "retested.json"
    f.write_text(json.dumps(results))
    out = build(str(f), tmp_path / "out")
    data = json.loads((out / "data/dashboard.json").read_text())
    cards = {c["id"]: c for n in data["nodes"] for c in n["catalogues"]["catalogues"]}
    h = cards[first["id"]]["history"]
    assert cards[first["id"]]["status"] != "fail" and cards[first["id"]]["retest"]["at"] == at
    assert (h["runs"], h["up"], h["last_down"]) == (2, 1, "2099-01-01T07:00:00Z")
    assert all(c["history"]["runs"] == 1 for i, c in cards.items() if i != first["id"])
