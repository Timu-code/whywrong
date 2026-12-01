import time

from src.runner import OK, RE, TLE, OutputCache, normalize, run, same_output


def _write(tmp_path, name, code):
    p = tmp_path / name
    p.write_text(code, encoding="utf-8")
    return str(p)


def test_ok_and_output(tmp_path):
    f = _write(tmp_path, "add.py", "a, b = map(int, input().split())\nprint(a + b)\n")
    r = run(f, "2 3\n")
    assert r.status == OK
    assert r.stdout.strip() == "5"


def test_runtime_error(tmp_path):
    f = _write(tmp_path, "re.py", "a = []\nprint(a[3])\n")
    r = run(f, "")
    assert r.status == RE
    assert "IndexError" in r.stderr


def test_time_limit(tmp_path):
    f = _write(tmp_path, "loop.py", "while True:\n    pass\n")
    t0 = time.perf_counter()
    r = run(f, "", time_limit=1.0)
    assert r.status == TLE
    assert time.perf_counter() - t0 < 1.0 + 3.0   # 제한 시간 + 여유 안에 반환


def test_normalize_trailing_spaces_and_blank_lines():
    assert normalize("1 2 \n3\n\n\n") == ["1 2", "3"]
    assert same_output("7\n", "7")
    assert same_output("1 2\r\n", "1 2   \n")
    assert not same_output("7", "8")


def test_float_compare():
    assert same_output("0.3333333", "0.33333335", "float(1e-6)")
    assert not same_output("0.33", "0.34", "float(1e-6)")
    assert not same_output("1 2", "1", "float(1e-6)")


def test_workdir_recreated_if_deleted(tmp_path):
    import shutil
    import src.runner as rn
    f = _write(tmp_path, "ok.py", "print(1)\n")
    shutil.rmtree(rn._WORKDIR, ignore_errors=True)
    assert run(f, "").status == OK


def test_cache_hit(tmp_path):
    f = _write(tmp_path, "echo.py", "print(input())\n")
    c = OutputCache()
    c.get("T", f, "hi\n", 2.0)
    c.get("T", f, "hi\n", 2.0)
    assert c.misses == 1 and c.hits == 1


def test_time_limit_with_large_slowly_read_input(tmp_path):
    """큰 입력을 한 줄씩 천천히 읽는 코드도 제한 시간에 끊겨야 한다 (Windows 파이프 쓰기 막힘 회귀 방지)."""
    f = _write(tmp_path, "slow.py", "import sys, time\nfor line in sys.stdin:\n    time.sleep(0.01)\n")
    big = "1 2 3 4 5 6 7 8\n" * 200000      # 약 3MB
    t0 = time.perf_counter()
    r = run(f, big, time_limit=1.0)
    assert r.status == TLE
    assert time.perf_counter() - t0 < 1.0 + 4.0


def test_python_hangul_output_and_error_are_not_garbled(tmp_path):
    # 제출 코드는 -I로 돌아 PYTHONIOENCODING이 무시된다. UTF-8 모드(-X utf8)가 없으면 Windows에서 한글 출력이 cp949로 깨졌다.
    from src.runner import run
    p = tmp_path / "k.py"
    p.write_text("s = input()\nprint('한글 ' + s)\n", encoding="utf-8")
    assert run(str(p), "입력\n", 2.0).stdout == "한글 입력\n"
    p.write_text("ㅇㄴㅇ\n", encoding="utf-8")
    assert "ᄋᄂᄋ" in run(str(p), "", 2.0).stderr


def test_python_syntax_error_is_compile_error(tmp_path):
    import pytest
    from src.runner import CompileError
    f = _write(tmp_path, "bad.py", "def f(:\n    pass\n")
    with pytest.raises(CompileError) as e:      # 문법 오류는 반례가 아니라 컴파일 오류처럼 바로 알린다
        run(f, "")
    assert "문법 오류" in str(e.value) and "제출 코드" in str(e.value) and str(tmp_path) not in str(e.value)


def test_error_message_hides_file_path(tmp_path):
    f = _write(tmp_path, "re2.py", "a = []\nprint(a[3])\n")
    r = run(f, "")                              # 웹 제출은 사용자 이름이 든 임시 폴더라 경로를 숨긴다
    assert "IndexError" in r.stderr and "제출 코드" in r.stderr and str(tmp_path) not in r.stderr
