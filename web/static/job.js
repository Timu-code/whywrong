// 작업 진행 상황을 1초마다 조회하고 결과를 표시한다. TODO(C): 표시 방식 다듬기
const STATUS_KO = {WA: "틀린 답", TLE: "시간 초과", RE: "실행 중 오류"};

function showResult(r) {
  document.getElementById("progress").hidden = true;
  const box = document.getElementById("result");
  box.hidden = false;
  if (!r.found) {
    document.getElementById("r-title").textContent = "이 예산 안에서는 반례를 찾지 못했습니다.";
    box.querySelector(".cols").hidden = true;
  } else {
    document.getElementById("r-title").textContent = `반례 발견 — ${STATUS_KO[r.fail_status] || r.fail_status}`;
    document.getElementById("r-input").textContent = r.cex_input || "";
    document.getElementById("r-expected").textContent = r.expected || "";
    document.getElementById("r-actual").textContent = r.actual || "";
    document.getElementById("r-actual-label").textContent = r.fail_status === "WA" ? "실제 출력" : "오류 내용";
    const d = document.getElementById("r-diag");
    if (r.diag_type || r.explanation) {
      d.innerHTML = "";
      const h = document.createElement("h3");
      h.textContent = `원인: ${r.diag_type_ko || r.diag_type || "판단 못 함"}` + (r.diag_line ? ` (${r.diag_line}행)` : "");
      const p1 = document.createElement("p"); p1.textContent = r.explanation || "";
      const p2 = document.createElement("p"); p2.className = "hint"; p2.textContent = r.fix_hint ? `힌트: ${r.fix_hint}` : "";
      d.append(h, p1, p2);
    }
  }
  const llm = r.llm_calls ? ` · AI 호출 ${r.llm_calls}회, 버려진 AI 입력 ${r.invalid}개` : "";
  document.getElementById("r-meta").textContent = `실행 ${r.execs}회 · ${Number(r.elapsed).toFixed(1)}초${llm}`;
}

function pollJob(jobId, onDone) {
  const bar = document.getElementById("bar"), text = document.getElementById("ptext");
  document.getElementById("progress").hidden = false;
  document.getElementById("result").hidden = true;
  const timer = setInterval(async () => {
    const res = await fetch(`/api/jobs/${jobId}`);
    const j = await res.json();
    if (j.status === "done") {
      clearInterval(timer); showResult(j.result); if (onDone) onDone(j.result);
    } else if (j.status === "error") {
      clearInterval(timer);
      const e = document.getElementById("error"); e.hidden = false; e.textContent = "오류: " + j.message;
      document.getElementById("progress").hidden = true;
    } else {
      const pct = j.total ? Math.round(100 * j.done / j.total) : 0;
      bar.style.width = pct + "%";
      text.textContent = j.status === "queued" ? "대기 중…" : (j.done ? `입력 ${j.done}/${j.total} 확인 중` : "AI가 입력을 만드는 중…");
    }
  }, 1000);
}
