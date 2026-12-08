(() => {
  "use strict";

  const IMG = "https://image.tmdb.org/t/p/";
  const FIRST = 10;                       // recommendations shown before "Show more"
  const DEFAULT_ID = "tt0816692";         // Interstellar (falls back to the most-voted film)
  const $ = (id) => document.getElementById(id);
  const compact = new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 });

  let movies = [], recs = [], byId = new Map();
  let current = -1, expanded = false;
  let active = -1, shown = [];            // autocomplete state

  const norm = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

  function el(tag, props = {}, ...kids) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(props)) {
      if (k === "className") node.className = v;
      else if (k === "text") node.textContent = v;
      else node.setAttribute(k, v);
    }
    node.append(...kids);
    return node;
  }

  const label = (m) => (m.year ? `${m.title} (${m.year})` : m.title);
  const imdbUrl = (m) => `https://www.imdb.com/title/${m.id}/`;
  const ratingText = (m) => (m.rating ? `★ ${m.rating.toFixed(1)}` : "");

  function poster(m, size) {
    const box = el("div", { className: "poster" });
    const fallback = () => { box.replaceChildren(m.title); box.classList.add("noposter"); };
    if (!m.poster) { fallback(); return box; }
    const img = el("img", { src: IMG + size + m.poster, alt: `Poster of ${label(m)}`, loading: "lazy" });
    img.addEventListener("error", fallback);
    box.append(img);
    return box;
  }

  // ---------- rendering ----------
  function renderSelected(m) {
    const info = el("div", { className: "info" },
      el("h2", { text: label(m) }));
    if (m.orig) info.append(el("p", { className: "muted", text: `Original title: ${m.orig}` }));
    if (m.rating) {
      info.append(el("p", {},
        el("span", { className: "stars", text: ratingText(m) }),
        el("span", { className: "muted", text: `  ·  ${compact.format(m.votes)} votes on IMDb` })));
    }
    info.append(el("p", {}, el("a", { href: imdbUrl(m), rel: "noopener", target: "_blank", text: "View on IMDb ↗" })));
    const box = $("selected");
    box.replaceChildren(el("div", { className: "hero" }, poster(m, "w500"), info));
    box.hidden = false;
  }

  function renderRecs() {
    const [neighbours, tags] = recs[current];
    const list = expanded ? neighbours : neighbours.slice(0, FIRST);
    $("results-title").textContent = `Movies similar to ${label(movies[current])}`;

    $("grid").replaceChildren(...list.map((i) => {
      const m = movies[i];
      const sub = [m.year || "", ratingText(m)].filter(Boolean).join("  ·  ");
      return el("div", { className: "item" },
        el("a", { className: "card", href: `#${m.id}`, title: label(m) },
          poster(m, "w342"),
          el("span", { className: "t", text: m.title }),
          el("span", { className: "s", text: sub })),
        el("a", { className: "imdb", href: imdbUrl(m), rel: "noopener", target: "_blank", text: "IMDb ↗" }));
    }));
    $("results").hidden = false;

    const more = $("more");
    more.hidden = neighbours.length <= FIRST;
    more.textContent = expanded ? "Show fewer" : `Show more (${neighbours.length - FIRST})`;

    $("tags").replaceChildren(...tags.map((t) => el("span", { className: "chip", text: t })));
    $("tags-section").hidden = tags.length === 0;
  }

  function select(i) {
    current = i;
    expanded = false;
    const m = movies[i];
    $("q").value = label(m);
    document.title = `Movies like ${label(m)}`;
    renderSelected(m);
    renderRecs();
  }

  // navigation goes through the URL hash so every movie page is linkable / back-button friendly
  function go(i) {
    const id = movies[i].id;
    if (location.hash.slice(1) === id) select(i);
    else location.hash = id;
  }

  window.addEventListener("hashchange", () => {
    const i = byId.get(location.hash.slice(1));
    if (i !== undefined && i !== current) {
      select(i);
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  });

  // ---------- autocomplete ----------
  function search(query) {
    const q = norm(query.trim());
    if (!q) return [];
    const LIM = 8, a = [], b = [], c = [];
    for (let i = 0; i < movies.length && a.length < LIM; i++) {
      const s = movies[i].search;                       // movies are sorted by popularity
      if (s.startsWith(q)) a.push(i);
      else if (b.length < LIM && s.includes(" " + q)) b.push(i);
      else if (c.length < LIM && s.includes(q)) c.push(i);
    }
    return a.concat(b, c).slice(0, LIM);
  }

  function closeList() {
    $("suggestions").hidden = true;
    $("q").setAttribute("aria-expanded", "false");
    active = -1;
  }

  function showList(indices) {
    shown = indices;
    active = indices.length ? 0 : -1;
    const ul = $("suggestions");
    ul.replaceChildren(...indices.map((i, n) => {
      const m = movies[i];
      const li = el("li", { role: "option", id: `opt-${n}`, "aria-selected": String(n === active) },
        el("span", { text: label(m) }), el("span", { className: "r", text: ratingText(m) }));
      li.addEventListener("mousedown", (e) => { e.preventDefault(); closeList(); go(i); $("q").blur(); });
      return li;
    }));
    ul.hidden = indices.length === 0;
    $("q").setAttribute("aria-expanded", String(indices.length > 0));
  }

  function moveActive(delta) {
    if (!shown.length) return;
    active = (active + delta + shown.length) % shown.length;
    [...$("suggestions").children].forEach((li, n) => li.setAttribute("aria-selected", String(n === active)));
    $("suggestions").children[active].scrollIntoView({ block: "nearest" });
  }

  function setupSearch() {
    const q = $("q");
    q.disabled = false;
    q.placeholder = "Type a movie title…";
    q.addEventListener("input", () => showList(search(q.value)));
    q.addEventListener("focus", () => q.select());
    q.addEventListener("blur", closeList);
    q.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") { e.preventDefault(); moveActive(1); }
      else if (e.key === "ArrowUp") { e.preventDefault(); moveActive(-1); }
      else if (e.key === "Enter") {
        if (active >= 0 && !$("suggestions").hidden) { e.preventDefault(); const i = shown[active]; closeList(); go(i); q.blur(); }
      } else if (e.key === "Escape") { closeList(); }
    });
    $("more").addEventListener("click", () => { expanded = !expanded; renderRecs(); });
  }

  // ---------- start ----------
  async function init() {
    try {
      const res = await fetch("data/movies.json");
      if (!res.ok) throw new Error(res.status);
      const data = await res.json();
      movies = data.movies.map(([id, title, year, poster, rating, votes, orig]) => (
        { id, title, year, poster, rating, votes, orig,
          search: norm(`${title} ${orig} ${year || ""}`) }));
      recs = data.recs;
      movies.forEach((m, i) => byId.set(m.id, i));
      $("updated").textContent = `${movies.length.toLocaleString("en")} movies · data updated ${data.generated}`;
    } catch (err) {
      $("status").textContent = "Could not load the movie data. If you just set this site up, run the “Update data & site” workflow first.";
      return;
    }
    $("status").textContent = "";
    setupSearch();
    const start = byId.get(location.hash.slice(1)) ?? byId.get(DEFAULT_ID) ?? 0;
    select(start);
  }

  init();
})();
