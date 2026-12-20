/* Fonctions partagées par la page publique et la page admin. */
window.Common = (() => {
  "use strict";

  const PALETTE = ["#e6550d", "#31a354", "#3182bd", "#756bb1", "#d6336c", "#0c8599", "#e8a10c", "#5c7cfa"];

  function escapeHtml(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }

  async function fetchJSON(url, options) {
    let resp;
    try {
      resp = await fetch(url, { credentials: "same-origin", ...options });
    } catch {
      throw new Error("Pas de réseau"); // sans « status » : reconnu comme une coupure, pas comme un refus
    }
    if (!resp.ok) {
      let detail = `HTTP ${resp.status}`;
      try { detail = (await resp.json()).detail || detail; } catch { /* corps non JSON */ }
      const err = new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
      err.status = resp.status;
      throw err;
    }
    return resp.json();
  }

  function showToast(message, isError = false) {
    const el = document.getElementById("toast");
    el.textContent = message;
    el.hidden = false;
    el.classList.toggle("error", isError);
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => { el.hidden = true; }, 3000);
  }

  /** ring = [[lat, lon], ...] */
  function pointInPolygon(lat, lon, ring) {
    let inside = false;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const [yi, xi] = ring[i];
      const [yj, xj] = ring[j];
      if ((yi > lat) !== (yj > lat) && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) inside = !inside;
    }
    return inside;
  }

  function depth(v) {
    let d = 0;
    while (Array.isArray(v) && v.length) { v = v[0]; d++; }
    return d;
  }

  /** Format canonique d'un secteur : [[contour, enclave, ...], ...] (morceaux avec enclaves),
      en [lat, lon]. Accepte aussi un contour seul ou une liste de contours (anciens formats). */
  function toPolys(polygon) {
    const d = depth(polygon);
    if (d === 2) return [[polygon]];
    if (d === 3) return polygon.map((ring) => [ring]);
    if (d === 4) return polygon;
    return [];
  }

  function pointInPolys(lat, lon, polys) {
    return polys.some((poly) => poly.length && pointInPolygon(lat, lon, poly[0])
      && !poly.slice(1).some((hole) => pointInPolygon(lat, lon, hole)));
  }

  function outerRings(polys) { return polys.map((p) => p[0]).filter(Boolean); }
  function holeRings(polys) { return polys.flatMap((p) => p.slice(1)); }

  function osmLayer() {
    return L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">contributeurs OpenStreetMap</a>',
    });
  }

  // Fonds IGN de la Géoplateforme : libres, sans clé d'accès.
  const ignUrl = (layer, format) => "https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0"
    + `&LAYER=${layer}&STYLE=normal&FORMAT=${format}&TILEMATRIXSET=PM&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}`;
  const IGN_PLAN_URL = ignUrl("GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2", "image/png");

  function ignLayer(layer, format, maxNativeZoom) {
    return L.tileLayer(
      ignUrl(layer, format),
      { maxZoom: 19, maxNativeZoom, attribution: '&copy; <a href="https://www.ign.fr/">IGN</a> – Géoplateforme' },
    );
  }

  const BASE_KEY = "fond-de-carte";

  /** Ajoute les fonds de carte (OSM, plan IGN, photo aérienne) et un sélecteur ; mémorise le choix. */
  function addBaseLayers(map) {
    const layers = {
      "Plan OpenStreetMap": osmLayer(),
      "Plan IGN": ignLayer("GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2", "image/png", 18),
      "Photo aérienne (IGN)": ignLayer("ORTHOIMAGERY.ORTHOPHOTOS", "image/jpeg", 19),
    };
    let saved = null;
    try { saved = localStorage.getItem(BASE_KEY); } catch { /* indisponible */ }
    const current = layers[saved] || layers["Plan OpenStreetMap"];
    current.addTo(map);
    L.control.layers(layers, null, { position: "topright" }).addTo(map);
    map.baseLayers = layers; // pour changer de fond depuis le code (carte préparée hors réseau)
    map.on("baselayerchange", (e) => { try { localStorage.setItem(BASE_KEY, e.name); } catch { /* indisponible */ } });
    return current;
  }

  /** Code court d'un secteur pour les pastilles : initiale de la commune + rang (C1, B2…). */
  function sectorCode(communeNom, index, sector = null) {
    if (sector && sector.kind === "entreprises") return "E"; // tournée des entreprises (toutes communes)
    return `${(communeNom || "?").trim().charAt(0).toUpperCase()}${index + 1}`;
  }

  /** La tournée des entreprises couvre toutes les communes : chaque commune la renvoie avec ses
   *  propres entreprises. On la regroupe en une seule (dans la première commune) ; chaque adresse
   *  garde sa commune (a.slug) pour les envois. Modifie et renvoie la liste. */
  function mergeShared(datas) {
    const seen = new Map();
    for (const d of datas) {
      if (!d || !d.sectors) continue;
      d.sectors.forEach((s) => (s.addresses || []).forEach((a) => { if (!a.slug) a.slug = d.commune.slug; }));
      d.sectors = d.sectors.filter((s) => {
        if (s.kind !== "entreprises") return true;
        const first = seen.get(s.id);
        if (!first) {
          seen.set(s.id, s);
          s.communes = [d.commune.nom];
          s.slugs = [d.commune.slug];
          return true;
        }
        const ids = new Set((first.addresses || []).map((a) => a.id));
        first.addresses = [...(first.addresses || []), ...(s.addresses || []).filter((a) => !ids.has(a.id))];
        first.polygon = [...first.polygon, ...s.polygon];
        if (!first.slugs.includes(d.commune.slug)) { first.communes.push(d.commune.nom); first.slugs.push(d.commune.slug); }
        return false;
      });
    }
    return datas;
  }

  /** Étiquette de secteur : pastille avec le code, puis le nom (masqué quand on est loin). */
  function labelHtml(sector, code) {
    return `<span class="sector-tag" style="border-color:${sector.couleur}">`
      + `<b class="sector-code" style="background:${sector.couleur}">${escapeHtml(code)}</b>`
      + `<span class="sector-name">${escapeHtml(sector.nom)}</span></span>`;
  }

  /** En dessous de ce zoom, seules les pastilles sont affichées (évite les noms qui se chevauchent). */
  function compactLabelsBelow(map, zoom) {
    const update = () => map.getContainer().classList.toggle("labels-compact", map.getZoom() < zoom);
    map.on("zoomend", update);
    update();
  }

  /** Distance (m) d'un point au bord le plus proche d'un secteur (contours et enclaves). */
  function distanceToEdge(lat, lon, polys) {
    const kx = 111320 * Math.cos((lat * Math.PI) / 180);
    const ky = 110540;
    let best = Infinity;
    for (const poly of polys) {
      for (const ring of poly) {
        for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
          const ax = (ring[j][1] - lon) * kx, ay = (ring[j][0] - lat) * ky;
          const bx = (ring[i][1] - lon) * kx, by = (ring[i][0] - lat) * ky;
          const dx = bx - ax, dy = by - ay;
          const l2 = dx * dx + dy * dy;
          const t = l2 ? Math.max(0, Math.min(1, -(ax * dx + ay * dy) / l2)) : 0;
          best = Math.min(best, Math.hypot(ax + t * dx, ay + t * dy));
        }
      }
    }
    return best;
  }

  /** Texte comparable pour la recherche : minuscules, sans accents ni ponctuation. */
  function normalizeText(s) {
    return String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()
      .replace(/[^a-z0-9]+/g, " ").trim();
  }

  function labelPoint(sector, addresses) {
    const polys = toPolys(sector.polygon);
    if (addresses && addresses.length) {
      const lat = addresses.reduce((s, a) => s + a.lat, 0) / addresses.length;
      const lon = addresses.reduce((s, a) => s + a.lon, 0) / addresses.length;
      if (pointInPolys(lat, lon, polys)) return [lat, lon];
      // sinon : l'adresse la plus proche du centre de gravité, toujours dans le secteur
      let best = addresses[0];
      let bestD = Infinity;
      for (const a of addresses) {
        const d = (a.lat - lat) ** 2 + (a.lon - lon) ** 2;
        if (d < bestD) { bestD = d; best = a; }
      }
      return [best.lat, best.lon];
    }
    const outers = outerRings(polys);
    const largest = outers.reduce((big, r) => (r.length > big.length ? r : big), outers[0] || []);
    return L.latLngBounds(largest).getCenter();
  }

  function formatDistance(m) {
    if (m < 1000) return `${Math.max(10, Math.round(m / 10) * 10)} m`;
    return `${(m / 1000).toFixed(1).replace(".", ",")} km`;
  }

  function formatDuration(min) {
    const total = Math.round(min);
    if (total < 60) return `${total} min`;
    return `${Math.floor(total / 60)} h ${String(total % 60).padStart(2, "0")}`;
  }

  const OFF_ROAD = "hors route (à travers champs)";
  const PART_MARKER = "__partie__";
  const ENCLAVE_MARKER = "__enclave__";

  /** Description de la limite : liste ordonnée des routes suivies. */
  function renderLimite(container, limite) {
    if (!limite || !limite.length) {
      container.innerHTML = `<p class="hint">Description indisponible.</p>`;
      return;
    }
    // un secteur en plusieurs morceaux et/ou avec enclaves : une liste par contour
    const groups = [];
    for (const run of limite) {
      if (run.nom === PART_MARKER) groups.push({ titre: `Morceau ${run.partie}`, runs: [] });
      else if (run.nom === ENCLAVE_MARKER) groups.push({ titre: "Enclave (zone au milieu qui ne fait pas partie du secteur)", runs: [] });
      else {
        if (!groups.length) groups.push({ titre: null, runs: [] });
        groups[groups.length - 1].runs.push(run);
      }
    }
    const list = (runs) => `<ol class="limite-list">${runs.map((run) => {
      const what = run.nom === OFF_ROAD ? `à travers champs` : `<strong>${escapeHtml(run.nom)}</strong>`;
      const cross = run.croise && run.croise.length
        ? ` <span class="hint">— croise ${run.croise.map(escapeHtml).join(", ")}</span>` : "";
      return `<li>${what} sur ${formatDistance(run.m)}${cross}</li>`;
    }).join("")}</ol>`;
    const intro = `<p class="hint">En partant du point le plus au nord, dans le sens des aiguilles d'une montre, la limite suit :</p>`;
    if (groups.length === 1) {
      container.innerHTML = intro + list(groups[0].runs);
    } else {
      container.innerHTML = `<p class="hint">Pour chaque contour, en partant du point le plus au nord, dans le sens des aiguilles d'une montre :</p>`
        + groups.map((g) => `${g.titre ? `<p class="limite-part">${escapeHtml(g.titre)}</p>` : ""}${list(g.runs)}`).join("");
    }
  }

  function voieText(v) {
    let nums = "";
    if (v.min !== null && v.min !== undefined) {
      nums = v.min === v.max ? `n° ${v.min}` : `n° ${v.min} à ${v.max}`;
      if (v.cote) nums += `, côté ${v.cote}`;
    }
    const count = `${v.nb} adresse${v.nb > 1 ? "s" : ""}`;
    const partial = v.partiel ? ` <span class="badge">en partie</span>` : "";
    return `<span class="voie-nom">${escapeHtml(v.nom)}</span> <span class="voie-detail">${nums ? `${nums} · ` : ""}${count}</span>${partial}`;
  }

  /** Résumé : hameaux puis rues et numéros contenus dans le secteur. */
  function renderResume(container, resume) {
    if (!resume || !resume.length) {
      container.innerHTML = `<p class="hint">Aucune adresse dans ce secteur.</p>`;
      return;
    }
    container.innerHTML = resume.map((e) => `
      <div class="resume-entry">
        <h4>${escapeHtml(e.nom)} <small>${e.nb} adresse${e.nb > 1 ? "s" : ""}</small></h4>
        <ul>${e.voies.map((v) => `<li>${voieText(v)}</li>`).join("")}</ul>
      </div>`).join("");
  }

  // ---- Équipes ---------------------------------------------------------------------

  const STATUT_LABEL = { a_faire: "À faire", en_cours: "En cours", termine: "Terminé" };

  function initials(nom) {
    const parts = String(nom).split(/[\s-]+/).filter(Boolean);
    return ((parts[0] || "?")[0] + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase();
  }

  /** Pastille ronde aux initiales, de couleur stable pour une même personne. */
  function personAvatar(p, size = "") {
    const hues = [4, 24, 145, 200, 220, 262, 290, 330, 170, 40];
    const hue = hues[Math.abs(Number(p.id) || 0) % hues.length];
    return `<span class="avatar ${size}" style="background:hsl(${hue} 62% 46%)" aria-hidden="true">${escapeHtml(initials(p.nom))}</span>`;
  }

  function formatDay(iso, long = false) {
    if (!iso) return "";
    const d = new Date(`${iso}T12:00:00`);
    return d.toLocaleDateString("fr-FR", long ? { weekday: "long", day: "numeric", month: "long" } : { weekday: "short", day: "numeric", month: "short" });
  }

  function telHref(tel) {
    return `tel:${String(tel).replace(/[^0-9+]/g, "")}`;
  }

  function hasTeam(e) {
    return !!e && (e.responsables.length || e.equipiers.length || e.date || e.note || e.statut !== "a_faire");
  }

  function statutPill(statut) {
    return `<span class="statut-pill statut-${escapeHtml(statut)}">${STATUT_LABEL[statut] || ""}</span>`;
  }

  /** Une ligne courte pour la liste des secteurs : avancement, responsable, date. */
  function teamLine(e) {
    if (!hasTeam(e)) return "";
    const bits = [statutPill(e.statut)];
    if (e.responsables.length) {
      const others = e.responsables.length - 1 + e.equipiers.length;
      bits.push(`<span>★ ${escapeHtml(e.responsables[0].nom)}${others > 0 ? ` +${others}` : ""}</span>`);
    } else if (e.equipiers.length) {
      bits.push(`<span>${e.equipiers.length} équipier${e.equipiers.length > 1 ? "s" : ""}</span>`);
    }
    if (e.date) bits.push(`<span>${escapeHtml(formatDay(e.date))}${e.creneau ? ` · ${escapeHtml(e.creneau.toLowerCase())}` : ""}</span>`);
    return `<span class="team-line">${bits.join("")}</span>`;
  }

  /** Fiche « Équipe » d'un secteur (site public et plan imprimé). */
  function renderEquipe(container, e) {
    const member = (p, role) => `<li class="equipe-member${role === "responsable" ? " lead" : ""}">
        ${personAvatar(p, "sm")}
        <span class="equipe-who"><span class="equipe-name">${escapeHtml(p.nom)}</span>${role === "responsable" ? `<span class="equipe-role">Responsable</span>` : ""}</span>
        ${p.telephone ? `<a class="equipe-tel" href="${telHref(p.telephone)}">${escapeHtml(p.telephone)}</a>` : ""}
      </li>`;
    const when = e.date
      ? `<span class="equipe-date">${escapeHtml(formatDay(e.date, true))}${e.creneau ? ` · ${escapeHtml(e.creneau.toLowerCase())}` : ""}</span>`
      : `<span class="equipe-date muted">Date à définir</span>`;
    const people = [...e.responsables.map((p) => member(p, "responsable")), ...e.equipiers.map((p) => member(p, "equipier"))];
    container.innerHTML = `
      <div class="equipe-head">${when}${statutPill(e.statut)}</div>
      ${people.length ? `<ul class="equipe-list">${people.join("")}</ul>` : `<p class="hint">Équipe pas encore constituée.</p>`}
      ${e.note ? `<p class="equipe-note">${escapeHtml(e.note)}</p>` : ""}`;
  }

  // ---- Téléphone : GPS, montants ----------------------------------------------------

  const UA = navigator.userAgent;
  const IS_IOS = /iPhone|iPad|iPod/.test(UA) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const IS_ANDROID = /Android/.test(UA);

  /** Liens « Y aller » : Plans sur iPhone, choix des applis GPS sur Android, Google Maps ailleurs. */
  function navLinks(lat, lon, label) {
    const ll = `${Number(lat).toFixed(6)},${Number(lon).toFixed(6)}`;
    const google = `https://www.google.com/maps/dir/?api=1&destination=${ll}&travelmode=driving`;
    const waze = `https://waze.com/ul?ll=${ll}&navigate=yes`;
    const apple = `https://maps.apple.com/?daddr=${ll}&dirflg=d`;
    const main = IS_IOS ? apple : IS_ANDROID ? `geo:${ll}?q=${ll}(${encodeURIComponent(label)})` : google;
    return { main, others: main === google ? [["Waze", waze]] : [["Google Maps", google], ["Waze", waze]] };
  }

  /** Maisons comptées dans le pourcentage d'avancement, selon le réglage de l'admin :
   *  « passees » = faites + refus + absents à repasser, « terminees » = faites + refus, « faites » = faites seulement. */
  const AVANCEMENT = {
    passees: { label: "maisons passées", court: "passées", detail: "faites, refus et absents à repasser" },
    terminees: { label: "maisons terminées", court: "terminées", detail: "faites et refus — les absents restent à faire" },
    faites: { label: "maisons faites", court: "faites", detail: "seulement les maisons faites" },
  };
  function doneCount(c, mode) {
    const fait = c.fait || 0;
    const refus = c.refus || 0;
    const absent = c.absent || 0;
    if (mode === "faites") return fait;
    if (mode === "terminees") return fait + refus;
    return fait + refus + absent;
  }

  /** Avancement d'un secteur : pourcentage principal (selon le réglage) et pourcentage provisoire
   *  (toutes les maisons passées, absents à repasser compris), montré en transparence s'il diffère. */
  function progress(c, total, mode) {
    const pct = (n) => (total ? Math.round((n / total) * 100) : 0);
    const done = doneCount(c, mode);
    const prov = doneCount(c, "passees");
    return { done, pct: pct(done), prov, provPct: pct(prov), absent: c.absent || 0, showProv: prov > done };
  }
  /** « 17 % provisoire · 2 à repasser » */
  function provText(p) {
    return `${p.provPct} % provisoire${p.absent ? ` · ${p.absent} à repasser` : ""}`;
  }

  function euros(v) {
    const n = Number(v) || 0;
    return `${n.toLocaleString("fr-FR", { minimumFractionDigits: Math.abs(n % 1) > 0.001 ? 2 : 0, maximumFractionDigits: 2 })} €`;
  }

  function parseEuros(v) {
    return Number(String(v).replace(",", ".").replace(/[^0-9.]/g, "")) || 0;
  }

  /**
   * Ordre de passage conseillé : un parcours qui enchaîne les maisons proches (plus proche voisin,
   * puis amélioré en décroisant les trajets, « 2-opt »). À vol d'oiseau : un conseil, pas un GPS.
   * points = [{id, lat, lon}], start = [lat, lon] (mairie, caserne…) ou null. Renvoie les id dans l'ordre.
   */
  function routeOrder(points, start) {
    const n = points.length;
    if (n < 3) return points.map((p) => p.id);
    const lat0 = points.reduce((a, p) => a + p.lat, 0) / n;
    const kx = 111320 * Math.cos((lat0 * Math.PI) / 180);
    const xy = points.map((p) => [p.lon * kx, p.lat * 110540]);
    const d = (i, j) => Math.hypot(xy[i][0] - xy[j][0], xy[i][1] - xy[j][1]);
    // départ : la maison la plus proche du point de départ (sinon la plus à l'ouest)
    let first = 0;
    if (start) {
      const s = [start[1] * kx, start[0] * 110540];
      let best = Infinity;
      xy.forEach((q, i) => { const v = Math.hypot(q[0] - s[0], q[1] - s[1]); if (v < best) { best = v; first = i; } });
    } else {
      xy.forEach((q, i) => { if (q[0] < xy[first][0]) first = i; });
    }
    const used = new Uint8Array(n);
    const tour = [first];
    used[first] = 1;
    for (let k = 1; k < n; k++) {
      const last = tour[tour.length - 1];
      let best = -1;
      let bd = Infinity;
      for (let j = 0; j < n; j++) if (!used[j]) { const v = d(last, j); if (v < bd) { bd = v; best = j; } }
      tour.push(best);
      used[best] = 1;
    }
    // 2-opt sur un trajet ouvert (le départ reste en tête)
    let improved = true;
    let passes = 0;
    while (improved && passes < 30) {
      improved = false;
      passes++;
      for (let i = 1; i < n - 1; i++) {
        for (let j = i + 1; j < n; j++) {
          const a = tour[i - 1];
          const b = tour[i];
          const c = tour[j];
          const e = j + 1 < n ? tour[j + 1] : null;
          const before = d(a, b) + (e === null ? 0 : d(c, e));
          const after = d(a, c) + (e === null ? 0 : d(b, e));
          if (after < before - 0.5) {
            for (let x = i, y = j; x < y; x++, y--) [tour[x], tour[y]] = [tour[y], tour[x]];
            improved = true;
          }
        }
      }
    }
    return tour.map((i) => points[i].id);
  }

  function tourneeTitle(annee) {
    return annee ? `Tournée des calendriers ${annee}` : "Tournée des calendriers";
  }

  function hameauxPreview(resume, max = 3) {
    const names = (resume || []).filter((e) => e.nom !== "Habitations isolées").map((e) => e.nom);
    return names.slice(0, max).join(", ") + (names.length > max ? "…" : "");
  }

  return {
    PALETTE, escapeHtml, fetchJSON, showToast, pointInPolygon, osmLayer, labelPoint,
    formatDistance, formatDuration, renderLimite, renderResume, hameauxPreview,
    toPolys, pointInPolys, outerRings, holeRings, OFF_ROAD,
    addBaseLayers, sectorCode, labelHtml, compactLabelsBelow, distanceToEdge, normalizeText,
    tourneeTitle, IS_IOS, IS_ANDROID, navLinks, euros, parseEuros, STATUT_LABEL, personAvatar, formatDay, telHref, hasTeam, statutPill, teamLine, renderEquipe,
    IGN_PLAN_URL, routeOrder, AVANCEMENT, doneCount, progress, provText, mergeShared,
  };
})();

/* Tableaux « .stack » : sur téléphone, chaque ligne devient une fiche où chaque valeur porte le nom
   de sa colonne (CSS : td::before { content: attr(data-label) }). Les libellés sont recopiés depuis
   l'en-tête du tableau à chaque fois que son contenu change. */
(() => {
  const label = (table) => {
    const heads = [...table.querySelectorAll("thead th")].map((th) => th.textContent.trim());
    table.querySelectorAll("tbody tr").forEach((tr) => {
      [...tr.children].forEach((td, i) => {
        const l = td.colSpan > 1 ? "" : heads[i] || "";
        if (td.dataset.label !== l) td.dataset.label = l;
      });
    });
  };
  const all = () => document.querySelectorAll("table.stack").forEach(label);
  let pending = false;
  const schedule = () => { if (!pending) { pending = true; requestAnimationFrame(() => { pending = false; all(); }); } };
  const start = () => { all(); new MutationObserver(schedule).observe(document.body, { childList: true, subtree: true }); };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
