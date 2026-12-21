# Rani Guard (Browser Extension)

**Local-first Manifest V3 extension** — flags Terms & Conditions clauses that break your rules right before you click **I Agree**.

- **Zero cloud:** talks exclusively to your local Rani server (`http://127.0.0.1:8765`).
- **One-click wipe:** calls `/api/dissolve` when you close/wipe the popover.

## Install (Unpacked)
1. Start Rani locally: `rani ui`
2. Open `chrome://extensions` (or Brave / Edge / Arc)
3. Enable **Developer Mode**
4. Click **Load unpacked** → select `extensions/rani-guard/`
