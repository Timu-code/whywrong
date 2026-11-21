import os

from src.pipeline import find_counterexample
from src.problem import load_problem


def test_correct_code_has_no_counterexample():
    # 거짓 양성 0: 정답 코드 vs 정답 코드
    p = load_problem("P00")
    for method in ("random", "edge"):
        rec = find_counterexample(p, p.solution, method=method, budget=30, seed=0)
        assert rec["found"] is False, rec


def test_known_bugs_are_found():
    p = load_problem("P00")
    for bug in ("repro_01.py", "repro_02.py"):
        rec = find_counterexample(p, os.path.join(p.bugs_dir, bug), method="edge", budget=60, seed=0)
        assert rec["found"], bug
        assert rec["fail_status"] == "WA"
        assert rec["expected"].strip() != rec["actual"].strip()


def test_record_keys():
    p = load_problem("P00")
    rec = find_counterexample(p, os.path.join(p.bugs_dir, "repro_01.py"), budget=50)
    for k in ("problem", "bug", "method", "seed", "found", "first_hit_exec", "execs",
              "invalid", "elapsed", "cex_size_raw", "fail_status", "llm_calls", "parse_fail"):
        assert k in rec


def test_tle_is_rechecked_before_reporting(monkeypatch):
    """첫 실행이 TLE여도 재확인에서 정상이면 반례로 보고하지 않는다 (CPU 부하로 인한 거짓 양성 방지)."""
    import src.judge as jd
    import src.pipeline as pl
    from src.runner import Result

    p = load_problem("P00")
    real_run = jd.run
    calls = {"n": 0}

    def flaky_run(code_path, inp, time_limit=2.0):
        calls["n"] += 1
        if calls["n"] == 1:
            return Result("TLE", "", "", time_limit)
        return real_run(code_path, inp, time_limit)

    monkeypatch.setattr(jd, "run", flaky_run)
    rec = pl.find_counterexample(p, p.solution, method="random", budget=5, seed=0)
    assert rec["found"] is False
    assert rec.get("tle_rechecks") == 1


def test_minimize_shrinks_counterexample():
    p = load_problem("P01")
    rec = find_counterexample(p, os.path.join(p.bugs_dir, "repro_01.py"), method="random", budget=100,
                              seed=0, do_minimize=True)
    assert rec["found"]
    assert rec["cex_size_min"] <= rec["cex_size_raw"]
    from src.judge import judge
    assert judge(p, os.path.join(p.bugs_dir, "repro_01.py"), rec["cex_input"]).fail   # 최소 반례도 여전히 틀림
