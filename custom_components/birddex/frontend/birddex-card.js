/* Birddex dashboard card: type: custom:birddex-card */

const T = {
  pl: { title: "Birddex", caught: n => `${n} złapanych gatunków`, collected: (n, t) => `${n} / ${t} gatunków w kolekcji`,
        visits: n => `${n}× w karmniku`, seen: "👁 widziany", last: "ostatnio", empty: "Jeszcze nikt nie przyleciał.",
        loading: "Ładowanie…", not_loaded: "Birddex nie jest skonfigurowany.", locale: "pl-PL",
        open: "Otwórz Birddex" },
  en: { title: "Birddex", caught: n => `${n} species caught`, collected: (n, t) => `${n} / ${t} species collected`,
        visits: n => `${n}× at the feeder`, seen: "👁 seen", last: "last", empty: "No visitors yet.",
        loading: "Loading…", not_loaded: "Birddex is not set up.", locale: "en-GB",
        open: "Open Birddex" },
};
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const norm = s => String(s || "").trim().toLowerCase();

class BirddexCard extends HTMLElement {
  static getStubConfig() { return { show: "caught", sort: "recent", limit: 9, columns: 3 }; }

  // used by the visual card editor (HA 2024.11+)
  static getConfigForm() {
    return {
      schema: [
        { name: "title", selector: { text: {} } },
        { name: "show", selector: { select: { mode: "dropdown", options: [
          { value: "caught", label: "Caught by the camera" },
          { value: "collected", label: "Caught + seen" },
          { value: "seen", label: "Seen (binoculars)" },
          { value: "feeder", label: "Feeder birds (incl. not caught)" } ] } } },
        { name: "sort", selector: { select: { mode: "dropdown", options: [
          { value: "recent", label: "Most recent" }, { value: "visits", label: "Most visits" },
          { value: "number", label: "Birddex number" } ] } } },
        { name: "limit", selector: { number: { min: 1, max: 100, mode: "box" } } },
        { name: "columns", selector: { number: { min: 1, max: 8, mode: "box" } } },
        { name: "show_header", selector: { boolean: {} } },
      ],
    };
  }

  setConfig(config) {
    this._config = { show: "caught", sort: "recent", limit: 9, columns: 3, show_header: true, ...config };
    if (this._data) this._render();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this._start();
  }

  getCardSize() { return 1 + Math.ceil((this._config?.limit || 9) / (this._config?.columns || 3)) * 3; }
  getGridOptions() { return { columns: 12, min_columns: 6, rows: "auto" }; }

  connectedCallback() { if (this._hass && !this._unsub) this._start(); }
  disconnectedCallback() {
    if (this._unsub) { this._unsub.then(u => u && u()).catch(() => {}); this._unsub = null; }
  }

  get t() {
    const cfg = this._config?.language || this._data?.language || "auto";
    const lang = cfg === "auto" ? ((this._hass?.language || "en").startsWith("pl") ? "pl" : "en") : cfg;
    return Object.assign({ lang }, T[lang] || T.en);
  }

  _start() {
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._load();
    this._unsub = this._hass.connection
      .subscribeMessage(() => { clearTimeout(this._tm); this._tm = setTimeout(() => this._load(), 500); },
                        { type: "birddex/subscribe" })
      .catch(() => null);
  }

  async _load() {
    try {
      this._data = await this._hass.connection.sendMessagePromise({ type: "birddex/data" });
      this._error = null;
    } catch (e) {
      this._error = e.code === "not_loaded" ? this.t.not_loaded : (e.message || String(e));
    }
    this._render();
  }

  _items() {
    const d = this._data, c = this._config;
    const species = d.dex?.species || [];
    const byName = {}, bySci = {};
    for (const s of species) { bySci[s.scientific] = s; for (const n of s.match_names || []) byName[n] = s; }
    const lang = this.t.lang;
    const nameOf = (s, b) => s?.names?.[lang] || s?.names?.en || (lang === "en" ? b?.name : b?.name_local) || b?.name;
    const url = (rel, v) => rel ? `${d.files_url}/${rel}${v ? "?v=" + encodeURIComponent(v) : ""}` : "";

    const caught = new Map();
    for (const b of Object.values(d.birds || {})) {
      const s = bySci[b.scientific] || byName[norm(b.name)];
      const key = s ? s.scientific : "x:" + b.name;
      const prev = caught.get(key);
      if (prev) { prev.count += b.count; if (b.last_seen > prev.last) Object.assign(prev, { last: b.last_seen, photo: url(b.photo, b.photo_ts) || prev.photo }); continue; }
      caught.set(key, { s, name: nameOf(s, b), no: s?.no ?? 9999, count: b.count, last: b.last_seen,
                        photo: url(b.photo, b.photo_ts) || url(s?.image), caught: true });
    }
    const seenItem = (sci, v) => { const s = bySci[sci]; return { s, name: nameOf(s) || v.name || sci, no: s?.no ?? 9999,
      count: 0, last: v.date, photo: url(s?.image), seen: true }; };

    let items = [];
    if (c.show === "caught") items = [...caught.values()];
    else if (c.show === "seen") items = Object.entries(d.seen || {}).map(([k, v]) => seenItem(k, v));
    else if (c.show === "collected") {
      items = [...caught.values()];
      for (const [k, v] of Object.entries(d.seen || {})) if (!caught.has(k)) items.push(seenItem(k, v));
    } else if (c.show === "feeder") {
      items = species.filter(s => s.feeder).map(s => caught.get(s.scientific) ||
        (d.seen?.[s.scientific] ? seenItem(s.scientific, d.seen[s.scientific])
                                : { s, name: nameOf(s), no: s.no, count: 0, last: "", photo: url(s.image), missing: true }));
    }
    const cmp = { recent: (a, b) => (b.last || "").localeCompare(a.last || "") || a.no - b.no,
                  visits: (a, b) => b.count - a.count || a.no - b.no, number: (a, b) => a.no - b.no }[c.sort] || (() => 0);
    return items.sort(cmp).slice(0, Number(c.limit) || 9);
  }

