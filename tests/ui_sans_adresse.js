// Argent en plus sur une tournée, sans valider de maison : le responsable l'ajoute depuis la caisse de son appli,
// le trésorier depuis l'onglet Trésorerie (encore chez l'équipe ou déjà chez lui).
const { chromium, devices } = require("playwright");
const B = process.env.TEST_URL || "http://127.0.0.1:8123";
const SP = process.env.TEST_DIR || ".";
function check(c, m) { console.log(`${c ? "OK  " : "FAIL"} ${m}`); if (!c) process.exitCode = 1; }
const txt = async (pg, sel) => (await pg.textContent(sel)).replace(/\u202f|\u00a0/g, " ");
(async () => {
  const browser = await chromium.launch();
  const a = await (await browser.newContext({ viewport: { width: 1360, height: 950 } })).newPage();
  const errors = [];
  a.on("pageerror", (e) => errors.push(e.message));
  a.on("dialog", (d) => d.accept());
  await a.route(/tile\.openstreetmap\.org|data\.geopf\.fr|fonts\.g/, (r) => r.abort());
  await a.goto(`${B}/admin`); await a.fill("#password", "secret123"); await a.click("#login-form button");
  await a.waitForSelector("#editor-view:not([hidden])");
  const req = a.request;
  await req.put(`${B}/api/admin/settings`, { data: { suivi_adresses: true, dons_actifs: true } });
  const autos = (await (await req.get(`${B}/api/admin/communes/courzieu`)).json()).auto_sectors;
  const secs = (await (await req.put(`${B}/api/admin/communes/courzieu/sectors`, { data: { sectors: autos } })).json()).sectors;
  const [jean] = (await (await req.post(`${B}/api/admin/personnes`, { data: { personnes: [{ nom: "Jean Dupont" }] } })).json()).personnes;
  await req.put(`${B}/api/admin/secteurs/${secs[0].id}/equipe`, { data: { membres: [{ personne_id: jean.id, role: "responsable" }] } });

  // 1. le responsable, sur son téléphone : 8 € en plus dans la caisse
  const p = await (await browser.newContext({ ...devices["iPhone 13"] })).newPage();
  p.on("pageerror", (e) => errors.push(e.message));
  await p.route(/tile\.openstreetmap\.org|data\.geopf\.fr|fonts\.g/, (r) => r.abort());
  await p.goto(`${B}/equipe#acces=${jean.code}`); await p.waitForTimeout(1500);
  await p.click('.t-tabs a[data-tab="caisse"]'); await p.waitForTimeout(400);
  await p.click('[data-action="plus"]');
  check(await p.isVisible("#plus-dialog"), "« Argent en plus » ouvre la fenêtre");
  await p.fill("#plus-montant", "8"); await p.fill("#plus-note", "trouvé dans la sacoche");
  await p.click('#plus-form button[type="submit"]'); await p.waitForTimeout(1200);
  const caisse = await txt(p, "#v-caisse");
  check(!(await p.isVisible("#plus-dialog")) && caisse.includes("Sans adresse (argent en plus)"), "le don apparaît « Sans adresse (argent en plus) »");
  check(/Caisse à remettre\s*8 €/.test(caisse) && /Total du secteur\s*8 €/.test(caisse) && !caisse.includes("🧾"), `compté dans le total et la caisse à remettre`);
  await p.screenshot({ path: `${SP}/sans-adresse-equipe.png` });

  // 2. le trésorier : 15 € déjà chez lui pour le secteur 2
  await a.click('.admin-tab[data-tab="tresorerie"]'); await a.waitForTimeout(1500);
  check((await txt(a, "#sa-list")).includes("8,00 €") && (await txt(a, "#sa-list")).includes("dans la caisse de l'équipe"), "l'ajout du responsable est listé (dans la caisse de l'équipe)");
  await a.selectOption("#sa-secteur", String(secs[1].id));
  await a.fill("#sa-montant", "15"); await a.selectOption("#sa-chez", "tresorier");
  await a.click('#sa-form button[type="submit"]'); await a.waitForTimeout(1500);
  check((await txt(a, "#sa-list")).includes("15,00 €") && (await txt(a, "#sa-list")).includes("chez le trésorier"), "ajout du trésorier listé (chez le trésorier)");
  check((await txt(a, "#treso-dispo")).includes("15,00 €"), "les 15 € sont à déposer en banque");
  check((await txt(a, "#treso-mouv")).includes("Argent en plus"), "mouvement de caisse « Argent en plus »");
  await a.locator("#sans-adresse-section").screenshot({ path: `${SP}/sans-adresse-admin.png` });
  // annulation
  await a.locator('#sa-list tr:not(.annule) [data-act="annuler"]').first().click(); await a.waitForTimeout(1500);
  check(await a.locator("#sa-list tr.annule").count() === 1 && (await txt(a, "#treso-dispo")).includes("Rien à déposer"), "annulé : barré, plus rien à déposer");
  // 3. le suivi par secteur compte bien les 8 €
  await a.click('.admin-tab[data-tab="bilan"]'); await a.waitForTimeout(1200);
  check((await txt(a, "#bilan-body")).includes("8,00 €"), "Suivi : 8 € sur le secteur du responsable");
  check(errors.length === 0, `aucune erreur JS ${errors.join(" | ")}`);
  await browser.close();
})();
