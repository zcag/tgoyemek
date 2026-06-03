"use strict";
const $ = (s) => document.querySelector(s);
const api = (p) => fetch(p).then((r) => r.json());

// a few handy presets; saved account addresses are appended if a token is set
const PRESETS = [
  { label: "Kadıköy, İstanbul", lat: 40.9926, lng: 29.0687 },
  { label: "Beşiktaş, İstanbul", lat: 41.0426, lng: 29.0096 },
  { label: "Çankaya, Ankara", lat: 39.9075, lng: 32.8628 },
  { label: "Alsancak, İzmir", lat: 38.4329, lng: 27.1413 },
];

const state = {
  loc: PRESETS[0],
  all: [],
  cuisines: [],
  selectedCuisines: new Set(),
  sort: "rating",
  desc: false,
  filters: { query: "", minRating: 0, maxBasket: 1000, maxEta: 90, maxDist: 20,
             open: false, discount: false, flash: false, go: false },
};

// ---- filter/sort (mirrors discovery.py) ----
function etaUpper(s) { const m = /(\d+)\s*-\s*(\d+)/.exec(s || ""); return m ? +m[2] : null; }
function etaLower(s) { const m = /(\d+)\s*-\s*(\d+)/.exec(s || ""); return m ? +m[1] : null; }

function matches(r) {
  const f = state.filters;
  if (f.open && r.closed) return false;
  if (f.minRating > 0 && (r.rating || 0) < f.minRating) return false;
  if (f.maxBasket < 1000 && (r.minBasketPrice || 0) > f.maxBasket) return false;
  if (f.maxDist < 20 && (r.distance == null || r.distance > f.maxDist)) return false;
  if (f.maxEta < 90) { const u = etaUpper(r.eta); if (u == null || u > f.maxEta) return false; }
  if (f.discount && !r.hasDiscount) return false;
  if (f.flash && !r.flashsale) return false;
  if (f.go && r.deliveryType !== "GO") return false;
  if (f.query && !r.name.toLowerCase().includes(f.query.toLowerCase())) return false;
  if (state.selectedCuisines.size) {
    const cs = r.cuisines.map((c) => c.toLowerCase());
    let hit = false;
    for (const c of state.selectedCuisines) if (cs.includes(c.toLowerCase())) { hit = true; break; }
    if (!hit) return false;
  }
  return true;
}

function sortKey(r) {
  switch (state.sort) {
    case "rating": return -(r.rating || 0);
    case "distance": return r.distance == null ? 1e9 : r.distance;
    case "eta": return etaLower(r.eta) ?? 1e9;
    case "min_basket": return r.minBasketPrice == null ? 1e9 : r.minBasketPrice;
    case "name": return r.name.toLowerCase();
    default: return 0;
  }
}

function filtered() {
  let rows = state.all.filter(matches);
  rows.sort((a, b) => {
    const ka = sortKey(a), kb = sortKey(b);
    const c = ka < kb ? -1 : ka > kb ? 1 : 0;
    return state.desc ? -c : c;
  });
  return rows;
}

// ---- rendering ----
function ratingBadge(r) {
  if (r.rating == null) return "";
  const cls = r.rating >= 4.3 ? "rating" : "rating low";
  return `<span class="${cls}">★ ${r.rating.toFixed(1)}</span>`;
}

function card(r) {
  const badges = [];
  if (r.flashsale) badges.push(`<span class="badge flash">FLASH</span>`);
  if (r.deliveryType === "GO") badges.push(`<span class="badge go">GO</span>`);
  if (r.closed) badges.push(`<span class="badge closed">CLOSED</span>`);
  const img = r.imageUrl
    ? `<img class="thumb" loading="lazy" decoding="async" src="${esc(r.imageUrl)}" alt="">` : "";
  return `<div class="card ${r.closed ? "closed" : ""}" data-id="${r.id}">
    <div class="img">${img}<div class="badges">${badges.join("")}</div></div>
    <div class="body">
      <div class="name">${esc(r.name)}</div>
      <div class="cuisine">${esc(r.cuisines.join(" · ") || "")}</div>
      ${r.campaignText ? `<div class="campaign">${esc(r.campaignText.trim())}</div>` : ""}
      <div class="meta">
        ${ratingBadge(r)}
        ${r.eta ? `<span>${r.eta}</span>` : ""}
        ${r.distance != null ? `<span class="dot">·</span><span>${r.distance}km</span>` : ""}
        ${r.minBasketPrice ? `<span class="dot">·</span><span>min ${r.minBasketPrice}₺</span>` : ""}
      </div>
    </div>
  </div>`;
}

