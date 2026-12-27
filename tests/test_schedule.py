import datetime as dt
import json

from federation_dashboard import schedule

NOW = dt.datetime(2026, 12, 18, 12, 0, tzinfo=dt.timezone.utc)


def dashboard(cat_age_h, comp_age_h, catalogue="pass", comp_tally=None, comp_error=""):
    t = lambda h: (NOW - dt.timedelta(hours=h)).isoformat()
    return {
        "nodes": [{"id": "egi", "name": "EGI",
                   "catalogues": {"catalogues": [{"id": "c1", "name": "Catalogue", "status": catalogue}]},
                   "compliance": {"tally": comp_tally or {"PASS": 6, "FAIL": 2, "FIREWALL": 0, "ERROR": 0},
                                  "error": comp_error}}],
        "suites": {"catalogues": {"run": {"generated": t(cat_age_h)}},
                   "compliance": {"run": {"generated": t(comp_age_h)}}},
    }


def test_compliance_fail_and_firewall_are_not_failures_but_errors_are():
    assert schedule.failures(dashboard(1, 1, comp_tally={"FAIL": 3, "FIREWALL": 10})) == []
    assert schedule.failures(dashboard(1, 1, comp_tally={"ERROR": 2})) == ["EGI: landing page ERROR (2 point(s))"]
    assert schedule.failures(dashboard(1, 1, comp_error="timeout")) == ["EGI: landing page ERROR"]
    assert schedule.failures(dashboard(1, 1, catalogue="fail")) == ["EGI: catalogue Catalogue FAIL"]


def test_a_failure_reruns_both_suites_about_one_hour_later():
    assert schedule.decide(dashboard(0.75, 0.6, catalogue="fail"), NOW)[0] is True
    # A run that ended a few minutes ago: wait for the next hour.
    assert schedule.decide(dashboard(0.75, 0.2, catalogue="fail"), NOW)[0] is False


def test_without_failures_the_suites_run_once_every_24_hours():
    assert schedule.decide(dashboard(5, 3), NOW)[0] is False
    assert schedule.decide(dashboard(23.5, 3), NOW)[0] is True


def test_unknown_run_time_runs_the_suites():
    d = dashboard(1, 1)
    del d["suites"]["compliance"]
    assert schedule.decide(d, NOW)[0] is True


def test_child_pipeline_triggers_both_suites_or_nothing():
    jobs = json.loads(schedule.child_pipeline(True, "why").split("\n", 1)[1])
    assert jobs["run-eosc-basic-compliance"]["trigger"]["project"] == "EOSC-A/eosc-basic-compliance"
    assert jobs["run-eosc-basic-compliance"]["variables"]["RUN_COMPLIANCE"] == "true"
    assert jobs["run-eosc-catalogues-test"]["trigger"] == {"project": "EOSC-A/eosc-catalogues-test", "branch": "main"}
    assert list(json.loads(schedule.child_pipeline(False, "why").split("\n", 1)[1])) == ["nothing-to-do"]


def test_a_scheduler_pipeline_that_waited_for_the_runner_does_nothing():
    d = dashboard(2, 2, catalogue="fail")
    assert schedule.decide(d, NOW, created=NOW - dt.timedelta(minutes=5))[0] is True
    assert schedule.decide(d, NOW, created=(NOW - dt.timedelta(hours=3)).isoformat())[0] is False


def test_cronman_runs_both_suites_catalogues_first():
    d = dashboard(2, 2)  # no failure, results 2 h old: the hourly scheduler waits
    assert schedule.decide(d, NOW)[0] is False
    run, why = schedule.decide(d, NOW, force=True)
    assert run is True and "CRONMAN" in why
    jobs = json.loads(schedule.child_pipeline(True, why, ordered=True).split("\n", 1)[1])
    assert jobs["stages"] == ["first", "second"]
    cat, comp = jobs["run-eosc-catalogues-test"], jobs["run-eosc-basic-compliance"]
    assert cat["stage"] == "first" and cat["trigger"]["strategy"] == "depend"
    assert comp["stage"] == "second" and comp["when"] == "always"
    assert comp["variables"] == {"RUN_COMPLIANCE": "true", "DEPTH": "2"}


def test_cronman_pipeline_that_waited_for_the_runner_does_nothing():
    d = dashboard(2, 2)
    assert schedule.decide(d, NOW, created=NOW - dt.timedelta(hours=3), force=True)[0] is False


def test_retests_are_expected_once_for_each_new_run_with_a_failed_catalogue():
    def shown(status, run):
        return {"nodes": [{"catalogues": {"catalogues": [{"status": status}]}}],
                "suites": {"catalogues": {"run": {"generated": run}}}}
    old, new = "2026-12-26T07:00:00Z", "2026-12-27T07:00:00Z"
    assert schedule.retests_expected(shown("fail", new), shown("pass", old))
    assert schedule.retests_expected(shown("fail", new), {})
    assert not schedule.retests_expected(shown("fail", new), shown("fail", new))
    assert not schedule.retests_expected(shown("pass", new), shown("fail", old))
