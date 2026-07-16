const api = {
  health: "/api/v1/health",
  agent: "/api/v1/agent/chat",
  order: "/api/v1/sql/order",
  tickets: "/api/v1/tickets",
  clearMemory: (sessionId) => `/api/v1/customer/memory/${encodeURIComponent(sessionId)}`,
  knowledgeStatus: "/api/v1/knowledge/status",
  knowledgeSources: "/api/v1/knowledge/sources",
  rebuildKnowledge: "/api/v1/knowledge/rebuild",
};

const $ = (id) => document.getElementById(id);

function jsonPretty(value) {
  return JSON.stringify(value, null, 2);
}

function addMessage(text, type = "agent") {
  const node = document.createElement("div");
  node.className = `message ${type}`;
  node.textContent = text;
  $("messages").appendChild(node);
  $("messages").scrollTop = $("messages").scrollHeight;
}

function addToolSummary(data) {
  const tools = data.tools_used || [];
  const events = data.tool_events || [];
  if (!tools.length && !events.length) return;

  const node = document.createElement("div");
  node.className = "tool-summary";
  const chips = tools.map((tool) => `<span class="tool-chip">${tool}</span>`).join("");
  node.innerHTML = `<div>${chips || "未调用工具"}</div><div>工具事件：${events.length} 条</div>`;
  $("messages").appendChild(node);
  $("messages").scrollTop = $("messages").scrollHeight;
  renderToolTrace(data);
}

function renderToolTrace(data) {
  const events = data.tool_events || [];
  const tickets = data.ticket_ids || [];
  const container = $("toolTrace");
  container.innerHTML = "";

  if (!events.length) {
    container.textContent = "本轮未调用工具";
    return;
  }

  events.slice(-8).forEach((event) => {
    const node = document.createElement("div");
    node.className = "tool-card";
    const title = event.type === "tool_call" ? "调用" : "结果";
    const payload = event.args || event.content || "";
    node.innerHTML = `<strong>${title}: ${event.tool || "unknown"}</strong><code>${escapeHtml(formatPayload(payload))}</code>`;
    container.appendChild(node);
  });

  if (tickets.length) {
    const node = document.createElement("div");
    node.className = "tool-card";
    node.innerHTML = `<strong>创建工单</strong><code>${tickets.join("\\n")}</code>`;
    container.appendChild(node);
  }
}

function formatPayload(payload) {
  if (typeof payload === "string") return payload;
  return JSON.stringify(payload, null, 2);
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || response.statusText);
  }
  return data;
}

async function checkHealth() {
  try {
    await requestJson(api.health);
    $("healthText").textContent = "服务正常";
    $("healthText").className = "status-ok";
  } catch (error) {
    $("healthText").textContent = "服务异常";
    $("healthText").className = "status-bad";
  }
}

async function sendMessage(event) {
  event.preventDefault();
  const message = $("messageInput").value.trim();
  if (!message) return;

  const userId = $("userId").value.trim() || "anonymous";
  const sessionId = $("sessionId").value.trim() || null;
  $("messageInput").value = "";
  addMessage(message, "user");
  addMessage("Agent 正在处理...", "meta");

  try {
    const data = await requestJson(api.agent, {
      method: "POST",
      body: JSON.stringify({ message, user_id: userId, session_id: sessionId }),
    });
    const meta = $("messages").lastElementChild;
    if (meta && meta.classList.contains("meta")) meta.remove();
    addMessage(data.answer || "无回复", "agent");
    addToolSummary(data.data || {});
  } catch (error) {
    const meta = $("messages").lastElementChild;
    if (meta && meta.classList.contains("meta")) meta.remove();
    addMessage(`请求失败：${error.message}`, "agent");
  }
}

async function queryOrder() {
  const orderId = $("orderId").value.trim();
  if (!orderId) return;
  $("orderResult").textContent = "查询中...";
  try {
    const data = await requestJson(api.order, {
      method: "POST",
      body: JSON.stringify({ order_id: orderId }),
    });
    $("orderResult").textContent = jsonPretty(data.data);
  } catch (error) {
    $("orderResult").textContent = `查询失败：${error.message}`;
  }
}

async function loadTickets() {
  const status = $("ticketStatus").value;
  const params = new URLSearchParams();
  if (status) params.set("status", status);
  params.set("limit", "10");

  try {
    const data = await requestJson(`${api.tickets}?${params.toString()}`);
    $("tickets").innerHTML = "";
    if (!data.data.length) {
      $("tickets").textContent = "暂无工单";
      return;
    }
    data.data.forEach((ticket) => {
      const node = document.createElement("div");
      node.className = "ticket";
      node.innerHTML = `<strong>${ticket.ticket_id}</strong><br>${ticket.status} · ${ticket.priority}<br>${ticket.description || ""}`;
      $("tickets").appendChild(node);
    });
  } catch (error) {
    $("tickets").textContent = `加载失败：${error.message}`;
  }
}

async function loadKnowledge() {
  try {
    const status = await requestJson(api.knowledgeStatus);
    $("docCount").textContent = status.document_count;
    $("chunkCount").textContent = status.chunk_count;

    const sources = await requestJson(api.knowledgeSources);
    $("sources").innerHTML = "";
    sources.sources.forEach((source) => {
      const node = document.createElement("div");
      node.className = "source";
      node.textContent = source.name;
      $("sources").appendChild(node);
    });
  } catch (error) {
    $("sources").textContent = `加载失败：${error.message}`;
  }
}

async function rebuildKnowledge() {
  $("rebuildKnowledgeBtn").disabled = true;
  $("rebuildKnowledgeBtn").textContent = "重建中";
  try {
    await requestJson(api.rebuildKnowledge, { method: "POST" });
    await loadKnowledge();
  } catch (error) {
    alert(`重建失败：${error.message}`);
  } finally {
    $("rebuildKnowledgeBtn").disabled = false;
    $("rebuildKnowledgeBtn").textContent = "重建索引";
  }
}

async function clearMemory() {
  const sessionId = $("sessionId").value.trim();
  if (!sessionId) return;
  try {
    await requestJson(api.clearMemory(sessionId), { method: "DELETE" });
    addMessage(`已清除会话 ${sessionId}`, "meta");
  } catch (error) {
    addMessage(`清除失败：${error.message}`, "meta");
  }
}

function newSession() {
  $("sessionId").value = `session_${Date.now()}`;
  $("messages").innerHTML = "";
  addMessage("新会话已创建", "meta");
}

function bindEvents() {
  $("chatForm").addEventListener("submit", sendMessage);
  $("queryOrderBtn").addEventListener("click", queryOrder);
  $("loadTicketsBtn").addEventListener("click", loadTickets);
  $("refreshBtn").addEventListener("click", () => {
    checkHealth();
    queryOrder();
    loadTickets();
    loadKnowledge();
  });
  $("rebuildKnowledgeBtn").addEventListener("click", rebuildKnowledge);
  $("clearMemoryBtn").addEventListener("click", clearMemory);
  $("newSessionBtn").addEventListener("click", newSession);
}

async function init() {
  bindEvents();
  addMessage("工作台已就绪。可以询问售后政策、订单物流或投诉处理。", "meta");
  await checkHealth();
  await loadKnowledge();
  await loadTickets();
  await queryOrder();
}

init();
