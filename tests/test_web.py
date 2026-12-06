"""웹 서버 테스트 (Flask 테스트 클라이언트, LLM 없이 random 방법)."""
import re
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


def test_md_lite_renders_problem_format_and_escapes_html():
    from web.app import md_lite
    html = str(md_lite("# 제목\n설명 **굵게** <b>x</b>\n\n## 입력\n- 첫째 줄: N\n## 예제\n```\n1 2\n```"))
    assert "제목" not in html                      # 첫 줄 제목은 화면 제목과 겹쳐 뺌
    assert "<strong>굵게</strong>" in html and "&lt;b&gt;x&lt;/b&gt;" in html
    assert "<h4>입력</h4>" in html and "<ul><li>첫째&nbsp;줄:&nbsp;N</li></ul>" in html   # 끝 세 낱말은 붙임
    assert "<pre>1 2\n</pre>" in html


def test_form_errors_render_page_and_keep_code(client):
    r = client.post("/api/submit", data={"problem_id": "P01", "code": "   ", "method": "random"})
    assert r.status_code == 400 and "코드가 비어 있습니다" in r.get_data(as_text=True)
    long_code = "x = 1\n" * 20_000
    r = client.post("/api/submit", data={"problem_id": "P01", "code": long_code, "method": "edge"})
    html = r.get_data(as_text=True)
    assert r.status_code == 400 and "코드가 너무 깁니다" in html and "x = 1" in html
    assert client.post("/api/submit", json={"problem_id": "P01", "code": "x", "method": "random",
                                            "model": "bad"}).status_code == 400


def test_404_page_is_korean(client):
    r = client.get("/jobs/999")
    assert r.status_code == 404 and "페이지를 찾을 수 없습니다" in r.get_data(as_text=True)
    assert client.get("/api/jobs/999").status_code == 404


def test_counterexample_kept_when_llm_down(monkeypatch):
    import src.diagnose as dg
    import src.llm as llm
    from src.pipeline import explain

    def down(*a, **k):
        raise llm.LLMUnavailable("Ollama 꺼짐")
    monkeypatch.setattr(dg, "diagnose", down)
    code = open("problems/P01_boj2559_window/bugs/repro_01.py", encoding="utf-8").read()
    rec = explain("P01", code, method="edge", model="qwen2.5-coder:1.5b")
    assert rec["found"] and rec["cex_input"] and rec["diag_error"] == "Ollama 꺼짐"


def test_retry_link_refills_previous_submission(client):
    from web.models import Job, Submission, db
    with client.application.app_context():
        s = Submission(problem_id="P01", code="print(42)\n", method="edge", model="qwen2.5-coder:1.5b", lang="python")
        db.session.add(s)
        db.session.flush()
        j = Job(submission_id=s.id, status="done")
        db.session.add(j)
        db.session.commit()
        jid = j.id
    assert f"again={jid}" in client.get(f"/jobs/{jid}").get_data(as_text=True)
    html = client.get(f"/submit/P01?again={jid}").get_data(as_text=True)
    assert "print(42)" in html and 'value="edge" selected' in html
    assert "print(42)" not in client.get(f"/submit/P02?again={jid}").get_data(as_text=True)   # 다른 문제면 채우지 않음


def test_restart_closes_unfinished_jobs(tmp_path):
    # 서버가 꺼지면 메모리 큐에 있던 작업은 사라진다. 다시 켤 때 오류로 닫아야 화면이 끝없이 기다리지 않는다.
    from web.models import Job, Submission, db
    url = "sqlite:///" + str(tmp_path / "r.db")
    app = create_app(url)
    with app.app_context():
        for st in ("queued", "running", "done"):
            s = Submission(problem_id="P01", code="print(0)", method="random")
            db.session.add(s)
            db.session.flush()
            db.session.add(Job(submission_id=s.id, status=st, result_json="{}" if st == "done" else None))
        db.session.commit()
    app2 = create_app(url)
    c = app2.test_client()
    got = [c.get(f"/api/jobs/{i}").get_json() for i in (1, 2, 3)]
    assert [j["status"] for j in got] == ["error", "error", "done"]
    assert "다시 시작" in got[0]["message"]


