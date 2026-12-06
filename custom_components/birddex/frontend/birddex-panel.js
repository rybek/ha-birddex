/* Birddex panel for Home Assistant. No build step, no dependencies. */

const I18N = {
  pl: {
    all: "Wszystkie", feeder: "Karmnik", caught: "📷 Złapane", seen: "👁 Widziane", missing: "Do złapania",
    search: "Szukaj (PL / EN / łac.)",
    sort_no: "Nr", sort_recent: "Ostatnio spotkane", sort_visits: "Najwięcej wizyt", sort_rarity: "Rzadkość", sort_name: "Nazwa",
    stats: (got, total, cam, seenOnly, fGot, fTotal) =>
      `Kolekcja ${got} / ${total} gatunków w okolicy (📷 ${cam} z karmnika, 👁 ${seenOnly} tylko widziane) · karmnik ${fGot} / ${fTotal}`,
    extra_count: n => ` · +${n} spoza listy`,
    tiers: { common: "pospolity", uncommon: "niepospolity", rare: "rzadki", legendary: "legendarny" },
    feeder_tag: "karmnik", empty: "Nic tu nie ma.",
    extra_title: n => `Złapane, ale spoza listy okolicy (${n})`,
    extra_help: "Tego gatunku nie ma na liście okolicy albo nazwa z Birdfy nie została dopasowana.",
    status: "status", st_both: "📷 + 👁", st_caught: "📷 złapany", st_seen: "👁 widziany",
    visits: "wizyt w karmniku", first: "pierwsza wizyta", records: n => `${n} obserwacji w okolicy (GBIF)`,
    your_feeder: "Twój karmnik", reference: "Zdjęcie wzorcowe",
    seen_on: d => `👁 Widziany ${d}`, unsee: "Usuń z widzianych", see: "👁 Widziałem", where: "Gdzie? (opcjonalnie)",
    saving: "Zapisuję…", save_failed: "Nie udało się zapisać: ",
    no_desc: "Brak opisu.", desc_fallback: "Brak opisu w tym języku, pokazano angielski.",
    birda_search: "Birda (szukaj)",
    credit: "Opis i zdjęcie wzorcowe: BirdNET+ Taxonomy (CC BY-SA 4.0)",
    building: (d, t) => `Pobieram listę ptaków z okolicy… ${t ? `${d} / ${t}` : ""}`,
    build_error: e => `Nie udało się pobrać listy gatunków: ${e}`,
    no_dex: "Lista gatunków jeszcze nie jest gotowa.",
    rebuild: "Przebuduj listę", footer: (a, g) => `Okolica: ${a.radius_km} km od ${a.lat}, ${a.lng}, obserwacje od ${a.since} r. Lista z ${g}. Dane: GBIF.org, BirdNET+ Taxonomy.`,
    locale: "pl-PL",
  },
  en: {
    all: "All", feeder: "Feeder", caught: "📷 Caught", seen: "👁 Seen", missing: "To catch",
    search: "Search (EN / PL / Latin)",
    sort_no: "No.", sort_recent: "Recently met", sort_visits: "Most visits", sort_rarity: "Rarity", sort_name: "Name",
    stats: (got, total, cam, seenOnly, fGot, fTotal) =>
      `Collection ${got} / ${total} local species (📷 ${cam} at the feeder, 👁 ${seenOnly} seen only) · feeder ${fGot} / ${fTotal}`,
    extra_count: n => ` · +${n} not on the list`,
    tiers: { common: "common", uncommon: "uncommon", rare: "rare", legendary: "legendary" },
    feeder_tag: "feeder", empty: "Nothing here.",
    extra_title: n => `Caught, but not on the local list (${n})`,
    extra_help: "This species is not on the local list, or its Birdfy name was not matched.",
    status: "status", st_both: "📷 + 👁", st_caught: "📷 caught", st_seen: "👁 seen",
    visits: "feeder visits", first: "first visit", records: n => `${n} local records (GBIF)`,
    your_feeder: "Your feeder", reference: "Reference photo",
    seen_on: d => `👁 Seen ${d}`, unsee: "Remove from seen", see: "👁 I saw it", where: "Where? (optional)",
    saving: "Saving…", save_failed: "Could not save: ",
    no_desc: "No description.", desc_fallback: "No description in this language, showing Polish.",
    birda_search: "Birda (search)",
    credit: "Description and reference photo: BirdNET+ Taxonomy (CC BY-SA 4.0)",
    building: (d, t) => `Downloading the local bird list… ${t ? `${d} / ${t}` : ""}`,
    build_error: e => `Could not download the species list: ${e}`,
    no_dex: "The species list is not ready yet.",
    rebuild: "Rebuild list", footer: (a, g) => `Area: ${a.radius_km} km around ${a.lat}, ${a.lng}, records since ${a.since}. List from ${g}. Data: GBIF.org, BirdNET+ Taxonomy.`,
    locale: "en-GB",
  },
};
I18N.pl.desc_fallback = "Brak polskiego opisu, pokazano angielski.";
const TIER_ORDER = { common: 0, uncommon: 1, rare: 2, legendary: 3 };

