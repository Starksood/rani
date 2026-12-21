/* Rani Guard content script — talks ONLY to local http://127.0.0.1:8765 */
(() => {
  const RANI_API = "http://127.0.0.1:8765";
  const AGREE_RE = /\b(i\s*agree|accept\s*(terms|all)?|sign\s*up|create\s*account)\b/i;
  const TERMS_RE = /terms|privacy|agreement|policy|conditions/i;

  function findCandidateText() {
    const body = document.body ? document.body.innerText : "";
    if (!body || body.length < 40) return null;
    if (!TERMS_RE.test(body)) return null;
    return body.slice(0, 12000);
  }

  function renderBadge(targetBtn, data) {
    if (!targetBtn || targetBtn.dataset.raniBadged) return;
    targetBtn.dataset.raniBadged = "1";

    const count = (data.fractures || []).length;
    const badge = document.createElement("button");
    badge.type = "button";
    badge.textContent = count === 0 ? "● Rani: 0" : `● Rani: ${count}`;
    badge.title = count === 0 ? "0 collisions with your rules" : "Click to inspect colliding clauses";
    badge.style.cssText = [
      "margin-left:8px",
      "padding:4px 9px",
      "border-radius:999px",
      "font:600 11px/1.2 -apple-system,BlinkMacSystemFont,sans-serif",
      "cursor:pointer",
      "border:1px solid " + (count === 0 ? "#1f6b4a" : "#b83b2a"),
      "background:" + (count === 0 ? "#eef7f2" : "#fdf2f0"),
      "color:" + (count === 0 ? "#1f6b4a" : "#b83b2a"),
      "vertical-align:middle",
    ].join(";");

    badge.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      togglePopover(data);
    });
    targetBtn.insertAdjacentElement("afterend", badge);
  }

  function togglePopover(data) {
    const existing = document.getElementById("rani-guard-popover");
    if (existing) {
      existing.remove();
      return;
    }
    const panel = document.createElement("div");
    panel.id = "rani-guard-popover";
    panel.style.cssText = [
      "position:fixed",
      "right:18px",
      "bottom:18px",
      "z-index:2147483647",
      "width:360px",
      "max-height:70vh",
      "overflow:auto",
      "background:#ffffff",
      "color:#171717",
      "border:1px solid #d9d3c7",
      "border-radius:14px",
      "box-shadow:0 12px 32px rgba(0,0,0,0.16)",
      "padding:16px",
      "font:13px/1.45 -apple-system,BlinkMacSystemFont,sans-serif",
    ].join(";");

    const fracs = data.fractures || [];
    const header = document.createElement("div");
    header.style.cssText = "display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;";
    header.innerHTML = `<strong>Rani Guard · ${fracs.length} fracture(s)</strong>`;
    const closeBtn = document.createElement("button");
    closeBtn.textContent = "Wipe";
    closeBtn.style.cssText = "border:1px solid #e4b6af;background:#fdf2f0;color:#b83b2a;border-radius:8px;padding:3px 8px;cursor:pointer;font-size:11px;font-weight:600;";
    closeBtn.addEventListener("click", async () => {
      if (data.session_id) {
        try {
          await fetch(`${RANI_API}/api/dissolve`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ session_id: data.session_id }),
          });
        } catch (_) {}
      }
      panel.remove();
    });
    header.appendChild(closeBtn);
    panel.appendChild(header);

    if (!fracs.length) {
      const ok = document.createElement("div");
      ok.textContent = "EQUILIBRIUM — 0 collisions found against your rules.";
      ok.style.color = "#1f6b4a";
      panel.appendChild(ok);
    } else {
      fracs.slice(0, 6).forEach((f) => {
        const box = document.createElement("div");
        box.style.cssText = "border:1px solid #ead0cc;background:#fdf2f0;border-radius:10px;padding:8px 10px;margin-bottom:8px;font-size:12px;";
        const rEl = document.createElement("div");
        rEl.style.fontWeight = "600";
        rEl.textContent = `YOU: ${f.rule}`;
        const cEl = document.createElement("div");
        cEl.style.marginTop = "4px";
        cEl.textContent = `DOC (L${f.line}): ${f.clause}`;
        box.appendChild(rEl);
        box.appendChild(cEl);
        panel.appendChild(box);
      });
    }
    document.body.appendChild(panel);
  }

  async function scanPage() {
    const buttons = Array.from(document.querySelectorAll("button, input[type='submit'], a")).filter((el) =>
      AGREE_RE.test((el.textContent || el.value || "").trim())
    );
    if (!buttons.length) return;
    const text = findCandidateText();
    if (!text) return;

    try {
      const starterRes = await fetch(`${RANI_API}/api/starter`);
      const starter = await starterRes.json();
      const rules = (starter.rules || []).map((r) => r.text);
      const res = await fetch(`${RANI_API}/api/cross`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          rules,
          filename: window.location.hostname || "page.txt",
          text,
        }),
      });
      const data = await res.json();
      if (!data.error) renderBadge(buttons[0], data);
    } catch (_) {
      // Local Rani server not running — stay completely silent.
    }
  }

  chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    if (msg && msg.action === "rani_scan_now") {
      scanPage().then(() => sendResponse({ ok: true }));
      return true;
    }
    return false;
  });

  setTimeout(scanPage, 1200);
})();