// Render in chunks (a grid of all ~800 cards + their images crushes mobile
// Safari). Show CHUNK at a time; an IntersectionObserver appends more as you
// scroll. Card clicks use one delegated listener (bound once in init).
const CHUNK = 60;
let renderLimit = CHUNK;
let io = null;

function renderGrid(reset = true) {
  if (reset) renderLimit = CHUNK;
  const rows = filtered();
  state._rows = rows;
  $("#count").innerHTML = `<b>${rows.length}</b> of ${state.all.length} nearby`;
  const grid = $("#grid");
  if (io) { io.disconnect(); io = null; }
  if (!rows.length) { grid.innerHTML = `<div class="empty">No restaurants match these filters.</div>`; return; }
  grid.innerHTML = rows.slice(0, renderLimit).map(card).join("") + `<div id="sentinel"></div>`;
  if (renderLimit < rows.length) {
    io = new IntersectionObserver((es) => es[0].isIntersecting && growGrid(), { root: grid, rootMargin: "500px" });
    io.observe($("#sentinel"));
  }
}

function growGrid() {
  const grid = $("#grid"), rows = state._rows, start = renderLimit;
  renderLimit = Math.min(renderLimit + CHUNK, rows.length);
  $("#sentinel").insertAdjacentHTML("beforebegin", rows.slice(start, renderLimit).map(card).join(""));
  if (renderLimit >= rows.length && io) { io.disconnect(); io = null; }
}

function renderCuisines() {
  const q = $("#cuisineSearch").value.toLowerCase();
  const list = state.cuisines.filter((c) => c.name.toLowerCase().includes(q));
  $("#cuisines").innerHTML = list.map((c) => {
    const on = state.selectedCuisines.has(c.name) ? "checked" : "";
    return `<label><input type="checkbox" value="${esc(c.name)}" ${on}/> ${esc(c.name)}<span class="c-count">${c.count}</span></label>`;
  }).join("");
  $("#cuisines").querySelectorAll("input").forEach((el) =>
    el.addEventListener("change", () => {
      el.checked ? state.selectedCuisines.add(el.value) : state.selectedCuisines.delete(el.value);
      $("#cuisineSel").textContent = state.selectedCuisines.size ? `${state.selectedCuisines.size} on` : "";
      renderGrid();
    }));
}

// ---- data ----
async function loadLocation() {
  $("#status").textContent = "Loading restaurants…";
  $("#grid").innerHTML = `<div class="loading">Fetching the neighbourhood…</div>`;
  const { lat, lng } = state.loc;
  const data = await api(`/api/restaurants?lat=${lat}&lng=${lng}&pool=800`);
  state.all = data.restaurants;
  state.cuisines = data.cuisines;
  $("#status").textContent = `${data.count} restaurants · ${data.cuisines.length} cuisines`;
  renderCuisines();
  renderGrid();
}

