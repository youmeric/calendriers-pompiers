// Historique des tournées : onglet Suivi (photo de chaque année), bilan « tournées d'alors » / « d'aujourd'hui », année par année.
const { chromium } = require("playwright");
const B = process.env.TEST_URL || "http://127.0.0.1:8123";
const SP = process.env.TEST_DIR || ".";
function check(c, m) { console.log(`${c ? "OK  " : "FAIL"} ${m}`); if (!c) process.exitCode = 1; }
const txt = async (pg, sel) => (await pg.textContent(sel)).replace(/\u202f|\u00a0/g, " ");
(async () => {
  const browser = await chromium.launch();
  const errors = [];
  const ctx = await browser.newContext({ viewport: { width: 1360, height: 950 } });
  const a = await ctx.newPage();
  a.on("pageerror", (e) => errors.push(e.message));
  await a.route(/tile\.openstreetmap\.org|data\.geopf\.fr|fonts\.g/, (r) => r.abort());
  await a.goto(`${B}/admin`); await a.fill("#password", "secret123"); await a.click("#login-form button");
  await a.waitForSelector("#editor-view:not([hidden])");
  const req = a.request;
  await req.put(`${B}/api/admin/settings`, { data: { suivi_adresses: true, dons_actifs: true, annee: 2026 } });
  const autos = (await (await req.get(`${B}/api/admin/communes/courzieu`)).json()).auto_sectors;
  const secs = (await (await req.put(`${B}/api/admin/communes/courzieu/sectors`, { data: { sectors: autos } })).json()).sectors;
  const [jean] = (await (await req.post(`${B}/api/admin/personnes`, { data: { personnes: [{ nom: "Jean Dupont" }] } })).json()).personnes;
  await req.put(`${B}/api/admin/secteurs/${secs[0].id}/equipe`, { data: { membres: [{ personne_id: jean.id, role: "responsable" }] } });
  const pub = async () => (await (await req.get(`${B}/api/communes/courzieu`)).json()).sectors;
  const h1 = (await pub()).find((s) => s.id === secs[0].id).addresses.slice(0, 3);
  const team = (await browser.newContext()).request;
  await team.post(`${B}/api/equipe/login`, { data: { code: jean.code } });
  for (const [x, m] of [[h1[0], 10], [h1[1], 20], [h1[2], 0]]) {
    await team.post(`${B}/api/communes/courzieu/addresses/${x.id}/status`, { data: { status: "fait" } });
    if (m) await team.post(`${B}/api/equipe/dons`, { data: { slug: "courzieu", address_id: x.id, montant: m, mode: "especes" } });
  }
  await req.get(`${B}/api/admin/historique`); // photo 2026
  // 2027 : les secteurs 1 et 2 échangent leur zone, une maison faite
  await req.put(`${B}/api/admin/settings`, { data: { annee: 2027 } });
  const adm = (await (await req.get(`${B}/api/admin/communes/courzieu`)).json()).sectors;
  const poly = Object.fromEntries(adm.map((s) => [s.id, s.polygon]));
  await req.put(`${B}/api/admin/communes/courzieu/sectors`, { data: { sectors: adm.map((s) => ({ id: s.id, nom: s.nom, couleur: s.couleur,
    polygon: s.id === secs[0].id ? poly[secs[1].id] : s.id === secs[1].id ? poly[secs[0].id] : s.polygon })) } });
  await req.put(`${B}/api/admin/secteurs/${secs[1].id}/equipe`, { data: { membres: [{ personne_id: jean.id, role: "responsable" }] } });
  const b = (await pub()).find((s) => s.id === secs[1].id).addresses[0];
  await team.post(`${B}/api/communes/courzieu/addresses/${b.id}/status`, { data: { status: "fait" } });
  await team.post(`${B}/api/equipe/dons`, { data: { slug: "courzieu", address_id: b.id, montant: 15, mode: "cheque" } });

  // onglet Suivi : historique
  await a.click('.admin-tab[data-tab="bilan"]'); await a.waitForTimeout(1200);
  await a.click("#histo-section summary"); await a.waitForTimeout(1000);
  const h = await txt(a, "#histo-list");
  check(h.includes("2026") && h.includes("2027") && h.includes("prise automatiquement") && h.includes("30,00 €"), "historique : 2026 et 2027, photos automatiques");
  check(await a.locator('#histo-list [data-act="photo"]').count() === 1, "« Reprendre la photo » pour l'année en cours seulement");
  await a.locator("#histo-section").screenshot({ path: `${SP}/historique-suivi.png` });

  // bilan 2026, tournées d'alors
  const r = await ctx.newPage();
  r.on("pageerror", (e) => errors.push(e.message));
  await r.goto(`${B}/bilan.html?annee=2026`); await r.waitForTimeout(1500);
  check(await r.inputValue("#rp-vue") === "alors" && (await txt(r, "#rp-sub")).includes("telles qu'elles étaient en 2026"), "bilan 2026 : tournées d'alors par défaut");
  const t1 = await txt(r, "#rp-table");
  check(t1.includes("Jean Dupont") && /C1[\s\S]*30,00 €/.test(t1), "détail : C1 de 2026 avec Jean et ses 30 €");
  check(await r.isVisible("#rp-evo") && (await txt(r, "#rp-evo")).includes("2027"), "« année par année » : colonnes 2026 et 2027");
  await r.screenshot({ path: `${SP}/historique-bilan-alors.png`, fullPage: true });
  // même année, tournées d'aujourd'hui
  await r.selectOption("#rp-vue", "aujourdhui"); await r.waitForTimeout(1500);
  const rows = await r.$$eval("#rp-evo tbody tr", (trs) => trs.map((t) => t.textContent.replace(/\u202f|\u00a0/g, " ")));
  const c2 = rows.find((x) => x.includes("C2"));
  check(r.url().includes("vue=aujourdhui") && c2 && c2.includes("30 €") && c2.includes("15 €"), `tournées d'aujourd'hui : C2 a les 30 € de 2026 (mêmes maisons) et 15 € en 2027`);
  await r.screenshot({ path: `${SP}/historique-bilan-aujourdhui.png`, fullPage: true });
  check(errors.length === 0, `aucune erreur JS ${errors.join(" | ")}`);
  await browser.close();
})();
