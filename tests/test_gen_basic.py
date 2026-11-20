from src.gen_basic import gen_edge, gen_random
from src.problem import load_problem, validate_input


def test_random_deterministic_and_budget():
    p = load_problem("P00")
    a = list(gen_random(p, 10, seed=1))
    b = list(gen_random(p, 10, seed=1))
    assert a == b
    assert len(a) == 10
    assert list(gen_random(p, 10, seed=2)) != a


def test_edge_budget_and_valid():
    p = load_problem("P00")
    xs = list(gen_edge(p, 8, seed=0))
    assert len(xs) == 8
    for s in xs:
        ok, why = validate_input(p, s)
        assert ok, why
