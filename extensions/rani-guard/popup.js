const RANI_API = "http://127.0.0.1:8765";

async function loadPopup() {
  const el = document.getElementById("status");
  const list = document.getElementById("rulesList");
  try {
    const res = await fetch(`${RANI_API}/api/starter`);
    const data = await res.json();
    const rules = data.rules || [];
    el.textContent = `Connected (${data.engine}) · ${rules.length} rules`;
    el.style.color = "#1f6b4a";

    const saved = await chrome.storage.local.get("disabledRuleIds");
    const disabled = new Set(saved.disabledRuleIds || []);
    list.innerHTML = "";
    rules.forEach((r) => {
      const lbl = document.createElement("label");
      lbl.className = "rule-item";
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = !disabled.has(r.rule_id);
      cb.addEventListener("change", async () => {
        if (cb.checked) disabled.delete(r.rule_id);
        else disabled.add(r.rule_id);
        await chrome.storage.local.set({ disabledRuleIds: Array.from(disabled) });
      });
      const txt = document.createElement("span");
      txt.textContent = r.label;
      lbl.appendChild(cb);
      lbl.appendChild(txt);
      list.appendChild(lbl);
    });
  } catch (_) {
    el.textContent = "Local server offline. Run: rani ui";
    el.style.color = "#b83b2a";
    list.textContent = "";
  }
}

document.getElementById("scanBtn").addEventListener("click", async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (tab && tab.id) {
    chrome.tabs.sendMessage(tab.id, { action: "rani_scan_now" }, () => window.close());
  }
});

loadPopup();
