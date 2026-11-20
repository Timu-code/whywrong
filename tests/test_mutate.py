"""변이 생성기와 버그 파일 형식 테스트 (빠름)."""
import csv
import difflib
import glob
import io
import os
import tokenize

from tools.mutate import OPERATORS, find_mutants

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SAMPLE = """import sys
n = int(input())
a = list(map(int, input().split()))
best = 0
for i in range(1, n):
    if a[i] > a[i - 1]:
        best = max(best, a[i] + a[0])
print(best)
"""


def test_each_mutant_changes_exactly_one_place():
    ms = find_mutants(SAMPLE)
    assert len(ms) >= 10
    assert {m.operator for m in ms} <= set(OPERATORS)
    for m in ms:
        diff = [d for d in difflib.ndiff(SAMPLE.splitlines(), m.source.splitlines()) if d[:2] in ("- ", "+ ")]
        removed = [d for d in diff if d.startswith("- ")]
        if m.operator == "drop_if":
            assert removed, m.desc
        else:
            assert len(removed) == 1, (m.desc, diff)
        compile(m.source, "<mutant>", "exec")


def test_mutants_are_unique_and_keep_line_numbers():
    ms = find_mutants(SAMPLE)
    assert len({m.source for m in ms}) == len(ms)
    for m in ms:
        if m.operator != "drop_if":
            assert len(m.source.splitlines()) == len(SAMPLE.splitlines())


def test_bug_files_have_no_hint_comments():
    """버그 코드에 주석이 있으면 LLM·피험자에게 정답이 노출된다."""
    for path in glob.glob(os.path.join(ROOT, "problems", "*", "bugs", "*.py")):
        with open(path, encoding="utf-8") as f:
            src = f.read()
        toks = tokenize.generate_tokens(io.StringIO(src).readline)
        comments = [t.string for t in toks if t.type == tokenize.COMMENT]
        assert not comments, f"{path}: {comments[:2]}"


def test_labels_match_files_and_lines_exist():
    for labels in glob.glob(os.path.join(ROOT, "problems", "*", "bugs", "labels.csv")):
        bdir = os.path.dirname(labels)
        with open(labels, encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        files = {f for f in os.listdir(bdir) if f.endswith(".py")}
        assert {r["file"] for r in rows} == files, labels
        for r in rows:
            assert r["source"] in ("repro", "mut")
            with open(os.path.join(bdir, r["file"]), encoding="utf-8") as f:
                n_lines = len(f.read().splitlines())
            assert 1 <= int(r["line"]) <= n_lines, (r["file"], r["line"])
