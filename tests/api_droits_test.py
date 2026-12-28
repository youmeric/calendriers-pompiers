"""Ce que les équipes peuvent faire : réglé par l'admin (non / proposé / appliqué tout de suite ; toute l'équipe / responsable)."""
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
    autos = admin.get("/api/admin/communes/courzieu").json()["auto_sectors"]
    secs = admin.put("/api/admin/communes/courzieu/sectors", json={"sectors": autos}).json()["sectors"]
    s1 = secs[0]["id"]
    jean, paul, luc = admin.post("/api/admin/personnes", json={"personnes": [{"nom": "Jean"}, {"nom": "Paul"}, {"nom": "Luc"}]}).json()["personnes"]
    admin.put(f"/api/admin/secteurs/{s1}/equipe", json={"membres": [{"personne_id": jean["id"], "role": "responsable"}, {"personne_id": paul["id"], "role": "equipier"}]})
    admin.put("/api/admin/settings", json={"suivi_adresses": True, "dons_actifs": True})
    pub = lambda: {s["id"]: s["addresses"] for s in admin.get("/api/communes/courzieu").json()["sectors"]}  # noqa: E731
    adrs = pub()[s1]
    a, b, c = adrs[0], adrs[1], adrs[2]
    j = TestClient(app); j.post("/api/equipe/login", json={"code": jean["code"]})
    p = TestClient(app); p.post("/api/equipe/login", json={"code": paul["code"]})
    lat, lon = a["lat"] + 0.0001, a["lon"] + 0.0001
    manq = {"slug": "courzieu", "type": "manquante", "sector_id": s1, "lat": lat, "lon": lon, "numero": "3 bis", "nom_voie": "Chemin Neuf"}

    # 1. par défaut : comme avant
    d = p.get("/api/equipe/moi").json()["droits"]
    check(d["droit_maison"] == "valider" and d["droit_notes"] == "tous" and d["droit_remplacants"] == "oui", "par défaut : maisons proposées à l'admin, notes pour tous")
    r = p.post("/api/equipe/signalements", json=manq)
    check(r.status_code == 200 and r.json()["statut"] == "nouveau" and not any(x.get("nom_voie") == "Chemin Neuf" for x in pub()[s1]), "maison manquante : proposée, pas encore dans la liste")

    # 2. ajoutée tout de suite
    admin.put("/api/admin/settings", json={"droit_maison": "direct"})
    r = p.post("/api/equipe/signalements", json={**manq, "numero": "5"})
    check(r.status_code == 200 and r.json()["statut"] == "auto" and r.json()["applique"] == "ajouter", "maison manquante : ajoutée tout de suite")
    new = next((x for x in pub()[s1] if x["label"] == "5 Chemin Neuf"), None)
    check(new is not None, "la maison est dans la liste des équipes")
    sigs = admin.get("/api/admin/signalements").json()["signalements"]
    auto = next(x for x in sigs if x["id"] == r.json()["id"])
    check(auto["statut"] == "auto" and auto["address_id"] == new["id"], "admin : le signalement est marqué « appliqué automatiquement »")
    check(admin.post(f"/api/admin/signalements/{auto['id']}", json={"action": "rouvrir"}).status_code == 409, "pas de « rouvrir » (éviterait un doublon)")
    r = admin.post(f"/api/admin/signalements/{auto['id']}", json={"action": "defaire"})
    check(r.status_code == 200 and not any(x["id"] == new["id"] for x in pub()[s1]), "« Défaire » : la maison ajoutée est retirée")
    sans_rue = p.post("/api/equipe/signalements", json={**manq, "numero": "", "nom_voie": ""}).json()
    check(sans_rue["statut"] == "nouveau", "sans rue : reste proposée (l'admin complète)")

    # 3. correction et maison vide appliquées tout de suite
    admin.put("/api/admin/settings", json={"droit_correction": "direct", "droit_vide": "direct"})
    r = p.post("/api/equipe/signalements", json={"slug": "courzieu", "type": "erreur", "address_id": a["id"], "numero": "14", "nom_voie": "Rue des Écoles"})
    check(r.json()["statut"] == "auto" and next(x for x in pub()[s1] if x["id"] == a["id"])["label"] == "14 Rue des Écoles", "adresse fausse : corrigée tout de suite")
    r = p.post("/api/equipe/signalements", json={"slug": "courzieu", "type": "vide", "address_id": b["id"]})
    check(r.json()["statut"] == "auto" and not any(x["id"] == b["id"] for x in pub()[s1]), "maison vide : retirée de la liste tout de suite")
    admin.post(f"/api/admin/signalements/{r.json()['id']}", json={"action": "defaire"})
    check(any(x["id"] == b["id"] for x in pub()[s1]), "« Défaire » : la maison revient")

    # 4. interdit, ou responsable seulement
    admin.put("/api/admin/settings", json={"droit_maison": "non", "droit_autre": "non"})
    check(p.post("/api/equipe/signalements", json=manq).status_code == 403, "maisons manquantes interdites : refusé")
    check(p.post("/api/equipe/signalements", json={"slug": "courzieu", "type": "autre", "address_id": c["id"]}).status_code == 403, "« autre problème » interdit")
    check(admin.post("/api/equipe/signalements", json={"slug": "courzieu", "type": "autre", "address_id": c["id"]}).status_code == 200, "l'admin peut toujours")
    admin.put("/api/admin/settings", json={"droit_adresses_qui": "responsable", "droit_notes": "responsable", "droit_logements": "non"})
    check(p.post("/api/equipe/signalements", json={"slug": "courzieu", "type": "vide", "address_id": c["id"]}).status_code == 403
          and j.post("/api/equipe/signalements", json={"slug": "courzieu", "type": "erreur", "address_id": c["id"], "note": "?"}).status_code == 200,
          "signalements : responsable seulement")
    check(p.post("/api/equipe/notes", json={"slug": "courzieu", "address_id": c["id"], "note": "chien"}).status_code == 403
          and j.post("/api/equipe/notes", json={"slug": "courzieu", "address_id": c["id"], "note": "chien"}).status_code == 200, "notes : responsable seulement")
    check(j.post("/api/equipe/logements", json={"slug": "courzieu", "address_id": c["id"], "logements": 4}).status_code == 403, "logements : personne")

    # 5. dons, équipe, avancement, argent en plus
    don = p.post("/api/equipe/dons", json={"slug": "courzieu", "address_id": c["id"], "montant": 10, "mode": "especes"}).json()
    admin.put("/api/admin/settings", json={"droit_annuler_dons": "responsable", "droit_remplacants": "non", "droit_avancement": "non", "droit_argent_plus": "non"})
    check(p.delete(f"/api/equipe/dons/{don['id']}").status_code == 403 and j.delete(f"/api/equipe/dons/{don['id']}").status_code == 200, "annuler un don : responsable seulement")
    check(j.post(f"/api/equipe/secteurs/{s1}/equipiers", json={"personne_id": luc["id"]}).status_code == 403, "remplaçants : l'admin compose les équipes")
    check(j.post(f"/api/equipe/secteurs/{s1}/avancement", json={"statut": "en_cours"}).status_code == 403, "avancement : par l'admin")
    check(j.post(f"/api/equipe/secteurs/{s1}/dons-sans-adresse", json={"montant": 5, "mode": "especes"}).status_code == 403, "argent en plus : par le trésorier")

    # 6. réglages : visibles, journalisés, valeurs contrôlées
    st = admin.get("/api/admin/settings").json()
    check(st["droit_maison"] == "non" and st["droit_argent_plus"] == "non", "réglages renvoyés")
    check(admin.put("/api/admin/settings", json={"droit_maison": "peut-etre"}).status_code == 422, "valeur inconnue refusée")
    jr = admin.get("/api/admin/journal").json()
    txt = str(jr)
    check("droit_maison" in txt, "changement noté au journal")
print("ÉCHECS :", fails)
sys.exit(1 if fails else 0)
