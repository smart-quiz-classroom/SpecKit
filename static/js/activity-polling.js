// Polls the server for the authoritative activity state (about every 0.5 s)
// and updates the page. The server decides state and who may see what; this
// script only displays it. Used by the Student activity list and the Teacher
// monitor (the Student answer sheet uses answer-sheet.js).
(() => {
  const script = document.currentScript;
  const scope = script?.closest("section") || script?.parentElement;
  if (!script || !scope) return;

  const STATE_LABELS = { preparing: "準備中", started: "進行中", ended: "已結束" };
  const stateNode = scope.querySelector("[data-state]");
  const questionNode = scope.querySelector("[data-question]");
  const boardNode = scope.querySelector("[data-board]");
  const answerLink = scope.querySelector("[data-answer-link]");
  const resultsLink = scope.querySelector("[data-results-link]");
  const waitingNode = scope.querySelector("[data-waiting]");

  const formatTime = (iso) => {
    const date = new Date(iso);
    const ms = String(date.getMilliseconds()).padStart(3, "0");
    return `${date.toLocaleTimeString("zh-TW", { hour12: false })}.${ms}`;
  };

  const el = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  // One row per answer unit, one column per team, plus the current scorer.
  const renderBoard = (data) => {
    const table = el("table");
    const head = el("tr");
    head.append(el("th", "", "題目"), el("th", "", "目前得分組別"));
    data.team_names.forEach((name) => head.append(el("th", "", name)));
    table.append(el("thead"));
    table.tHead.append(head);
    const body = el("tbody");
    data.units.forEach((unit) => {
      const row = el("tr");
      if (unit.leaders.length) row.className = "winner";
      row.append(el("td", "", unit.label));
      row.append(el("td", "", unit.leaders.length ? `🏆 ${unit.leaders.join("、")}` : "—"));
      unit.teams.forEach((team) => {
        if (team.status !== "submitted") {
          row.append(el("td", "cell-wait", "等待作答"));
          return;
        }
        const cell = el("td", team.is_correct ? "cell-correct" : "cell-wrong");
        cell.append(el("span", "cell-answer", team.answers.join(" ／ ")));
        const rank = team.rank ? ` · 第 ${team.rank} 名 +${team.points} 分` : "";
        cell.append(el("span", "cell-meta", `${team.is_correct ? "✓ 答對" : "✗ 答錯"}${rank} · ${formatTime(team.submitted_at)}`));
        row.append(cell);
      });
      body.append(row);
    });
    table.append(body);
    boardNode.replaceChildren(table);
  };

  const poll = async () => {
    try {
      const url = script.dataset.monitorUrl || script.dataset.url;
      const response = await fetch(url, { headers: { Accept: "application/json" } });
      if (!response.ok) throw new Error("State unavailable");
      const data = await response.json();

      // The monitor reloads when the activity starts or ends elsewhere,
      // so its buttons always match the server state.
      if (script.dataset.monitorUrl && script.dataset.version && String(data.state_version) !== script.dataset.version) {
        window.location.reload();
        return;
      }

      if (stateNode) {
        stateNode.textContent = STATE_LABELS[data.state] || data.state;
        if (stateNode.classList.contains("badge")) stateNode.className = `badge badge-${data.state}`;
      }
      if (answerLink) answerLink.hidden = data.state !== "started";
      if (resultsLink) resultsLink.hidden = data.state !== "ended";
      if (waitingNode) waitingNode.hidden = data.state !== "preparing";
      if (questionNode) {
        questionNode.textContent = data.state === "started" ? `共 ${data.unit_count} 題同時開放作答` : "";
      }
      if (boardNode && data.units) renderBoard(data);
    } catch (_) {
      /* Keep the last server-confirmed state and retry next interval. */
    }
  };
  poll();
  window.setInterval(poll, 500);
})();
