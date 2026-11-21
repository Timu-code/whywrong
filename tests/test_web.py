"""웹 서버 테스트 (Flask 테스트 클라이언트, LLM 없이 random 방법)."""
import time

import pytest

from web.app import create_app


@pytest.fixture()
def client(tmp_path):
    app = create_app("sqlite:///" + str(tmp_path / "t.db"))
    app.testing = True
    with app.test_client() as c:
        yield c


def _wait_job(c, job_id, timeout=120):
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = c.get(f"/api/jobs/{job_id}").get_json()
        if j["status"] in ("done", "error"):
            return j
        time.sleep(0.3)
    raise AssertionError("작업이 끝나지 않음")


def test_pages_render(client):
    assert client.get("/").status_code == 200
    assert "P01" in client.get("/").get_data(as_text=True)
    assert client.get("/submit/P01").status_code == 200
    assert client.get("/submit/P99").status_code == 404
    assert client.get("/history").status_code == 200


def test_submit_and_get_result(client, monkeypatch):
    import src.pipeline as pl
    monkeypatch.setattr(pl, "find_counterexample", _no_diag(pl.find_counterexample))
    code = open("problems/P01_boj2559_window/bugs/repro_01.py", encoding="utf-8").read()
    r = client.post("/api/submit", json={"problem_id": "P01", "code": code, "method": "random"})
    j = _wait_job(client, r.get_json()["job_id"])
    assert j["status"] == "done", j
    assert j["result"]["found"] is True and j["result"]["cex_input"]


def _no_diag(fn):
    def wrapped(*a, **k):
        k["do_diagnose"] = False             # 테스트에서는 LLM 진단을 끈다
        return fn(*a, **k)
    return wrapped


def test_submit_validation(client):
    assert client.post("/api/submit", json={"problem_id": "P01", "code": "", "method": "random"}).status_code == 400
    assert client.post("/api/submit", json={"problem_id": "P01", "code": "x", "method": "bad"}).status_code == 400


def test_study_flow_records_time(client):
    assert client.get("/study/TEST/1").status_code == 200
    client.post("/api/study/start", json={"subject": "TEST", "order": 1})
    client.post("/api/study/tool", json={"subject": "TEST", "order": 1})
    time.sleep(1.1)
    r = client.post("/api/study/answer", json={"subject": "TEST", "order": 1, "answer": "0 초기화", "gave_up": False})
    assert r.get_json()["seconds"] >= 1.0
    csv_text = client.get("/study/export").get_data(as_text=True)
    assert "TEST,1,P01,repro_01.py,tool" in csv_text and ",1,0 초기화," in csv_text
    assert "모든 과제를 마쳤습니다" in client.get("/study/TEST/3").get_data(as_text=True)
