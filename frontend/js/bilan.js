/* Onglets « Suivi » (avancement et totaux par secteur, carte en direct, signalements, paiements carte
   en attente) et « Réglages » (suivi, dons, SumUp, sauvegardes, RGPD, mentions) de l'admin ;
   export des dons (bouton de l'onglet Trésorerie). La caisse du trésorier est dans treso.js. */
(() => {
  "use strict";
  const { escapeHtml, fetchJSON, showToast, sectorCode, toPolys, addBaseLayers, doneCount, AVANCEMENT, progress, provText } = window.Common;
  let avancement = "passees"; // ce qui compte dans le pourcentage (réglage « Pourcentage d'avancement »)
  const $ = (id) => document.getElementById(id);
  const euros = (v) => `${Number(v).toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} €`;
  const MODE = { especes: "Espèces", cheque: "Chèque", cb: "Carte" };

  let onUnauthorized = () => {};
  let perms = []; // droits du compte connecté : chaque bloc de l'onglet n'apparaît qu'avec le sien
  const can = (...p) => p.some((x) => perms.includes(x));
  let codes = new Map(); // sector_id -> {code, couleur}

  async function api(url, options) {
    try {
      return await fetchJSON(url, options);
    } catch (err) {
      if (err.status === 401) onUnauthorized();
      if (err.status === 422) err.message = "Valeur refusée : vérifiez la saisie.";
      throw err;
    }
  }
  const put = (body) => api("/api/admin/settings", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

  function flashSaved() {
    const el = $(!$("reglages-view").hidden ? "reglages-saved" : "bilan-saved");
    el.hidden = false;
    el.classList.remove("pop");
    void el.offsetWidth;
    el.classList.add("pop");
    clearTimeout(flashSaved.t);
    flashSaved.t = setTimeout(() => { el.hidden = true; }, 1800);
  }

  function applySettings(st, { fields = true } = {}) {
    avancement = st.avancement || "passees";
    $("avancement-select").value = avancement;
    $("avancement-select").disabled = !can("reglages", "suivi");
    $("suivi-toggle").checked = st.suivi_adresses;
    $("dons-toggle").checked = st.dons_actifs;
    $("dons-toggle").disabled = !st.suivi_adresses;
    $("sumup-toggle").checked = st.sumup_actif;
    $("sumup-toggle").disabled = !st.dons_actifs || !st.suivi_adresses;
    // les champs texte ne sont remplis qu'au chargement : une réponse ne doit pas effacer une saisie en cours
    if (fields) {
      $("sumup-key").value = st.sumup_affiliate_key;
      $("sumup-appid").value = st.sumup_app_id;
    }
    $("sumup-fields").hidden = !st.sumup_actif;
    $("recus-toggle").checked = st.recus_actifs !== false;
    $("recus-toggle").disabled = !st.dons_actifs || !st.suivi_adresses;
    // réglages simples (data-setting) : remplis au chargement, enregistrés à chaque changement
    document.querySelectorAll("#reglages-view .set-group [data-setting]").forEach((el) => {
      const k = el.dataset.setting;
      if (el.hasAttribute("data-secret")) {
        if (fields) el.value = "";
        el.placeholder = st[`${k}_set`] ? "réglé (laisser vide pour le garder)" : "";
      } else if (fields && st[k] !== undefined) el.value = st[k];
    });
    if (st.caserne_logo !== undefined) {
      $("brand-logo-preview").src = st.caserne_logo;
      $("brand-logo-reset").hidden = !st.caserne_logo_perso;
    }
    droitColors();
    $("offsite-webdav").hidden = st.offsite_mode !== "webdav";
    $("offsite-dossier").hidden = st.offsite_mode !== "dossier";
    $("offsite-test").hidden = !st.offsite_mode;
    const last = st.offsite_dernier;
    $("offsite-badge").textContent = !st.offsite_mode ? "désactivée" : !last ? "jamais envoyée" : last.ok ? "✓ à jour" : "✕ échec";
    $("offsite-badge").className = `set-badge${last && st.offsite_mode ? (last.ok ? " ok" : " ko") : ""}`;
    $("offsite-status").textContent = st.offsite_mode && last
      ? `Dernier envoi : ${new Date(last.at).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" })} — ${last.ok ? "" : "échec : "}${last.message}` : "";
    const p = st.purge_derniere;
    $("rgpd-status").textContent = p ? `Dernier nettoyage : ${new Date(p.at).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" })} — `
      + `${p.telephones} téléphone(s), ${p.notes} note(s), ${p.connexions} connexion(s), ${p.journal} ligne(s) de journal effacé(s).` : "";
  }

  // ce que les équipes peuvent faire : couleur selon le choix (vert : tout de suite, rouge : interdit)
  function droitColors() {
    document.querySelectorAll(".droits-group select").forEach((el) => {
      el.classList.toggle("droit-off", el.value === "non");
      el.classList.toggle("droit-auto", el.value === "direct");
    });
  }
  document.querySelectorAll(".droits-group select").forEach((el) => el.addEventListener("change", droitColors));

  document.querySelectorAll("#reglages-view .set-group [data-setting]").forEach((el) => el.addEventListener("change", () => {
    const k = el.dataset.setting;
    if (el.hasAttribute("data-secret") && !el.value) return;
    const v = el.hasAttribute("data-number") ? Number(String(el.value).replace(",", ".")) : el.value;
    saveSetting({ [k]: v });
  }));
  $("recus-toggle").addEventListener("change", () => saveSetting({ recus_actifs: $("recus-toggle").checked }));
  // logo de la caserne : lu dans le navigateur, envoyé en base64
  $("brand-logo-file").addEventListener("change", async () => {
    const file = $("brand-logo-file").files[0];
    $("brand-logo-file").value = "";
    if (!file) return;
    if (file.size > 1_000_000) { showToast("Image trop lourde (1 Mo au plus).", true); return; }
    const data = await new Promise((resolve, reject) => {
      const r = new FileReader();
      r.onload = () => resolve(String(r.result).split(",")[1] || "");
      r.onerror = reject;
      r.readAsDataURL(file);
    });
    try {
      const res = await api("/api/admin/logo", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ type: file.type, data }) });
      $("brand-logo-preview").src = res.logo;
      $("brand-logo-reset").hidden = false;
      document.querySelectorAll(".brand-logo, .login-logo").forEach((img) => { img.src = res.logo; });
      showToast("Logo enregistré ✓");
    } catch (err) { showToast(err.message, true); }
  });
  $("brand-logo-reset").addEventListener("click", async () => {
    try {
      const res = await api("/api/admin/logo", { method: "DELETE" });
      $("brand-logo-preview").src = res.logo;
      $("brand-logo-reset").hidden = true;
      document.querySelectorAll(".brand-logo, .login-logo").forEach((img) => { img.src = res.logo; });
      showToast("Logo d'origine rétabli");
    } catch (err) { showToast(err.message, true); }
  });
  $("avancement-select").addEventListener("change", async () => {
    await saveSetting({ avancement: $("avancement-select").value });
    render().catch(() => {});
  });
  $("offsite-test").addEventListener("click", async () => {
    $("offsite-test").disabled = true;
    $("offsite-status").textContent = "Envoi en cours…";
    try {
      const r = await api("/api/admin/sauvegarde-externe/test", { method: "POST" });
      showToast(r.ok ? "Copie chiffrée envoyée ✓" : `Échec : ${r.message}`, !r.ok);
      applySettings(await api("/api/admin/settings"), { fields: false });
    } catch (err) { showToast(err.message, true); } finally { $("offsite-test").disabled = false; }
  });
  $("rgpd-now").addEventListener("click", async () => {
    if (!confirm("Effacer maintenant les données arrivées au bout de leur durée de conservation ?")) return;
    try {
      await api("/api/admin/rgpd/nettoyer", { method: "POST" });
      applySettings(await api("/api/admin/settings"), { fields: false });
      showToast("Nettoyage fait ✓");
    } catch (err) { showToast(err.message, true); }
  });

  async function loadCodes() {
    const index = await fetchJSON("/api/communes");
    codes = new Map();
    const datas = await Promise.all(index.communes.map((c) => fetchJSON(`/api/communes/${encodeURIComponent(c.slug)}`)));
    datas.forEach((d) => d.sectors.forEach((s, i) => codes.set(s.id, { code: sectorCode(d.commune.nom, i, s), couleur: s.couleur, nom: s.nom })));
    $("bilan-title").textContent = `Suivi — ${window.Common.tourneeTitle(index.annee)}`;
  }

  function tag(id) {
    const c = codes.get(id);
    return c ? `<b class="sector-code" style="background:${c.couleur}">${escapeHtml(c.code)}</b>` : "";
  }

  // ---- carte de l'avancement en direct ----
  let liveMap = null;
  let liveLayer = null;
  let fitted = false;

  function progressColor(pct, done) {
    if (done) return "#16a34a";
    if (pct <= 0) return "#cbd5e1";
    // orange clair -> orange franc selon l'avancement
    const t = Math.min(1, pct / 100);
    const mix = (a, b) => Math.round(a + (b - a) * t);
    return `rgb(${mix(253, 234)}, ${mix(186, 88)}, ${mix(116, 12)})`;
  }

  function renderLiveMap(rows) {
    if (!liveMap) {
      liveMap = L.map("live-map", { zoomSnap: 0.5 }).setView([45.742, 4.57], 13);
      addBaseLayers(liveMap);
      liveLayer = L.layerGroup().addTo(liveMap);
    }
    setTimeout(() => liveMap.invalidateSize(), 50);
    liveLayer.clearLayers();
    const bounds = L.latLngBounds([]);
    for (const s of rows) {
      const pg = progress(s.counts, s.adresses, avancement);
      const { done, pct } = pg;
      const finished = s.adresses > 0 && done >= s.adresses;
      const poly = L.polygon(toPolys(s.polygon), {
        color: s.couleur, weight: 2, fillColor: progressColor(pct, finished), fillOpacity: 0.6,
      }).addTo(liveLayer);
      poly.bindTooltip(`<b>${escapeHtml(codes.get(s.sector_id)?.code || "")} ${escapeHtml(s.nom)}</b><br>${s.counts.fait} faites · ${s.counts.absent} absents · ${s.counts.refus} refus / ${s.adresses}<br>${euros(s.totaux.total)} de dons`, { sticky: true });
      L.marker(poly.getBounds().getCenter(), {
        interactive: false,
        icon: L.divIcon({
          className: "live-label-icon",
          html: `<span class="live-label">${tag(s.sector_id)}<b>${pct} %</b>${pg.showProv ? `<small class="prov-text">${pg.provPct} %</small>` : ""}<small>${euros(s.totaux.total)}</small></span>`,
          iconSize: null,
        }),
      }).addTo(liveLayer);
      bounds.extend(poly.getBounds());
    }
    if (!fitted && bounds.isValid()) { liveMap.fitBounds(bounds, { padding: [16, 16] }); fitted = true; }
    $("live-updated").textContent = `mis à jour à ${new Date().toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })}`;
  }

  // ---- signalements du terrain ----
  const SIG = {
    manquante: ["🏠", "Maison manquante"], vide: ["🚫", "Maison vide / pas une habitation"],
    erreur: ["✏️", "Adresse fausse"], entreprise: ["🏢", "C'est une entreprise"], autre: ["⚠", "Autre problème"],
  };
  const AUTO = { manquante: "maison ajoutée", erreur: "adresse corrigée", vide: "maison retirée de la liste", entreprise: "passée dans la tournée des entreprises" };
  let sigLayer = null;
  let sigs = [];

  function renderSignalements(list) {
    sigs = list;
    const open = list.filter((x) => x.statut === "nouveau");
    const done = list.filter((x) => x.statut !== "nouveau");
    $("sig-count").hidden = !open.length;
    $("sig-count").textContent = open.length;
    const when = (iso) => new Date(iso).toLocaleDateString("fr-FR", { day: "numeric", month: "short" });
    const item = (x) => {
      const [icon, label] = SIG[x.type] || SIG.autre;
      const where = (x.type === "manquante" ? [x.numero, x.nom_voie].filter(Boolean).join(" ") || "position sur la carte" : x.adresse || x.address_id)
        + (x.entreprise ? ` · 🏢 « ${x.entreprise} »` : x.entreprise === "" && x.type === "manquante" ? " · 🏢 entreprise" : "");
      let actions = "";
      if (x.statut === "auto") {
        const undo = (x.type === "manquante" || x.type === "vide") && x.address_id;
        actions = `<span class="sig-auto">⚡ ${AUTO[x.type] || "appliqué"} tout de suite${x.traite_le ? ` le ${when(x.traite_le)}` : ""}</span>
          ${undo ? `<button type="button" class="btn small" data-act="defaire">${x.type === "manquante" ? "Défaire (retirer la maison)" : "Défaire (remettre la maison)"}</button>`
            : `<small class="hint sig-hint">Pour revenir dessus : onglet Secteurs, cliquez la maison.</small>`}`;
      } else if (x.statut !== "nouveau") {
        actions = `<span class="hint">${x.statut === "traite" ? "✓ traité" : "ignoré"}${x.traite_le ? ` le ${when(x.traite_le)}` : ""}</span>
          <button type="button" class="btn small" data-act="rouvrir">Rouvrir</button>`;
      } else if (x.type === "entreprise") {
        actions = x.deja_entreprise ? `<span class="hint">déjà dans la tournée des entreprises (🏢 ${escapeHtml(x.deja_entreprise)})</span> <button type="button" class="btn small" data-act="traite">Marquer traité</button>`
          : `<input class="sig-voie" data-f="entreprise" value="${escapeHtml(x.entreprise || "")}" placeholder="Nom de l'entreprise (facultatif)" aria-label="Nom de l'entreprise" />
          <button type="button" class="btn small primary" data-act="entreprise">🏢 Ajouter à la tournée des entreprises</button>
          <button type="button" class="btn small" data-act="ignore">Ignorer</button>`;
      } else if (x.type === "manquante") {
        actions = `<input class="sig-num" data-f="numero" value="${escapeHtml(x.numero)}" placeholder="N°" aria-label="Numéro" />
          <input class="sig-voie" data-f="nom_voie" value="${escapeHtml(x.nom_voie)}" placeholder="Rue ou lieu-dit" aria-label="Rue" />
          ${x.entreprise !== null && x.entreprise !== undefined ? `<input class="sig-voie" data-f="entreprise" value="${escapeHtml(x.entreprise)}" placeholder="Nom de l'entreprise" aria-label="Nom de l'entreprise" />` : ""}
          <button type="button" class="btn small primary" data-act="ajouter">${x.entreprise !== null && x.entreprise !== undefined ? "🏢 Ajouter l'entreprise" : "Ajouter la maison"}</button>
          <button type="button" class="btn small" data-act="ignore">Ignorer</button>`;
      } else if (x.type === "vide") {
        actions = x.exclue ? `<span class="hint">adresse déjà exclue</span> <button type="button" class="btn small" data-act="traite">Marquer traité</button>`
          : `<button type="button" class="btn small primary" data-act="exclure">Exclure l'adresse</button> <button type="button" class="btn small" data-act="ignore">Ignorer</button>`;
      } else if (x.address_id && !x.exclue) {
        // adresse fausse : on corrige le numéro / la rue ici (pour déplacer le point : onglet Secteurs)
        // pré-rempli avec ce que l'équipe propose, sinon l'adresse actuelle
        const prop = !!x.nom_voie;
        actions = `${prop ? `<small class="hint sig-hint">L'équipe propose : <b>${escapeHtml([x.numero, x.nom_voie].filter(Boolean).join(" "))}</b></small>` : ""}
          <input class="sig-num" data-f="numero" value="${escapeHtml(prop ? x.numero : x.numero_actuel || "")}" placeholder="N°" aria-label="Numéro" />
          <input class="sig-voie" data-f="nom_voie" value="${escapeHtml(prop ? x.nom_voie : x.voie_actuelle || "")}" placeholder="Rue ou lieu-dit" aria-label="Rue" />
          <button type="button" class="btn small primary" data-act="corriger">Corriger l'adresse</button>
          <button type="button" class="btn small" data-act="traite">Marquer traité</button> <button type="button" class="btn small" data-act="ignore">Ignorer</button>
          <small class="hint sig-hint">Mal placée sur la carte ? Onglet Secteurs, cliquez la maison → « Corriger l'adresse » → « Déplacer le point ».</small>`;
      } else {
        actions = `<button type="button" class="btn small primary" data-act="traite">Marquer traité</button> <button type="button" class="btn small" data-act="ignore">Ignorer</button>`;
      }
      return `<div class="sig-item${x.statut !== "nouveau" ? " done" : ""}" data-id="${x.id}">
        <div class="sig-what"><span class="sig-icon" aria-hidden="true">${icon}</span>
          <div><b>${escapeHtml(label)}</b> · ${tag(x.sector_id)} ${escapeHtml(where)}
            ${x.note ? `<p class="sig-note">« ${escapeHtml(x.note)} »</p>` : ""}
            <small class="hint">par ${escapeHtml(x.personne_nom)}, le ${when(x.created_at)}</small></div>
          ${x.lat != null ? `<button type="button" class="icon-btn" data-act="voir" title="Voir sur la carte" aria-label="Voir sur la carte">📍</button>` : ""}</div>
        <div class="sig-actions">${actions}</div></div>`;
    };
    $("sig-list").innerHTML = (open.map(item).join("") || `<p class="hint">Aucun signalement en attente.</p>`)
      + (done.length ? `<details class="sig-done"><summary>Déjà traités (${done.length})</summary>${done.map(item).join("")}</details>` : "");
    // sur la carte en direct
    if (!liveMap) return;
    if (!sigLayer) sigLayer = L.layerGroup().addTo(liveMap);
    sigLayer.clearLayers();
    for (const x of open) {
      if (x.lat == null) continue;
      L.circleMarker([x.lat, x.lon], { radius: 7, color: "#7c3aed", weight: 3, fillColor: "#ede9fe", fillOpacity: 1, dashArray: x.type === "manquante" ? "3 3" : null })
        .bindTooltip(`${(SIG[x.type] || SIG.autre)[1]}${x.adresse ? ` · ${escapeHtml(x.adresse)}` : ""}`).addTo(sigLayer);
    }
  }

  $("sig-list").addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-act]");
    if (!btn) return;
    const row = btn.closest(".sig-item");
    const x = sigs.find((s) => String(s.id) === row.dataset.id);
    if (btn.dataset.act === "voir") {
      liveMap.setView([x.lat, x.lon], 18);
      $("live-map").scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    const body = { action: btn.dataset.act };
    row.querySelectorAll("[data-f]").forEach((i) => { body[i.dataset.f] = i.value; });
    if (body.action === "exclure" && !confirm(`Exclure « ${x.adresse} » ? Elle sortira de la liste des maisons (réversible dans l'onglet Secteurs).`)) return;
    try {
      await api(`/api/admin/signalements/${x.id}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      flashSaved();
      if (body.action === "ajouter") showToast("Maison ajoutée à la liste ✓");
      if (body.action === "entreprise") showToast("Ajoutée à la tournée des entreprises ✓");
      if (body.action === "defaire") showToast(x.type === "manquante" ? "Maison retirée de la liste" : "Maison remise dans la liste");
      if (body.action === "corriger") showToast("Adresse corrigée ✓ (les équipes la voient au prochain rafraîchissement)");
      await render();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  // ---- sauvegardes ----
  function renderBackups(info) {
    const list = info.sauvegardes;
    const size = (n) => (n > 1048576 ? `${(n / 1048576).toFixed(1)} Mo` : `${Math.max(1, Math.round(n / 1024))} Ko`);
    $("backup-info").textContent = list.length
      ? `Dernière : ${new Date(list[0].date).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" })} · ${list.length} gardée${list.length > 1 ? "s" : ""}`
      : "Aucune sauvegarde pour l'instant (la première se fait dans l'heure qui suit le démarrage).";
    $("backup-list").innerHTML = list.slice(0, 5).map((b) => `<li><a href="/api/admin/sauvegardes/${encodeURIComponent(b.nom)}" download>${escapeHtml(b.nom.replace(/^calendriers-|\.db$/g, ""))}</a> <small>${size(b.taille)}</small></li>`).join("");
  }

  $("backup-now").addEventListener("click", async () => {
    try {
      const r = await api("/api/admin/sauvegardes", { method: "POST" });
      renderBackups(r);
      showToast("Sauvegarde faite ✓");
    } catch (err) {
      showToast(err.message, true);
    }
  });

  // ---- historique des tournées (photo de chaque année) ----
  async function loadHistorique() {
    const h = await api("/api/admin/historique");
    const dt = (iso) => new Date(iso).toLocaleDateString("fr-FR", { day: "numeric", month: "short", year: "numeric" });
    $("histo-list").innerHTML = `<div class="bilan-table-wrap"><table class="bilan-table histo-table stack"><thead><tr>
        <th>Tournée</th><th>Maisons faites</th><th>Dons</th><th>Photo des tournées</th><th></th></tr></thead><tbody>
      ${h.annees.map((y) => `<tr><td><b>${y.annee}</b>${y.courante ? ` <span class="hint">en cours</span>` : ""}</td>
        <td>${y.fait}</td><td><b>${euros(y.dons.total)}</b> <small>${y.dons.nb} don${y.dons.nb > 1 ? "s" : ""}</small></td>
        <td>${y.photo ? `${y.photo.nb} tournée${y.photo.nb > 1 ? "s" : ""} <small>${y.photo.par === "automatique" ? "prise automatiquement" : `reprise par ${escapeHtml(y.photo.par)}`} le ${dt(y.photo.saved_at)}</small>` : `<span class="hint">aucune (avant l'historique)</span>`}</td>
        <td class="histo-actions">
          ${y.photo ? `<a class="btn small" href="/bilan.html?annee=${y.annee}&vue=alors" target="_blank" rel="noopener">Tournées d'alors</a>` : ""}
          <a class="btn small" href="/bilan.html?annee=${y.annee}&vue=aujourdhui" target="_blank" rel="noopener">Sur les tournées d'aujourd'hui</a>
          ${y.courante && can("secteurs", "suivi") ? `<button type="button" class="btn small" data-act="photo" title="À faire si vous avez retouché les tournées en cours de saison sans que des maisons aient été passées depuis">📸 Reprendre la photo</button>` : ""}
        </td></tr>`).join("")}
      </tbody></table></div>`;
  }
  $("histo-section").addEventListener("toggle", () => { if ($("histo-section").open) loadHistorique().catch((e) => showToast(e.message, true)); });
  $("histo-list").addEventListener("click", async (e) => {
    if (!e.target.closest('[data-act="photo"]')) return;
    if (!confirm("Reprendre la photo des tournées de l'année en cours telles qu'elles sont maintenant ?")) return;
    try {
      await api("/api/admin/historique/photo", { method: "POST" });
      showToast("Photo des tournées reprise ✓");
      await loadHistorique();
    } catch (err) { showToast(err.message, true); }
  });

  async function render() {
    const none = Promise.resolve(null);
    const reglages = !$("reglages-view").hidden;
    const [settings, bilan, backups, sig] = await Promise.all([api("/api/admin/settings"),
      !reglages && can("suivi", "dons") ? api("/api/admin/bilan") : none,
      reglages && can("reglages") ? api("/api/admin/sauvegardes") : none,
      !reglages && can("suivi") ? api("/api/admin/signalements") : none]);
    applySettings(settings);
    if (backups) renderBackups(backups);
    if (!bilan) return;
    renderLiveMap(bilan.secteurs);
    if (sig) renderSignalements(sig.signalements);
    const t = bilan.totaux;
    const maisons = bilan.secteurs.reduce((n, s) => n + s.adresses, 0);
    const faites = bilan.secteurs.reduce((n, s) => n + s.counts.fait, 0);
    const passees = bilan.secteurs.reduce((n, s) => n + doneCount(s.counts, avancement), 0);
    const all = progress(bilan.secteurs.reduce((c, s) => ({ fait: c.fait + s.counts.fait, absent: c.absent + s.counts.absent, refus: c.refus + s.counts.refus }), { fait: 0, absent: 0, refus: 0 }), maisons, avancement);
    $("bilan-cards").innerHTML = `
      <div class="bilan-card"><span>Avancement</span><strong>${maisons ? Math.round((passees / maisons) * 100) : 0} %</strong><small>${passees} ${AVANCEMENT[avancement].court} / ${maisons}${avancement === "faites" ? "" : ` · dont ${faites} faites`}</small>${all.showProv ? `<small class="prov-text">${provText(all)}</small>` : ""}</div>
      <div class="bilan-card total"><span>Total des dons</span><strong>${euros(t.total)}</strong><small>${t.nb} don${t.nb > 1 ? "s" : ""}${t.nb ? ` · moyenne ${euros(t.total / t.nb)}` : ""}</small></div>
      <div class="bilan-card"><span>Espèces</span><strong>${euros(t.especes)}</strong></div>
      <div class="bilan-card"><span>Chèques</span><strong>${euros(t.cheque)}</strong></div>
      <div class="bilan-card"><span>Carte</span><strong>${euros(t.cb)}</strong></div>`;
    $("bilan-attente").innerHTML = bilan.attente.length ? `
      <div class="warning warn"><div class="warning-body"><b>Paiements carte en attente</b> : SumUp n'a pas confirmé. Vérifiez dans l'appli SumUp puis validez ou annulez.
        ${bilan.attente.map((d) => `<div class="attente-row" data-id="${d.id}">${tag(d.sector_id)} ${euros(d.montant)} · ${escapeHtml(d.personne_nom)} · ${new Date(d.created_at).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" })}
          <span><button type="button" class="btn small" data-act="ok">Payé</button> <button type="button" class="btn small" data-act="echec">Non payé</button></span></div>`).join("")}
      </div></div>` : "";
    $("bilan-body").innerHTML = bilan.secteurs.map((s) => {
      const pg = progress(s.counts, s.adresses, avancement);
      const { pct } = pg;
      return `<tr>
        <td><span class="bilan-sector">${tag(s.sector_id)} ${escapeHtml(s.nom)}</span><small class="hint">${escapeHtml(s.commune)}</small></td>
        <td><span class="bilan-progress">${pg.showProv ? `<span class="prov" style="width:${pg.provPct}%;background:${s.couleur}"></span>` : ""}<span style="width:${pct}%;background:${s.couleur}"></span></span>
          <small><b>${pct} %</b>${pg.showProv ? ` <span class="prov-text">(${pg.provPct} % provisoire)</span>` : ""} · ${s.counts.fait} faites · ${s.counts.absent} absents · ${s.counts.refus} refus / ${s.adresses}</small></td>
        <td>${s.totaux.nb}${s.totaux.attente ? ` <small class="wait">+${s.totaux.attente} en attente</small>` : ""}</td>
        <td>${euros(s.totaux.especes)}</td><td>${euros(s.totaux.cheque)}</td><td>${euros(s.totaux.cb)}</td>
        <td><b>${euros(s.totaux.total)}</b></td>
        <td>${reste(s.caisse.reste)}</td>
      </tr>`;
    }).join("") + (bilan.annexes && bilan.annexes.nb ? `<tr class="annexe-row">
        <td><span class="bilan-sector">📮 Dons hors tournée</span><small class="hint">boîte aux lettres, reçus après…</small></td><td></td>
        <td>${bilan.annexes.nb}</td><td>${euros(bilan.annexes.especes)}</td><td>${euros(bilan.annexes.cheque)}</td><td>${euros(bilan.annexes.cb)}</td>
        <td><b>${euros(bilan.annexes.total)}</b></td><td><span class="hint">chez le trésorier</span></td></tr>` : "") + `<tr class="bilan-total-row"><td>Total</td><td>${maisons ? Math.round((passees / maisons) * 100) : 0} % · ${passees} ${AVANCEMENT[avancement].court} / ${maisons}</td><td>${t.nb}</td>
      <td>${euros(t.especes)}</td><td>${euros(t.cheque)}</td><td>${euros(t.cb)}</td><td><b>${euros(t.total)}</b></td>
      <td>${reste(bilan.secteurs.reduce((acc, s) => ({ especes: acc.especes + s.caisse.reste.especes, cheques: acc.cheques + s.caisse.reste.cheques }), { especes: 0, cheques: 0 }))}</td></tr>`;
  }

  function reste(r) {
    const total = r.especes + r.cheques;
    if (Math.abs(total) < 0.005) return `<span class="hint">—</span>`;
    return `<b class="${total < 0 ? "ecart neg" : ""}">${euros(total)}</b><small>${euros(r.especes)} esp. · ${euros(r.cheques)} chq.</small>`;
  }

  // ---- réglages ----
  async function saveSetting(body) {
    try {
      applySettings(await put(body), { fields: false });
      flashSaved();
    } catch (err) {
      showToast(err.message, true);
      render().catch(() => {});
    }
  }
  $("dons-toggle").addEventListener("change", () => saveSetting({ dons_actifs: $("dons-toggle").checked }));
  $("sumup-toggle").addEventListener("change", () => saveSetting({ sumup_actif: $("sumup-toggle").checked }));
  $("sumup-key").addEventListener("change", () => saveSetting({ sumup_affiliate_key: $("sumup-key").value }));
  $("sumup-appid").addEventListener("change", () => saveSetting({ sumup_app_id: $("sumup-appid").value }));
  window.addEventListener("suivi-change", () => render().catch(() => {}));

  // ---- paiements en attente ----
  $("bilan-attente").addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-act]");
    if (!btn) return;
    const id = btn.closest(".attente-row").dataset.id;
    const tx = btn.dataset.act === "ok" ? (prompt("N° de transaction SumUp (facultatif) :") || "") : "";
    try {
      await api(`/api/equipe/dons/${id}/statut`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ statut: btn.dataset.act, tx_code: tx }),
      });
      flashSaved();
      await render();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  $("bilan-refresh").addEventListener("click", () => render().catch((err) => showToast(err.message, true)));

  // ---- export ----
  $("bilan-export").addEventListener("click", async () => {
    try {
      if (!codes.size) await loadCodes(); // codes des secteurs, si l'onglet Suivi n'a pas encore été ouvert
      const { annee, dons } = await api("/api/admin/dons");
      // guillemets doublés, et pas de formule Excel cachée dans un nom ou une note (=, +, -, @)
      const cell = (v) => `"${String(v ?? "").replace(/^([=+\-@])/, "'$1").replace(/"/g, '""')}"`;
      const statut = { ok: "Payé", attente: "En attente", echec: "Échoué" };
      const rows = [["Date", "Secteur", "Adresse", "Montant", "Moyen", "Statut", "N° transaction", "Saisi par", "Note"]];
      for (const d of dons) {
        rows.push([new Date(d.created_at).toLocaleString("fr-FR"), codes.get(d.sector_id)?.code || d.sector_id, d.adresse,
          String(d.montant).replace(".", ","), MODE[d.mode], statut[d.statut], d.tx_code, d.personne_nom, d.note]);
      }
      const csv = "﻿" + rows.map((r) => r.map(cell).join(";")).join("\r\n");
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
      a.download = `dons-tournee-${annee}.csv`;
      document.body.appendChild(a);
      a.click();
      setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    } catch (err) {
      showToast(err.message, true);
    }
  });

  // actualisation automatique tant que l'onglet est affiché
  let busy = false;
  setInterval(async () => {
    if (busy || $("bilan-view").hidden || document.visibilityState !== "visible") return;
    busy = true;
    try { await render(); } catch { /* réessai au prochain tour */ } finally { busy = false; }
  }, 30000);

  window.Bilan = {
    async open(opts = {}) {
      if (opts.onUnauthorized) onUnauthorized = opts.onUnauthorized;
      if (opts.perms) perms = opts.perms;
      const show = (sel, ok) => document.querySelectorAll(sel).forEach((el) => { el.hidden = !ok; });
      show("#bilan-view .bilan-main", can("suivi", "dons"));
      show("#sig-section", can("suivi"));
      show("#bilan-print, #bilan-attente", can("dons"));
      await loadCodes();
      await render();
    },
    /** Onglet Réglages : mêmes réglages, sans le suivi. */
    async openReglages(opts = {}) {
      if (opts.onUnauthorized) onUnauthorized = opts.onUnauthorized;
      if (opts.perms) perms = opts.perms;
      await render();
    },
    /** Appelé par la trésorerie quand un don hors tournée ou une remise change les totaux. */
    refresh: () => (!$("bilan-view").hidden ? render() : Promise.resolve()),
  };
})();
