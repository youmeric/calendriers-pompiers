// Admin central d'Almaneo sur téléphone : rubriques dans une barre en bas, rien ne dépasse, fenêtres plein écran.
const { chromium, devices } = require("playwright");
const SP = process.env.TEST_DIR || require("os").tmpdir();
const PORT = (process.env.TEST_URL || "http://127.0.0.1:8123").split(":").pop();
const CENTRAL = `http://127.0.0.1:${PORT}`;
function check(c, m) { console.log(`${c ? "OK  " : "FAIL"} ${m}`); if (!c) process.exitCode = 1; }
(async () => {
  const browser = await chromium.launch();
  const errors = [];
  const req = (await browser.newContext()).request;
  await req.post(`${CENTRAL}/api/plateforme/login`, { data: { password: "central-secret" } });
  await req.post(`${CENTRAL}/api/plateforme/casernes`, { data: { nom: "Amicale des sapeurs-pompiers de Grézieu-la-Varenne", slug: "grezieu", hosts: [],
    admin_identifiant: "chef.grezieu", admin_nom: "Paul Chef", admin_password: "motdepasse1", communes: [] } });
  await req.post(`${CENTRAL}/api/plateforme/comptes`, { data: { identifiant: "marie", nom: "Marie Durand", password: "un-long-mot-de-passe" } });

  const p = await (await browser.newContext({ ...devices["iPhone 13"] })).newPage();
  p.on("pageerror", (e) => errors.push(e.message));
  await p.goto(`${CENTRAL}/plateforme`); await p.waitForTimeout(400);
  check(await p.evaluate(() => document.documentElement.scrollWidth) <= 390, "connexion : rien ne dépasse");
  await p.fill("#pf-password", "central-secret"); await p.click('#pf-login-form button[type="submit"]'); await p.waitForTimeout(1000);
  const vh = p.viewportSize().height;
  const nav = await p.locator("#pf-nav").boundingBox();
  check(nav && nav.y + nav.height >= vh - 2 && nav.y > vh - 100, `rubriques dans une barre en bas de l'écran (${nav && Math.round(nav.y)})`);
  const tabs = await p.$$eval("#pf-nav a", (as) => as.map((a) => { const r = a.getBoundingClientRect(); const l = a.querySelector(".tab-label");
    return { ok: r.left >= 0 && r.right <= innerWidth, full: l.scrollWidth <= l.clientWidth + 1 }; }));
  check(tabs.length === 6 && tabs.every((t) => t.ok && t.full), "les 6 rubriques visibles, libellés entiers");
  const head = await p.locator(".pf-top").boundingBox();
  check(head.height <= 64 && !(await p.isVisible("#pf-me .tl-label")) && await p.isVisible("#pf-me .me-avatar"), "en-tête compact : initiales du compte");
  for (const v of ["casernes", "demandes", "tarifs", "reglages", "comptes", "journal"]) {
    await p.click(`#pf-nav a[data-view="${v}"]`); await p.waitForTimeout(250);
    const w = await p.evaluate(() => document.documentElement.scrollWidth);
    const shown = await p.$$eval(".pf-view", (els) => els.filter((e) => !e.hidden).map((e) => e.dataset.view));
    check(w <= 390 && shown.length === 1 && shown[0] === v, `« ${v} » : seule rubrique affichée, pas de défilement horizontal (${w}px)`);
    await p.screenshot({ path: `${SP}/pf-mobile-${v}.png` });
  }
  await p.click('#pf-nav a[data-view="comptes"]');
  check(await p.$eval("#pf-a-ident", (e) => parseFloat(getComputedStyle(e).fontSize)) >= 16, "champs en 16 px (pas de zoom à la saisie)");
  await p.click('#pf-nav a[data-view="casernes"]'); await p.waitForTimeout(200);
  await p.click('.pf-caserne [data-act="gerer"]'); await p.waitForTimeout(400);
  const dlg = await p.locator("#pf-manage").boundingBox();
  check(dlg && dlg.width >= 388 && dlg.height >= vh - 2, "fenêtre « Gérer » en plein écran");
  await p.screenshot({ path: `${SP}/pf-mobile-gerer.png` });
  await p.keyboard.press("Escape");
  await p.click("#pf-new"); await p.waitForTimeout(300);
  const btn = await p.locator('#pf-create-form button[type="submit"]').boundingBox();
  check(btn && btn.y + btn.height <= vh, "« Créer la caserne » reste visible en bas de la fenêtre");
  // sur ordinateur : rubriques en haut, une à la fois
  const pc = await (await browser.newContext({ viewport: { width: 1360, height: 900 } })).newPage();
  pc.on("pageerror", (e) => errors.push(e.message));
  await pc.goto(`${CENTRAL}/plateforme#journal`); await pc.fill("#pf-password", "central-secret"); await pc.click('#pf-login-form button[type="submit"]'); await pc.waitForTimeout(1000);
  const pnav = await pc.locator("#pf-nav").boundingBox();
  check(pnav.y < 60 && await pc.isVisible("#pf-journal") && !(await pc.isVisible("#pf-list")), "ordinateur : rubriques en haut, l'adresse #journal ouvre le journal");
  check(await pc.isVisible("#pf-me .tl-label"), "ordinateur : nom du compte affiché");
  check(errors.length === 0, `aucune erreur JS ${errors.join(" | ")}`);
  await browser.close();
})();
