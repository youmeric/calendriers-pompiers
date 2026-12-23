"""Argent en plus sur une tournée, sans maison : compté dans le secteur, au registre, dans la caisse de l'équipe
(saisi par le responsable ou par l'admin) ou déjà chez le trésorier (remise confirmée d'office)."""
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
    s1, s2 = secs[0]["id"], secs[1]["id"]
    jean, paul = admin.post("/api/admin/personnes", json={"personnes": [{"nom": "Jean"}, {"nom": "Paul"}]}).json()["personnes"]
    admin.put(f"/api/admin/secteurs/{s1}/equipe", json={"membres": [{"personne_id": jean["id"], "role": "responsable"}, {"personne_id": paul["id"], "role": "equipier"}]})
    admin.put("/api/admin/settings", json={"suivi_adresses": True, "dons_actifs": True})
    j = TestClient(app); j.post("/api/equipe/login", json={"code": jean["code"]})
    p = TestClient(app); p.post("/api/equipe/login", json={"code": paul["code"]})

    # 1. le responsable trouve 7 € en plus dans sa caisse
    url = f"/api/equipe/secteurs/{s1}/dons-sans-adresse"
    check(p.post(url, json={"montant": 7, "mode": "especes"}).status_code == 403, "un équipier ne peut pas : c'est le responsable")
    r = j.post(url, json={"montant": 7, "mode": "especes", "note": "trouvé dans la sacoche", "chez": "tresorier"})
    check(r.status_code == 200 and r.json()["chez"] == "equipe", "responsable : 7 € en plus, comptés dans sa caisse (jamais « chez le trésorier »)")
    caisse = j.get(f"/api/equipe/secteurs/{s1}/caisse").json()
    check(caisse["reste"]["especes"] == 7, "caisse de l'équipe : 7 € à remettre")
    suivi = j.get(f"/api/equipe/secteurs/{s1}/suivi").json()
    check(suivi["totaux"]["total"] == 7, "total du secteur : 7 €")
    statuses = admin.get("/api/communes/courzieu").json()["sectors"][0]["addresses"]
    check(all(not a.get("status") for a in statuses), "aucune maison validée")

    # 2. l'admin ajoute 20 € déjà reçus (chèque) au secteur 2, et 5 € encore chez l'équipe du secteur 1
    a1 = admin.post(f"/api/admin/secteurs/{s2}/dons-sans-adresse", json={"montant": 20, "mode": "cheque", "tx_code": "1234567", "chez": "tresorier"})
    a2 = admin.post(f"/api/admin/secteurs/{s1}/dons-sans-adresse", json={"montant": 5, "mode": "especes", "chez": "equipe"})
    check(a1.status_code == 200 and a2.status_code == 200, "admin : deux dons sans adresse")
    check(admin.post("/api/admin/secteurs/99999/dons-sans-adresse", json={"montant": 5, "mode": "especes"}).status_code == 404, "secteur inconnu refusé")
    b = {x["sector_id"]: x for x in admin.get("/api/admin/bilan").json()["secteurs"]}
    check(b[s1]["totaux"]["total"] == 12 and b[s2]["totaux"]["total"] == 20, "suivi : 12 € pour le secteur 1, 20 € pour le secteur 2")
    check(b[s2]["caisse"]["reste"]["cheques"] == 0 and b[s1]["caisse"]["reste"]["especes"] == 12, "secteur 2 : rien à remettre (déjà chez le trésorier) ; secteur 1 : 12 € à remettre")
    t = admin.get("/api/admin/tresorerie").json()
    check(t["a_deposer"]["cheques"] == 20 and t["a_deposer"]["nb_cheques"] == 1 and t["chaine"]["reste_terrain"]["especes"] == 12,
          "trésorerie : le chèque de 20 € est à déposer, 12 € encore chez l'équipe")
    reg = admin.get("/api/admin/fiscal").json()["registre"]
    check(sum(1 for x in reg if x["adresse"] == "Sans adresse (argent en plus)") == 3, "registre : « Sans adresse (argent en plus) »")
    lst = admin.get("/api/admin/dons-sans-adresse").json()
    check(len(lst["dons"]) == 3 and len(lst["secteurs"]) == len(secs) and {d["chez"] for d in lst["dons"]} == {"equipe", "tresorier"}, "liste des dons sans adresse et des secteurs")

    # 3. annulation : la remise faite d'office part avec le don
    admin.delete(f"/api/admin/dons-sans-adresse/{a1.json()['id']}?motif=doublon")
    t = admin.get("/api/admin/tresorerie").json()
    check(t["a_deposer"]["cheques"] == 0 and admin.get("/api/admin/bilan").json()["totaux"]["total"] == 12, "annulé : sorti du total et de la caisse du trésorier")
    check(TestClient(app).post(f"/api/admin/secteurs/{s1}/dons-sans-adresse", json={"montant": 5, "mode": "especes"}).status_code == 401, "réservé")
print("ÉCHECS :", fails)
sys.exit(1 if fails else 0)
