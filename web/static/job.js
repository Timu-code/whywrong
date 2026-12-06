// 작업 진행 상황을 1초마다 조회하고 결과를 표시한다.
const VERDICT = {WA: "이 입력에서 출력이 다릅니다 (WA)", TLE: "이 입력에서 시간 제한을 넘깁니다 (TLE)", RE: "이 입력에서 실행 중 오류가 납니다 (RE)"};

function setText(id, text) { document.getElementById(id).textContent = glueText(text); }

// 문단 끝 줄에 낱말 한두 개만 남지 않게 마지막 공백 두 개를 줄바꿈 없는 공백으로 (서버의 glue와 같음)
function glueText(text, n = 2) {
  const s = String(text ?? "").split("");
  for (let i = s.length - 1; i >= 0 && n > 0; i--) if (s[i] === " ") { s[i] = "\u00a0"; n--; }
  return s.join("");
}
function glueEl(el, n = 2) {             // 요소 안 글자 마디들을 뒤에서부터 (코드 조각 안의 공백은 건드리지 않음)
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  const nodes = [];
  while (walker.nextNode()) if (!walker.currentNode.parentElement.closest("code")) nodes.push(walker.currentNode);
  for (let i = nodes.length - 1; i >= 0 && n > 0; i--) {
    const t = nodes[i].data.split("");
    for (let j = t.length - 1; j >= 0 && n > 0; j--) if (t[j] === " ") { t[j] = "\u00a0"; n--; }
    nodes[i].data = t.join("");
  }
  return el;
}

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

// AI가 지목한 줄을 코드에서 점선으로 표시한다(추정이라 확정된 오류와 구분). n이 없으면 표시를 지운다.
function markLine(n) {
  const pre = document.getElementById("sub-code") || document.getElementById("code");
  if (!pre) return;
  pre.querySelectorAll(".ln.ai-hit").forEach(el => el.classList.remove("ai-hit"));
  const line = n ? pre.querySelectorAll(".ln")[n - 1] : null;
  if (!line) return;
  line.classList.add("ai-hit");
  const box = document.getElementById("code-box");
  if (box) box.open = true;
}

// 반례를 한 문장으로 요약한다. 출력이 짧으면 값을 그대로, 길면 밑줄 안내로.
function cexSummary(r) {
  const el = document.getElementById("r-summary");
  el.textContent = "";
  const short = (s) => s && s.trim().length <= 40 && !s.trim().includes("\n");
  if (r.fail_status === "WA" && short(r.expected) && short(r.actual)) {
    withCode(el, `이 입력을 넣으면 정답은 \`${r.expected.trim()}\`인데 코드는 \`${r.actual.trim()}\`을(를) 출력합니다.`);
  } else if (r.fail_status === "WA") {
    el.textContent = "이 입력에서 기대 출력과 다른 줄을 빨간 밑줄로 표시했습니다.";
  } else if (r.fail_status === "TLE") {
    el.textContent = "이 입력에서 코드가 제한 시간 안에 끝나지 않습니다. 입력 크기에 비해 느린 방법을 쓰고 있지 않은지 보세요.";
  } else if (r.fail_status === "RE") {
    const last = (r.actual || "").trim().split("\n").pop() || "";
    withCode(el, last ? `이 입력에서 코드가 \`${last}\`(으)로 멈춥니다.` : "이 입력에서 코드가 실행 중 오류로 멈춥니다.");
  }
  const tip = document.createElement("span");
  tip.className = "tip";
  tip.textContent = " 먼저 이 반례로 코드를 직접 따라가 보세요.";
  el.append(tip);
  glueEl(el);
}

// 반례로 실행 따라가기: 줄마다 바뀐 변수를 표로 (값은 서버가 repr로 줄여 보냄, textContent로만 넣음)
function showTrace(r) {
  const box = document.getElementById("r-trace");
  if (!box) return;
  const t = r.found && r.trace;
  box.hidden = !(t && t.steps && t.steps.length);
  if (box.hidden) return;
  const body = document.getElementById("r-trace-body");
  body.textContent = "";
  const table = document.createElement("table");
  const head = table.insertRow();
  ["순서", "줄", "코드", "바뀐 변수"].forEach(h => { const th = document.createElement("th"); th.textContent = h; head.append(th); });
  t.steps.forEach((s, i) => {
    const tr = table.insertRow();
    const changes = Object.entries(s.changes || {}).map(([k, v]) => `${k} = ${v}`).join(", ");
    [String(i + 1), String(s.line), s.code, changes || "—"].forEach((text, j) => {
      const td = tr.insertCell();
      td.textContent = text;
      if (j >= 2) td.className = j === 2 ? "code-cell" : (changes ? "vars" : "vars none");
    });
  });
  body.append(table);
  const notes = [];
  if (t.cut) notes.push(`처음 ${t.steps.length}단계만 보여 줍니다 (전체 ${t.total}단계 이상).`);
  if (t.error) notes.push(`${t.error}행에서 오류로 멈췄습니다.`);
  if (notes.length) {
    const p = document.createElement("p");
    p.className = "hint";
    p.textContent = notes.join(" ");
    body.append(p);
  }
}

