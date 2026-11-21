"""원인 진단 테스트 (가짜 LLM)."""
import src.diagnose as dg
from src.llm import LLMResponse
from src.problem import load_problem


def test_rules():
    assert dg.rule_type("TLE", "", "") == "TLE"
    assert dg.rule_type("RE", "", "Traceback ... IndexError: list index out of range") == "RTE"
    assert dg.rule_type("WA", "1\n2\n3\n", "1 2 3\n") == "IO"
    assert dg.rule_type("WA", "5\n", "0\n") is None


def test_rule_wins_and_llm_text_kept(monkeypatch):
    p = load_problem("P00")
    monkeypatch.setattr(dg.llm, "generate_json", lambda *a, **k: LLMResponse(
        True, {"type": "LOGIC", "line": "7행", "explanation": "설명", "fix_hint": "힌트"}, "", 0.1, 5))
    d = dg.diagnose(p, "print(1)", "1\n5\n", "5\n", "Traceback\nIndexError", "RE")
    assert d["type"] == "RTE" and d["llm_type"] == "LOGIC" and d["line"] == 7
    assert d["explanation"] == "설명" and d["fix_hint"] == "힌트"


def test_llm_type_used_when_no_rule(monkeypatch):
    p = load_problem("P00")
    monkeypatch.setattr(dg.llm, "generate_json", lambda *a, **k: LLMResponse(
        True, {"type": "init", "line": 6, "explanation": "e", "fix_hint": "f"}, "", 0.1, 5))
    d = dg.diagnose(p, "x", "2\n-1 -2\n", "-1\n", "0\n", "WA")
    assert d["type"] == "INIT" and d["rule_type"] is None


def test_bad_llm_response_is_safe(monkeypatch):
    p = load_problem("P00")
    monkeypatch.setattr(dg.llm, "generate_json", lambda *a, **k: LLMResponse(False, None, "x", 0.1, 0))
    d = dg.diagnose(p, "x", "1\n", "1\n", "2\n", "WA")
    assert d["type"] is None and d["explanation"] == ""


def test_placeholder_answer_is_retried_then_dropped(monkeypatch):
    """작은 모델이 형식 예시의 "..."를 그대로 베끼면 다시 요청하고, 그래도 같으면 빈 설명으로 둔다."""
    p = load_problem("P00")
    calls = []

    def fake(*a, **k):
        calls.append(1)
        return LLMResponse(True, {"type": "INIT", "line": 6, "explanation": "...", "fix_hint": "..."}, "", 0.1, 5)
    monkeypatch.setattr(dg.llm, "generate_json", fake)
    d = dg.diagnose(p, "x", "2\n-1 -2\n", "-1\n", "0\n", "WA")
    assert len(calls) == 2
    assert d["explanation"] == "" and d["fix_hint"] == "" and d["type"] == "INIT"
