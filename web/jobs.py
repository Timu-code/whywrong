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

_queue: "queue.Queue[int]" = queue.Queue()
_worker: threading.Thread | None = None
_lock = threading.Lock()


def enqueue(app, job_id: int) -> None:
    global _worker
    with _lock:
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_loop, args=(app,), daemon=True, name="whywrong-worker")
            _worker.start()
    _queue.put(job_id)


def _loop(app) -> None:
    from src.pipeline import explain   # 늦게 불러와 서버 시작을 빠르게

    while True:
        job_id = _queue.get()
        with app.app_context():
            job = db.session.get(Job, job_id)
            if job is None:
                continue
            sub = job.submission
            job.status, job.started_at = "running", now()
            db.session.commit()
            last = [0.0]

            def progress(done, total):
                t = time.perf_counter()
                if t - last[0] >= 0.5:              # DB 쓰기는 0.5초에 한 번만
                    last[0] = t
                    job.done, job.total = done, total
                    db.session.commit()

            try:
                rec = explain(sub.problem_id, sub.code, method=sub.method, model=sub.model, on_progress=progress)
                job.result_json = json.dumps(rec, ensure_ascii=False, default=str)
                job.status = "done"
            except Exception as e:  # noqa: BLE001 — 오류도 화면에 보여 준다
                job.status, job.error = "error", f"{type(e).__name__}: {e}"[:1000]
            job.finished_at = now()
            db.session.commit()


def wait_idle(timeout: float = 120.0) -> bool:
    """테스트용: 큐가 빌 때까지 기다린다."""
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout:
        if _queue.unfinished_tasks == 0 or _queue.empty():
            return True
        time.sleep(0.1)
    return False
