"""LLM 생성기 테스트 (가짜 LLM, Ollama 없이 동작)."""
import os

import src.gen_llm as gl
from src.llm import LLMResponse
from src.pipeline import find_counterexample
from src.problem import load_problem


def _fake(responses):
    """호출마다 responses의 다음 값을 돌려주는 가짜 generate_json. 받은 프롬프트를 기록한다."""
    calls = []

    def fake(prompt, **kw):
        calls.append(prompt)
        data = responses[min(len(calls) - 1, len(responses) - 1)]
        if data is None:
            return LLMResponse(ok=False, data=None, raw="garbage", elapsed=0.01, eval_count=0)
        return LLMResponse(ok=True, data=data, raw=str(data), elapsed=0.01, eval_count=10)
    return fake, calls


def test_normalize_candidate():
    assert gl.normalize_candidate("2\n-1 -2") == "2\n-1 -2\n"
    assert gl.normalize_candidate(["2", "-1 -2"]) == "2\n-1 -2\n"
    assert gl.normalize_candidate("") is None
    assert gl.normalize_candidate({"a": 1}) is None


def test_llm_finds_counterexample_and_counts(monkeypatch):
    p = load_problem("P00")
    fake, calls = _fake([{"inputs": ["0\n5", "2\n-3 -5"]}])   # 첫 후보는 무효(n=0), 둘째가 반례
    monkeypatch.setattr(gl.llm, "generate_json", fake)
    rec = find_counterexample(p, os.path.join(p.bugs_dir, "repro_01.py"), method="llm", budget=10)
    assert rec["found"] and rec["hit_source"] == "llm"
    assert rec["invalid"] == 1 and rec["llm_calls"] == 1 and rec["llm_candidates"] == 2


def test_parse_failure_is_counted_and_retried(monkeypatch):
    p = load_problem("P00")
    fake, calls = _fake([None, None, None, None, None, None])
    monkeypatch.setattr(gl.llm, "generate_json", fake)
    rec = find_counterexample(p, os.path.join(p.bugs_dir, "repro_01.py"), method="llm", budget=10)
    assert not rec["found"]
    assert rec["parse_fail"] == 6 and rec["llm_calls"] == 6    # 3라운드 × (시도 + 재시도 1회)


def test_feedback_reaches_next_round_and_budget_respected(monkeypatch):
    p = load_problem("P00")
    fake, calls = _fake([{"inputs": ["1\n5", "2\n3 4", "3\n1 2 3"]}, {"inputs": ["1\n7"]}, {"inputs": ["1\n9"]}])
    monkeypatch.setattr(gl.llm, "generate_json", fake)
    rec = find_counterexample(p, os.path.join(p.bugs_dir, "repro_01.py"), method="llm", budget=4)
    assert rec["execs"] + rec["invalid"] <= 4
    assert len(calls) >= 2 and "Previous attempts" in calls[1] and repr("1\n5\n") in calls[1]


def test_hybrid_falls_back_to_edge_and_random(monkeypatch):
    p = load_problem("P00")
    fake, _ = _fake([{"inputs": ["1\n5"]}])          # LLM 후보는 반례가 아님
    monkeypatch.setattr(gl.llm, "generate_json", fake)
    rec = find_counterexample(p, os.path.join(p.bugs_dir, "repro_01.py"), method="hybrid", budget=40)
    assert rec["found"] and rec["hit_source"] in ("edge", "random")
