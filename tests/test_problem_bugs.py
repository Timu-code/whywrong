"""모든 문제 패키지 점검 + 등록된 버그(real/repro)를 기준선 방법으로 실제로 잡는지 확인."""
import csv
import os

import pytest

from src.pipeline import find_counterexample
from src.problem import _problem_dirs, load_problem_dir
from tools.check_problem import check

pytestmark = pytest.mark.slow

PROBLEMS = [load_problem_dir(d) for d in _problem_dirs()]
BUGS = []
for p in PROBLEMS:
    labels = os.path.join(p.bugs_dir, "labels.csv")
    if os.path.isfile(labels):
        with open(labels, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row["source"] in ("real", "repro"):
                    BUGS.append((p, row["file"], row["bug_type"]))


@pytest.mark.parametrize("p", PROBLEMS, ids=lambda p: p.id)
def test_problem_package(p):
    assert check(p.path, n_small=40, n_validate=5) == []


@pytest.mark.parametrize("p,bug,bug_type", BUGS, ids=[f"{b[0].id}-{b[1]}" for b in BUGS])
def test_known_bug_is_caught(p, bug, bug_type):
    path = os.path.join(p.bugs_dir, bug)
    rec = find_counterexample(p, path, method="edge", budget=40, seed=0)
    if not rec["found"]:
        rec = find_counterexample(p, path, method="random", budget=80, seed=0)
    assert rec["found"], f"{p.id}/{bug} ({bug_type}) 를 잡지 못함"
