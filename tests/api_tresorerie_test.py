"""Onglet Trésorerie : l'argent suivi du terrain à la banque, remises à confirmer, dépôts au fur et à mesure,
mouvements de la caisse du trésorier avec le solde après chacun."""
import datetime as dt, os, sys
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
    s1 = admin.put("/api/admin/communes/courzieu/sectors", json={"sectors": autos}).json()["sectors"][0]["id"]
    jean, = admin.post("/api/admin/personnes", json={"personnes": [{"nom": "Jean"}]}).json()["personnes"]
    admin.put(f"/api/admin/secteurs/{s1}/equipe", json={"membres": [{"personne_id": jean["id"], "role": "responsable"}]})
    admin.put("/api/admin/settings", json={"suivi_adresses": True, "dons_actifs": True})
    adrs = admin.get("/api/communes/courzieu").json()["sectors"][0]["addresses"]
    j = TestClient(app); j.post("/api/equipe/login", json={"code": jean["code"]})
    for a, m, mode in ((adrs[0], 20, "especes"), (adrs[1], 30, "especes"), (adrs[2], 15, "cheque"), (adrs[3], 10, "cheque"), (adrs[4], 12, "cb")):
        j.post("/api/equipe/dons", json={"slug": "courzieu", "address_id": a["id"], "montant": m, "mode": mode})
    t = admin.get("/api/admin/tresorerie").json()
    c = t["chaine"]
    check(c["encaisse"]["especes"] == 50 and c["encaisse"]["cheques"] == 25 and c["carte"]["total"] == 12, "encaissé : 50 € espèces, 25 € chèques, 12 € carte")
    check(c["reste_terrain"]["especes"] == 50 and t["a_deposer"]["especes"] == 0 and t["mouvements"] == [], "tout est encore chez l'équipe")

    # l'équipe remet 50 € + 2 chèques ; pas encore confirmé
    r = j.post(f"/api/equipe/secteurs/{s1}/remises", json={"especes": 50, "cheques": 25, "nb_cheques": 2, "recu_par": "Paul (trésorier)"})
    check(r.status_code == 200, "remise déclarée par l'équipe")
    t = admin.get("/api/admin/tresorerie").json()
    check(t["a_confirmer"]["nb"] == 1 and t["a_confirmer"]["especes"] == 50 and t["a_deposer"]["especes"] == 0,
          "remise à confirmer : pas encore comptée dans la caisse du trésorier")
    rid = next(x["id"] for x in t["remises"] if not x["confirme_le"])
    admin.post(f"/api/admin/remises/{rid}/confirmer", json={"confirme": True})
    admin.post("/api/admin/dons-annexes", json={"montant": 5, "mode": "especes", "origine": "boite"})
    t = admin.get("/api/admin/tresorerie").json()
    check(t["a_confirmer"]["nb"] == 0 and t["a_deposer"] == {"especes": 55, "cheques": 25, "nb_cheques": 2},
          "à déposer : 55 € espèces (dont 5 € de la boîte aux lettres), 25 € en 2 chèques")

    # dépôts au fur et à mesure (aujourd'hui, puis le lendemain)
    jour1, jour2 = dt.date.today().isoformat(), (dt.date.today() + dt.timedelta(days=1)).isoformat()
    d1 = admin.post("/api/admin/depots", json={"date_depot": jour1, "especes": 40, "cheques": 15, "nb_cheques": 1, "reference": "B-001"})
    check(d1.status_code == 200, "premier dépôt")
    admin.post("/api/admin/depots", json={"date_depot": jour2, "especes": 15, "cheques": 10, "nb_cheques": 1, "reference": "B-002"})
    t = admin.get("/api/admin/tresorerie").json()
    check(t["a_deposer"] == {"especes": 0, "cheques": 0, "nb_cheques": 0} and t["chaine"]["depose"]["especes"] == 55, "tout est déposé : 55 € + 25 €")
    check(t["dernier_depot"] == jour2, "date du dernier dépôt")
    mv = t["mouvements"]  # du plus récent au plus ancien
    check([m["type"] for m in mv].count("depot") == 2 and mv[0]["type"] == "depot" and mv[0]["solde"] == {"especes": 0, "cheques": 0, "nb_cheques": 0},
          "mouvements : le dernier dépôt remet la caisse à zéro")
    d1m = next(m for m in mv if m["type"] == "depot" and "B-001" in m["detail"])
    check(d1m["especes"] == -40 and d1m["solde"]["especes"] == 15 and d1m["solde"]["cheques"] == 10, "après le premier dépôt : 15 € espèces et 10 € chèques en caisse")
    # annulation d'un dépôt saisi par erreur : l'argent revient « à déposer »
    admin.delete(f"/api/admin/depots/{d1.json()['id']}")
    t = admin.get("/api/admin/tresorerie").json()
    check(t["a_deposer"]["especes"] == 40 and len([m for m in t["mouvements"] if m["type"] == "depot"]) == 1, "dépôt annulé : 40 € à déposer de nouveau")
    check(TestClient(app).get("/api/admin/tresorerie").status_code == 401 and j.get("/api/admin/tresorerie").status_code == 401, "réservé à la console")
print("ÉCHECS :", fails)
sys.exit(1 if fails else 0)