const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const norm = s => String(s || "").trim().toLowerCase();
const slug = s => norm(s).normalize("NFKD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");

const STYLE = `
  :host { display: block; min-height: 100vh; background: var(--primary-background-color, #111418);
          color: var(--primary-text-color, #e8ecf1); --accent: #e3483f; --seen: #2a9d8f;
          --card: var(--card-background-color, #222831); --line: var(--divider-color, #2f3742);
          --muted: var(--secondary-text-color, #8b95a3);
          --common: #6b7785; --uncommon: #3f9e5a; --rare: #3a7bd5; --legendary: #d4a017;
          font: 14px/1.45 var(--paper-font-body1_-_font-family, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif); }
  * { box-sizing: border-box; }
  header { position: sticky; top: 0; z-index: 5; background: var(--app-header-background-color, var(--primary-background-color));
           color: var(--app-header-text-color, inherit); padding: 10px 16px; border-bottom: 1px solid var(--line); }
  .top { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
  .menu { background: none; border: 0; color: inherit; font-size: 22px; cursor: pointer; padding: 0 4px; }
  h1 { margin: 0; font-size: 20px; letter-spacing: .5px; font-weight: 600; }
  h1 span { color: var(--accent); }
  .progress { flex: 1; min-width: 200px; }
  .bar { height: 8px; background: var(--card); border-radius: 4px; overflow: hidden; }
  .bar i { display: block; height: 100%; background: var(--accent); width: 0; transition: width .4s; }
  .stats { color: var(--muted); font-size: 12px; margin-top: 4px; }
  .controls { display: flex; gap: 8px; margin-top: 10px; flex-wrap: wrap; align-items: center; }
  .chip { background: var(--card); border: 1px solid var(--line); color: var(--primary-text-color, inherit);
          padding: 5px 11px; border-radius: 14px; cursor: pointer; font-size: 13px; }
  .chip.on { background: var(--accent); border-color: var(--accent); color: #fff; }
  input, select { background: var(--card); border: 1px solid var(--line); color: inherit;
                  padding: 5px 9px; border-radius: 8px; font-size: 13px; font-family: inherit; }
  input[type=search] { flex: 1; min-width: 140px; }
  main { padding: 14px 16px 30px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 12px; }
  .card { background: var(--card); border-radius: 12px; overflow: hidden; cursor: pointer;
          border: 2px solid transparent; transition: transform .12s; position: relative;
          box-shadow: var(--ha-card-box-shadow, none); }
  .card:hover { transform: translateY(-2px); }
  .card.caught { border-color: var(--accent); }
  .card.seen { border-color: var(--seen); }
  .card .img { aspect-ratio: 3/2; background: #0c0e11 center/cover no-repeat; }
  .card:not(.caught):not(.seen) .img { filter: grayscale(1) brightness(.45) contrast(1.1); }
  .card.seen .img { filter: saturate(.8); }
  .card .no { position: absolute; top: 6px; left: 8px; font: 600 11px ui-monospace, monospace; color: #fff;
              background: rgba(0,0,0,.6); padding: 1px 6px; border-radius: 6px; }
  .card .ball { position: absolute; top: 6px; right: 8px; font-size: 11px; color: #fff;
                background: var(--accent); padding: 1px 7px; border-radius: 6px; font-weight: 600; }
  .card .ball.eye { background: var(--seen); }
  .card .body { padding: 7px 9px 9px; }
  .card .n1 { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .card:not(.caught):not(.seen) .n1 { color: var(--muted); }
  .card .n2 { color: var(--muted); font-size: 11px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .tier { display: inline-block; font-size: 10px; text-transform: uppercase; letter-spacing: .6px;
          padding: 1px 6px; border-radius: 5px; margin-top: 5px; color: #fff; }
  .t-common { background: var(--common); } .t-uncommon { background: var(--uncommon); }
  .t-rare { background: var(--rare); } .t-legendary { background: var(--legendary); color: #222; }
  h2 { font-size: 15px; margin: 24px 0 10px; color: var(--muted); font-weight: 600; }
  .empty { color: var(--muted); padding: 30px 0; text-align: center; }
  .notice { background: rgba(212,160,23,.15); border: 1px solid rgba(212,160,23,.4); padding: 10px 14px;
            border-radius: 10px; margin-bottom: 12px; display: flex; gap: 10px; align-items: center; justify-content: space-between; }
  dialog { border: 0; padding: 0; border-radius: 14px; background: var(--card); color: inherit;
           width: min(720px, 94vw); max-height: 92vh; }
  dialog::backdrop { background: rgba(0,0,0,.7); }
  .d-imgs { display: grid; grid-template-columns: 1fr; gap: 2px; background: #000; }
  .d-imgs.two { grid-template-columns: 1fr 1fr; }
  .d-imgs figure { margin: 0; position: relative; }
  .d-imgs img { width: 100%; aspect-ratio: 3/2; object-fit: cover; display: block; }
  .d-imgs figcaption { position: absolute; bottom: 0; left: 0; right: 0; font-size: 11px; color: #fff;
                       background: linear-gradient(transparent, rgba(0,0,0,.8)); padding: 14px 8px 5px; }
  .d-body { padding: 16px 18px 18px; overflow: auto; }
  .d-body h3 { margin: 0; font-size: 22px; }
  .sub { color: var(--muted); margin-top: 2px; }
  .facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 8px; margin: 14px 0; }
  .fact { background: var(--primary-background-color, #111418); border-radius: 9px; padding: 7px 10px; }
  .fact b { display: block; font-size: 16px; }
  .fact span { color: var(--muted); font-size: 11px; }
  .desc { white-space: pre-line; }
  .seenbox { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin: 0 0 14px;
             background: var(--primary-background-color, #111418); border-radius: 9px; padding: 8px 10px; }
  .seenbox.on { border-left: 3px solid var(--seen); justify-content: space-between; }
  .seenbox input[type=text] { flex: 1; min-width: 120px; }
  .btn { background: var(--seen); color: #fff; border: 0; border-radius: 8px; padding: 6px 12px;
         font-size: 13px; cursor: pointer; font-weight: 600; font-family: inherit; }
  .btn.ghost { background: transparent; border: 1px solid var(--line); color: var(--muted); font-weight: 400; }
  .btn:disabled { opacity: .6; cursor: default; }
  .links { margin-top: 14px; display: flex; gap: 8px; flex-wrap: wrap; }
  .links a { color: inherit; background: var(--primary-background-color, #111418); border: 1px solid var(--line);
             padding: 5px 11px; border-radius: 8px; text-decoration: none; font-size: 13px; }
  .credit { color: var(--muted); font-size: 11px; margin-top: 14px; }
  .close { position: absolute; top: 8px; right: 10px; background: rgba(0,0,0,.6); color: #fff;
           border: 0; border-radius: 50%; width: 30px; height: 30px; font-size: 18px; cursor: pointer; z-index: 2; }
  footer { color: var(--muted); font-size: 11px; padding: 0 16px 20px; }
`;

class BirddexPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._data = null;
    this._filter = new URLSearchParams(location.search).get("f") || "feeder";
    this._sort = "no";
    this._q = "";
    this._extra = [];
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this._start();
  }
  get hass() { return this._hass; }
  set narrow(v) { this._narrow = v; const m = this.shadowRoot.querySelector(".menu"); if (m) m.style.display = v ? "" : "none"; }
  set panel(v) { this._panel = v; }

  get t() {
    const cfg = this._data?.language || "auto";
    const lang = cfg === "auto" ? ((this._hass?.language || "en").startsWith("pl") ? "pl" : "en") : cfg;
    return Object.assign({ lang }, I18N[lang] || I18N.en);
  }

  async _start() {
    this._renderShell();
    await this._load();
    try {
      this._unsub = await this._hass.connection.subscribeMessage(() => this._scheduleLoad(), { type: "birddex/subscribe" });
    } catch (e) { console.warn("Birddex subscribe failed", e); }
  }

  disconnectedCallback() { if (this._unsub) { this._unsub(); this._unsub = null; this._hass = null; } }

  _scheduleLoad() {
    clearTimeout(this._loadTimer);
    this._loadTimer = setTimeout(() => this._load(), 300);
  }

  async _load() {
    try {
      this._data = await this._hass.connection.sendMessagePromise({ type: "birddex/data" });
    } catch (e) {
      this._data = { dex: {}, birds: {}, seen: {}, status: { state: "error", error: e.message || String(e) } };
    }
    this._renderShell();
    this._render();
  }

  // ------------------------------------------------------------------ helpers
  _url(rel, v) { return rel ? `${this._data.files_url}/${rel}${v ? `?v=${encodeURIComponent(v)}` : ""}` : ""; }
  _name(s, which = 0) {
    const t = this.t, other = t.lang === "pl" ? "en" : "pl";
    const a = s.names?.[t.lang] || s.names?.en || s.scientific, b = s.names?.[other];
    return which === 0 ? a : (b && b !== a ? b : "");
  }
  _fmt(iso, withTime = true) {
    if (!iso) return "–";
    const d = new Date(iso.length === 10 ? iso + "T12:00" : iso);
    return withTime ? d.toLocaleString(this.t.locale, { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" })
                    : d.toLocaleDateString(this.t.locale);
  }

  _attach() {
    const species = this._data.dex?.species || [];
    const byName = {}, bySci = {};
    for (const s of species) {
      bySci[s.scientific] = s;
      for (const n of s.match_names || []) { byName[n] = s; byName[slug(n)] = s; }
    }
    for (const s of species) { s.c = null; s.seen = this._data.seen?.[s.scientific] || null; }
    this._extra = [];
    for (const b of Object.values(this._data.birds || {})) {
      const s = bySci[b.scientific] || byName[norm(b.name)] || byName[slug(b.name)];
      if (!s) { this._extra.push(b); continue; }
      if (!s.c) s.c = { ...b };
      else {  // same species under two Birdfy names
        s.c.count += b.count;
        if (b.first_seen < s.c.first_seen) s.c.first_seen = b.first_seen;
        if (b.last_seen > s.c.last_seen) Object.assign(s.c, { last_seen: b.last_seen, photo: b.photo || s.c.photo, photo_ts: b.photo_ts });
      }
    }
    return species;
  }

  // ------------------------------------------------------------------ render
  _renderShell() {
    const t = this.t;
    if (this._shellLang === t.lang) return;
    this._shellLang = t.lang;
    const chips = ["all", "feeder", "caught", "seen", "missing"]
      .map(f => `<button class="chip ${f === this._filter ? "on" : ""}" data-f="${f}">${t[f]}</button>`).join("");
    this.shadowRoot.innerHTML = `<style>${STYLE}</style>
      <header>
        <div class="top">
          <button class="menu" title="Menu" style="${this._narrow ? "" : "display:none"}">☰</button>
          <h1>🐦 Bird<span>dex</span></h1>
          <div class="progress"><div class="bar"><i id="bar"></i></div><div class="stats" id="stats"></div></div>
        </div>
        <div class="controls">${chips}
          <input id="q" type="search" placeholder="${esc(t.search)}" value="${esc(this._q)}">
          <select id="sort">${["no", "recent", "visits", "rarity", "name"].map(v =>
            `<option value="${v}" ${v === this._sort ? "selected" : ""}>${esc(t["sort_" + v])}</option>`).join("")}</select>
        </div>
      </header>
      <main><div id="notice"></div><div class="grid" id="grid"></div><div id="extra"></div></main>
      <footer id="footer"></footer>
      <dialog id="dlg"><button class="close">×</button><div id="detail"></div></dialog>`;
    const $ = sel => this.shadowRoot.querySelector(sel);
    $(".menu").onclick = () => this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }));
    this.shadowRoot.querySelectorAll(".chip").forEach(b => b.onclick = () => {
      this._filter = b.dataset.f;
      this.shadowRoot.querySelectorAll(".chip").forEach(x => x.classList.toggle("on", x === b));
      this._render();
    });
    $("#q").oninput = e => { this._q = e.target.value; this._render(); };
    $("#sort").onchange = e => { this._sort = e.target.value; this._render(); };
    $(".close").onclick = () => $("#dlg").close();
    $("#grid").onclick = e => { const c = e.target.closest(".card"); if (c) this._openDetail(+c.dataset.no); };
    $("#extra").onclick = e => { const c = e.target.closest(".card"); if (c) this._openExtra(c.dataset.name); };
    $("#notice").onclick = e => { if (e.target.id === "rebuild") this._hass.callService("birddex", "rebuild_species_list"); };
    $("#detail").onclick = e => {
      const b = e.target.closest("[data-seen]");
      if (b) this._markSeen(+b.dataset.no, b.dataset.seen === "1");
    };
  }

  _render() {
    if (!this._data) return;
    const t = this.t, $ = sel => this.shadowRoot.querySelector(sel);
    const all = this._attach();
    const got = s => s.c || s.seen;
    const feeders = all.filter(s => s.feeder);
    const nGot = all.filter(got).length;
    $("#bar").style.width = (all.length ? 100 * nGot / all.length : 0) + "%";
    $("#stats").textContent = t.stats(nGot, all.length, all.filter(s => s.c).length,
      all.filter(s => s.seen && !s.c).length, feeders.filter(got).length, feeders.length) +
      (this._extra.length ? t.extra_count(this._extra.length) : "");

    // status notice
    const st = this._data.status || {};
    let notice = "";
    if (st.state === "building") notice = t.building(st.done, st.total);
    else if (st.state === "error") notice = t.build_error(st.error);
    else if (!all.length) notice = t.no_dex;
    const rebuild = this._data.is_admin && st.state !== "building" ? `<button class="btn ghost" id="rebuild">${esc(t.rebuild)}</button>` : "";
    $("#notice").innerHTML = notice ? `<div class="notice"><span>${esc(notice)}</span>${rebuild}</div>` : "";

    const q = norm(this._q), f = this._filter;
    let list = all.filter(s => f === "all" || (f === "feeder" && s.feeder) || (f === "caught" && s.c) ||
      (f === "seen" && s.seen) || (f === "missing" && !got(s)));
    if (q) list = list.filter(s => [s.names?.pl, s.names?.en, s.scientific].some(n => norm(n).includes(q)));
    const last = s => [s.c?.last_seen || "", s.seen?.date || ""].sort().pop();
    const cmp = {
      no: (a, b) => a.no - b.no,
      recent: (a, b) => last(b).localeCompare(last(a)) || a.no - b.no,
      visits: (a, b) => (b.c?.count || 0) - (a.c?.count || 0) || a.no - b.no,
      rarity: (a, b) => TIER_ORDER[b.tier] - TIER_ORDER[a.tier] || a.local_records - b.local_records,
      name: (a, b) => this._name(a).localeCompare(this._name(b), t.locale),
    }[this._sort];
    list.sort(cmp);
    $("#grid").innerHTML = list.length ? list.map(s => this._card(s)).join("") : `<div class="empty">${esc(t.empty)}</div>`;

    $("#extra").innerHTML = this._extra.length && (f === "all" || f === "caught") ? `
      <h2>${esc(t.extra_title(this._extra.length))}</h2>
      <div class="grid">${this._extra.map(b => `
        <div class="card caught" data-name="${esc(b.name)}">
          <div class="img" style="background-image:url('${esc(this._url(b.photo, b.photo_ts))}')"></div>
          <span class="ball">📷 ${b.count}×</span>
          <div class="body"><div class="n1">${esc(t.lang === "en" ? b.name : b.name_local)}</div><div class="n2">${esc(t.lang === "en" ? b.name_local : b.name)}</div></div>
        </div>`).join("")}</div>` : "";

    const a = this._data.dex?.area;
    $("#footer").textContent = a ? t.footer(a, this._fmt(this._data.dex.generated, false)) : "";
  }

  _card(s) {
    const t = this.t;
    const img = s.c?.photo ? this._url(s.c.photo, s.c.photo_ts) : this._url(s.image);
    const cls = s.c ? "caught" : s.seen ? "seen" : "";
    const badge = s.c ? `<span class="ball">📷 ${s.c.count}×</span>` : s.seen ? `<span class="ball eye">👁</span>` : "";
    return `<div class="card ${cls}" data-no="${s.no}">
      <div class="img" style="background-image:url('${esc(img)}')"></div>
      <span class="no">#${String(s.no).padStart(3, "0")}</span>${badge}
      <div class="body">
        <div class="n1">${esc(this._name(s))}</div>
        <div class="n2">${esc(this._name(s, 1) || s.scientific)}</div>
        <span class="tier t-${s.tier}">${esc(t.tiers[s.tier] || s.tier)}${s.feeder ? " · " + esc(t.feeder_tag) : ""}</span>
      </div></div>`;
  }

  _openDetail(no) {
    const t = this.t;
    const s = (this._data.dex?.species || []).find(x => x.no === no);
    if (!s) return;
    const cr = s.image_credit || {};
    const imgs = [];
    if (s.c?.photo) imgs.push(`<figure><img src="${esc(this._url(s.c.photo, s.c.photo_ts))}"><figcaption>${esc(t.your_feeder)} · ${esc(this._fmt(s.c.photo_ts || s.c.last_seen))}</figcaption></figure>`);
    if (s.image) imgs.push(`<figure><img src="${esc(this._url(s.image))}"><figcaption>${esc(t.reference)}${cr.author ? " · © " + esc(cr.author) : ""}</figcaption></figure>`);
    const other = t.lang === "pl" ? "en" : "pl";
    const desc = s.desc?.[t.lang] || s.desc?.[other] || t.no_desc;
    const fallback = !s.desc?.[t.lang] && s.desc?.[other];
    const wiki = s.wikipedia?.[t.lang] || s.wikipedia?.[other];
    const status = s.c && s.seen ? t.st_both : s.c ? t.st_caught : s.seen ? t.st_seen : "—";
    this.shadowRoot.querySelector("#detail").innerHTML = `
      ${imgs.length ? `<div class="d-imgs ${imgs.length > 1 ? "two" : ""}">${imgs.join("")}</div>` : ""}
      <div class="d-body">
        <h3>#${String(s.no).padStart(3, "0")} ${esc(this._name(s))}</h3>
        <div class="sub">${esc(this._name(s, 1))}${this._name(s, 1) ? " · " : ""}<i>${esc(s.scientific)}</i>${s.family ? " · " + esc(s.family) : ""}</div>
        <div class="facts">
          <div class="fact"><b>${esc(status)}</b><span>${esc(t.status)}</span></div>
          <div class="fact"><b>${s.c ? s.c.count : 0}</b><span>${esc(t.visits)}</span></div>
          <div class="fact"><b>${esc(s.c ? this._fmt(s.c.first_seen, false) : "–")}</b><span>${esc(t.first)}</span></div>
          <div class="fact"><b><span class="tier t-${s.tier}">${esc(t.tiers[s.tier])}</span></b><span>${esc(t.records(s.local_records))}</span></div>
        </div>
        ${this._seenBox(s)}
        <div class="desc">${esc(desc)}</div>
        <div class="links">
          ${wiki ? `<a href="${esc(wiki)}" target="_blank" rel="noopener">Wikipedia</a>` : ""}
          <a href="${esc(s.birda_url || "https://app.birda.org/species-guide")}" target="_blank" rel="noopener">${esc(s.birda_url ? "Birda" : t.birda_search)}</a>
          <a href="https://www.gbif.org/species/${encodeURIComponent(s.gbif_key)}" target="_blank" rel="noopener">GBIF</a>
        </div>
        <div class="credit">${esc(t.credit)}${cr.source ? ", " + esc(cr.source) : ""}${cr.author ? " / " + esc(cr.author) : ""}${cr.license ? " (" + esc(cr.license) + ")" : ""}${fallback ? ". " + esc(t.desc_fallback) : ""}</div>
      </div>`;
    const dlg = this.shadowRoot.querySelector("#dlg");
    if (!dlg.open) dlg.showModal();
  }

  _seenBox(s) {
    const t = this.t;
    if (s.seen) {
      return `<div class="seenbox on">
        <div>${esc(t.seen_on(this._fmt(s.seen.date, false)))}${s.seen.note ? ` · <i>${esc(s.seen.note)}</i>` : ""}</div>
        <button class="btn ghost" data-seen="0" data-no="${s.no}">${esc(t.unsee)}</button></div>`;
    }
    const today = new Date().toISOString().slice(0, 10);
    return `<div class="seenbox">
      <input id="seenDate" type="date" value="${today}" max="${today}">
      <input id="seenNote" type="text" maxlength="80" placeholder="${esc(t.where)}">
      <button class="btn" data-seen="1" data-no="${s.no}">${esc(t.see)}</button></div>`;
  }

  async _markSeen(no, on) {
    const t = this.t, root = this.shadowRoot;
    const s = this._data.dex.species.find(x => x.no === no);
    const btn = root.querySelector("[data-seen]");
    if (btn) { btn.disabled = true; btn.textContent = t.saving; }
    const msg = { type: "birddex/mark_seen", scientific_name: s.scientific, seen: on };
    if (on) {
      msg.date = root.querySelector("#seenDate")?.value || new Date().toISOString().slice(0, 10);
      msg.note = root.querySelector("#seenNote")?.value || "";
    }
    try {
      await this._hass.connection.sendMessagePromise(msg);
      if (on) this._data.seen[s.scientific] = { date: msg.date, note: msg.note };
      else delete this._data.seen[s.scientific];
      this._render();
      this._openDetail(no);
    } catch (e) {
      alert(t.save_failed + (e.message || e.code || e));
      if (btn) { btn.disabled = false; btn.textContent = on ? t.see : t.unsee; }
    }
  }

  _openExtra(name) {
    const t = this.t;
    const b = Object.values(this._data.birds || {}).find(x => x.name === name);
    if (!b) return;
    this.shadowRoot.querySelector("#detail").innerHTML = `
      ${b.photo ? `<div class="d-imgs"><figure><img src="${esc(this._url(b.photo, b.photo_ts))}"><figcaption>${esc(t.your_feeder)} · ${esc(this._fmt(b.last_seen))}</figcaption></figure></div>` : ""}
      <div class="d-body"><h3>${esc(b.name_local)}</h3><div class="sub">${esc(b.name)}</div>
        <div class="facts">
          <div class="fact"><b>${b.count}</b><span>${esc(t.visits)}</span></div>
          <div class="fact"><b>${esc(this._fmt(b.first_seen, false))}</b><span>${esc(t.first)}</span></div>
        </div>
        <div class="credit">${esc(t.extra_help)}</div></div>`;
    this.shadowRoot.querySelector("#dlg").showModal();
  }
}

customElements.define("birddex-panel", BirddexPanel);
