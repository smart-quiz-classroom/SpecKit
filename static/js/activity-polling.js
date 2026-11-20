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
      stateNode.textContent = data.state;
      if (questionNode) questionNode.textContent = data.current_question?.prompt || "";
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
