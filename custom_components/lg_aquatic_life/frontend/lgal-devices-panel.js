// SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
// SPDX-License-Identifier: GPL-3.0-or-later
//
// Sidebar panel "LG Aquatic Life": the device's own web interface through Home Assistant
// (ui_proxy.py). Only devices with the option "Web interface in the sidebar" are listed; the
// device asks for its own admin password as when opened directly.

const STORE = "lgal-devices-panel.entry";
const TEXT = {
  en: {
    none: "No device shows its web interface here yet. Turn it on under Settings → Devices & services → LG Aquatic Life → Configure.",
    error: "The devices could not be loaded",
    retry: "Retry",
    device: "Device",
  },
  de: {
    none: "Noch kein Gerät zeigt hier seine Weboberfläche. Einschalten unter Einstellungen → Geräte & Dienste → LG Aquatic Life → Konfigurieren.",
    error: "Die Geräte konnten nicht geladen werden",
    retry: "Erneut versuchen",
    device: "Gerät",
  },
};

class LgalDevicesPanel extends HTMLElement {
  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (this._menu) this._menu.hass = hass;
    if (first) this._start();
  }

  set narrow(narrow) {
    this._narrow = narrow;
    if (this._menu) this._menu.narrow = narrow;
  }

  _t(key) {
    return (TEXT[(this._hass.language || "en").slice(0, 2)] || TEXT.en)[key];
  }

  _start() {
    const root = this.attachShadow({ mode: "open" });
    root.innerHTML = `
      <style>
        :host { display: flex; flex-direction: column; height: 100vh; background: var(--primary-background-color); }
        .toolbar { display: flex; align-items: center; gap: 12px; box-sizing: border-box; height: var(--header-height, 56px);
          padding: 0 12px; flex: none; background: var(--app-header-background-color); color: var(--app-header-text-color, var(--text-primary-color));
          border-bottom: var(--app-header-border-bottom, none); }
        .title { flex: 1; font-size: var(--ha-font-size-xl, 20px); font-weight: var(--ha-font-weight-normal, 400);
          overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
        select { font: inherit; color: inherit; background: transparent; border: 1px solid currentColor; border-radius: 4px;
          padding: 4px 8px; max-width: 50%; }
        select option { color: var(--primary-text-color); background: var(--card-background-color); }
        iframe { flex: 1; width: 100%; border: 0; display: block; background: var(--primary-background-color); }
        .msg { padding: 24px; color: var(--primary-text-color); max-width: 640px; line-height: 1.5; }
        .msg button { margin-top: 12px; font: inherit; padding: 6px 14px; cursor: pointer; }
      </style>
      <div class="toolbar"><ha-menu-button></ha-menu-button><div class="title">LG Aquatic Life</div>
        <select hidden></select></div>
      <div class="msg"></div>`;
    this._menu = root.querySelector("ha-menu-button");
    this._menu.hass = this._hass;
    this._menu.narrow = this._narrow;
    this._select = root.querySelector("select");
    this._select.setAttribute("aria-label", this._t("device"));
    this._select.onchange = () => this._show(this._select.value);
    this._onVisible = () => { if (document.visibilityState === "visible") this._renew().catch(() => {}); };
    document.addEventListener("visibilitychange", this._onVisible);
    this._load();
  }

  // the cookie for the device pages; renewed while the panel is open
  async _renew() {
    const r = await this._hass.callApi("POST", "lg_aquatic_life/ui_session");
    clearTimeout(this._timer);
    this._timer = setTimeout(() => this._renew().catch(() => {}), (r.renew_s || 300) * 1000);
    return r;
  }

  async _load() {
    try {
      const { devices } = await this._renew();
      this._select.innerHTML = "";
      for (const d of devices) this._select.append(new Option(d.title, d.entry_id));
      this._select.hidden = devices.length < 2;
      if (!devices.length) return this._message(this._t("none"));
      let id = null;
      try { id = localStorage.getItem(STORE); } catch (e) { /* private mode */ }
      this._show(devices.some((d) => d.entry_id === id) ? id : devices[0].entry_id);
    } catch (e) {
      this._message(`${this._t("error")}: ${e.message || e.body?.message || e.error || e}`, true);
    }
  }

  _message(text, retry = false) {
    const msg = document.createElement("div");
    msg.className = "msg";
    msg.textContent = text;
    if (retry) {
      const b = document.createElement("button");
      b.textContent = this._t("retry");
      b.onclick = () => this._load();
      msg.append(document.createElement("br"), b);
    }
    this.shadowRoot.querySelector("iframe, .msg").replaceWith(msg);
  }

  _show(entryId) {
    this._select.value = entryId;
    try { localStorage.setItem(STORE, entryId); } catch (e) { /* private mode */ }
    const frame = document.createElement("iframe");
    frame.title = this._select.selectedOptions[0]?.text || "LG Aquatic Life";
    frame.allow = "clipboard-write";
    frame.src = `/api/lg_aquatic_life/ui/${encodeURIComponent(entryId)}/`;
    this.shadowRoot.querySelector("iframe, .msg").replaceWith(frame);
  }

  disconnectedCallback() {
    clearTimeout(this._timer);
    document.removeEventListener("visibilitychange", this._onVisible);
  }

  connectedCallback() {
    // back on the panel after another page: renew at once (the timer may have been throttled)
    if (this._hass && this.shadowRoot) {
      document.addEventListener("visibilitychange", this._onVisible);
      this._renew().catch(() => {});
    }
  }
}

customElements.define("lgal-devices-panel", LgalDevicesPanel);
