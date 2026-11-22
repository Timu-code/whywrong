"""실험 ④ 스크립트 테스트 (가짜 LLM, repro 버그 일부)."""
import json

import src.diagnose as dg
from eval import diag_eval
from src.llm import LLMResponse


def test_diag_eval_runs_and_scores(monkeypatch, tmp_path):
    monkeypatch.setattr(dg.llm, "generate_json", lambda *a, **k: LLMResponse(
        True, {"type": "INIT", "line": 6, "explanation": "설명입니다", "fix_hint": "힌트입니다"}, "", 0.01, 5))
    picked = [b for b in diag_eval.bugs({"repro"}) if b[0].id == "P01"][:2]
    monkeypatch.setattr(diag_eval, "bugs", lambda sources: picked)
    monkeypatch.setattr(diag_eval, "ROOT", str(tmp_path))
    out = tmp_path / "d.jsonl"
    assert diag_eval.main(["--model", "fake", "--out", str(out)]) == 0
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 2 and all(r["found"] for r in rows)
    for r in rows:
        assert r["type_ok"] == (r["diag_type"] == r["label_type"])
    assert (tmp_path / "results" / "diag_review_fake.csv").exists()
    assert diag_eval.main(["--model", "fake", "--out", str(out)]) == 0          # 이어서 실행: 중복 없음
    assert len(out.read_text(encoding="utf-8").splitlines()) == 2