def test_model_choices_follow_installed_models(client, monkeypatch):
    # Ollama에 설치된 다른 모델도 고를 수 있고, 임베딩 전용 모델과 이 PC에 없는 모델은 빠진다.
    import web.app as wa
    monkeypatch.setattr(wa, "installed_models", lambda: ["llama3.2:3b", "qwen2.5-coder:3b"])
    page = client.get("/submit/P01").get_data(as_text=True)
    opts = re.findall(r'<option value="([^"]+)"[^>]*?( selected)?>([^<]*)', page.split('name="model"')[1].split("</select>")[0])
    assert [o[0] for o in opts] == ["none", "qwen2.5-coder:1.5b", "qwen2.5-coder:3b", "qwen2.5-coder:7b", "llama3.2:3b"]
    assert [o[0] for o in opts if o[1]] == ["qwen2.5-coder:3b"]                     # 기본 선택은 3B 하나
    assert opts[0][2] == "AI 쓰지 않음" and opts[2][2] == "qwen2.5-coder:3b (추천)" and opts[4][2] == "llama3.2:3b"
    assert "설치된 다른 모델" in page and "입력이 버려지거나" in page and "영어로" in page
    bad = client.post("/api/submit", json={"problem_id": "P01", "code": "print(1)", "method": "random", "model": "gpt-4o"})
    assert bad.status_code == 400 and "없는 모델" in bad.get_json()["error"]
    monkeypatch.setattr(wa, "installed_models", lambda: [])                    # Ollama가 꺼져 있어도 실험 모델은 보인다
    assert 'value="qwen2.5-coder:7b"' in client.get("/submit/P01").get_data(as_text=True)


def test_malformed_requests_get_400_not_500(client):
    # 값이 문자열이 아니거나 본문이 JSON 객체가 아니면 서버 오류(500)가 아니라 400으로 거절한다
    bad = [("/api/submit", {"problem_id": "P01", "code": {"value": "print(1)"}, "method": "random"}),
           ("/api/submit", ["P01"]),
           ("/api/study/start", {"subject": "TEST", "order": "x"}),
           ("/api/study/start", ["TEST", 1]),
           ("/api/study/answer", {"subject": 3, "order": 1})]
    for url, body in bad:
        r = client.post(url, json=body)
        assert r.status_code == 400, (url, body, r.status_code)


def test_result_includes_trace_for_python(client, monkeypatch):
    # 반례를 찾으면 그 입력으로 실행을 따라간 기록(줄마다 바뀐 변수)이 결과에 들어간다
    import src.pipeline as pl
    monkeypatch.setattr(pl, "find_counterexample", _no_diag(pl.find_counterexample))
    code = open("problems/P01_boj2559_window/bugs/repro_01.py", encoding="utf-8").read()
    job_id = client.post("/api/submit", json={"problem_id": "P01", "code": code, "method": "random"}).get_json()["job_id"]
    t = _wait_job(client, job_id)["result"]["trace"]
    assert t and t["steps"], t
    assert any("result" in s["changes"] for s in t["steps"]), t["steps"]
    assert 'id="r-trace"' in client.get(f"/jobs/{job_id}").get_data(as_text=True)


