/* Rani Guard v0.2.0 content script — local-first, domain-cached, highlight-in-page.
 * Communicates strictly with http://127.0.0.1:8765 (zero cloud).
 */
(() => {
  const RANI_API = "http://127.0.0.1:8765";
  const AGREE_RE = /\b(i\s*agree|accept\s*(terms|all)?|sign\s*up|create\s*account)\b/i;
  const TERMS_RE = /\b(terms|privacy|agreement|policy|conditions|tos|eula)\b/i;
  const URL_HINT_RE = /(terms|privacy|legal|policy|tos|agreement|eula)/i;

  function simpleHash(str) {
    let h = 2166136261;
    for (let i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return (h >>> 0).toString(16);
  }

  function findTermsLinkNear(btn) {
    const scope = btn.closest("form, dialog, [role='dialog'], section") || document.body;
    const links = Array.from(scope.querySelectorAll("a[href]"));
    for (const a of links) {
      const txt = (a.textContent || "").trim();
      const href = a.href || "";
      if (TERMS_RE.test(txt) || URL_HINT_RE.test(href)) {
        try {
          const u = new URL(href, window.location.href);
          if (u.origin === window.location.origin) return u.toString();
        } catch (_) {}
      }
    }
    return null;
  }

  async function extractCandidateText(btn) {
    // 1. Prefer same-origin linked Terms/Privacy page near the Agree button
    const link = findTermsLinkNear(btn);
    if (link) {
      try {
        const res = await fetch(link, { credentials: "same-origin" });
        if (res.ok) {
          const html = await res.text();
          const doc = new DOMParser().parseFromString(html, "text/html");
          doc.querySelectorAll("script,style,nav,footer").forEach((el) => el.remove());
          const linkedText = (doc.body ? doc.body.innerText : "").trim();
          if (linkedText.length >= 80) {
            return { source: link, text: linkedText.slice(0, 15000) };
          }
        }
      } catch (_) {}
    }

    // 2. Fallback to visible page text when terms/privacy cues are present
    const body = (document.body ? document.body.innerText : "").trim();
    if (body.length < 40 || !TERMS_RE.test(body)) return null;
    return { source: window.location.hostname || "page.txt", text: body.slice(0, 12000) };
  }

  async function getEnabledRules() {
    const starterRes = await fetch(`${RANI_API}/api/starter`);
    const starter = await starterRes.json();
    const allRules = starter.rules || [];
    try {
      const saved = await chrome.storage.local.get("disabledRuleIds");
      const disabled = new Set(saved.disabledRuleIds || []);
      const filtered = allRules.filter((r) => !disabled.has(r.rule_id));
      return (filtered.length ? filtered : allRules).map((r) => r.text);
    } catch (_) {
      return allRules.map((r) => r.text);
    }
  }

  function highlightInPage(clause) {
    const needle = String(clause || "").slice(0, 48).trim();
    if (!needle) return false;
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (node.nodeValue && node.nodeValue.toLowerCase().includes(needle.toLowerCase())) {
        const parent = node.parentElement;
        if (!parent) continue;
        parent.scrollIntoView({ behavior: "smooth", block: "center" });
        const prevBg = parent.style.backgroundColor;
        const prevOutline = parent.style.outline;
        parent.style.backgroundColor = "#fde2de";
        parent.style.outline = "2px solid #b83b2a";
        setTimeout(() => {
          parent.style.backgroundColor = prevBg;
          parent.style.outline = prevOutline;
        }, 4000);
        return true;
      }
    }
    return false;
  }

  function createBadge(btn) {
    const badge = document.createElement("button");
    badge.type = "button";
    badge.textContent = "◌ Rani…";
    badge.style.cssText = [
      "margin-left:8px",
      "padding:4px 10px",
      "border-radius:999px",
      "font:600 11px/1.2 -apple-system,BlinkMacSystemFont,sans-serif",
      "cursor:pointer",
      "border:1px solid #b5aea0",
      "background:#f6f4ef",
      "color:#66635c",
      "vertical-align:middle",
      "transition:all 0.2s ease",
    ].join(";");
    btn.dataset.raniBadged = "1";
    btn.insertAdjacentElement("afterend", badge);
    return badge;
  }

  function styleBadge(badge, data, fromCache) {
    const count = (data.fractures || []).length;
    badge.textContent = count === 0 ? "● Rani: 0" : `● Rani: ${count}`;
    badge.title = `${count} collision(s)${fromCache ? " (cached)" : ""} — click to inspect`;
    badge.style.borderColor = count === 0 ? "#1f6b4a" : "#b83b2a";
    badge.style.background = count === 0 ? "#eef7f2" : "#fdf2f0";
    badge.style.color = count === 0 ? "#1f6b4a" : "#b83b2a";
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
      "width:370px",
      "max-height:72vh",
      "overflow:auto",
      "background:#ffffff",
      "color:#171717",
      "border:1px solid #d9d3c7",
      "border-radius:14px",
      "box-shadow:0 12px 32px rgba(0,0,0,0.16)",
      "padding:16px",
      "font:13px/1.45 -apple-system,BlinkMacSystemFont,sans-serif",
      "transition:opacity 0.28s ease, transform 0.28s ease",
    ].join(";");

    const fracs = data.fractures || [];
    const header = document.createElement("div");
    header.style.cssText = "display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;";
    const title = document.createElement("strong");
    title.textContent = `Rani Guard · ${fracs.length} fracture(s)`;
    const wipeBtn = document.createElement("button");
    wipeBtn.textContent = "Dissolve";
    wipeBtn.style.cssText = "border:1px solid #e4b6af;background:#fdf2f0;color:#b83b2a;border-radius:8px;padding:3px 9px;cursor:pointer;font-size:11px;font-weight:600;";
    wipeBtn.addEventListener("click", async () => {
      if (data.session_id) {
        try {
          await fetch(`${RANI_API}/api/dissolve`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ session_id: data.session_id }),
          });
        } catch (_) {}
      }
      panel.style.opacity = "0";
      panel.style.transform = "translateY(10px) scale(0.96)";
      setTimeout(() => panel.remove(), 260);
    });
    header.appendChild(title);
    header.appendChild(wipeBtn);
    panel.appendChild(header);

    if (!fracs.length) {
      const ok = document.createElement("div");
      ok.textContent = "EQUILIBRIUM — 0 collisions against your active rules.";
      ok.style.color = "#1f6b4a";
      panel.appendChild(ok);
    } else {
      fracs.slice(0, 8).forEach((f) => {
        const box = document.createElement("div");
        box.style.cssText = "border:1px solid #ead0cc;background:#fdf2f0;border-radius:10px;padding:9px 10px;margin-bottom:8px;font-size:12px;";
        const rEl = document.createElement("div");
        rEl.style.fontWeight = "600";
        rEl.textContent = `YOU: ${f.rule}`;
        const cEl = document.createElement("div");
        cEl.style.marginTop = "4px";
        cEl.textContent = `DOC (L${f.line}): ${f.clause}`;
        const hlBtn = document.createElement("button");
        hlBtn.textContent = "Highlight in page";
        hlBtn.style.cssText = "margin-top:6px;border:1px solid #d9d3c7;background:#fff;color:#171717;border-radius:6px;padding:2px 7px;font-size:11px;cursor:pointer;";
        hlBtn.addEventListener("click", () => highlightInPage(f.clause));
        box.appendChild(rEl);
        box.appendChild(cEl);
        box.appendChild(hlBtn);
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
    const btn = buttons[0];
    if (btn.dataset.raniBadged) return;

    const extracted = await extractCandidateText(btn);
    if (!extracted) return;

    const badge = createBadge(btn);
    try {
      const rules = await getEnabledRules();
      const cacheKey = `rani_cache_${simpleHash(extracted.source + "|" + extracted.text + "|" + rules.join("|"))}`;
      try {
        const hit = await chrome.storage.local.get(cacheKey);
        if (hit && hit[cacheKey]) {
          styleBadge(badge, hit[cacheKey], true);
          badge.addEventListener("click", (e) => {
            e.preventDefault();
            e.stopPropagation();
            togglePopover(hit[cacheKey]);
          });
          return;
        }
      } catch (_) {}

      const res = await fetch(`${RANI_API}/api/cross`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ rules, filename: extracted.source, text: extracted.text }),
      });
      const data = await res.json();
      if (data.error) throw new Error(data.error);
      try {
        await chrome.storage.local.set({ [cacheKey]: data });
      } catch (_) {}
      styleBadge(badge, data, false);
      badge.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();
        togglePopover(data);
      });
    } catch (_) {
      badge.remove();
      delete btn.dataset.raniBadged;
    }
  }

  chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    if (msg && msg.action === "rani_scan_now") {
      scanPage().then(() => sendResponse({ ok: true }));
      return true;
    }
    return false;
  });

  setTimeout(scanPage, 1000);
})();
