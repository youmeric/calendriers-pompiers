/* Onglet « Trésorerie » de l'admin : l'argent de la tournée du terrain jusqu'à la banque.
   Où est l'argent (équipes, trésorier, banque), remises à confirmer, dépôts en banque faits au fur
   et à mesure, mouvements de la caisse du trésorier avec le solde après chacun, dons hors tournée. */
(() => {
  "use strict";
  const { escapeHtml, fetchJSON, showToast } = window.Common;
  const $ = (id) => document.getElementById(id);
  const euros = (v) => `${Number(v).toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} €`;
  const signed = (v) => (Math.abs(v) < 0.005 ? `<span class="hint">—</span>` : `<span class="${v < 0 ? "mv-out" : "mv-in"}">${v > 0 ? "+" : "−"} ${euros(Math.abs(v))}</span>`);
  const dateFr = (iso) => new Date(iso.length === 10 ? `${iso}T12:00:00` : iso).toLocaleDateString("fr-FR");
  const dateTimeFr = (iso) => new Date(iso).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" });
  const nbChq = (n) => `${n} chèque${Math.abs(n) > 1 ? "s" : ""}`;
  const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
  const parseEuros = (v) => { const n = Number(String(v || "").replace(/\s/g, "").replace(",", ".").replace(/[^0-9.]/g, "")); return Number.isFinite(n) ? n : 0; };
  const json = (method, body) => ({ method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

  let onUnauthorized = () => {};
  let data = null;

  async function api(url, options) {
    try {
      return await fetchJSON(url, options);
    } catch (err) {
      if (err.status === 401) onUnauthorized();
      if (err.status === 422 && !err.message) err.message = "Valeur refusée : vérifiez la saisie.";
      throw err;
    }
  }

  function flashSaved() {
    const el = $("treso-saved");
    el.hidden = false;
    el.classList.remove("pop");
    void el.offsetWidth;
    el.classList.add("pop");
    clearTimeout(flashSaved.t);
    flashSaved.t = setTimeout(() => { el.hidden = true; }, 1800);
  }

  // ---- où est l'argent ----
  function renderFlow(t) {
    const c = t.chaine;
    const sum = (x) => x.especes + x.cheques;
    const split = (x) => `${euros(x.especes)} espèces · ${euros(x.cheques)} en ${nbChq(x.nb_cheques)}`;
    const step = (cls, titre, x, extra) => `<div class="treso-step ${cls}"><span>${titre}</span><strong>${euros(sum(x))}</strong><small>${split(x)}</small>${extra || ""}</div>`;
    const conf = t.a_confirmer.nb
      ? `<small class="treso-wait">+ ${euros(sum(t.a_confirmer))} déclarés par ${t.a_confirmer.nb > 1 ? `${t.a_confirmer.nb} équipes` : "une équipe"}, à confirmer</small>` : "";
    $("treso-flow").innerHTML = `
      ${step("", "Encaissé", c.encaisse, `<small class="hint">espèces et chèques, dons hors tournée compris</small>`)}
      <span class="treso-arrow" aria-hidden="true">→</span>
      ${step(sum(c.reste_terrain) > 0.005 ? "warn" : "", "Encore chez les équipes", c.reste_terrain, `<small class="hint">à vous remettre</small>`)}
      <span class="treso-arrow" aria-hidden="true">→</span>
      ${step("main", "Chez vous, à déposer", t.a_deposer, conf)}
      <span class="treso-arrow" aria-hidden="true">→</span>
      ${step("ok", "Déposé en banque", c.depose, t.dernier_depot ? `<small class="hint">dernier dépôt le ${dateFr(t.dernier_depot)}</small>` : `<small class="hint">aucun dépôt pour l'instant</small>`)}
      <p class="treso-carte">💳 Carte (SumUp) : <b>${euros(c.carte.total)}</b> en ${c.carte.nb} paiement${c.carte.nb > 1 ? "s" : ""}, versés directement par SumUp sur le compte de l'amicale.</p>`;
    const alerts = [];
    if (t.cloture) alerts.push(`<div class="warning"><div class="warning-body"><b>Tournée ${t.annee} clôturée</b> : les remises et les dépôts ne peuvent plus être modifiés (dossier comptable).</div></div>`);
    if (t.a_deposer.especes < -0.005 || t.a_deposer.cheques < -0.005) {
      alerts.push(`<div class="warning warn"><div class="warning-body"><b>Plus de dépôts que d'argent reçu</b> : une remise n'est peut-être pas encore confirmée, ou un dépôt a été saisi deux fois.</div></div>`);
    }
    $("treso-alertes").innerHTML = alerts.join("");
  }

  // ---- remises à confirmer, historique des remises ----
  const ecart = (v) => (Math.abs(v) < 0.005 ? "" : ` <span class="ecart ${v < 0 ? "neg" : "pos"}" title="Écart avec ce que l'équipe avait encaissé">${v > 0 ? "+" : ""}${euros(v)}</span>`);
  function remiseRow(r, withActions) {
    return `<tr data-id="${r.id}" class="${r.annule_le ? "cancelled" : ""}">
      <td>${dateTimeFr(r.created_at)}</td>
      <td><b>${escapeHtml(r.secteur || "—")}</b></td>
      <td>${escapeHtml(r.remis_par)} <span class="hint">→</span> ${escapeHtml(r.recu_par)}${r.note ? `<small>${escapeHtml(r.note)}</small>` : ""}</td>
      <td>${euros(r.especes)}${ecart(r.ecart_especes)}</td>
      <td>${euros(r.cheques)} <small>${nbChq(r.nb_cheques)}</small>${ecart(r.ecart_cheques)}</td>
      <td>${r.annule_le ? `<small>annulée par ${escapeHtml(r.annule_par || "")}</small>`
        : r.confirme_le ? `<span class="confirmed">✓ reçue le ${dateFr(r.confirme_le)}</span>`
          : withActions ? `<button type="button" class="btn small primary" data-act="confirm">Confirmer la réception</button>` : `<span class="hint">à confirmer</span>`}</td>
      <td>${withActions && !r.annule_le && !data.cloture ? `<button type="button" class="icon-btn danger" data-act="delete" title="Annuler cette remise (saisie par erreur)" aria-label="Annuler cette remise">✕</button>` : ""}</td>
    </tr>`;
  }
  const remisesTable = (rows, withActions) => `<div class="bilan-table-wrap"><table class="bilan-table remises-table stack"><thead><tr>
      <th>Déclarée le</th><th>Secteur</th><th>Remise par → à</th><th>Espèces</th><th>Chèques</th><th>Réception</th><th></th></tr></thead>
      <tbody>${rows.map((r) => remiseRow(r, withActions)).join("")}</tbody></table></div>`;

  function renderRemises(t) {
    const pending = t.remises.filter((r) => !r.confirme_le && !r.annule_le).sort((a, b) => a.created_at.localeCompare(b.created_at));
    $("treso-confirm-count").hidden = !pending.length;
    $("treso-confirm-count").textContent = pending.length;
    $("treso-confirm").innerHTML = pending.length ? remisesTable(pending, !t.cloture)
      : `<p class="empty-ok">✓ Rien à confirmer : toutes les remises déclarées sont reçues.</p>`;
    const all = [...t.remises].sort((a, b) => b.created_at.localeCompare(a.created_at));
    $("remises-list").innerHTML = all.length ? remisesTable(all, !t.cloture) : `<p class="hint">Aucune remise pour l'instant.</p>`;
  }

  async function onRemiseClick(e) {
    const btn = e.target.closest("[data-act]");
    if (!btn) return;
    const id = btn.closest("tr").dataset.id;
    try {
      if (btn.dataset.act === "confirm") {
        await api(`/api/admin/remises/${id}/confirmer`, json("POST", { confirme: true }));
        showToast("Remise confirmée : l'argent est dans votre caisse ✓");
      } else {
        if (!confirm("Annuler cette remise (saisie par erreur) ? Elle ne comptera plus mais restera visible dans le dossier comptable.")) return;
        await api(`/api/admin/remises/${id}`, { method: "DELETE" });
      }
      flashSaved();
      await reload();
    } catch (err) { showToast(err.message, true); }
  }
  $("treso-confirm").addEventListener("click", onRemiseClick);
  $("remises-list").addEventListener("click", onRemiseClick);

  // ---- dépôts en banque ----
  function renderDeposit(t) {
    const a = t.a_deposer;
    const vide = a.especes < 0.005 && a.cheques < 0.005;
    $("treso-dispo").innerHTML = vide
      ? "Rien à déposer pour l'instant : tout l'argent reçu est déjà en banque."
      : `En caisse chez vous : <b>${euros(a.especes)}</b> en espèces et <b>${euros(a.cheques)}</b> en ${nbChq(a.nb_cheques)}. Vous pouvez tout déposer ou seulement une partie.`;
    $("tr-d-tout").disabled = vide;
    $("treso-depot").hidden = !!t.cloture;
    if (!$("tr-d-date").value) $("tr-d-date").value = today();
    const rows = [...t.depots].sort((x, y) => (y.date_depot + y.created_at).localeCompare(x.date_depot + x.created_at));
    const ok = rows.filter((d) => !d.annule_le);
    const tot = ok.reduce((s, d) => ({ especes: s.especes + d.especes, cheques: s.cheques + d.cheques, nb: s.nb + d.nb_cheques }), { especes: 0, cheques: 0, nb: 0 });
    $("treso-depots").innerHTML = rows.length ? `<div class="bilan-table-wrap"><table class="bilan-table depots-table stack"><thead><tr>
        <th>Date</th><th>Espèces</th><th>Chèques</th><th>Total</th><th>Bordereau</th><th>Saisi par</th><th></th></tr></thead><tbody>
      ${rows.map((d) => `<tr data-id="${d.id}" class="${d.annule_le ? "cancelled" : ""}"><td><b>${dateFr(d.date_depot)}</b></td>
        <td>${euros(d.especes)}</td><td>${euros(d.cheques)} <small>${nbChq(d.nb_cheques)}</small></td><td><b>${euros(d.especes + d.cheques)}</b></td>
        <td>${escapeHtml(d.reference || "")}${d.note ? `<small>${escapeHtml(d.note)}</small>` : ""}</td>
        <td>${escapeHtml(d.par)}${d.annule_le ? `<small>annulé par ${escapeHtml(d.annule_par || "")}</small>` : ""}</td>
        <td>${d.annule_le || t.cloture ? "" : `<button type="button" class="icon-btn danger" data-act="cancel-depot" title="Annuler ce dépôt (saisi par erreur)" aria-label="Annuler ce dépôt">✕</button>`}</td></tr>`).join("")}
      <tr class="bilan-total-row"><td>Total déposé</td><td>${euros(tot.especes)}</td><td>${euros(tot.cheques)} <small>${nbChq(tot.nb)}</small></td><td><b>${euros(tot.especes + tot.cheques)}</b></td><td colspan="3">${ok.length} dépôt${ok.length > 1 ? "s" : ""}</td></tr>
      </tbody></table></div>` : `<p class="hint">Aucun dépôt enregistré. Après chaque passage à la banque, saisissez le montant ci-dessus : le suivi se met à jour tout seul.</p>`;
  }

  $("tr-d-tout").addEventListener("click", () => {
    const a = data.a_deposer;
    $("tr-d-esp").value = a.especes > 0 ? String(a.especes).replace(".", ",") : "";
    $("tr-d-chq").value = a.cheques > 0 ? String(a.cheques).replace(".", ",") : "";
    $("tr-d-nb").value = a.nb_cheques > 0 ? a.nb_cheques : "";
  });

  $("treso-depot").addEventListener("submit", async (e) => {
    e.preventDefault();
    const especes = parseEuros($("tr-d-esp").value), cheques = parseEuros($("tr-d-chq").value);
    const nb = Number($("tr-d-nb").value) || 0;
    if (!(especes > 0 || cheques > 0)) { showToast("Indiquez le montant déposé (espèces et/ou chèques).", true); return; }
    if (cheques > 0 && !nb && !confirm("Vous n'avez pas indiqué le nombre de chèques. Enregistrer quand même ?")) return;
    const a = data.a_deposer;
    if ((especes > a.especes + 0.005 || cheques > a.cheques + 0.005)
      && !confirm(`Ce dépôt dépasse ce que vous avez en caisse (${euros(Math.max(a.especes, 0))} espèces, ${euros(Math.max(a.cheques, 0))} chèques).\n`
        + "Une remise n'est peut-être pas encore confirmée. Enregistrer quand même ?")) return;
    try {
      await api("/api/admin/depots", json("POST", {
        date_depot: $("tr-d-date").value, especes, cheques, nb_cheques: nb,
        reference: $("tr-d-ref").value.trim(), note: $("tr-d-note").value.trim(),
      }));
      showToast(`Dépôt de ${euros(especes + cheques)} enregistré ✓`);
      ["tr-d-esp", "tr-d-chq", "tr-d-nb", "tr-d-ref", "tr-d-note"].forEach((id) => { $(id).value = ""; });
      $("tr-d-date").value = today();
      flashSaved();
      await reload();
    } catch (err) { showToast(err.message, true); }
  });

  $("treso-depots").addEventListener("click", async (e) => {
    const btn = e.target.closest('[data-act="cancel-depot"]');
    if (!btn) return;
    if (!confirm("Annuler ce dépôt (saisi par erreur) ? Il restera visible, barré, et l'argent reviendra « à déposer ».")) return;
    try {
      await api(`/api/admin/depots/${btn.closest("tr").dataset.id}`, { method: "DELETE" });
      showToast("Dépôt annulé");
      flashSaved();
      await reload();
    } catch (err) { showToast(err.message, true); }
  });

  // ---- mouvements de la caisse du trésorier ----
  const ICON = { remise: "📥", annexe: "📮", depot: "🏦" };
  function renderMouvements(t) {
    const m = t.mouvements;
    $("treso-mouv").innerHTML = m.length ? `<div class="bilan-table-wrap"><table class="bilan-table mouv-table stack"><thead><tr>
        <th>Date</th><th>Mouvement</th><th>Espèces</th><th>Chèques</th><th>En caisse après</th></tr></thead><tbody>
      ${m.map((x) => `<tr class="mv-${x.type}"><td>${dateFr(x.jour)}</td>
        <td>${ICON[x.type] || ""} ${escapeHtml(x.libelle)}${x.detail ? `<small>${escapeHtml(x.detail)}</small>` : ""}</td>
        <td>${signed(x.especes)}</td><td>${signed(x.cheques)}${x.nb_cheques ? ` <small>${x.nb_cheques > 0 ? "+" : "−"}${nbChq(Math.abs(x.nb_cheques))}</small>` : ""}</td>
        <td class="${x.solde.especes < -0.005 || x.solde.cheques < -0.005 ? "ecart neg" : ""}"><b>${euros(x.solde.especes + x.solde.cheques)}</b>
          <small>${euros(x.solde.especes)} esp. · ${euros(x.solde.cheques)} chq.</small></td></tr>`).join("")}
      </tbody></table></div>` : `<p class="hint">Aucun mouvement : rien n'a encore été remis ni déposé.</p>`;
  }

  // ---- dons hors tournée (boîte aux lettres de la caserne, reçus après la tournée…) ----
  const MODE_AX = { especes: "espèces", cheque: "chèque", cb: "carte" };
  async function loadAnnexes() {
    const r = await api("/api/admin/dons-annexes");
    const actifs = r.dons.filter((d) => !d.annule_le);
    $("annexes-list").innerHTML = r.dons.length ? `<p class="hint">${actifs.length} don${actifs.length > 1 ? "s" : ""} hors tournée en ${r.annee} : <b>${euros(r.totaux.total)}</b></p>
      <div class="bilan-table-wrap"><table class="bilan-table annexes-table stack"><thead><tr><th>N°</th><th>Date</th><th>Origine</th><th>Montant</th><th>Précisions</th><th>Saisi par</th><th></th></tr></thead><tbody>
      ${r.dons.map((d) => `<tr data-id="${d.id}" class="${d.annule_le ? "annule" : ""}"><td>${d.numero}</td>
        <td>${new Date(d.created_at).toLocaleDateString("fr-FR")}</td><td>${escapeHtml(d.origine_label)}</td>
        <td><b>${euros(d.montant)}</b> ${MODE_AX[d.mode]}${d.tx_code ? ` <small>n° ${escapeHtml(d.tx_code)}</small>` : ""}</td>
        <td>${escapeHtml(d.note)}${d.annule_le ? `<small class="hint">annulé : ${escapeHtml(d.motif || "")}</small>` : ""}</td><td>${escapeHtml(d.par)}</td>
        <td>${d.annule_le ? "" : `<button type="button" class="icon-btn danger" data-act="annuler" aria-label="Annuler ce don">✕</button>`}</td></tr>`).join("")}
      </tbody></table></div>` : `<p class="hint">Aucun don hors tournée pour l'instant.</p>`;
  }

  $("ax-mode").addEventListener("change", () => { $("ax-cheque-box").hidden = $("ax-mode").value !== "cheque"; });
  $("annexe-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const montant = parseEuros($("ax-montant").value);
    if (!(montant > 0)) { showToast("Indiquez le montant du don.", true); return; }
    try {
      const d = await api("/api/admin/dons-annexes", json("POST", {
        montant, mode: $("ax-mode").value, origine: $("ax-origine").value, note: $("ax-note").value.trim(),
        tx_code: $("ax-mode").value === "cheque" ? $("ax-tx").value.trim() : "",
      }));
      showToast(`Don de ${euros(d.montant)} ajouté (n° ${d.numero}) ✓`);
      $("ax-montant").value = ""; $("ax-note").value = ""; $("ax-tx").value = "";
      await reload();
    } catch (err) { showToast(err.message, true); }
  });
  $("annexes-list").addEventListener("click", async (e) => {
    const btn = e.target.closest('[data-act="annuler"]');
    if (!btn) return;
    const motif = prompt("Motif de l'annulation (le don reste au registre, marqué annulé) :", "erreur de saisie");
    if (motif === null) return;
    try {
      await api(`/api/admin/dons-annexes/${btn.closest("tr").dataset.id}?motif=${encodeURIComponent(motif)}`, { method: "DELETE" });
      showToast("Don annulé");
      await reload();
    } catch (err) { showToast(err.message, true); }
  });

  // ---- argent en plus sur une tournée, sans maison connue ----
  async function loadSansAdresse() {
    const r = await api("/api/admin/dons-sans-adresse");
    const sel = $("sa-secteur");
    const keep = sel.value;
    sel.innerHTML = `<option value="">Choisir…</option>` + r.secteurs.map((s) => `<option value="${s.id}">${escapeHtml(s.label)}</option>`).join("");
    if (keep && r.secteurs.some((s) => String(s.id) === keep)) sel.value = keep;
    const actifs = r.dons.filter((d) => !d.annule_le);
    const total = actifs.reduce((n, d) => n + d.montant, 0);
    $("sa-list").innerHTML = r.dons.length ? `<p class="hint">${actifs.length} ajout${actifs.length > 1 ? "s" : ""} sans adresse en ${r.annee} : <b>${euros(total)}</b></p>
      <div class="bilan-table-wrap"><table class="bilan-table annexes-table stack"><thead><tr><th>N°</th><th>Tournée</th><th>Date</th><th>Montant</th><th>Argent</th><th>Précisions</th><th>Saisi par</th><th></th></tr></thead><tbody>
      ${r.dons.map((d) => `<tr data-id="${d.id}" class="${d.annule_le ? "annule" : ""}"><td>${d.numero}</td><td>${escapeHtml(d.secteur)}</td>
        <td>${new Date(d.created_at).toLocaleDateString("fr-FR")}</td>
        <td><b>${euros(d.montant)}</b> ${MODE_AX[d.mode]}${d.tx_code ? ` <small>n° ${escapeHtml(d.tx_code)}</small>` : ""}</td>
        <td>${d.mode === "cb" ? "compte SumUp" : d.chez === "tresorier" ? "chez le trésorier" : "dans la caisse de l'équipe"}</td>
        <td>${escapeHtml(d.note)}${d.annule_le ? `<small class="hint">annulé : ${escapeHtml(d.motif || "")}</small>` : ""}</td><td>${escapeHtml(d.par)}</td>
        <td>${d.annule_le ? "" : `<button type="button" class="icon-btn danger" data-act="annuler" aria-label="Annuler cet ajout">✕</button>`}</td></tr>`).join("")}
      </tbody></table></div>` : "";
  }

  $("sa-mode").addEventListener("change", () => { $("sa-cheque-box").hidden = $("sa-mode").value !== "cheque"; });
  $("sa-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const sid = $("sa-secteur").value;
    const montant = parseEuros($("sa-montant").value);
    if (!sid) { showToast("Choisissez la tournée.", true); return; }
    if (!(montant > 0)) { showToast("Indiquez le montant.", true); return; }
    try {
      const d = await api(`/api/admin/secteurs/${sid}/dons-sans-adresse`, json("POST", {
        montant, mode: $("sa-mode").value, chez: $("sa-chez").value, note: $("sa-note").value.trim(),
        tx_code: $("sa-mode").value === "cheque" ? $("sa-tx").value.trim() : "",
      }));
      showToast(`${euros(d.montant)} ajoutés à ${d.secteur} (n° ${d.numero}) ✓`);
      $("sa-montant").value = ""; $("sa-note").value = ""; $("sa-tx").value = "";
      await reload();
    } catch (err) { showToast(err.message, true); }
  });
  $("sa-list").addEventListener("click", async (e) => {
    const btn = e.target.closest('[data-act="annuler"]');
    if (!btn) return;
    const motif = prompt("Motif de l'annulation (l'ajout reste au registre, marqué annulé) :", "erreur de saisie");
    if (motif === null) return;
    try {
      await api(`/api/admin/dons-sans-adresse/${btn.closest("tr").dataset.id}?motif=${encodeURIComponent(motif)}`, { method: "DELETE" });
      showToast("Ajout annulé");
      await reload();
    } catch (err) { showToast(err.message, true); }
  });

  // ---- chargement ----
  async function reload() {
    const [t] = await Promise.all([api("/api/admin/tresorerie"), loadAnnexes(), loadSansAdresse()]);
    data = t;
    $("treso-annee").textContent = String(t.annee);
    renderFlow(t);
    renderRemises(t);
    renderDeposit(t);
    renderMouvements(t);
    if (window.Bilan && window.Bilan.refresh) window.Bilan.refresh().catch(() => {});
  }

  $("treso-refresh").addEventListener("click", () => reload().catch((err) => showToast(err.message, true)));

  // actualisation automatique tant que l'onglet est affiché (les équipes déclarent leurs remises depuis le terrain)
  let busy = false;
  setInterval(async () => {
    const typing = document.activeElement && $("treso-view").contains(document.activeElement) && document.activeElement.matches("input, select, textarea");
    if (busy || typing || $("treso-view").hidden || document.visibilityState !== "visible") return;
    busy = true;
    try { await reload(); } catch { /* réessai au prochain tour */ } finally { busy = false; }
  }, 30000);

  window.Treso = {
    async open(opts = {}) {
      if (opts.onUnauthorized) onUnauthorized = opts.onUnauthorized;
      await reload();
    },
  };
})();
