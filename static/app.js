const app = document.getElementById("app");
const historyEl = document.getElementById("history");
const welcome = document.getElementById("welcome");
const messagesEl = document.getElementById("messages");
const form = document.getElementById("composer");
const promptEl = document.getElementById("prompt");
const sendBtn = document.getElementById("send");
const csrf = document.querySelector('meta[name="csrf-token"]').content;
let activeConversation = null;

function escapeHTML(value) {
  return value.replace(/[&<>"']/g, ch => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"
  })[ch]);
}
function renderText(value) {
  // Safe text rendering; code is shown as text rather than interpreted as HTML.
  return escapeHTML(value).replace(/```([\s\S]*?)```/g, '<pre><code>$1</code></pre>')
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\n/g, '<br>');
}
function showMessages() {
  welcome.hidden = true;
  messagesEl.hidden = false;
}
function addMessage(role, content) {
  showMessages();
  const row = document.createElement("div");
  row.className = `message-row ${role}`;
  const label = role === "assistant" ? "J" : "YOU";
  row.innerHTML = `<div class="message-avatar">${label}</div><div class="message-content">${renderText(content)}</div>`;
  messagesEl.appendChild(row);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}
function addTyping() {
  const row = document.createElement("div");
  row.className = "message-row assistant typing";
  row.id = "typing";
  row.innerHTML = '<div class="message-avatar">J</div><div class="message-content"><span></span><span></span><span></span></div>';
  messagesEl.appendChild(row);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}
function removeTyping() { document.getElementById("typing")?.remove(); }

async function api(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: { "Content-Type": "application/json", "X-CSRFToken": csrf, ...(options.headers || {}) }
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "Something went wrong.");
  return data;
}
function setActiveHistory(id) {
  document.querySelectorAll(".history-item").forEach(el => el.classList.toggle("active", Number(el.dataset.id) === Number(id)));
}
function addHistoryItem(item) {
  historyEl.querySelector(".empty-history")?.remove();
  const button = document.createElement("button");
  button.className = "history-item";
  button.dataset.id = item.id;
  const title = document.createElement("em");
  title.textContent = item.title;
  button.innerHTML = '<span>◌</span>';
  button.appendChild(title);
  const del = document.createElement("b");
  del.className = "delete-chat";
  del.dataset.delete = item.id;
  del.textContent = "×";
  del.title = "Delete";
  button.appendChild(del);
  historyEl.prepend(button);
  setActiveHistory(item.id);
}
async function newConversation() {
  try {
    const data = await api("/api/conversations", { method: "POST", body: "{}" });
    activeConversation = data.id;
    messagesEl.innerHTML = "";
    messagesEl.hidden = true;
    welcome.hidden = false;
    addHistoryItem(data);
    promptEl.focus();
  } catch (err) { alert(err.message); }
}
async function openConversation(id) {
  try {
    const data = await api(`/api/conversations/${id}`);
    activeConversation = data.id;
    messagesEl.innerHTML = "";
    data.messages.forEach(m => addMessage(m.role, m.content));
    if (!data.messages.length) { messagesEl.hidden = true; welcome.hidden = false; }
    setActiveHistory(id);
  } catch (err) { alert(err.message); }
}
async function deleteConversation(id) {
  if (!confirm("Delete this conversation?")) return;
  try {
    await api(`/api/conversations/${id}`, { method: "DELETE" });
    document.querySelector(`.history-item[data-id="${id}"]`)?.remove();
    if (Number(activeConversation) === Number(id)) {
      activeConversation = null;
      messagesEl.innerHTML = "";
      messagesEl.hidden = true;
      welcome.hidden = false;
    }
    if (!historyEl.querySelector(".history-item")) historyEl.innerHTML = '<div class="empty-history">Your conversations will appear here.</div>';
  } catch (err) { alert(err.message); }
}
async function sendMessage(text) {
  const content = text.trim();
  if (!content) return;
  if (!activeConversation) await newConversation();
  if (!activeConversation) return;
  addMessage("user", content);
  promptEl.value = "";
  promptEl.style.height = "auto";
  sendBtn.disabled = true;
  addTyping();
  try {
    const data = await api(`/api/conversations/${activeConversation}/messages`, {
      method: "POST", body: JSON.stringify({ message: content })
    });
    removeTyping();
    addMessage("assistant", data.reply);
    const item = document.querySelector(`.history-item[data-id="${activeConversation}"] em`);
    if (item) item.textContent = data.title;
  } catch (err) {
    removeTyping();
    addMessage("assistant", `I couldn't complete that request. ${err.message}`);
  } finally {
    sendBtn.disabled = false;
    promptEl.focus();
  }
}
form.addEventListener("submit", e => { e.preventDefault(); sendMessage(promptEl.value); });
promptEl.addEventListener("keydown", e => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); }
});
promptEl.addEventListener("input", () => {
  promptEl.style.height = "auto";
  promptEl.style.height = `${Math.min(promptEl.scrollHeight, 160)}px`;
});
document.getElementById("new-chat").addEventListener("click", newConversation);
document.getElementById("mobile-menu").addEventListener("click", () => document.getElementById("sidebar").classList.toggle("open"));
historyEl.addEventListener("click", e => {
  const del = e.target.closest("[data-delete]");
  if (del) { e.stopPropagation(); deleteConversation(del.dataset.delete); return; }
  const item = e.target.closest(".history-item");
  if (item) openConversation(item.dataset.id);
});
document.querySelectorAll(".suggestions button").forEach(btn => btn.addEventListener("click", () => {
  promptEl.value = btn.dataset.prompt;
  promptEl.focus();
  promptEl.setSelectionRange(promptEl.value.length, promptEl.value.length);
}));
