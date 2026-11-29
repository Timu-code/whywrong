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


def test_generate_json_missing_model_raises(monkeypatch, tmp_path):
    # Ollama에 없는 모델(404)은 파싱 실패로 넘기지 않고 멈춘다 (실험 결과가 조용히 오염되지 않게)
    import pytest
    monkeypatch.setattr(llm, "LOG_PATH", str(tmp_path / "calls.jsonl"))

    class _NotFound(_FakeResp):
        status_code = 404
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: _NotFound({"error": "model 'x' not found"}))
    with pytest.raises(llm.LLMUnavailable, match="ollama pull nope:1b"):
        llm.generate_json("prompt", model="nope:1b")


def test_installed_models_skips_embedding_models(monkeypatch):
    # 임베딩 전용 모델은 글을 쓰지 못하므로 선택지에서 뺀다 (이름에 embed가 없어도 BERT 계열이면)
    tags = {"models": [
        {"name": "qwen2.5-coder:3b", "details": {"family": "qwen2", "families": ["qwen2"]}},
        {"name": "nomic-embed-text:latest", "details": {"family": "nomic-bert", "families": ["nomic-bert"]}},
        {"name": "all-minilm:latest", "details": {"family": "bert", "families": ["bert"]}},
        {"name": "llama3.2:1b", "details": {"family": "llama", "families": None}},
        {"name": "codellama:13b", "details": {"family": "llama"}},
        {"name": "codellama:7b", "details": {"family": "llama"}},
    ]}
    monkeypatch.setattr(llm.requests, "get", lambda *a, **k: _FakeResp(tags))
    assert llm.installed_models() == ["codellama:7b", "codellama:13b", "llama3.2:1b", "qwen2.5-coder:3b"]   # 숫자는 값으로 정렬
