// 사용자 실험: 화면을 연 시각·도구 사용·답한 시각을 서버에 기록한다. (시간 측정은 서버가 함)
async function post(url, body) {
  const r = await fetch(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  const j = await r.json().catch(() => ({}));
  return {ok: r.ok, ...j};
}

function startStudy(cfg) {
  const ids = {subject: cfg.subject, order: cfg.order};
  post("/api/study/start", ids);
  const tool = document.getElementById("tool-btn");
  if (tool) {
    tool.addEventListener("click", async () => {
      tool.disabled = true;
      try {
        await post("/api/study/tool", ids);
        const j = await post("/api/submit", {problem_id: cfg.problem_id, code: document.getElementById("code").textContent,
                                             method: cfg.method, model: cfg.model, source: "study", subject: cfg.subject});
        if (!j.ok) throw new Error(j.error || "반례 찾기를 시작하지 못했습니다. 다시 눌러 주세요.");
        pollJob(j.job_id, () => { tool.disabled = false; });
      } catch (e) {                      // 시작하지 못하면 버튼을 되살리고 이유를 보여 준다
        const box = document.getElementById("error");
        box.textContent = e instanceof TypeError ? "서버에 연결할 수 없습니다. 서버가 켜져 있는지 확인한 뒤 다시 눌러 주세요." : e.message;
        box.hidden = false;
        tool.disabled = false;
      }
    });
  }
  const finish = async (gaveUp) => {
    let j;
    try {
      j = await post("/api/study/answer", {...ids, answer: document.getElementById("answer").value, gave_up: gaveUp});
    } catch (e) {
      j = {ok: false, error: "서버에 연결할 수 없습니다. 서버가 켜져 있는지 확인한 뒤 다시 제출해 주세요."};
    }
    if (!j.ok) {                         // 저장이 안 됐으면 다음 과제로 넘어가지 않는다 (기록이 사라지지 않게)
      const e = document.getElementById("study-error");
      e.textContent = j.error || "답을 저장하지 못했습니다. 다시 제출해 주세요.";
      e.hidden = false;
      return;
    }
    location.href = cfg.next;
  };
  document.getElementById("submit-btn").addEventListener("click", () => {
    const a = document.getElementById("answer");
    if (!a.value.trim()) { a.placeholder = "틀린 이유를 한 줄이라도 적어 주세요. 모르겠으면 포기를 누르세요."; a.focus(); return; }
    finish(false);
  });
  document.getElementById("giveup-btn").addEventListener("click", () => { if (confirm("포기하고 다음 과제로 넘어갈까요?")) finish(true); });
}
