"""Ollama 클라이언트 (로컬 LLM).

generate_json(): 프롬프트를 보내고 JSON 응답을 파싱해 돌려준다. 모든 호출을 logs/llm_calls.jsonl에 기록한다.
render_prompt(): prompts/<이름>.txt 템플릿에 값을 채운다 ({{키}} 형식).
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import time
from dataclasses import dataclass

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROMPTS_DIR = os.path.join(ROOT, "prompts")
LOG_PATH = os.path.join(ROOT, "logs", "llm_calls.jsonl")
# localhost가 아니라 127.0.0.1: Windows에서 localhost는 IPv6(::1)를 먼저 시도해 요청마다 약 2초가 더 걸렸다 (11/25 측정)
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
DEFAULT_MODEL = "qwen2.5-coder:3b"


class LLMUnavailable(RuntimeError):
    """Ollama 서버에 연결할 수 없음. 조용히 'LLM이 못 찾음'으로 기록되지 않도록 실험을 멈춘다."""


@dataclass
class LLMResponse:
    ok: bool               # JSON 파싱 성공 여부
    data: dict | None      # 파싱된 JSON
    raw: str               # 응답 원문
    elapsed: float         # 초
    eval_count: int        # 생성 토큰 수
    error: str = ""


def is_available(timeout: float = 0.5) -> bool:
    """Ollama 서버가 응답하는지 (웹 화면 안내용)."""
    try:
        return requests.get(f"{OLLAMA_URL}/api/tags", timeout=timeout).ok
    except requests.RequestException:
        return False


def _natural(name: str) -> list:
    """이름 속 숫자를 값으로 비교하는 정렬 키: codellama:7b < codellama:13b < codellama:34b."""
    return [(0, float(t), "") if t[:1].isdigit() else (1, 0.0, t) for t in re.split(r"(\d+(?:\.\d+)?)", name) if t]


def _is_embedding(m: dict) -> bool:
    """임베딩 전용 모델(글을 쓰지 못함): 이름에 embed가 있거나 BERT 계열 (all-minilm, bge 등)."""
    fams = (m.get("details") or {}).get("families") or [(m.get("details") or {}).get("family", "")]
    return "embed" in m.get("name", "") or any("bert" in (f or "") for f in fams)


def installed_models(timeout: float = 0.5) -> list[str]:
    """Ollama에 설치된 글쓰기 모델 이름 (웹의 모델 선택지용). Ollama가 꺼져 있으면 빈 목록."""
    try:
        tags = requests.get(f"{OLLAMA_URL}/api/tags", timeout=timeout).json()["models"]
        return sorted((m["name"] for m in tags if not _is_embedding(m)), key=_natural)
    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
        return []


def render_prompt(name: str, **values) -> str:
    """prompts/<name>.txt 를 읽어 {{키}}를 값으로 바꾼다."""
    with open(os.path.join(PROMPTS_DIR, name + ".txt"), encoding="utf-8") as f:
        text = f.read()
    values = {"lang": "Python", "lang_fence": "python", **values}   # 실험(Python)의 프롬프트 내용은 그대로
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", str(v))
    return text


def _log(entry: dict) -> None:
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def generate_json(prompt: str, model: str = DEFAULT_MODEL, prompt_version: str = "",
                  temperature: float = 0.7, seed: int = 0, timeout: float = 300.0,
                  num_predict: int = 512) -> LLMResponse:
    """Ollama /api/generate 를 JSON 모드로 호출한다."""
    body = {
        "model": model,
        "prompt": prompt,
        "format": "json",
        "stream": False,
        "options": {"temperature": temperature, "seed": seed, "num_predict": num_predict},
    }
    t0 = time.perf_counter()
    raw, err, data, eval_count = "", "", None, 0
    try:
        r = requests.post(f"{OLLAMA_URL}/api/generate", json=body, timeout=timeout)
        if getattr(r, "status_code", 200) == 404:
            # 설치되지 않은 모델: 답이 비었다고(파싱 실패) 넘기면 실험 결과가 조용히 오염되므로 연결 실패처럼 멈춘다
            _log({"time": _dt.datetime.now().isoformat(timespec="seconds"), "model": model,
                  "prompt_version": prompt_version, "error": "model not found (404)"})
            raise LLMUnavailable(f"AI 모델 {model}이(가) 이 PC의 Ollama에 없습니다. `ollama pull {model}`로 설치하거나 다른 모델을 고르세요.")
        r.raise_for_status()
        j = r.json()
        raw = j.get("response", "")
        eval_count = int(j.get("eval_count", 0))
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("JSON 최상위가 객체가 아님")
    except (requests.ConnectionError, requests.Timeout) as e:
        _log({"time": _dt.datetime.now().isoformat(timespec="seconds"), "model": model,
              "prompt_version": prompt_version, "error": f"{type(e).__name__}: {e}"})
        raise LLMUnavailable(f"Ollama 서버({OLLAMA_URL})에 연결할 수 없습니다. Ollama 앱을 실행했는지 확인하세요. ({type(e).__name__})") from e
    except (requests.RequestException, ValueError) as e:
        err = f"{type(e).__name__}: {e}"
        data = None
    elapsed = time.perf_counter() - t0
    resp = LLMResponse(ok=data is not None, data=data, raw=raw, elapsed=elapsed,
                       eval_count=eval_count, error=err)
    _log({
        "time": _dt.datetime.now().isoformat(timespec="seconds"),
        "model": model, "prompt_version": prompt_version, "temperature": temperature, "seed": seed,
        "prompt": prompt, "response": raw, "elapsed": round(elapsed, 3),
        "eval_count": eval_count, "parsed": resp.ok, "error": err,
    })
    return resp
