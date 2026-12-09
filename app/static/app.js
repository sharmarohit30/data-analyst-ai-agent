(() => {
  const $ = (id) => document.getElementById(id);
  const state = {
    dataset: null,
    messages: [],
    aiEnabled: false,
    busy: false,
  };

  const elements = {
    welcomeState: $("welcomeState"),
    chatState: $("chatState"),
    fileInput: $("fileInput"),
    uploadCard: $("uploadCard"),
    datasetPanel: $("datasetPanel"),
    messageForm: $("messageForm"),
    messageInput: $("messageInput"),
    sendButton: $("sendButton"),
    messageList: $("messageList"),
    toast: $("toast"),
  };

  async function api(path, options = {}) {
    const response = await fetch(path, options);
    let payload = {};
    try {
      payload = await response.json();
    } catch (_) {
      payload = {};
    }
    if (!response.ok) {
      const detail = payload.detail;
      const message = Array.isArray(detail)
        ? detail.map((item) => item.msg).join("; ")
        : detail || `Request failed (${response.status})`;
      throw new Error(message);
    }
    return payload;
  }

  function showToast(message, isError = false) {
    elements.toast.textContent = message;
    elements.toast.classList.toggle("error", isError);
    elements.toast.classList.add("show");
    window.clearTimeout(showToast.timer);
    showToast.timer = window.setTimeout(() => elements.toast.classList.remove("show"), 3200);
  }

  function setMode(aiEnabled) {
    state.aiEnabled = aiEnabled;
    const badge = $("modeBadge");
    badge.classList.toggle("ai-mode", aiEnabled);
    badge.querySelector("span").textContent = aiEnabled ? "AI MODE" : "DEMO MODE";
    $("connectionStatus").textContent = aiEnabled ? "AI connected" : "Local demo mode";
  }

  function formatNumber(value) {
    const parsed = Number(value);
    if (value !== "" && value !== null && value !== undefined && Number.isFinite(parsed)) {
      return new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 }).format(parsed);
    }
    return value === null || value === undefined ? "—" : String(value);
  }

  function fieldKind(type) {
    const value = String(type || "").toLowerCase();
    if (/int|float|double|decimal|numeric/.test(value)) return { label: "#", className: "numeric" };
    if (/date|time/.test(value)) return { label: "◷", className: "date" };
    return { label: "A", className: "" };
  }

  function renderDataset(dataset) {
    state.dataset = dataset;
    state.messages = [];
    elements.welcomeState.classList.add("hidden");
    elements.chatState.classList.remove("hidden");
    elements.datasetPanel.classList.remove("hidden");
    $("uploadCard").classList.add("hidden");
    $("sidebarDatasetName").textContent = dataset.name;
    $("sidebarDatasetName").title = dataset.name;
    $("datasetNavDot").classList.add("ready");
    $("datasetTitle").textContent = dataset.name;
    $("datasetFormat").textContent = dataset.format + (dataset.sheet_name ? ` · ${dataset.sheet_name}` : "");
    $("breadcrumbTitle").textContent = dataset.name;
    $("fieldCount").textContent = dataset.column_count;
    $("statGrid").replaceChildren();
    [
      ["ROWS", dataset.row_count],
      ["FIELDS", dataset.column_count],
      ["DUPLICATES", dataset.duplicate_rows],
      ["FORMAT", dataset.format],
    ].forEach(([label, value]) => {
      const card = document.createElement("div");
      card.className = "stat-card";
      const name = document.createElement("span");
      name.textContent = label;
      const number = document.createElement("strong");
      number.textContent = typeof value === "number" ? formatNumber(value) : value;
      card.append(name, number);
      $("statGrid").append(card);
    });

    const fields = $("fieldList");
    fields.replaceChildren();
    (dataset.columns || []).forEach((column) => {
      const item = document.createElement("div");
      item.className = "field-item";
      const kind = fieldKind(column.type);
      const icon = document.createElement("span");
      icon.className = `field-type ${kind.className}`;
      icon.textContent = kind.label;
      const name = document.createElement("span");
      name.className = "field-name";
      name.textContent = column.name;
      name.title = `${column.name} · ${column.type}`;
      const missing = document.createElement("span");
      missing.className = "field-null";
      missing.textContent = column.null_percent ? `${column.null_percent}% null` : "";
      item.append(icon, name, missing);
      fields.append(item);
    });

    renderPreview(dataset);

    $("chatIntro").classList.remove("hidden");
    $("suggestionRow").classList.remove("hidden");
    $("messageInput").disabled = false;
    $("sendButton").disabled = false;
    $("messageInput").placeholder = `Ask a question about ${dataset.name}…`;
    $("messageInput").focus();
    renderMessages();
  }

  function clearActiveDataset() {
    state.dataset = null;
    state.messages = [];
    elements.welcomeState.classList.remove("hidden");
    elements.chatState.classList.add("hidden");
    elements.datasetPanel.classList.add("hidden");
    $("uploadCard").classList.remove("hidden");
    $("sidebarDatasetName").textContent = "No dataset loaded";
    $("datasetNavDot").classList.remove("ready");
    $("breadcrumbTitle").textContent = "New analysis";
    $("messageInput").disabled = true;
    $("sendButton").disabled = true;
    $("messageInput").placeholder = "Ask a question about your data…";
  }

  function renderPreview(dataset) {
    const container = $("previewTable");
    container.replaceChildren();
    const columns = (dataset.columns || []).map((column) => column.name).slice(0, 6);
    if (!columns.length || !dataset.preview || !dataset.preview.length) {
      container.textContent = "No preview rows available.";
      return;
    }
    const table = document.createElement("table");
    table.className = "preview-table";
    const head = document.createElement("tr");
    columns.forEach((column) => {
      const th = document.createElement("th");
      th.textContent = column;
      head.append(th);
    });
    const thead = document.createElement("thead");
    thead.append(head);
    const tbody = document.createElement("tbody");
    dataset.preview.slice(0, 5).forEach((record) => {
      const row = document.createElement("tr");
      columns.forEach((column) => {
        const cell = document.createElement("td");
        cell.textContent = formatNumber(record[column]);
        cell.title = String(record[column] ?? "");
        row.append(cell);
      });
      tbody.append(row);
    });
    table.append(thead, tbody);
    container.append(table);
    if ((dataset.columns || []).length > 6) {
      const note = document.createElement("div");
      note.className = "preview-note";
      note.textContent = "Showing the first 6 fields.";
      container.append(note);
    }
  }

  function appendMessage(role, content, result = null, pending = false) {
    state.messages.push({ role, content, result, pending });
    renderMessages();
  }

  function renderMessages() {
    const list = elements.messageList;
    list.replaceChildren();
    state.messages.forEach((message) => {
      const row = document.createElement("article");
      row.className = `message ${message.role}`;
      const avatar = document.createElement("div");
      avatar.className = "message-avatar";
      avatar.textContent = message.role === "assistant" ? "✦" : "YOU";
      const body = document.createElement("div");
      body.className = "message-body";
      const role = document.createElement("div");
      role.className = "message-role";
      role.textContent = message.role === "assistant" ? "INSIGHTLY" : "YOU";
      body.append(role);
      if (message.pending) {
        const dots = document.createElement("div");
        dots.className = "thinking-dots";
        dots.setAttribute("aria-label", "Analyzing your data");
        for (let i = 0; i < 3; i += 1) dots.append(document.createElement("i"));
        body.append(dots);
      } else {
        const text = document.createElement("div");
        text.className = "message-text";
        text.textContent = message.content;
        body.append(text);
        if (message.result) body.append(renderResult(message.result));
      }
      row.append(avatar, body);
      list.append(row);
    });
    window.requestAnimationFrame(() => {
      elements.chatState.scrollTop = elements.chatState.scrollHeight;
      elements.messageList.scrollIntoView({ block: "end", behavior: "smooth" });
    });
  }

  function renderResult(result) {
    const card = document.createElement("section");
    card.className = "result-card";
    const heading = document.createElement("div");
    heading.className = "result-heading";
    const left = document.createElement("span");
    left.textContent = "QUERY RESULTS";
    const right = document.createElement("span");
    right.textContent = `${formatNumber(result.row_count || 0)} ${result.truncated ? "shown" : "rows"}`;
    heading.append(left, right);
    card.append(heading);

    if (result.rows && result.rows.length && result.columns && result.columns.length) {
      const tableWrap = document.createElement("div");
      tableWrap.className = "result-table-wrap";
      const table = document.createElement("table");
      table.className = "result-table";
      const thead = document.createElement("thead");
      const headRow = document.createElement("tr");
      result.columns.slice(0, 8).forEach((column) => {
        const th = document.createElement("th");
        th.textContent = column;
        headRow.append(th);
      });
      thead.append(headRow);
      const tbody = document.createElement("tbody");
      result.rows.slice(0, 20).forEach((record) => {
        const tr = document.createElement("tr");
        result.columns.slice(0, 8).forEach((column) => {
          const td = document.createElement("td");
          td.textContent = formatNumber(record[column]);
          tr.append(td);
        });
        tbody.append(tr);
      });
      table.append(thead, tbody);
      tableWrap.append(table);
      card.append(tableWrap);
      if (result.truncated || result.rows.length > 20 || result.columns.length > 8) {
        const note = document.createElement("div");
        note.className = "truncate-note";
        note.textContent = "Showing a preview of the query result.";
        card.append(note);
      }
      const chart = buildChart(result);
      if (chart) card.append(chart);
    }

    if (result.sql) {
      const details = document.createElement("details");
      details.className = "sql-details";
      const summary = document.createElement("summary");
      summary.textContent = "View SQL used";
      const pre = document.createElement("pre");
      pre.textContent = result.sql;
      details.append(summary, pre);
      card.append(details);
    }
    const caption = document.createElement("div");
    caption.className = "mode-caption";
    caption.textContent = result.mode === "ai" ? "AI-assisted analysis · numbers calculated by SQL" : "Local demo analysis · add an API key for AI reasoning";
    card.append(caption);
    return card;
  }

  function buildChart(result) {
    if (!result.chart || !result.rows || result.rows.length < 1) return null;
    const { type, x, y } = result.chart;
    const values = result.rows
      .map((row) => ({ label: String(row[x] ?? "—"), value: Number(row[y]) }))
      .filter((item) => Number.isFinite(item.value))
      .slice(0, 12);
    if (!values.length) return null;
    const wrap = document.createElement("div");
    wrap.className = "chart-wrap";
    const title = document.createElement("div");
    title.className = "chart-title";
    title.textContent = `${y} by ${x}`;
    wrap.append(title);
    if (type === "line" && values.length > 1) wrap.append(makeLineChart(values));
    else wrap.append(makeBarChart(values));
    return wrap;
  }

  function makeBarChart(values) {
    const chart = document.createElement("div");
    chart.className = "bar-chart";
    const max = Math.max(...values.map((item) => Math.abs(item.value)), 1);
    values.forEach((item) => {
      const row = document.createElement("div");
      row.className = "bar-row";
      const label = document.createElement("span");
      label.className = "bar-label";
      label.textContent = item.label;
      label.title = item.label;
      const track = document.createElement("div");
      track.className = "bar-track";
      const fill = document.createElement("div");
      fill.className = "bar-fill";
      fill.style.width = `${Math.max(2, Math.abs(item.value) / max * 100)}%`;
      track.append(fill);
      const value = document.createElement("span");
      value.className = "bar-value";
      value.textContent = formatNumber(item.value);
      row.append(label, track, value);
      chart.append(row);
    });
    return chart;
  }

  function makeLineChart(values) {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 600 160");
    svg.setAttribute("preserveAspectRatio", "none");
    svg.classList.add("line-chart");
    const max = Math.max(...values.map((item) => item.value));
    const min = Math.min(...values.map((item) => item.value));
    const range = Math.max(max - min, 1);
    const left = 24, right = 585, top = 13, bottom = 119;
    [0, .5, 1].forEach((fraction) => {
      const y = top + (bottom - top) * fraction;
      const grid = document.createElementNS(ns, "line");
      grid.setAttribute("x1", left); grid.setAttribute("x2", right);
      grid.setAttribute("y1", y); grid.setAttribute("y2", y);
      grid.setAttribute("stroke", "#eeedf3"); grid.setAttribute("stroke-dasharray", "3 4");
      svg.append(grid);
    });
    const points = values.map((item, index) => {
      const x = left + (values.length === 1 ? 0 : index / (values.length - 1)) * (right - left);
      const y = bottom - ((item.value - min) / range) * (bottom - top);
      return { x, y, ...item };
    });
    const area = document.createElementNS(ns, "path");
    const linePoints = points.map((point) => `${point.x},${point.y}`).join(" ");
    area.setAttribute("d", `M ${left},${bottom} L ${linePoints} L ${right},${bottom} Z`);
    area.setAttribute("fill", "#8d7cf2"); area.setAttribute("fill-opacity", ".09"); svg.append(area);
    const path = document.createElementNS(ns, "polyline");
    path.setAttribute("points", linePoints); path.setAttribute("fill", "none");
    path.setAttribute("stroke", "#7963ea"); path.setAttribute("stroke-width", "2.5");
    path.setAttribute("stroke-linecap", "round"); path.setAttribute("stroke-linejoin", "round"); svg.append(path);
    points.forEach((point, index) => {
      const circle = document.createElementNS(ns, "circle");
      circle.setAttribute("cx", point.x); circle.setAttribute("cy", point.y); circle.setAttribute("r", "3.3");
      circle.setAttribute("fill", "#fff"); circle.setAttribute("stroke", "#7963ea"); circle.setAttribute("stroke-width", "2");
      svg.append(circle);
      if (index === 0 || index === points.length - 1 || index % Math.ceil(points.length / 5) === 0) {
        const label = document.createElementNS(ns, "text");
        label.setAttribute("x", point.x); label.setAttribute("y", "146"); label.setAttribute("text-anchor", "middle");
        label.textContent = point.label.length > 13 ? point.label.slice(0, 12) + "…" : point.label;
        svg.append(label);
      }
    });
    return svg;
  }

  async function uploadFile(file) {
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    showToast("Uploading and profiling your dataset…");
    try {
      const dataset = await api("/api/datasets", { method: "POST", body: form });
      renderDataset(dataset);
      showToast("Dataset ready. Ask your first question.");
    } catch (error) {
      showToast(error.message, true);
    } finally {
      elements.fileInput.value = "";
    }
  }

  async function loadDemoDataset() {
    showToast("Preparing the sample dataset…");
    try {
      const dataset = await api("/api/demo-dataset", { method: "POST" });
      renderDataset(dataset);
      showToast("Sample sales data is ready.");
    } catch (error) {
      showToast(error.message, true);
    }
  }

  async function submitQuestion(text) {
    const question = (text || elements.messageInput.value).trim();
    if (!question || !state.dataset || state.busy) return;
    state.busy = true;
    elements.messageInput.value = "";
    resizeInput();
    elements.sendButton.disabled = true;
    elements.messageInput.disabled = true;
    const previousMessages = state.messages.filter((item) => !item.pending).map(({ role, content }) => ({ role, content }));
    state.messages.push({ role: "user", content: question });
    state.messages.push({ role: "assistant", content: "", pending: true });
    renderMessages();
    try {
      const result = await api("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ dataset_id: state.dataset.id, message: question, history: previousMessages }),
      });
      state.messages.pop();
      state.messages.push({ role: "assistant", content: result.answer, result });
      renderMessages();
    } catch (error) {
      state.messages.pop();
      state.messages.push({ role: "assistant", content: `I couldn't complete that analysis: ${error.message}` });
      renderMessages();
    } finally {
      state.busy = false;
      elements.messageInput.disabled = !state.dataset;
      elements.sendButton.disabled = !state.dataset;
      elements.messageInput.focus();
    }
  }

  function resizeInput() {
    elements.messageInput.style.height = "auto";
    elements.messageInput.style.height = `${Math.min(elements.messageInput.scrollHeight, 120)}px`;
  }

  function wireEvents() {
    ["welcomeUploadButton", "composerUploadButton"].forEach((id) => $(id).addEventListener("click", () => elements.fileInput.click()));
    elements.fileInput.addEventListener("change", () => uploadFile(elements.fileInput.files[0]));
    $("demoButton").addEventListener("click", loadDemoDataset);
    $("welcomeDemoButton").addEventListener("click", loadDemoDataset);
    $("newAnalysisButton").addEventListener("click", clearActiveDataset);
    $("helpButton").addEventListener("click", () => $("helpDialog").showModal());
    $("messageForm").addEventListener("submit", (event) => {
      event.preventDefault();
      submitQuestion();
    });
    elements.messageInput.addEventListener("input", resizeInput);
    elements.messageInput.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        submitQuestion();
      }
    });
    document.querySelectorAll("[data-prompt]").forEach((button) => {
      button.addEventListener("click", () => {
        if (state.dataset) submitQuestion(button.dataset.prompt);
        else {
          elements.fileInput.click();
          showToast("Upload a dataset first, or explore the sample data.");
        }
      });
    });
    $("deleteDatasetButton").addEventListener("click", async () => {
      if (!state.dataset || !window.confirm(`Delete ${state.dataset.name} and its local data?`)) return;
      try {
        await api(`/api/datasets/${state.dataset.id}`, { method: "DELETE" });
        clearActiveDataset();
        showToast("Dataset deleted from this computer.");
      } catch (error) {
        showToast(error.message, true);
      }
    });
    elements.uploadCard.addEventListener("dragover", (event) => {
      event.preventDefault();
      elements.uploadCard.classList.add("drag-over");
    });
    elements.uploadCard.addEventListener("dragleave", () => elements.uploadCard.classList.remove("drag-over"));
    elements.uploadCard.addEventListener("drop", (event) => {
      event.preventDefault();
      elements.uploadCard.classList.remove("drag-over");
      uploadFile(event.dataTransfer.files[0]);
    });
  }

  async function initialize() {
    wireEvents();
    try {
      const health = await api("/api/health");
      setMode(health.ai_enabled);
      const datasets = await api("/api/datasets");
      if (datasets.length) renderDataset(datasets[0]);
    } catch (error) {
      $("connectionStatus").textContent = "Server unavailable";
      showToast("The backend is unavailable. Restart the app and refresh this page.", true);
    }
  }

  initialize();
})();
