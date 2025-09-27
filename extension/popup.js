const serverEl = document.getElementById("serverUrl");
const outputEl = document.getElementById("output");
const statusEl = document.getElementById("status");

let agentTurns = []; // transcript memory for agent

function setStatus(msg, type = "") {
  statusEl.textContent = msg;
  statusEl.className = type;
}

function renderPretty(markdown) {
  let html = markdown
    .replace(/\*\*(.*?)\*\*/g, "<b>$1</b>")
    .replace(/```([\s\S]*?)```/g, "<pre>$1</pre>")
    .replace(/\n/g, "<br>");
  outputEl.innerHTML = html;
}

async function saveServerUrl() {
  const url = serverEl.value.trim();
  if (chrome?.storage) {
    await chrome.storage.local.set({ serverUrl: url });
  }
  return url;
}

async function loadServerUrl() {
  if (chrome?.storage) {
    const data = await chrome.storage.local.get("serverUrl");
    if (data.serverUrl) {
      serverEl.value = data.serverUrl;
    }
  }
}

// ---------- Summarize ----------
async function summarizePage() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  chrome.scripting.executeScript(
    { target: { tabId: tab.id }, func: () => document.body.innerText },
    async (results) => {
      const text = results[0].result;
      await sendToServer("/summarize", { text });
    }
  );
}

async function summarizeYoutube() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const url = tab.url;
  await sendToServer("/summarize_youtube", { url });
}

// ---------- Translate ----------
async function translateText() {
  const text = document.getElementById("translateText").value;
  const lang = document.getElementById("targetLang").value;
  await sendToServer("/translate", { text, target_lang: lang });
}

// ---------- Agentic Stock Research ----------
async function runAgentResearch() {
  const base = (await saveServerUrl()).replace(/\/+$/, "");
  const ticker = (document.getElementById("agentTicker").value || "AAPL").toUpperCase();
  const days = parseInt(document.getElementById("agentDays").value || "30", 10);

  const body = {
    query: `Find the news about ${ticker} in the last ${days} days and link it with daily stock price changes.`,
    ticker,
    days,
    turns: agentTurns
  };

  const res = await fetch(base + "/agent", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  });

  if (!res.ok) throw new Error(`Agent error ${res.status}`);
  const data = await res.json();
  agentTurns = data.turns || [];
  renderPretty(data.pretty || "");
}

// ---------- Helper ----------
async function sendToServer(endpoint, body) {
  const base = (await saveServerUrl()).replace(/\/+$/, "");
  const res = await fetch(base + endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  });
  if (!res.ok) throw new Error(`Error ${res.status}`);
  const data = await res.json();
  renderPretty(data.summary || data.translation || data.pretty || JSON.stringify(data, null, 2));
}

// ---------- Event Listeners ----------
document.getElementById("summarizePage")?.addEventListener("click", async () => {
  try { setStatus("Summarizing page…"); await summarizePage(); setStatus("Done.", "ok"); }
  catch (e) { setStatus(e.message, "err"); }
});

document.getElementById("summarizeYoutube")?.addEventListener("click", async () => {
  try { setStatus("Summarizing YouTube…"); await summarizeYoutube(); setStatus("Done.", "ok"); }
  catch (e) { setStatus(e.message, "err"); }
});

document.getElementById("translateBtn")?.addEventListener("click", async () => {
  try { setStatus("Translating…"); await translateText(); setStatus("Done.", "ok"); }
  catch (e) { setStatus(e.message, "err"); }
});

document.getElementById("runAgent")?.addEventListener("click", async () => {
  try { setStatus("Running agent…"); await runAgentResearch(); setStatus("Agent done.", "ok"); }
  catch (e) { setStatus(e.message, "err"); }
});

// ---------- Init ----------
loadServerUrl();
