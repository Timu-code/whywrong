"""평가 하네스: 중단 후 재실행 시 이어서 도는지 (LLM 없이 random/edge만)."""
import json
import os

from eval.run_eval import main


def test_resume_skips_done(tmp_path):
    cfg = tmp_path / "t.yaml"
    cfg.write_text("name: t\nproblems: [P01]\nbug_sources: [repro]\nbugs_per_problem: 2\n"
                   "methods: [random, edge]\nseeds: [0]\nbudget: 20\ntime_budget: 30\n", encoding="utf-8")
    out = tmp_path / "out.jsonl"
    assert main(["--config", str(cfg), "--out", str(out)]) == 0
    lines = out.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 4                     # 버그 2 × 방법 2
    rec = json.loads(lines[0])
    for k in ("problem", "bug", "method", "found", "execs", "bug_source", "bug_type", "difficulty", "git_tag", "pc"):
        assert k in rec
    assert main(["--config", str(cfg), "--out", str(out)]) == 0
    assert len(out.read_text(encoding="utf-8").splitlines()) == 4   # 다시 돌려도 중복 없음


def test_sample_is_deterministic_and_capped():
    from eval.run_eval import select_bugs
    cfg = {"problems": "all", "sample": 5, "sample_seed": 7}
    a, b = select_bugs(cfg), select_bugs(cfg)
    assert len(a) == 5
    assert [(p.id, f) for p, f, _ in a] == [(p.id, f) for p, f, _ in b]
    assert len(select_bugs({"problems": ["P01"], "sample": 999})) == len(select_bugs({"problems": ["P01"]}))