// ---- menu slide-over ----
async function openMenu(id) {
  const { lat, lng } = state.loc;
  $("#overlay").classList.remove("hidden");
  const panel = $("#menu");
  panel.classList.remove("hidden");
  panel.innerHTML = `<div class="loading">Loading menu…</div>`;
  let m;
  try { m = await api(`/api/menu/${id}?lat=${lat}&lng=${lng}`); }
  catch { panel.innerHTML = `<div class="loading">Couldn't load menu.</div>`; return; }
  const sub = [
    m.score != null ? `★ ${m.score}` : "",
    m.kitchens?.join(", ") || "",
    m.eta || "",
    m.minBasketPrice ? `min ${m.minBasketPrice}₺` : "",
    m.closed ? "CLOSED" : "",
  ].filter(Boolean).join("  ·  ");
  panel.innerHTML = `
    <div class="mhead">
      <button class="mclose">×</button>
      <h2>${esc(m.name)}</h2>
      <div class="sub">${esc(sub)}</div>
    </div>
    <div class="mfilter"><input type="search" placeholder="Filter this menu…" id="menuFilter"/></div>
    <div class="mbody" id="mbody"></div>`;
  const renderMenu = (q = "") => {
    q = q.toLowerCase();
    $("#mbody").innerHTML = m.sections.map((s) => {
      const prods = s.products.filter((p) =>
        !q || p.name.toLowerCase().includes(q) || (p.description || "").toLowerCase().includes(q));
      if (!prods.length) return "";
      return `<div class="section"><h3>${esc(s.name || "")}</h3>` + prods.map((p) => `
        <div class="prod ${p.active ? "" : "inactive"}">
          ${p.imageUrl ? `<div class="pimg" style="background-image:url('${p.imageUrl}')"></div>` : ""}
          <div>
            <div class="pname">${esc(p.name)}</div>
            ${p.description ? `<div class="pdesc">${esc(p.description)}</div>` : ""}
          </div>
          ${p.price != null ? `<div class="pprice">${p.price}₺</div>` : ""}
        </div>`).join("") + `</div>`;
    }).join("") || `<div class="empty">No items match.</div>`;
  };
  renderMenu();
  $("#menuFilter").addEventListener("input", (e) => renderMenu(e.target.value));
  panel.querySelector(".mclose").addEventListener("click", closeMenu);
}
function closeMenu() { $("#menu").classList.add("hidden"); $("#overlay").classList.add("hidden"); }

// ---- search (suggestions) ----
let searchTimer;
async function onSearch(v) {
  const box = $("#suggest");
  if (!v.trim()) { box.classList.add("hidden"); return; }
  const { lat, lng } = state.loc;
  const data = await api(`/api/search?q=${encodeURIComponent(v)}&lat=${lat}&lng=${lng}`);
  const kws = data.keywords.map((k) => `<div class="kw" data-kw="${esc(k)}">🔍 ${esc(k)}</div>`).join("");
  const rs = data.restaurants.slice(0, 8).map((r) =>
    `<div class="row" data-id="${r.id}"><span>${esc(r.name)}</span><span class="c-count">${r.rating ? "★" + r.rating : ""}</span></div>`).join("");
  box.innerHTML = kws + (rs ? `<div class="sep">Restaurants</div>${rs}` : "");
  box.classList.remove("hidden");
  box.querySelectorAll(".kw").forEach((el) => el.addEventListener("click", () => {
    $("#search").value = el.dataset.kw; $("#fQuery").value = el.dataset.kw;
    state.filters.query = el.dataset.kw; box.classList.add("hidden"); renderGrid();
  }));
  box.querySelectorAll(".row").forEach((el) =>
    el.addEventListener("click", () => { box.classList.add("hidden"); openMenu(+el.dataset.id); }));
}

// ---- wiring ----
function esc(s) { return (s ?? "").toString().replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }

