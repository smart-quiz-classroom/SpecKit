(() => {
  const script = document.currentScript;
  const section = script?.closest("section") || script?.parentElement;
  if (!script || !section) return;
  const stateNode = section.querySelector("[data-state]");
  const questionNode = section.querySelector("[data-question]");
  const teamsNode = section.querySelector("[data-teams]");
  const poll = async () => {
    try {
      const monitor = Boolean(script.dataset.monitorUrl);
      const response = await fetch(monitor ? script.dataset.monitorUrl : script.dataset.url, { headers: { Accept: "application/json" } });
      if (!response.ok) throw new Error("State unavailable");
      const data = await response.json();
      // The answer page is rendered for one question; follow the server when it moves on.
      if (script.dataset.questionId) {
        if (data.state === "ended" && script.dataset.resultsUrl) {
          window.location.assign(script.dataset.resultsUrl);
          return;
        }
        if (data.current_question && String(data.current_question.id) !== script.dataset.questionId) {
          window.location.reload();
          return;
        }
      }
      if (stateNode) stateNode.textContent = data.state;
      // Activity list: show the link that matches the server's current state.
      const answerLink = section.querySelector("[data-answer-link]");
      const resultsLink = section.querySelector("[data-results-link]");
      if (answerLink) answerLink.hidden = data.state !== "started";
      if (resultsLink) resultsLink.hidden = data.state !== "ended";
      if (questionNode) {
        const q = data.current_question;
        questionNode.textContent = q
          ? `Question ${q.index} / ${q.total} — ${q.number}${q.sub_item ? ` (${q.sub_item})` : ""}: ${q.prompt}`
          : "";
      }
      if (teamsNode) {
        teamsNode.replaceChildren(...data.teams.map((team) => {
          const item = document.createElement("li");
          item.textContent = `${team.team}: ${team.status}${team.answer ? ` — ${team.answer}` : ""}`;
          return item;
        }));
      }
    } catch (_) { /* Keep the last server-confirmed state and retry next interval. */ }
  };
  poll();
  window.setInterval(poll, 500);
})();
