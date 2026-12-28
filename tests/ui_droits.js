// « Ce que les équipes peuvent faire » : l'admin règle, l'appli des équipes suit (boutons cachés, maison ajoutée tout de suite).
const { chromium, devices } = require("playwright");
const B = process.env.TEST_URL || "http://127.0.0.1:8123";
const SP = process.env.TEST_DIR || ".";
function check(c, m) { console.log(`${c ? "OK  " : "FAIL"} ${m}`); if (!c) process.exitCode = 1; }
(async () => {
  const browser = await chromium.launch();
  const errors = [];
  const block = (p) => p.route(/tile\.openstreetmap\.org|data\.geopf\.fr|fonts\.g/, (r) => r.abort());
  const a = await (await browser.newContext({ viewport: { width: 1360, height: 950 } })).newPage();
  a.on("pageerror", (e) => errors.push(e.message)); await block(a);
  await a.goto(`${B}/admin`); await a.fill("#password", "secret123"); await a.click("#login-form button");
  await a.waitForSelector("#editor-view:not([hidden])");
  const req = a.request;
  await req.put(`${B}/api/admin/settings`, { data: { suivi_adresses: true, dons_actifs: true } });
  const autos = (await (await req.get(`${B}/api/admin/communes/courzieu`)).json()).auto_sectors;
  const secs = (await (await req.put(`${B}/api/admin/communes/courzieu/sectors`, { data: { sectors: autos } })).json()).sectors;
  const [jean, paul] = (await (await req.post(`${B}/api/admin/personnes`, { data: { personnes: [{ nom: "Jean Dupont" }, { nom: "Paul Martin" }] } })).json()).personnes;
  await req.put(`${B}/api/admin/secteurs/${secs[0].id}/equipe`, { data: { membres: [{ personne_id: jean.id, role: "responsable" }, { personne_id: paul.id, role: "equipier" }] } });
  const adrs = (await (await req.get(`${B}/api/communes/courzieu`)).json()).sectors.find((s) => s.id === secs[0].id).addresses;
  const team = (await browser.newContext()).request;
  await team.post(`${B}/api/equipe/login`, { data: { code: paul.code } });
  await team.post(`${B}/api/equipe/dons`, { data: { slug: "courzieu", address_id: adrs[0].id, montant: 10, mode: "especes" } });

  // 1. l'admin règle dans l'onglet Réglages
  await a.click('.admin-tab[data-tab="reglages"]'); await a.waitForTimeout(1000);
  check(await a.isVisible("#droits-card") && await a.inputValue('[data-setting="droit_maison"]') === "valider", "Réglages : « Ce que les équipes peuvent faire », valeurs d'aujourd'hui par défaut");
  await a.selectOption('[data-setting="droit_maison"]', "direct"); await a.waitForTimeout(600);
  check(await a.isVisible("#reglages-saved"), "réglage enregistré");
  await a.selectOption('[data-setting="droit_logements"]', "non"); await a.waitForTimeout(400);
  await a.selectOption('[data-setting="droit_notes"]', "responsable"); await a.waitForTimeout(400);
  await a.selectOption('[data-setting="droit_annuler_dons"]', "responsable"); await a.waitForTimeout(400);
  await a.selectOption('[data-setting="droit_vide"]', "non"); await a.waitForTimeout(400);
  const st = await (await req.get(`${B}/api/admin/settings`)).json();
  check(st.droit_maison === "direct" && st.droit_logements === "non" && st.droit_notes === "responsable" && st.droit_vide === "non", "réglages enregistrés côté serveur");
  check(await a.$eval('[data-setting="droit_maison"]', (e) => e.classList.contains("droit-auto")) && await a.$eval('[data-setting="droit_vide"]', (e) => e.classList.contains("droit-off")), "couleurs : vert « tout de suite », rouge « interdit »");
  await a.locator("#droits-card").screenshot({ path: `${SP}/droits-admin.png` });

  // 2. l'équipier sur son téléphone
  const p = await (await browser.newContext({ ...devices["iPhone 13"] })).newPage();
  p.on("pageerror", (e) => errors.push(e.message)); await block(p);
  await p.goto(`${B}/equipe#acces=${paul.code}`); await p.waitForTimeout(1500);
  await p.click('.t-tabs a[data-tab="maisons"]'); await p.click('.t-filter[data-filter="all"]'); await p.waitForTimeout(300);
  await p.locator(".t-row").first().locator(".t-row-main").click(); await p.waitForTimeout(300);
  check(await p.isHidden("#tf-bld") && await p.isHidden("#tf-note-box"), "fiche : immeuble et note cachés (pas permis à l'équipier)");
  await p.click("#tf-sig"); await p.waitForTimeout(300);
  const types = await p.$$eval('input[name="sig-type"]', (rs) => rs.filter((r) => !r.closest("label").hidden).map((r) => r.value));
  check(!types.includes("vide") && types.includes("erreur") && (await p.textContent("#sig-dialog")).includes("Numéro ou nom de rue faux"), `signalement : « maison vide » retiré (${types.join(", ")})`);
  await p.click('#sig-form [data-close]'); await p.waitForTimeout(200);
  await p.click('.t-tabs a[data-tab="caisse"]'); await p.waitForTimeout(300);
  check(await p.locator('#v-caisse [data-act="delete"]').count() === 0, "caisse : l'équipier ne peut plus annuler son don");
  // maison manquante ajoutée tout de suite
  await p.click('.t-tabs a[data-tab="maisons"]'); await p.waitForTimeout(200);
  await p.click("#v-maisons .t-missing"); await p.waitForTimeout(500);
  const box = await p.locator("#t-map").boundingBox();
  await p.mouse.click(box.x + box.width / 2 + 25, box.y + box.height / 2 + 25); await p.waitForTimeout(400);
  check((await p.textContent("#sig-address")).includes("tout de suite"), "maison manquante : « ajoutée tout de suite »");
  await p.fill("#sig-numero", "99"); await p.fill("#sig-voie", "Chemin des Essais");
  check(await p.$eval("#sig-form", (f) => f.scrollWidth <= f.clientWidth + 1), "fenêtre de signalement : rien ne déborde");
  await p.screenshot({ path: `${SP}/droits-equipe-manquante.png` });
  await p.click('#sig-form button[type="submit"]'); await p.waitForTimeout(2000);
  await p.click('.t-tabs a[data-tab="maisons"]'); await p.click('.t-filter[data-filter="all"]'); await p.waitForTimeout(300);
  await p.fill("#t-search", "Chemin des Essais"); await p.waitForTimeout(400);
  check((await p.textContent("#t-list")).includes("99 Chemin des Essais"), "la nouvelle maison est déjà dans la liste de l'équipe");

  // 3. l'admin la voit, marquée « tout de suite », et peut défaire
  await a.click('.admin-tab[data-tab="bilan"]'); await a.waitForTimeout(1500);
  const sig = await a.textContent("#sig-list");
  check(sig.includes("maison ajoutée tout de suite"), "admin : signalement « ⚡ maison ajoutée tout de suite »");
  await a.locator('#sig-list details summary').click().catch(() => {});
  await a.click('#sig-list [data-act="defaire"]'); await a.waitForTimeout(1200);
  const after = await (await req.get(`${B}/api/communes/courzieu`)).json();
  check(!after.sectors.some((s) => s.addresses.some((x) => x.label === "99 Chemin des Essais")), "« Défaire » : la maison est retirée");

  // 4. le responsable garde ses droits
  const j = await (await browser.newContext({ ...devices["iPhone 13"] })).newPage();
  j.on("pageerror", (e) => errors.push(e.message)); await block(j);
  await j.goto(`${B}/equipe#acces=${jean.code}`); await j.waitForTimeout(1500);
  await j.click('.t-tabs a[data-tab="maisons"]'); await j.click('.t-filter[data-filter="all"]'); await j.waitForTimeout(300);
  await j.locator(".t-row").first().locator(".t-row-main").click(); await j.waitForTimeout(300);
  check(await j.isVisible("#tf-note-box") && await j.isHidden("#tf-bld"), "responsable : note permise, immeuble toujours caché (personne)");
  check(errors.length === 0, `aucune erreur JS ${errors.join(" | ")}`);
  await browser.close();
})();