function bindFilters() {
  const f = state.filters;
  const upd = () => renderGrid();
  $("#fQuery").addEventListener("input", (e) => { f.query = e.target.value; upd(); });
  $("#fRating").addEventListener("input", (e) => { f.minRating = +e.target.value;
    $("#fRatingVal").textContent = f.minRating ? f.minRating.toFixed(1) + "+" : "any"; upd(); });
  $("#fBasket").addEventListener("input", (e) => { f.maxBasket = +e.target.value;
    $("#fBasketVal").textContent = f.maxBasket < 1000 ? "≤" + f.maxBasket + "₺" : "any"; upd(); });
  $("#fEta").addEventListener("input", (e) => { f.maxEta = +e.target.value;
    $("#fEtaVal").textContent = f.maxEta < 90 ? "≤" + f.maxEta + "min" : "any"; upd(); });
  $("#fDist").addEventListener("input", (e) => { f.maxDist = +e.target.value;
    $("#fDistVal").textContent = f.maxDist < 20 ? "≤" + f.maxDist + "km" : "any"; upd(); });
  for (const [id, key] of [["fOpen", "open"], ["fDiscount", "discount"], ["fFlash", "flash"], ["fGo", "go"]])
    $("#" + id).addEventListener("change", (e) => { f[key] = e.target.checked; upd(); });
  $("#cuisineSearch").addEventListener("input", renderCuisines);
  $("#sort").addEventListener("change", (e) => { state.sort = e.target.value; renderGrid(); });
  $("#sortDir").addEventListener("click", (e) => {
    state.desc = !state.desc; e.target.textContent = state.desc ? "▲" : "▼"; renderGrid(); });
  $("#resetFilters").addEventListener("click", resetFilters);
}

function resetFilters() {
  state.filters = { query: "", minRating: 0, maxBasket: 1000, maxEta: 90, maxDist: 20,
                    open: false, discount: false, flash: false, go: false };
  state.selectedCuisines.clear();
  document.querySelectorAll(".sidebar input").forEach((el) => {
    if (el.type === "checkbox") el.checked = false;
    else if (el.type === "range") el.value = el.max;
    else el.value = "";
  });
  ["fRatingVal", "fBasketVal", "fEtaVal", "fDistVal"].forEach((i) => $("#" + i).textContent = "any");
  $("#cuisineSel").textContent = "";
  renderCuisines(); renderGrid();
}

function setupLocation(addresses) {
  // Your saved addresses lead the list (and become the default); city presets follow.
  const saved = addresses.map((a) => ({
    label: a.label || "address", sub: a.where, lat: a.lat, lng: a.lng, saved: true,
  }));
  const opts = [...saved, ...PRESETS];
  if (saved.length) state.loc = saved[0];

  const optHtml = (o, i) =>
    `<option value="${i}">${esc(o.saved ? `📍 ${o.label} — ${o.sub}` : o.label)}</option>`;
  let html = "";
  if (saved.length)
    html += `<optgroup label="Your addresses">${saved.map((o, i) => optHtml(o, i)).join("")}</optgroup>`;
  html += `<optgroup label="Cities">${PRESETS.map((o, i) => optHtml(o, saved.length + i)).join("")}</optgroup>`;
  $("#locPreset").innerHTML = html;
  $("#locPreset").value = "0";

  $("#locPreset").addEventListener("change", (e) => {
    const o = opts[+e.target.value]; state.loc = o;
    $("#locLat").value = o.lat; $("#locLng").value = o.lng; loadLocation();
  });
  $("#locLat").value = state.loc.lat; $("#locLng").value = state.loc.lng;
  $("#locGo").addEventListener("click", () => {
    state.loc = { label: "custom", lat: +$("#locLat").value, lng: +$("#locLng").value }; loadLocation();
  });
}

async function init() {
  bindFilters();
  $("#grid").addEventListener("click", (e) => {
    const c = e.target.closest(".card"); if (c) openMenu(+c.dataset.id);
  });
  $("#overlay").addEventListener("click", closeMenu);
  document.addEventListener("keydown", (e) => e.key === "Escape" && closeMenu());
  $("#search").addEventListener("input", (e) => { clearTimeout(searchTimer);
    const v = e.target.value; searchTimer = setTimeout(() => onSearch(v), 220); });
  document.addEventListener("click", (e) => {
    if (!e.target.closest(".searchbox")) $("#suggest").classList.add("hidden"); });
  const addresses = await api("/api/addresses").catch(() => []);
  setupLocation(addresses);
  await loadLocation();
}
init();
