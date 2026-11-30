"""AI 없이 의심 줄 찾기(src/localize.py) 테스트."""
from src.localize import ochiai, run_traced


def test_ochiai_ranks_line_seen_only_in_failing_runs_first():
    spectra = [({1, 2, 3}, True), ({1, 2, 3}, True), ({1, 2}, False), ({1, 2, 4}, False)]
    ranking = ochiai(spectra)
    assert ranking[0] == (3, 1.0)                     # 틀린 실행에서만 지난 줄
    assert dict(ranking)[4] == 0.0                    # 맞은 실행에서만 지난 줄
    assert ochiai([({1}, False)]) == []               # 틀린 실행이 없으면 순위를 내지 않는다


def test_run_traced_keeps_output_and_records_lines(tmp_path):
    code = tmp_path / "c.py"
    code.write_text("a = int(input())\nif a > 0:\n    print(1)\nelse:\n    print(2)\n", encoding="utf-8")
    res, lines = run_traced(str(code), "5\n", 2.0)
    assert res.status == "OK" and res.stdout.strip() == "1"
    assert lines == {1, 2, 3}                         # else 쪽(4, 5행)은 지나지 않음
    res, lines = run_traced(str(code), "x\n", 2.0)    # 실행 오류여도 지난 줄은 남는다
    assert res.status == "RE" and 1 in lines
