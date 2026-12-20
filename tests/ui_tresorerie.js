// Onglet Trésorerie : où est l'argent, confirmer une remise, déposer en banque en plusieurs fois, mouvements de caisse.
const { chromium } = require("playwright");
const B = process.env.TEST_URL || "http://127.0.0.1:8123";
const SP = process.env.TEST_DIR || ".";
function check(c, m) { console.log(`${c ? "OK  " : "FAIL"} ${m}`); if (!c) process.exitCode = 1; }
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
  const adrs = (await (await req.get(`${B}/api/communes/courzieu`)).json()).sectors.find((s) => s.id === secs[0].id).addresses;
  const team = (await browser.newContext()).request;
  await team.post(`${B}/api/equipe/login`, { data: { code: jean.code } });
  for (const [i, m, mode] of [[0, 20, "especes"], [1, 30, "especes"], [2, 15, "cheque"], [3, 10, "cheque"], [4, 12, "cb"]]) {
    await team.post(`${B}/api/equipe/dons`, { data: { slug: "courzieu", address_id: adrs[i].id, montant: m, mode } });
  }
  await team.post(`${B}/api/equipe/secteurs/${secs[0].id}/remises`, { data: { especes: 50, cheques: 25, nb_cheques: 2, recu_par: "Paul, trésorier" } });

  await a.click('.admin-tab[data-tab="tresorerie"]'); await a.waitForTimeout(1500);
  const flow = async () => (await a.textContent("#treso-flow")).replace(/\u202f|\u00a0/g, " ");
  check((await flow()).includes("75,00 €") && (await flow()).includes("à confirmer") && (await flow()).includes("12,00 €"), "où est l'argent : 75 € encaissés, remise à confirmer, 12 € par carte");
  check(await a.isVisible("#treso-confirm-count") && (await a.textContent("#treso-confirm")).includes("Jean Dupont"), "remise de Jean à confirmer");
  await a.click('#treso-confirm [data-act="confirm"]'); await a.waitForTimeout(1200);
  check((await a.textContent("#treso-confirm")).includes("Rien à confirmer") && (await a.textContent("#treso-dispo")).includes("50,00 €"), "confirmée : 50 € et 25 € en caisse chez le trésorier");
  // premier dépôt : une partie seulement
  await a.fill("#tr-d-esp", "40"); await a.fill("#tr-d-chq", "15"); await a.fill("#tr-d-nb", "1"); await a.fill("#tr-d-ref", "B-001");
  await a.click('#treso-depot button[type="submit"]'); await a.waitForTimeout(1200);
  check((await a.textContent("#treso-depots")).includes("B-001") && (await a.textContent("#treso-dispo")).includes("10,00 €"), "premier dépôt : il reste 10 € d'espèces et 10 € de chèques");
  // second dépôt : « tout ce qui est en caisse »
  await a.click("#tr-d-tout");
  check(await a.inputValue("#tr-d-esp") === "10" && await a.inputValue("#tr-d-chq") === "10" && await a.inputValue("#tr-d-nb") === "1", "« Tout ce qui est en caisse » remplit le dépôt");
  await a.fill("#tr-d-ref", "B-002");
  await a.click('#treso-depot button[type="submit"]'); await a.waitForTimeout(1200);
  check((await a.textContent("#treso-dispo")).includes("Rien à déposer") && (await a.textContent("#treso-depots")).includes("Total déposé"), "tout est déposé");
  check((await flow()).includes("75,00 €") && await a.locator("#treso-mouv tbody tr").count() === 3, "mouvements : une remise et deux dépôts");
  await a.screenshot({ path: `${SP}/treso-admin.png`, fullPage: true });
  // annulation d'un dépôt saisi par erreur
  await a.locator('#treso-depots [data-act="cancel-depot"]').first().click(); await a.waitForTimeout(1200);
  check(!(await a.textContent("#treso-dispo")).includes("Rien à déposer") && await a.locator("#treso-depots tr.cancelled").count() === 1, "dépôt annulé : barré, l'argent revient à déposer");
  // l'onglet Suivi ne montre plus la caisse ni les réglages
  await a.click('.admin-tab[data-tab="bilan"]'); await a.waitForTimeout(1200);
  check(!(await a.isVisible("#treso-flow")) && !(await a.isVisible("#suivi-toggle")) && await a.isVisible("#bilan-body"), "Suivi : avancement et tableau, sans caisse ni réglages");
  await a.screenshot({ path: `${SP}/suivi-admin.png`, fullPage: true });
  await a.click('.admin-tab[data-tab="reglages"]'); await a.waitForTimeout(1200);
  check(await a.isVisible("#suivi-toggle") && await a.isVisible("#backup-now") && (await a.textContent("#backup-info")).length > 0 && !(await a.isVisible("#bilan-body")),
    "Réglages : réglages et sauvegardes dans leur propre onglet");
  await a.click("#recus-toggle"); await a.waitForTimeout(800);
  check(await a.isVisible("#reglages-saved"), "réglage enregistré (badge « Enregistré »)");
  await a.screenshot({ path: `${SP}/reglages-admin.png`, fullPage: true });
  check(errors.length === 0, `aucune erreur JS ${errors.join(" | ")}`);
  await browser.close();
})();
