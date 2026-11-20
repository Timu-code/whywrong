from src.problem import load_problem
from tools.check_problem import check


def test_example_problem_passes():
    p = load_problem("P00")
    assert check(p.path, n_small=40, n_validate=5) == []
