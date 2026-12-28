"""Historique des tournées : photo de chaque année (figée après la tournée), bilan « tournées d'alors »
ou « tournées d'aujourd'hui » (maisons rangées là où elles sont maintenant), plusieurs années."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _env  # noqa: E402,F401
from fastapi.testclient import TestClient  # noqa: E402
from backend.app.main import app  # noqa: E402

fails = 0
def check(c, m):
    global fails
    print(("OK  " if c else "FAIL") + " " + m)
    fails += 0 if c else 1

admin = TestClient(app)
with admin:
    admin.post("/api/admin/login", json={"password": "secret123"})
    admin.put("/api/admin/settings", json={"suivi_adresses": True, "dons_actifs": True, "annee": 2026})
    autos = admin.get("/api/admin/communes/courzieu").json()["auto_sectors"]
    secs = admin.put("/api/admin/communes/courzieu/sectors", json={"sectors": autos}).json()["sectors"]
    s1, s2 = secs[0], secs[1]
    jean, = admin.post("/api/admin/personnes", json={"personnes": [{"nom": "Jean"}]}).json()["personnes"]
    admin.put(f"/api/admin/secteurs/{s1['id']}/equipe", json={"membres": [{"personne_id": jean["id"], "role": "responsable"}]})
    pub = lambda: {s["id"]: s["addresses"] for s in admin.get("/api/communes/courzieu").json()["sectors"]}  # noqa: E731
    h1 = pub()[s1["id"]][:3]
    j = TestClient(app); j.post("/api/equipe/login", json={"code": jean["code"]})
    for a, m in zip(h1, (10, 20, 0)):
        j.post(f"/api/communes/courzieu/addresses/{a['id']}/status", json={"status": "fait"})
        if m:
            j.post("/api/equipe/dons", json={"slug": "courzieu", "address_id": a["id"], "montant": m, "mode": "especes"})
    j.post(f"/api/equipe/secteurs/{s1['id']}/dons-sans-adresse", json={"montant": 5, "mode": "especes"})

    # 1. photo automatique de la tournée 2026
    h = admin.get("/api/admin/historique").json()
    y26 = next(x for x in h["annees"] if x["annee"] == 2026)
    check(y26["photo"] and y26["photo"]["nb"] == len(secs) and y26["photo"]["par"] == "automatique", "photo automatique des tournées 2026")
    check(y26["dons"]["total"] == 35 and y26["fait"] == 3, "2026 : 35 € et 3 maisons faites")
    photo_at = y26["photo"]["saved_at"]

    # 2. nouvelle année, on redécoupe : les secteurs 1 et 2 échangent leur zone
    admin.put("/api/admin/settings", json={"annee": 2027})
    adm = admin.get("/api/admin/communes/courzieu").json()["sectors"]
    poly = {s["id"]: s["polygon"] for s in adm}
    new = [{"id": s["id"], "nom": s["nom"], "couleur": s["couleur"],
            "polygon": poly[s2["id"]] if s["id"] == s1["id"] else poly[s1["id"]] if s["id"] == s2["id"] else s["polygon"]} for s in adm]
    admin.put("/api/admin/communes/courzieu/sectors", json={"sectors": new})
    admin.put(f"/api/admin/secteurs/{s1['id']}/equipe", json={"membres": []})
    check(all(a["id"] in {x["id"] for x in pub()[s2["id"]]} for a in h1), "redécoupage : les maisons de l'ancien secteur 1 sont dans le secteur 2")
    admin.put("/api/admin/settings", json={"annee": 2026})  # le trésorier saisit un don tardif sur 2026…
    admin.post("/api/admin/dons-annexes", json={"montant": 8, "mode": "especes", "origine": "decale"})
    admin.post(f"/api/admin/secteurs/{s1['id']}/dons-sans-adresse", json={"montant": 2, "mode": "especes", "chez": "tresorier"})
    h = admin.get("/api/admin/historique").json()
    admin.put("/api/admin/settings", json={"annee": 2027})
    y26 = next(x for x in h["annees"] if x["annee"] == 2026)
    check(y26["photo"]["saved_at"] == photo_at, "la photo 2026 n'a pas bougé (même avec des dons tardifs du trésorier)")

    # 3. bilan 2026 : tournées telles qu'elles étaient (par défaut pour une année passée)
    r = admin.get("/api/admin/bilan-annee?annee=2026").json()
    check(r["vue"] == "alors" and r["photo"], "année passée : tournées d'alors par défaut")
    row = {x["sector_id"]: x for x in r["secteurs"]}
    check(row[s1["id"]]["annees"]["2026"]["dons"]["total"] == 37 and row[s1["id"]]["annees"]["2026"]["fait"] == 3
          and row[s1["id"]]["responsables"] == ["Jean"], "tournée 1 de 2026 : 37 € (dont 7 € sans maison), 3 faites, Jean responsable (comme alors)")
    check(row[s2["id"]]["annees"]["2026"]["dons"]["total"] == 0, "tournée 2 de 2026 : rien")
    # 4. même année, sur les tournées d'aujourd'hui : les maisons ont suivi
    r = admin.get("/api/admin/bilan-annee?annee=2026&vue=aujourdhui").json()
    row = {x["sector_id"]: x for x in r["secteurs"]}
    check(r["vue"] == "aujourdhui" and row[s2["id"]]["annees"]["2026"]["dons"]["total"] == 30 and row[s2["id"]]["annees"]["2026"]["fait"] == 3,
          "tournées d'aujourd'hui : les 30 € et 3 maisons de 2026 comptent dans le secteur 2")
    check(row[s1["id"]]["annees"]["2026"]["dons"]["total"] == 7, "l'argent sans maison reste avec sa tournée")
    check(r["totaux"]["2026"]["dons"]["total"] == 45, "total : tournées + hors tournée (8 €)")

    # 5. tournée 2027 : nouvelle photo, plusieurs années côte à côte
    b = pub()[s2["id"]][0]
    j2 = TestClient(app); admin.put(f"/api/admin/secteurs/{s2['id']}/equipe", json={"membres": [{"personne_id": jean["id"], "role": "responsable"}]})
    j2.post("/api/equipe/login", json={"code": jean["code"]})
    j2.post(f"/api/communes/courzieu/addresses/{b['id']}/status", json={"status": "fait"})
    j2.post("/api/equipe/dons", json={"slug": "courzieu", "address_id": b["id"], "montant": 15, "mode": "cheque"})
    r = admin.get("/api/admin/bilan-annee").json()
    check(r["annee"] == 2027 and r["vue"] == "aujourdhui" and r["colonnes"] == [2026, 2027] and r["precedente"] == 2026, "année en cours : tournées d'aujourd'hui, colonnes 2026 et 2027")
    row = {x["sector_id"]: x for x in r["secteurs"]}
    check(row[s2["id"]]["annees"]["2027"]["dons"]["total"] == 15 and row[s2["id"]]["annees"]["2026"]["dons"]["total"] == 30, "secteur 2 : 30 € en 2026 (mêmes maisons), 15 € en 2027")
    h = admin.get("/api/admin/historique").json()
    y27 = next(x for x in h["annees"] if x["annee"] == 2027)
    check(y27["photo"] and y27["courante"], "photo 2027 prise automatiquement")
    p27 = admin.get("/api/admin/bilan-annee?annee=2027&vue=alors").json()
    check(p27["vue"] == "alors" and {x["sector_id"]: x for x in p27["secteurs"]}[s2["id"]]["responsables"] == ["Jean"], "2027 telle qu'elle est : Jean au secteur 2")

    # 6. photo à la main, journal, droits
    r = admin.post("/api/admin/historique/photo")
    check(r.status_code == 200 and r.json()["photo"]["par"] != "automatique", "photo reprise à la main")
    check("historique.photo" in str(admin.get("/api/admin/journal").json()), "notée au journal")
    check(TestClient(app).get("/api/admin/historique").status_code == 401, "réservé à l'admin")
print("ÉCHECS :", fails)
sys.exit(1 if fails else 0)
