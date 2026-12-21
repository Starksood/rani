const RANI_API = "http://127.0.0.1:8765";

async function checkServer() {
  const el = document.getElementById("status");
  try {
    const res = await fetch(`${RANI_API}/api/starter`);
    const data = await res.json();
    el.textContent = `Connected (${data.engine}) · ${(data.rules || []).length} rules active`;
    el.style.color = "#1f6b4a";
  } catch (_) {
    el.textContent = "Local server offline. Run: rani ui";
    el.style.color = "#b83b2a";
  }
}

document.getElementById("scanBtn").addEventListener("click", async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (tab && tab.id) {
    chrome.tabs.sendMessage(tab.id, { action: "rani_scan_now" }, () => window.close());
  }
});

checkServer();
