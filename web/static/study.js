// 사용자 실험: 화면을 연 시각·도구 사용·답한 시각을 서버에 기록한다. (시간 측정은 서버가 함)
async function post(url, body) {
  const r = await fetch(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  return r.json();
}

function startStudy(cfg) {
  const ids = {subject: cfg.subject, order: cfg.order};
  post("/api/study/start", ids);
  const tool = document.getElementById("tool-btn");
  if (tool) {
    tool.addEventListener("click", async () => {
      tool.disabled = true;
      await post("/api/study/tool", ids);
      const j = await post("/api/submit", {problem_id: cfg.problem_id, code: document.getElementById("code").textContent,
                                           method: cfg.method, model: cfg.model, source: "study", subject: cfg.subject});
      pollJob(j.job_id, () => { tool.disabled = false; });
    });
  }
  const finish = async (gaveUp) => {
    await post("/api/study/answer", {...ids, answer: document.getElementById("answer").value, gave_up: gaveUp});
    location.href = cfg.next;
  };
  document.getElementById("submit-btn").addEventListener("click", () => {
    const a = document.getElementById("answer");
    if (!a.value.trim()) { a.placeholder = "틀린 이유를 한 줄이라도 적어 주세요. 모르겠으면 포기를 누르세요."; a.focus(); return; }
    finish(false);
  });
  document.getElementById("giveup-btn").addEventListener("click", () => { if (confirm("포기하고 다음 과제로 넘어갈까요?")) finish(true); });
}
