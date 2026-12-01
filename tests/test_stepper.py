"""반례로 실행 따라가기(src/stepper.py) 테스트."""
from src.stepper import trace_values


def _code(tmp_path, text):
    p = tmp_path / "c.py"
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_records_changed_variables_per_line(tmp_path):
    path = _code(tmp_path, "n = int(input())\nbest = 0\nfor x in range(n):\n    best = max(best, -x)\nprint(best)\n")
    t = trace_values(path, "2\n")
    lines = [(s["line"], s["changes"]) for s in t["steps"]]
    assert lines[0] == (1, {"n": "2"}) and lines[1] == (2, {"best": "0"})
    assert (4, {}) in lines                           # max가 best를 바꾸지 못한 줄도 단계로 남는다
    assert t["steps"][0]["code"] == "n = int(input())" and not t["cut"] and t["error"] is None


def test_infinite_loop_keeps_first_steps(tmp_path):
    path = _code(tmp_path, "i = 0\nwhile True:\n    i += 1\n")
    t = trace_values(path, "", time_limit=0.4, max_steps=20)
    assert t["cut"] and len(t["steps"]) == 20         # 시간 초과로 죽어도 처음 20단계는 남는다


def test_error_line_is_reported(tmp_path):
    path = _code(tmp_path, "a = [1]\nb = a[3]\n")
    t = trace_values(path, "")
    assert t["error"] == 2


def test_trace_text_for_prompt(tmp_path):
    from src.stepper import trace_text
    path = _code(tmp_path, "n = int(input())\nbest = 0\nfor x in range(n):\n    best = max(best, -x)\nprint(best)\n")
    text = trace_text(trace_values(path, "3\n"), max_steps=4)
    rows = text.split("\n")
    assert rows[0] == "1. line 1: n=3" and rows[1] == "2. line 2: best=0" and len(rows) == 5
    assert rows[-1].startswith("... (first 4 of ")            # 잘렸으면 잘렸다고 적는다
    assert trace_text(None) == "(no trace available)"
