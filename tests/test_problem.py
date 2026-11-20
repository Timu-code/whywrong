from src.problem import gen_input, list_problems, load_problem, validate_input


def test_load_and_list():
    p = load_problem("P00")
    assert p.id == "P00"
    assert p.time_limit > 0
    assert ("P00", p.title) in list_problems()


def test_gen_deterministic_and_valid():
    p = load_problem("P00")
    for mode in ("random", "small", "max"):
        a = gen_input(p, 7, mode)
        assert a == gen_input(p, 7, mode)
        ok, why = validate_input(p, a)
        assert ok, why


def test_validate_rejects_bad_inputs():
    p = load_problem("P00")
    bad = ["0\n\n", "2\n1\n", "1\n5000\n", "abc\n1\n", "101\n" + " ".join(["1"] * 101) + "\n"]
    for s in bad:
        ok, _ = validate_input(p, s)
        assert not ok, s
