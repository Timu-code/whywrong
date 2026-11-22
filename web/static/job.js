// 작업 진행 상황을 1초마다 조회하고 결과를 표시한다.
const VERDICT = {WA: "이 입력에서 출력이 다릅니다 (WA)", TLE: "이 입력에서 시간 제한을 넘깁니다 (TLE)", RE: "이 입력에서 실행 중 오류가 납니다 (RE)"};

function setText(id, text) { document.getElementById(id).textContent = text; }

// AI 설명의 `코드` 표기를 코드 글꼴로 보여 준다 (textContent만 써서 HTML이 끼어들 수 없음).
function withCode(el, text) {
  (text || "").split("`").forEach((part, i) => {
    if (i % 2) { const c = document.createElement("code"); c.textContent = part; el.append(c); }
    else el.append(part);
  });
  return el;
}

// 실제 출력에서 기대 출력과 다른 줄만 빨간 펜 밑줄로 표시한다.
function markWrongLines(expected, actual) {
  const pre = document.getElementById("r-actual");
  pre.textContent = "";
  const exp = (expected || "").replace(/\s+$/, "").split("\n");
  const act = (actual || "").replace(/\s+$/, "").split("\n");
  act.forEach((line, i) => {
    const span = document.createElement("span");
    span.textContent = line;
    if ((exp[i] || "").trim() !== line.trim()) span.className = "wrong";
    pre.append(span, i < act.length - 1 ? "\n" : "");
  });
}

// 원인 진단이 가리킨 줄을 코드에서 표시한다 (결과 화면의 제출 코드, 사용자 실험의 과제 코드).
function markLine(n) {
  const pre = document.getElementById("sub-code") || document.getElementById("code");
  if (!pre || !n) return;
  pre.querySelectorAll(".ln.hit").forEach(el => el.classList.remove("hit"));
  const line = pre.querySelectorAll(".ln")[n - 1];
  if (!line) return;
  line.classList.add("hit");
  const box = document.getElementById("code-box");
  if (box) box.open = true;
}

function showResult(r) {
  document.getElementById("progress").hidden = true;
  const box = document.getElementById("result");
  box.hidden = false;
  const cols = box.querySelector(".cols");
  const diag = document.getElementById("r-diag");
  if (!r.found) {
    setText("r-title", `입력 ${r.execs}개를 확인했지만 틀리는 입력을 찾지 못했습니다.`);
    cols.hidden = true;
    diag.hidden = true;
  } else {
    setText("r-title", VERDICT[r.fail_status] || `반례를 찾았습니다 (${r.fail_status})`);
    cols.hidden = false;
    setText("r-input", r.cex_input || "");
    setText("r-expected", r.expected || "");
    document.getElementById("r-actual").classList.toggle("plain", r.fail_status !== "WA");
    if (r.fail_status === "WA") {
      setText("r-actual-label", "실제 출력");
      markWrongLines(r.expected, r.actual);
    } else {
      setText("r-actual-label", "오류 내용");
      // 오류 위치의 임시 파일 경로는 사용자에게 의미가 없어 "제출 코드"로 바꾼다.
      const msg = (r.actual || "").replace(/File "[^"]*submit_[^"]*\.py"/g, 'File "제출 코드"');
      setText("r-actual", msg || (r.fail_status === "TLE" ? "제한 시간 안에 끝나지 않았습니다." : ""));
    }
    diag.innerHTML = "";
    diag.hidden = !(r.diag_type || r.explanation || r.diag_error);
    if (r.diag_error) {
      const h = document.createElement("h3");
      h.textContent = "원인 진단은 하지 못했습니다";
      const p = document.createElement("p");
      p.className = "hint";
      p.textContent = r.diag_error;
      diag.append(h, p);
    } else if (!diag.hidden) {
      const h = document.createElement("h3");
      h.textContent = `원인: ${r.diag_type_ko || r.diag_type || "판단하지 못함"}` + (r.diag_line ? ` (${r.diag_line}행)` : "");
      const p1 = withCode(document.createElement("p"), r.explanation);
      const p2 = withCode(document.createElement("p"), r.fix_hint ? `고치는 방법: ${r.fix_hint}` : "");
      p2.className = "hint";
      diag.append(h, p1, p2);
      markLine(r.diag_line);
      if (r.diag_line && (document.getElementById("sub-code") || document.getElementById("code"))) {
        const p3 = document.createElement("p");
        p3.className = "hint";
        p3.textContent = `AI가 지목한 ${r.diag_line}행을 코드에 표시했습니다. AI의 판단이라 틀릴 수 있습니다.`;
        diag.append(p3);
      }
    }
  }
  const llm = r.llm_calls ? ` · AI 호출 ${r.llm_calls}회, 버려진 AI 입력 ${r.invalid}개` : "";
  const shrink = r.cex_input_raw ? ` · 반례를 ${r.cex_size_raw}개 값에서 ${r.cex_size_min}개로 줄임` : "";
  if (!r.found) {
    setText("r-meta", r.method === "hybrid" ? "코드가 맞았을 수도 있습니다. 문제의 제한(N의 범위 등)을 다시 확인해 보세요."
      : "다른 방법, 특히 'AI + 경계값 + 무작위'로 다시 찾아 보세요.");
    return;
  }
  setText("r-meta", `입력 ${r.execs}개 확인 · ${Number(r.elapsed).toFixed(1)}초${llm}${shrink}`);
}

function pollJob(jobId, onDone) {
  const bar = document.getElementById("bar");
  document.getElementById("progress").hidden = false;
  document.getElementById("result").hidden = true;
  document.getElementById("error").hidden = true;
  const t0 = Date.now();
  const timer = setInterval(async () => {
    let j;
    try {
      j = await (await fetch(`/api/jobs/${jobId}`)).json();
    } catch (e) {
      return;  // 서버가 잠깐 응답하지 않으면 다음 조회에서 다시 시도
    }
    if (j.status === "done") {
      clearInterval(timer);
      showResult(j.result);
      if (onDone) onDone(j.result);
    } else if (j.status === "error") {
      clearInterval(timer);
      document.getElementById("progress").hidden = true;
      const e = document.getElementById("error");
      e.hidden = false;
      e.textContent = j.message.startsWith("컴파일") || j.message.startsWith("Java는") ? j.message
        : "반례를 찾지 못하고 멈췄습니다: " + j.message;
      if (onDone) onDone(null);
    } else {
      bar.style.width = (j.stage && j.stage !== "search" ? 100 : (j.total ? Math.round(100 * j.done / j.total) : 0)) + "%";
      const STAGE = {minimize: "반례를 찾았습니다. 더 작은 입력으로 줄이는 중",
                     diagnose: "반례를 찾았습니다. AI가 원인을 진단하는 중 (1분 정도 걸릴 수 있음)"};
      const sec = ` · ${Math.round((Date.now() - t0) / 1000)}초`;
      setText("ptext", (j.status === "queued" ? "앞선 작업을 기다리는 중"
        : STAGE[j.stage] || (j.done ? `입력 ${j.done} / ${j.total}개 확인 중` : "AI가 입력을 만드는 중")) + sec);
    }
  }, 1000);
}

// 반례 입력 복사
document.addEventListener("click", async (ev) => {
  if (ev.target.id !== "copy-input") return;
  try {
    await navigator.clipboard.writeText(document.getElementById("r-input").textContent);
    ev.target.textContent = "복사됨";
    setTimeout(() => { ev.target.textContent = "복사"; }, 1500);
  } catch (e) {
    ev.target.textContent = "복사 실패";
  }
});
