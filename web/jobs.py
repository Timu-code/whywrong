"""백그라운드 작업: 작업 큐를 스레드 하나가 차례로 처리한다 (CPU 한 대에서 LLM이 동시에 돌면 느려지므로 한 번에 하나).

요청을 받으면 Job 행을 만들고 ID를 바로 돌려준다. 스레드가 pipeline.explain()을 돌리며
진행률을 DB에 쓰고, 화면은 /api/jobs/<id>를 1초마다 조회한다. Celery·Redis는 쓰지 않는다.
"""
from __future__ import annotations

import json
import queue
import threading
import time

from .models import Job, db, now

_queue: "queue.Queue[tuple]" = queue.Queue()   # (앱, 작업 번호): 작업마다 자기 앱의 DB로 처리
_worker: threading.Thread | None = None
_lock = threading.Lock()
# 진행 단계(search / minimize / diagnose). 화면 문구용이라 DB에 두지 않는다.
# shortcut: 서버 프로세스 하나에서만 맞음, 여러 프로세스로 띄우면 Job 테이블에 열을 추가.
stage: dict[int, str] = {}


def enqueue(app, job_id: int) -> None:
    global _worker
    with _lock:
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_loop, daemon=True, name="whywrong-worker")
            _worker.start()
    _queue.put((app, job_id))


def _loop() -> None:
    from src.llm import LLMUnavailable
    from src.runner import CompileError
    from src.pipeline import explain   # 늦게 불러와 서버 시작을 빠르게

    while True:
        app, job_id = _queue.get()
        with app.app_context():
            job = db.session.get(Job, job_id)
            if job is None:
                continue
            sub = job.submission
            job.status, job.started_at = "running", now()
            db.session.commit()
            last = [0.0]

            def progress(done, total, step="search"):
                t = time.perf_counter()
                changed = stage.get(job_id) != step
                stage[job_id] = step
                if changed or t - last[0] >= 0.5:   # DB 쓰기는 0.5초에 한 번만 (단계가 바뀌면 바로)
                    last[0] = t
                    job.done, job.total = done, total
                    db.session.commit()

            try:
                # 모델을 'AI 쓰지 않음'으로 고르면 model이 None: 원인 진단에도 AI를 쓰지 않는다
                rec = explain(sub.problem_id, sub.code, method=sub.method, model=sub.model, on_progress=progress,
                              lang=sub.lang or "python", ai_diag=sub.model is not None)
                job.result_json = json.dumps(rec, ensure_ascii=False, default=str)
                job.status = "done"
            except (LLMUnavailable, CompileError) as e:   # 안내 문구가 이미 들어 있어 예외 이름은 뺀다
                job.status, job.error = "error", str(e)[:1000]
            except Exception as e:  # noqa: BLE001 — 오류도 화면에 보여 준다
                job.status, job.error = "error", f"{type(e).__name__}: {e}"[:1000]
            stage.pop(job_id, None)
            job.finished_at = now()
            db.session.commit()


def close_orphans() -> int:
    """서버 시작 때 호출: 지난 실행에서 끝나지 못한 작업을 오류로 닫는다.
    큐는 메모리에만 있어서, 서버가 꺼지면 대기·실행 중이던 작업은 다시 처리되지 않고 화면이 계속 기다린다."""
    n = Job.query.filter(Job.status.in_(["queued", "running"])).update(
        {"status": "error", "error": "서버가 다시 시작되어 중단되었습니다. 다시 찾아 주세요.", "finished_at": now()},
        synchronize_session=False)
    db.session.commit()
    return n
