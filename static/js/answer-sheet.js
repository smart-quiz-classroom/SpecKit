// Student answer sheet: every blank is shown at once and each answer unit
// (a single blank or a whole group) is submitted on its own without
// reloading, so answers typed in other blanks are kept. The page also polls
// the server: when a teammate submits a unit it is locked here too, and when
// the Teacher ends the activity the page moves to the results.
(() => {
  const script = document.currentScript;
  if (!script) return;
  const sheet = document.querySelector("[data-sheet]");
  const stateNode = document.querySelector("[data-state]");
  const countNode = document.querySelector("[data-submitted-count]");
  const STATE_LABELS = { preparing: "準備中", started: "進行中", ended: "已結束" };

  const updateCount = () => {
    if (countNode) countNode.textContent = String(sheet.querySelectorAll(".unit-card.is-submitted").length);
  };

  // Replace a unit's inputs with the submitted answers and lock it.
  const lockUnit = (card, answersById) => {
    if (!card || card.classList.contains("is-submitted")) return;
    const form = card.querySelector("[data-unit-form]");
    if (form) {
      form.querySelectorAll("input[data-question-id]").forEach((input) => {
        const given = document.createElement("div");
        given.className = "given";
        given.textContent = answersById?.[input.dataset.questionId] ?? input.value;
        input.replaceWith(given);
      });
      form.querySelector(".unit-actions")?.remove();
      form.replaceWith(...form.childNodes);
    }
    card.classList.add("is-submitted");
    const done = card.querySelector("[data-unit-done]");
    if (done) done.hidden = false;
    updateCount();
  };

  sheet?.addEventListener("submit", async (event) => {
    const form = event.target.closest("[data-unit-form]");
    if (!form) return;
    event.preventDefault();
    const card = form.closest("[data-unit-card]");
    const errorNode = form.querySelector("[data-unit-error]");
    const button = form.querySelector("button");
    errorNode.textContent = "";
    button.disabled = true;
    try {
      const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        headers: { Accept: "application/json" },
        credentials: "same-origin",
      });
      const data = await response.json().catch(() => ({}));
      if (response.ok) {
        lockUnit(card, null);
        return;
      }
      if (response.status === 409) {
        // A teammate already answered this unit; the next poll shows their answer.
        errorNode.textContent = data.error || "本組已經送出過這一題。";
        poll();
        return;
      }
      errorNode.textContent = data.error || "送出失敗，請再試一次。";
    } catch (_) {
      errorNode.textContent = "連線失敗，答案沒有送出，請再送出一次。";
    }
    button.disabled = false;
  });

  const poll = async () => {
    try {
      const response = await fetch(script.dataset.url, { headers: { Accept: "application/json" } });
      if (!response.ok) return;
      const data = await response.json();
      if (data.state === "ended") {
        window.location.assign(script.dataset.resultsUrl);
        return;
      }
      if (stateNode) {
        stateNode.textContent = STATE_LABELS[data.state] || data.state;
        stateNode.className = `badge badge-${data.state}`;
      }
      Object.entries(data.own_submissions || {}).forEach(([unitKey, submission]) => {
        const card = sheet?.querySelector(`[data-unit-card="${CSS.escape(unitKey)}"]`);
        lockUnit(card, submission.answers);
      });
    } catch (_) {
      /* Keep the current page and retry on the next interval. */
    }
  };
  poll();
  window.setInterval(poll, 1000);
})();