function showResult(r) {
  document.getElementById("progress").hidden = true;
  const box = document.getElementById("result");
  box.hidden = false;
  const cols = box.querySelector(".cols");
  const diag = document.getElementById("r-diag");
  if (!r.found) {
    setText("r-title", `입력 ${r.execs}개를 확인했지만 틀리는 입력을 찾지 못했습니다.`);
    setText("r-summary", "");
    showTrace(r);
    cols.hidden = true;
    diag.hidden = true;
  } else {
    setText("r-title", VERDICT[r.fail_status] || `반례를 찾았습니다 (${r.fail_status})`);
    cexSummary(r);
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
    showTrace(r);
    diag.innerHTML = "";
    diag.hidden = !(r.diag_type || r.explanation || r.diag_error || r.ai_diag === false);
    if (!diag.hidden) {
      // 실행 결과 규칙으로 확정된 유형(시간 초과·실행 오류·출력 형식)과 AI 추정을 나눠 보여 준다.
      const h = document.createElement("h3");
      h.textContent = "원인";
      diag.append(h);
      if (r.diag_rule_ko) {
        const ok = document.createElement("p");
        ok.className = "confirmed";
        ok.innerHTML = '<span class="tag">실행으로 확인</span> ';
        ok.append(r.diag_rule_ko);
        diag.append(ok);
      }
      if (r.explanation || r.fix_hint) {
        // AI 설명은 접어 둔다: 열어야 보이고, 연 동안만 지목한 줄을 코드에 표시한다.
        const ai = document.createElement("details");
        ai.className = "ai-guess";
        const sum = document.createElement("summary");
        const guessType = r.diag_rule_ko ? "" : (r.diag_type_ko ? ` · ${r.diag_type_ko}` : "");
        sum.innerHTML = '<span class="tag tag-ai">AI 추정</span> ';
        sum.append(`AI의 원인 설명 보기${guessType}${r.diag_line ? ` · ${r.diag_line}행` : ""} (틀릴 수 있음)`);
        const p1 = glueEl(withCode(document.createElement("p"), r.explanation));
        const p2 = glueEl(withCode(document.createElement("p"), r.fix_hint ? `고치는 방법: ${r.fix_hint}` : ""));
        p2.className = "hint";
        ai.append(sum, p1, p2);
        if (r.diag_line && (document.getElementById("sub-code") || document.getElementById("code"))) {
          const p3 = document.createElement("p");
          p3.className = "hint";
          p3.textContent = `AI가 지목한 ${r.diag_line}행을 코드에 점선으로 표시했습니다.`;
          ai.append(p3);
        }
        ai.addEventListener("toggle", () => markLine(ai.open ? r.diag_line : null));
        diag.append(ai);
      } else if (r.diag_error || r.ai_diag === false) {
        const p = document.createElement("p");
        p.className = "hint";
        p.textContent = glueText(r.diag_error ? `AI 원인 설명은 하지 못했습니다. ${r.diag_error}`
          : "AI를 쓰지 않아 AI 원인 설명은 없습니다. 반례 입력과 출력, 실행 따라가기로 원인을 찾아 보세요.");
        diag.append(p);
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
  let fails = 0;
  const lost = (msg) => {
    clearInterval(timer);
    document.getElementById("progress").hidden = true;
    const e = document.getElementById("error");
    e.hidden = false;
    e.textContent = msg;
    if (onDone) onDone(null);
  };
  const timer = setInterval(async () => {
    let j;
    try {
      const res = await fetch(`/api/jobs/${jobId}`);
      if (res.status === 404) return lost("이 작업을 찾을 수 없습니다. 다시 제출해 주세요.");
      j = await res.json();
      fails = 0;
    } catch (e) {
      // 서버가 잠깐 응답하지 않으면 다시 시도하고, 5초 넘게 안 되면 알린다
      if (++fails >= 5) lost("서버에 연결할 수 없습니다. WhyWrong 실행 창이 켜져 있는지 확인한 뒤 이 페이지를 새로 고치세요.");
      return;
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
      e.textContent = j.message.startsWith("컴파일") || j.message.startsWith("문법 오류") || j.message.startsWith("Java는") ? j.message
        : "반례를 찾지 못하고 멈췄습니다: " + j.message;
      if (onDone) onDone(null);
    } else {
      bar.style.width = (j.stage && j.stage !== "search" ? 100 : (j.total ? Math.round(100 * j.done / j.total) : 0)) + "%";
      const STAGE = {minimize: "반례를 찾았습니다. 더 작은 입력으로 줄이는 중",
                     diagnose: j.ai_diag === false ? "반례를 찾았습니다. 원인을 정리하는 중"
                       : "반례를 찾았습니다. AI가 원인을 진단하는 중 (1분 정도 걸릴 수 있음)"};
      // 문구는 바뀔 때만 갱신해 읽기 프로그램이 매초 다시 읽지 않게 하고, 초는 읽지 않는 칸에
      const text = j.status === "queued" ? "앞선 작업을 기다리는 중"
        : STAGE[j.stage] || (j.done ? `입력 ${j.done} / ${j.total}개 확인 중`
          : j.ai_input === false ? "입력을 만드는 중" : "AI가 입력을 만드는 중");
      if (document.getElementById("ptext").textContent !== glueText(text)) setText("ptext", text);
      document.getElementById("psec").textContent = ` · ${Math.round((Date.now() - t0) / 1000)}초`;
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
