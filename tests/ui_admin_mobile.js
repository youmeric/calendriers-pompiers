// Admin sur téléphone : pas de défilement horizontal, onglets en barre en bas, champs à 16 px (pas de zoom sur iPhone),
// tableaux en fiches avec le nom de chaque colonne.
const { chromium, devices } = require("playwright");
const B = process.env.TEST_URL || "http://127.0.0.1:8123";
const SP = process.env.TEST_DIR || ".";
function check(c, m) { console.log(`${c ? "OK  " : "FAIL"} ${m}`); if (!c) process.exitCode = 1; }
(async () => {
  const browser = await chromium.launch();
  const seed = await (await browser.newContext()).newPage();
  await seed.goto(`${B}/admin`); await seed.fill("#password", "secret123"); await seed.click("#login-form button");
  await seed.waitForSelector("#editor-view:not([hidden])");
  const req = seed.request;
  await req.put(`${B}/api/admin/settings`, { data: { suivi_adresses: true, dons_actifs: true } });
  const autos = (await (await req.get(`${B}/api/admin/communes/courzieu`)).json()).auto_sectors;
  const secs = (await (await req.put(`${B}/api/admin/communes/courzieu/sectors`, { data: { sectors: autos } })).json()).sectors;
  const [jean] = (await (await req.post(`${B}/api/admin/personnes`, { data: { personnes: [{ nom: "Jean Dupont" }] } })).json()).personnes;
  await req.put(`${B}/api/admin/secteurs/${secs[0].id}/equipe`, { data: { membres: [{ personne_id: jean.id, role: "responsable" }] } });
  const adr = (await (await req.get(`${B}/api/communes/courzieu`)).json()).sectors.find((s) => s.id === secs[0].id).addresses[0];
  const team = (await browser.newContext()).request;
  await team.post(`${B}/api/equipe/login`, { data: { code: jean.code } });
  await team.post(`${B}/api/equipe/dons`, { data: { slug: "courzieu", address_id: adr.id, montant: 20, mode: "especes" } });
  await team.post(`${B}/api/equipe/secteurs/${secs[0].id}/remises`, { data: { especes: 20, cheques: 0, nb_cheques: 0, recu_par: "Paul" } });

  const p = await (await browser.newContext({ ...devices["iPhone 13"] })).newPage();
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  await p.route(/tile\.openstreetmap\.org|data\.geopf\.fr|fonts\.g/, (r) => r.abort());
  await p.goto(`${B}/admin`); await p.fill("#password", "secret123"); await p.click("#login-form button"); await p.waitForTimeout(1500);
  const nav = await p.evaluate(() => {
    const r = document.getElementById("admin-tabs").getBoundingClientRect();
    const tabs = [...document.querySelectorAll(".admin-tab:not([hidden])")].map((t) => t.getBoundingClientRect());
    return { bottom: Math.round(r.bottom), h: window.innerHeight, n: tabs.length, inside: tabs.every((t) => t.left >= 0 && t.right <= window.innerWidth + 0.5) };
  });
  check(nav.bottom === nav.h && nav.n === 6 && nav.inside, `onglets : barre fixe en bas de l'écran, les ${nav.n} onglets visibles en entier`);
  check(!(await p.isVisible("#btn-logout .tl-label")) && await p.isVisible("#btn-logout .tl-ico") && await p.isVisible("#btn-me .me-avatar"), "en-tête compact : icônes et initiales du compte");
  for (const tab of ["secteurs", "equipes", "bilan", "tresorerie", "reglages", "comptes"]) {
    await p.click(`.admin-tab[data-tab="${tab}"]`); await p.waitForTimeout(1200);
    const w = await p.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
    check(w[0] <= w[1], `${tab} : pas de défilement horizontal (${w[0]} / ${w[1]})`);
    await p.screenshot({ path: `${SP}/mobile-${tab}.png` });
  }
  await p.click('.admin-tab[data-tab="tresorerie"]'); await p.waitForTimeout(1200);
  check(await p.evaluate(() => getComputedStyle(document.getElementById("tr-d-esp")).fontSize) === "16px", "champs en 16 px (pas de zoom à la saisie sur iPhone)");
  const card = await p.evaluate(() => { const td = document.querySelector("#treso-confirm table.stack tbody td:nth-child(4)"); return td && [td.dataset.label, getComputedStyle(td).display]; });
  check(card && card[0] === "Espèces" && card[1] === "block", "remise à confirmer en fiche, chaque valeur avec le nom de sa colonne");
  await p.locator('#treso-confirm [data-act="confirm"]').click(); await p.waitForTimeout(1200);
  check((await p.textContent("#treso-confirm")).includes("Rien à confirmer"), "le bouton « Confirmer la réception » est utilisable au doigt");
  check(errors.length === 0, `aucune erreur JS ${errors.join(" | ")}`);
  await browser.close();
})();
