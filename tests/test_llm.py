"""LLM 클라이언트 테스트 (Ollama 없이 동작)."""
import json

import src.llm as llm


def test_render_prompt_fills_placeholders():
    text = llm.render_prompt("gen_v2", problem="P", input_format="F", example="1", code="print(1)", feedback="")
    assert "{{" not in text
    assert "print(1)" in text


class _FakeResp:
    def __init__(self, payload):
        self._p = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._p


def test_generate_json_parses_and_logs(monkeypatch, tmp_path):
    monkeypatch.setattr(llm, "LOG_PATH", str(tmp_path / "calls.jsonl"))
    monkeypatch.setattr(llm.requests, "post",
                        lambda *a, **k: _FakeResp({"response": '{"inputs": ["1\\n5\\n"]}', "eval_count": 10}))
    r = llm.generate_json("prompt", model="fake", prompt_version="t")
    assert r.ok and r.data["inputs"] == ["1\n5\n"]
    line = json.loads((tmp_path / "calls.jsonl").read_text(encoding="utf-8").strip())
    assert line["parsed"] is True and line["model"] == "fake"


def test_generate_json_bad_json_does_not_crash(monkeypatch, tmp_path):
    monkeypatch.setattr(llm, "LOG_PATH", str(tmp_path / "calls.jsonl"))
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: _FakeResp({"response": "not json"}))
    r = llm.generate_json("prompt", model="fake")
    assert not r.ok and r.data is None and r.raw == "not json"


def test_generate_json_connection_error_raises(monkeypatch, tmp_path):
    """서버가 꺼져 있으면 '파싱 실패'로 조용히 넘어가지 않고 예외로 멈춰야 한다."""
    import pytest
    monkeypatch.setattr(llm, "LOG_PATH", str(tmp_path / "calls.jsonl"))

    def boom(*a, **k):
        raise llm.requests.ConnectionError("no server")

    monkeypatch.setattr(llm.requests, "post", boom)
    with pytest.raises(llm.LLMUnavailable):
        llm.generate_json("prompt", model="fake")