  _render() {
    if (!this.shadowRoot || !this._config) return;
    const t = this.t, c = this._config;
    let body;
    if (this._error) body = `<div class="msg">${esc(this._error)}</div>`;
    else if (!this._data) body = `<div class="msg">${esc(t.loading)}</div>`;
    else {
      const items = this._items();
      const fmt = iso => iso ? new Date(iso.length === 10 ? iso + "T12:00" : iso)
        .toLocaleString(t.locale, { day: "2-digit", month: "2-digit", hour: iso.length === 10 ? undefined : "2-digit", minute: iso.length === 10 ? undefined : "2-digit" }) : "";
      body = items.length ? `<div class="grid" style="grid-template-columns:repeat(${Number(c.columns) || 3},1fr)">${items.map(i => `
        <div class="tile ${i.caught ? "caught" : i.seen ? "seen" : "missing"}">
          <div class="img" style="background-image:url('${esc(i.photo)}')"></div>
          ${i.no < 9999 ? `<span class="no">#${String(i.no).padStart(3, "0")}</span>` : ""}
          <div class="name">${esc(i.name)}</div>
          <div class="meta">${i.caught ? esc(t.visits(i.count)) + "<br>" + esc(t.last) + " " + esc(fmt(i.last)) : i.seen ? esc(t.seen) + " " + esc(fmt(i.last)) : "&nbsp;"}</div>
        </div>`).join("")}</div>` : `<div class="msg">${esc(t.empty)}</div>`;
    }
    const d = this._data;
    let sub = "";
    if (d && !this._error) {
      const species = d.dex?.species || [];
      const caughtSci = new Set(Object.values(d.birds || {}).map(b => b.scientific).filter(Boolean));
      const collected = species.filter(s => caughtSci.has(s.scientific) || d.seen?.[s.scientific]).length;
      sub = c.show === "caught" ? t.caught(Object.keys(d.birds || {}).length) : t.collected(collected, species.length);
    }
    this.shadowRoot.innerHTML = `
      <style>
        ha-card { padding: 12px; }
        .head { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; margin: 0 2px 10px; cursor: pointer; }
        .title { font-size: 18px; font-weight: 600; }
        .sub { color: var(--secondary-text-color); font-size: 13px; }
        .grid { display: grid; gap: 8px; }
        .tile { position: relative; border-radius: 10px; overflow: hidden; background: var(--secondary-background-color);
                border: 2px solid transparent; cursor: pointer; }
        .tile.caught { border-color: #e3483f; } .tile.seen { border-color: #2a9d8f; }
        .img { aspect-ratio: 4/3; background: #0c0e11 center/cover no-repeat; }
        .missing .img { filter: grayscale(1) brightness(.45); }
        .no { position: absolute; top: 4px; left: 5px; font: 600 10px ui-monospace, monospace; color: #fff;
              background: rgba(0,0,0,.6); padding: 1px 5px; border-radius: 5px; }
        .name { font-weight: 600; font-size: 13px; padding: 5px 7px 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .missing .name { color: var(--secondary-text-color); }
        .meta { color: var(--secondary-text-color); font-size: 11px; padding: 0 7px 6px; line-height: 1.35; }
        .msg { color: var(--secondary-text-color); padding: 12px 4px; }
      </style>
      <ha-card>
        ${c.show_header !== false ? `<div class="head" title="${esc(t.open)}"><span class="title">🐦 ${esc(c.title || t.title)}</span><span class="sub">${esc(sub)}</span></div>` : ""}
        ${body}
      </ha-card>`;
    this.shadowRoot.querySelectorAll(".head, .tile").forEach(el => el.onclick = () => {
      history.pushState(null, "", "/birddex");
      window.dispatchEvent(new CustomEvent("location-changed"));
    });
  }
}

if (!customElements.get("birddex-card")) customElements.define("birddex-card", BirddexCard);
window.customCards = window.customCards || [];
if (!window.customCards.some(c => c.type === "birddex-card")) {
  window.customCards.push({ type: "birddex-card", name: "Birddex", preview: false,
    description: "Birds caught by your Birdfy feeder (and seen through binoculars)." });
}