def test_endpoint_edge_cases(client):
    # 과제 번호 0은 마지막 과제가 아니라 404 (tasks[-1]로 새던 것)
    assert client.get("/study/TEST/0").status_code == 404
    # 도구 없는 과제(TEST 2번)에서 도구 사용은 기록하지 않는다
    assert client.post("/api/study/tool", json={"subject": "TEST", "order": 2}).status_code == 400
    # 시작 기록 없이 낸 답은 받지 않는다 (걸린 시간을 잴 수 없음)
    r = client.post("/api/study/answer", json={"subject": "TEST", "order": 1, "answer": "x"})
    assert r.status_code == 400 and "시작 기록" in r.get_json()["error"]
    # 깨진 JSON, 없는 작업, 잘못된 방식(GET)은 한국어 안내 (API는 JSON)
    r = client.post("/api/submit", data="not json", content_type="application/json")
    assert r.status_code == 400 and "JSON" in r.get_json()["error"]
    r = client.get("/api/jobs/999")
    assert r.status_code == 404 and "작업을 찾을 수 없습니다" in r.get_json()["error"]
    r = client.get("/api/submit")
    assert r.status_code == 405 and "방식" in r.get_json()["error"]
    r = client.post("/jobs/1")
    assert r.status_code == 405 and "방식" in r.get_data(as_text=True)


def test_glue_keeps_last_three_words_together_outside_tags():
    # 문단 끝 줄에 낱말 한두 개만 남지 않게 마지막 공백 두 개만 &nbsp;로, 태그 안 공백(속성)은 그대로
    from web.app import glue
    assert str(glue("합 중 최댓값을 구한다.")) == "합 중&nbsp;최댓값을&nbsp;구한다."
    assert str(glue('<a href="x y">링크</a> 짧은 문장')) == '<a href="x y">링크</a>&nbsp;짧은&nbsp;문장'
    assert str(glue("한낱말")) == "한낱말"


def test_no_ai_option(client, monkeypatch):
    # 'AI 쓰지 않음': 무작위·경계값에서만 고를 수 있고, 고르면 원인 진단에도 AI를 부르지 않는다
    import src.diagnose as dg
    calls = []
    real = dg.diagnose
    monkeypatch.setattr(dg, "diagnose", lambda *a, **k: calls.append(k.get("use_llm")) or real(*a, **k))
    page = client.get("/submit/P01").get_data(as_text=True)
    assert 'value="none"' in page and "AI 쓰지 않음" in page
    code = open("problems/P01_boj2559_window/bugs/repro_01.py", encoding="utf-8").read()
    bad = client.post("/api/submit", json={"problem_id": "P01", "code": code, "method": "hybrid", "model": "none"})
    assert bad.status_code == 400 and "AI 모델을 골라야" in bad.get_json()["error"]
    r = client.post("/api/submit", json={"problem_id": "P01", "code": code, "method": "edge", "model": "none"})
    jid = r.get_json()["job_id"]
    running = client.get(f"/api/jobs/{jid}").get_json()
    assert running.get("ai_input", False) is False or running["status"] == "done"
    j = _wait_job(client, jid)
    assert j["status"] == "done" and j["result"]["found"] and j["result"]["ai_diag"] is False
    assert calls == [False]                                   # 진단은 규칙만 (AI 호출 없음)
    assert "AI 사용 안 함" in client.get(f"/jobs/{jid}").get_data(as_text=True)
    assert "사용 안 함" in client.get("/history").get_data(as_text=True)
    assert 'value="none" data-note' in client.get(f"/submit/P01?again={jid}").get_data(as_text=True)


def test_rule_cause_kept_when_llm_down(monkeypatch):
    # Ollama가 꺼져도 실행 결과로 확정되는 원인(여기서는 출력 형식, IO)은 남는다
    import src.llm as llm
    from src.pipeline import explain

    def down(*a, **k):
        raise llm.LLMUnavailable("Ollama 꺼짐")
    monkeypatch.setattr(llm, "generate_json", down)
    code = open("problems/P02_boj11659_prefix/bugs/repro_03.py", encoding="utf-8").read()
    rec = explain("P02", code, method="edge", model="qwen2.5-coder:3b")
    assert rec["found"] and rec["diag_error"] == "Ollama 꺼짐" and rec["diag_rule"] == "IO"
