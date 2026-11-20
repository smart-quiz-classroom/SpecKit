(() => {
  const script = document.currentScript;
  const section = script?.closest("section") || script?.parentElement;
  if (!script || !section) return;
  const stateNode = section.querySelector("[data-state]");
  const questionNode = section.querySelector("[data-question]");
  const poll = async () => {
    try {
      const response = await fetch(script.dataset.url, { headers: { Accept: "application/json" } });
      if (!response.ok) throw new Error("State unavailable");
      const data = await response.json();
      stateNode.textContent = data.state;
      if (questionNode) questionNode.textContent = data.current_question?.prompt || "";
    } catch (_) { /* Keep the last server-confirmed state and retry next interval. */ }
  };
  poll();
  window.setInterval(poll, 500);
})();
