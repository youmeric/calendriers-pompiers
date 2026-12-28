"""Accès SQLite : secteurs dessinés par l'admin et statut de chaque adresse."""
from __future__ import annotations

import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from . import plateforme
from .geo import normalize_polys

DB_PATH = os.environ.get("DB_PATH", "db/status.db")

VALID_STATUSES = {"fait", "absent", "refus"}


_initialized: set[str] = set()


def db_path() -> str:
    """Base de la caserne en cours (version multi-casernes), sinon la base unique (DB_PATH)."""
    cas = plateforme.current.get()
    return cas.db_path if cas is not None else DB_PATH


@contextmanager
def get_conn():
    path = db_path()
    if path not in _initialized:  # première utilisation de cette base : tables et migrations
        _initialized.add(path)
        init_db()
    conn = sqlite3.connect(path)
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    path = db_path()
    _initialized.add(path)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS address_status (
                commune_slug TEXT NOT NULL,
                address_id TEXT NOT NULL,
                status TEXT,
                note TEXT,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (commune_slug, address_id)
            );
            CREATE TABLE IF NOT EXISTS sectors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                commune_slug TEXT NOT NULL,
                position INTEGER NOT NULL,
                nom TEXT NOT NULL,
                couleur TEXT NOT NULL,
                polygon TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS sectors_commune ON sectors (commune_slug, position);
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sector_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                commune_slug TEXT NOT NULL,
                saved_at TEXT NOT NULL,
                data TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS versions_commune ON sector_versions (commune_slug, id);
            CREATE TABLE IF NOT EXISTS excluded_addresses (
                commune_slug TEXT NOT NULL,
                address_id TEXT NOT NULL,
                excluded_at TEXT NOT NULL,
                PRIMARY KEY (commune_slug, address_id)
            );
            -- membres de la caserne qui participent à la tournée
            CREATE TABLE IF NOT EXISTS personnes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nom TEXT NOT NULL,
                telephone TEXT NOT NULL DEFAULT ''
            );
            -- qui fait quel secteur : responsable(s) puis équipiers, dans l'ordre
            CREATE TABLE IF NOT EXISTS sector_team (
                sector_id INTEGER NOT NULL,
                personne_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                position INTEGER NOT NULL,
                PRIMARY KEY (sector_id, personne_id)
            );
            -- dons reçus pendant la tournée (montant en centimes)
            CREATE TABLE IF NOT EXISTS dons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                annee INTEGER NOT NULL,
                commune_slug TEXT NOT NULL,
                address_id TEXT NOT NULL,
                sector_id INTEGER NOT NULL,
                montant_cents INTEGER NOT NULL,
                mode TEXT NOT NULL,
                statut TEXT NOT NULL,
                foreign_id TEXT UNIQUE,
                tx_code TEXT NOT NULL DEFAULT '',
                note TEXT NOT NULL DEFAULT '',
                personne_id INTEGER,
                personne_nom TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS dons_sector ON dons (annee, sector_id);
            -- caisse remise par le responsable d'un secteur au trésorier
            CREATE TABLE IF NOT EXISTS remises (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                annee INTEGER NOT NULL,
                sector_id INTEGER NOT NULL,
                especes_cents INTEGER NOT NULL,
                cheques_cents INTEGER NOT NULL,
                nb_cheques INTEGER NOT NULL,
                attendu_especes_cents INTEGER NOT NULL,
                attendu_cheques_cents INTEGER NOT NULL,
                remis_par TEXT NOT NULL,
                recu_par TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                confirme_le TEXT
            );
            -- organisation du secteur : date, créneau, avancement, consignes
            CREATE TABLE IF NOT EXISTS sector_plan (
                sector_id INTEGER PRIMARY KEY,
                date TEXT NOT NULL DEFAULT '',
                creneau TEXT NOT NULL DEFAULT '',
                statut TEXT NOT NULL DEFAULT 'a_faire',
                note TEXT NOT NULL DEFAULT ''
            );
            -- immeubles : nombre de logements d'une adresse (gardé d'une année sur l'autre)
            CREATE TABLE IF NOT EXISTS address_units (
                commune_slug TEXT NOT NULL,
                address_id TEXT NOT NULL,
                logements INTEGER NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (commune_slug, address_id)
            );
            -- nom de chaque logement (n° d'appartement, étage…), gardé d'une année sur l'autre
            CREATE TABLE IF NOT EXISTS unit_labels (
                commune_slug TEXT NOT NULL,
                address_id TEXT NOT NULL,
                logement INTEGER NOT NULL,
                libelle TEXT NOT NULL,
                PRIMARY KEY (commune_slug, address_id, logement)
            );
            -- statut de chaque logement d'un immeuble, par année
            CREATE TABLE IF NOT EXISTS unit_status (
                commune_slug TEXT NOT NULL,
                address_id TEXT NOT NULL,
                annee INTEGER NOT NULL,
                logement INTEGER NOT NULL,
                status TEXT,
                updated_at TEXT NOT NULL,
                par TEXT NOT NULL DEFAULT '',
                PRIMARY KEY (commune_slug, address_id, annee, logement)
            );
            -- dépôts en banque des espèces et chèques par le trésorier
            CREATE TABLE IF NOT EXISTS depots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                annee INTEGER NOT NULL,
                date_depot TEXT NOT NULL,
                especes_cents INTEGER NOT NULL,
                cheques_cents INTEGER NOT NULL,
                nb_cheques INTEGER NOT NULL,
                reference TEXT NOT NULL DEFAULT '',
                note TEXT NOT NULL DEFAULT '',
                par TEXT NOT NULL,
                created_at TEXT NOT NULL,
                annule_le TEXT,
                annule_par TEXT
            );
            -- clôture d'une année : montants figés, archive du registre et son empreinte
            CREATE TABLE IF NOT EXISTS clotures (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                annee INTEGER NOT NULL,
                cloture_le TEXT NOT NULL,
                par TEXT NOT NULL,
                nb_dons INTEGER NOT NULL,
                total_cents INTEGER NOT NULL,
                sha256 TEXT NOT NULL,
                fichier TEXT NOT NULL,
                rouvert_le TEXT,
                rouvert_par TEXT,
                motif_reouverture TEXT NOT NULL DEFAULT ''
            );
            -- comptes de la console d'administration (en plus du compte principal ADMIN_PASSWORD)
            CREATE TABLE IF NOT EXISTS roles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nom TEXT NOT NULL UNIQUE,
                permissions TEXT NOT NULL DEFAULT '[]',
                fixe INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS comptes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                identifiant TEXT NOT NULL UNIQUE COLLATE NOCASE,
                nom TEXT NOT NULL,
                mdp TEXT NOT NULL,
                role_id INTEGER NOT NULL,
                actif INTEGER NOT NULL DEFAULT 1,
                version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                derniere_connexion TEXT
            );
            -- journal des modifications : qui a fait quoi, quand
            CREATE TABLE IF NOT EXISTS journal (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                at TEXT NOT NULL,
                qui TEXT NOT NULL,
                source TEXT NOT NULL,
                action TEXT NOT NULL,
                objet TEXT NOT NULL DEFAULT '',
                details TEXT NOT NULL DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS journal_at ON journal (at);
            -- note de l'équipe sur une maison (« chien », « repasser le soir »…), gardée d'une année sur l'autre
            CREATE TABLE IF NOT EXISTS address_notes (
                commune_slug TEXT NOT NULL,
                address_id TEXT NOT NULL,
                note TEXT NOT NULL,
                personne_nom TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL,
                PRIMARY KEY (commune_slug, address_id)
            );
            -- maisons absentes de la Base Adresse, ajoutées par l'admin (souvent après un signalement)
            CREATE TABLE IF NOT EXISTS adresses_ajoutees (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                commune_slug TEXT NOT NULL,
                numero TEXT NOT NULL DEFAULT '',
                nom_voie TEXT NOT NULL DEFAULT '',
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                created_at TEXT NOT NULL
            );
            -- adresses corrigées par l'admin (numéro, rue, position) : la maison garde son identifiant,
            -- donc son statut, sa note, ses logements et ses dons
            CREATE TABLE IF NOT EXISTS adresses_corrigees (
                commune_slug TEXT NOT NULL,
                address_id TEXT NOT NULL,
                numero TEXT NOT NULL DEFAULT '',
                nom_voie TEXT NOT NULL DEFAULT '',
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                par TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL,
                PRIMARY KEY (commune_slug, address_id)
            );
            -- problèmes d'adresse signalés par les équipes, traités par l'admin
            CREATE TABLE IF NOT EXISTS signalements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                commune_slug TEXT NOT NULL,
                sector_id INTEGER,
                type TEXT NOT NULL,
                address_id TEXT,
                lat REAL,
                lon REAL,
                numero TEXT NOT NULL DEFAULT '',
                nom_voie TEXT NOT NULL DEFAULT '',
                note TEXT NOT NULL DEFAULT '',
                personne_nom TEXT NOT NULL DEFAULT '',
                statut TEXT NOT NULL DEFAULT 'nouveau',
                created_at TEXT NOT NULL,
                traite_le TEXT
            );
            -- photo des tournées de chaque année (découpage, maisons, équipe) : l'historique reste
            -- lisible quand les secteurs changent l'année suivante
            CREATE TABLE IF NOT EXISTS tournees_annee (
                annee INTEGER NOT NULL,
                sector_id INTEGER NOT NULL,
                position INTEGER NOT NULL,
                data TEXT NOT NULL,
                saved_at TEXT NOT NULL,
                par TEXT NOT NULL DEFAULT '',
                PRIMARY KEY (annee, sector_id)
            );
            """
        )
        columns = {row[1] for row in conn.execute("PRAGMA table_info(sectors)")}
        if "limite" not in columns:
            conn.execute("ALTER TABLE sectors ADD COLUMN limite TEXT")
        if "limite_src" not in columns:
            conn.execute("ALTER TABLE sectors ADD COLUMN limite_src TEXT")
        # « secteur » (dessiné sur la carte) ou « entreprises » (tournée des entreprises de la commune)
        if "kind" not in columns:
            conn.execute("ALTER TABLE sectors ADD COLUMN kind TEXT NOT NULL DEFAULT 'secteur'")
        # entreprises : adresses passées à la tournée des entreprises (avec le nom de l'entreprise)
        conn.execute("""CREATE TABLE IF NOT EXISTS entreprises (
            commune_slug TEXT NOT NULL, address_id TEXT NOT NULL, nom TEXT NOT NULL DEFAULT '',
            par TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, PRIMARY KEY (commune_slug, address_id))""")
        _merge_entreprise_sectors(conn)
        sigcols = {row[1] for row in conn.execute("PRAGMA table_info(signalements)")}
        if "entreprise" not in sigcols:  # nom de l'entreprise signalée (NULL : pas une entreprise)
            conn.execute("ALTER TABLE signalements ADD COLUMN entreprise TEXT")
        # statuts par année de tournée (avant : une seule année, sans colonne)
        scols = {row[1] for row in conn.execute("PRAGMA table_info(address_status)")}
        if "annee" not in scols:
            annee = _current_annee(conn)
            conn.executescript(f"""
                CREATE TABLE address_status_new (
                    commune_slug TEXT NOT NULL,
                    address_id TEXT NOT NULL,
                    annee INTEGER NOT NULL,
                    status TEXT,
                    note TEXT,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (commune_slug, address_id, annee)
                );
                INSERT INTO address_status_new (commune_slug, address_id, annee, status, note, updated_at)
                    SELECT commune_slug, address_id, {int(annee)}, status, note, updated_at FROM address_status;
                DROP TABLE address_status;
                ALTER TABLE address_status_new RENAME TO address_status;
            """)
        # dons saisis hors réseau : identifiant du téléphone pour ne jamais les compter deux fois
        dcols = {row[1] for row in conn.execute("PRAGMA table_info(dons)")}
        if "client_id" not in dcols:
            conn.execute("ALTER TABLE dons ADD COLUMN client_id TEXT")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS dons_client_id ON dons (client_id) WHERE client_id IS NOT NULL")
        # registre : numéro d'ordre par année, annulation tracée au lieu d'une suppression
        for col, decl in (("numero", "INTEGER"), ("annule_le", "TEXT"), ("annule_par", "TEXT"), ("motif", "TEXT NOT NULL DEFAULT ''")):
            if col not in dcols:
                conn.execute(f"ALTER TABLE dons ADD COLUMN {col} {decl}")
        for annee, in conn.execute("SELECT DISTINCT annee FROM dons WHERE numero IS NULL").fetchall():
            start = conn.execute("SELECT COALESCE(MAX(numero), 0) FROM dons WHERE annee = ?", (annee,)).fetchone()[0]
            ids = [r[0] for r in conn.execute("SELECT id FROM dons WHERE annee = ? AND numero IS NULL ORDER BY id", (annee,))]
            conn.executemany("UPDATE dons SET numero = ? WHERE id = ?", [(start + i + 1, did) for i, did in enumerate(ids)])
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS dons_numero ON dons (annee, numero)")
        if "logement" not in dcols:  # don fait dans un logement d'un immeuble
            conn.execute("ALTER TABLE dons ADD COLUMN logement INTEGER")
        if "recu_token" not in dcols:  # lien du reçu de paiement remis à l'habitant
            conn.execute("ALTER TABLE dons ADD COLUMN recu_token TEXT")
        if "origine" not in dcols:  # don hors tournée (boîte aux lettres de la caserne, reçu après…) ; vide sinon
            conn.execute("ALTER TABLE dons ADD COLUMN origine TEXT NOT NULL DEFAULT ''")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS dons_recu ON dons (recu_token) WHERE recu_token IS NOT NULL")
        scols = {row[1] for row in conn.execute("PRAGMA table_info(address_status)")}
        if "par" not in scols:  # qui a validé la maison
            conn.execute("ALTER TABLE address_status ADD COLUMN par TEXT NOT NULL DEFAULT ''")
        rcols = {row[1] for row in conn.execute("PRAGMA table_info(remises)")}
        for col in ("annule_le", "annule_par"):
            if col not in rcols:
                conn.execute(f"ALTER TABLE remises ADD COLUMN {col} TEXT")
        # code d'accès personnel des équipes (ajouté après coup : on complète les anciennes fiches)
        pcols = {row[1] for row in conn.execute("PRAGMA table_info(personnes)")}
        if "code" not in pcols:
            conn.execute("ALTER TABLE personnes ADD COLUMN code TEXT")
        if "acces_envoye_le" not in pcols:  # dernier envoi du code par le bot WhatsApp
            conn.execute("ALTER TABLE personnes ADD COLUMN acces_envoye_le TEXT")
        if "superviseur" not in pcols:  # accès à toutes les tournées sans être dans une équipe
            conn.execute("ALTER TABLE personnes ADD COLUMN superviseur INTEGER NOT NULL DEFAULT 0")
        if "derniere_activite" not in pcols:  # pour effacer les téléphones des personnes qui ne participent plus
            conn.execute("ALTER TABLE personnes ADD COLUMN derniere_activite TEXT")
            conn.execute("UPDATE personnes SET derniere_activite = ?", (_now(),))
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS personnes_code ON personnes (code)")
        for (pid,) in conn.execute("SELECT id FROM personnes WHERE code IS NULL OR code = ''").fetchall():
            conn.execute("UPDATE personnes SET code = ? WHERE id = ?", (_new_code(conn), pid))
        if not conn.execute("SELECT 1 FROM roles LIMIT 1").fetchone():
            conn.executemany("INSERT INTO roles (nom, permissions, fixe) VALUES (?, ?, ?)", [
                ("Administrateur", json.dumps(list(PERMISSIONS)), 1),
                ("Trésorier", json.dumps(["dons", "journal"]), 0),
                ("Chef de tournée", json.dumps(["secteurs", "equipes", "suivi"]), 0),
            ])
        conn.commit()


# droits de la console d'administration (clé -> libellé affiché)
PERMISSIONS = {
    "secteurs": "Secteurs : dessiner et modifier les secteurs, exclure des adresses",
    "equipes": "Équipes : personnes, équipes, codes d'accès et envoi WhatsApp",
    "suivi": "Suivi : avancement, statuts des maisons, signalements, espace équipe de tous les secteurs",
    "dons": "Dons et caisse : montants, paiements en attente, remises, export, bilan de l'année",
    "reglages": "Réglages : suivi, dons, SumUp, année, page publique, bot WhatsApp, sauvegardes",
    "journal": "Journal : voir qui a fait quoi",
    "comptes": "Comptes : créer les comptes et les rôles",
}


CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sans 0/O ni 1/I : se dicte sans erreur
CODE_LENGTH = 8


def _new_code(conn) -> str:
    while True:
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
        if not conn.execute("SELECT 1 FROM personnes WHERE code = ?", (code,)).fetchone():
            return code


def _current_annee(conn) -> int:
    row = conn.execute("SELECT value FROM settings WHERE key = 'annee'").fetchone()
    if row and str(row[0]).isdigit():
        return int(row[0])
    today = datetime.now().date()
    return today.year + 1 if today.month >= 7 else today.year


def current_annee() -> int:
    """Année de la tournée : réglée dans l'admin, sinon celle des calendriers distribués
    à cette saison (à partir de juillet, ceux de l'année suivante)."""
    with get_conn() as conn:
        return _current_annee(conn)


def normalize_code(raw: str) -> str:
    return "".join(ch for ch in raw.upper() if ch in CODE_ALPHABET)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---- Réglages ----------------------------------------------------------------

def get_or_create_secret() -> str:
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = 'session_secret'").fetchone()
        if row:
            return row[0]
        value = secrets.token_hex(32)
        conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('session_secret', ?)", (value,))
        conn.commit()
        return conn.execute("SELECT value FROM settings WHERE key = 'session_secret'").fetchone()[0]


def get_setting(key: str, default: str | None = None) -> str | None:
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row[0] if row else default


def set_setting(key: str, value: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        conn.commit()


# ---- Secteurs ----------------------------------------------------------------

MAX_VERSIONS = 30


ALL_COMMUNES = "*"  # tournée commune à toutes les communes (la tournée des entreprises)


def _merge_entreprise_sectors(conn) -> None:
    """Une seule tournée des entreprises pour toutes les communes. Les anciennes tournées par commune
    sont fusionnées dans la première : équipe, organisation, dons, remises et signalements la rejoignent."""
    ids = [r[0] for r in conn.execute("SELECT id FROM sectors WHERE kind = 'entreprises' ORDER BY id")]
    if not ids:
        return
    keep, others = ids[0], ids[1:]
    for sid in others:
        for table in ("dons", "remises", "signalements"):
            conn.execute(f"UPDATE {table} SET sector_id = ? WHERE sector_id = ?", (keep, sid))
        conn.execute("UPDATE OR IGNORE sector_team SET sector_id = ? WHERE sector_id = ?", (keep, sid))
        conn.execute("DELETE FROM sector_team WHERE sector_id = ?", (sid,))
        if not conn.execute("SELECT 1 FROM sector_plan WHERE sector_id = ?", (keep,)).fetchone():
            conn.execute("UPDATE sector_plan SET sector_id = ? WHERE sector_id = ?", (keep, sid))
        conn.execute("DELETE FROM sector_plan WHERE sector_id = ?", (sid,))
        conn.execute("DELETE FROM sectors WHERE id = ?", (sid,))
    conn.execute("UPDATE sectors SET commune_slug = ? WHERE id = ?", (ALL_COMMUNES, keep))
    conn.commit()


def list_sectors(commune_slug: str, kind: str | None = None) -> list[dict]:
    """Secteurs de la commune (tous, ou seulement kind="secteur" / "entreprises"), y compris la
    tournée commune à toutes les communes (tournée des entreprises), placée après les autres."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, nom, couleur, polygon, limite, limite_src, kind FROM sectors "
            "WHERE commune_slug IN (?, '*') AND (? IS NULL OR kind = ?) ORDER BY position, id",
            (commune_slug, kind, kind),
        ).fetchall()
    return [
        {"id": r[0], "nom": r[1], "couleur": r[2], "polygon": normalize_polys(json.loads(r[3])), "kind": r[6],
         "limite": json.loads(r[4]) if r[4] else None, "limite_src": r[5]}
        for r in rows
    ]


def set_sector_limite(sector_id: int, limite: list[dict], src: str) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE sectors SET limite = ?, limite_src = ? WHERE id = ?",
                     (json.dumps(limite, ensure_ascii=False), src, sector_id))
        conn.commit()


def replace_sectors(commune_slug: str, sectors: list[dict]) -> list[dict]:
    """Remplace les secteurs d'une commune. Les secteurs envoyés avec un `id`
    existant sont mis à jour (leur id, donc leur lien partagé, reste stable)."""
    now = _now()
    with get_conn() as conn:
        # la tournée des entreprises n'est pas dessinée : jamais touchée par l'éditeur des secteurs
        existing = {r[0] for r in conn.execute(
            "SELECT id FROM sectors WHERE commune_slug = ? AND kind = 'secteur'", (commune_slug,)).fetchall()}
        kept = set()
        for position, s in enumerate(sectors):
            polygon = json.dumps(s["polygon"])
            if s.get("id") in existing:
                # limite_src remis à zéro : la description sera recalculée
                conn.execute(
                    "UPDATE sectors SET position = ?, nom = ?, couleur = ?, polygon = ?, updated_at = ?, "
                    "limite_src = NULL WHERE id = ?",
                    (position, s["nom"], s["couleur"], polygon, now, s["id"]),
                )
                kept.add(s["id"])
            else:
                conn.execute(
                    "INSERT INTO sectors (commune_slug, position, nom, couleur, polygon, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (commune_slug, position, s["nom"], s["couleur"], polygon, now),
                )
        for sector_id in existing - kept:
            conn.execute("DELETE FROM sectors WHERE id = ?", (sector_id,))
            conn.execute("DELETE FROM sector_team WHERE sector_id = ?", (sector_id,))
            conn.execute("DELETE FROM sector_plan WHERE sector_id = ?", (sector_id,))
        conn.commit()
    saved = list_sectors(commune_slug, "secteur")
    _add_version(commune_slug, saved, now)
    return saved


def _add_version(commune_slug: str, sectors: list[dict], now: str) -> None:
    snapshot = [{k: s[k] for k in ("id", "nom", "couleur", "polygon")} for s in sectors]
    with get_conn() as conn:
        conn.execute("INSERT INTO sector_versions (commune_slug, saved_at, data) VALUES (?, ?, ?)",
                     (commune_slug, now, json.dumps(snapshot, ensure_ascii=False)))
        conn.execute(
            "DELETE FROM sector_versions WHERE commune_slug = ? AND id NOT IN "
            "(SELECT id FROM sector_versions WHERE commune_slug = ? ORDER BY id DESC LIMIT ?)",
            (commune_slug, commune_slug, MAX_VERSIONS),
        )
        conn.commit()


def list_versions(commune_slug: str) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, saved_at, data FROM sector_versions WHERE commune_slug = ? ORDER BY id DESC",
            (commune_slug,),
        ).fetchall()
    out = []
    for vid, saved_at, data in rows:
        sectors = json.loads(data)
        out.append({"id": vid, "saved_at": saved_at, "nb": len(sectors), "noms": [s["nom"] for s in sectors]})
    return out


def get_version(commune_slug: str, version_id: int) -> list[dict] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT data FROM sector_versions WHERE commune_slug = ? AND id = ?",
                           (commune_slug, version_id)).fetchone()
    if not row:
        return None
    sectors = json.loads(row[0])
    for s in sectors:
        s["polygon"] = normalize_polys(s["polygon"])
    return sectors


# ---- Adresses exclues (cimetière, bâtiment sans habitant…) ---------------------

def get_excluded(commune_slug: str) -> set[str]:
    with get_conn() as conn:
        rows = conn.execute("SELECT address_id FROM excluded_addresses WHERE commune_slug = ?",
                            (commune_slug,)).fetchall()
    return {r[0] for r in rows}


def set_excluded(commune_slug: str, address_ids: list[str], excluded: bool) -> None:
    now = _now()
    with get_conn() as conn:
        if excluded:
            conn.executemany(
                "INSERT OR IGNORE INTO excluded_addresses (commune_slug, address_id, excluded_at) VALUES (?, ?, ?)",
                [(commune_slug, a, now) for a in address_ids],
            )
        else:
            conn.executemany(
                "DELETE FROM excluded_addresses WHERE commune_slug = ? AND address_id = ?",
                [(commune_slug, a) for a in address_ids],
            )
        conn.commit()


# ---- Statuts des adresses -----------------------------------------------------

def get_statuses(commune_slug: str, annee: int | None = None) -> dict[str, dict]:
    annee = annee or current_annee()
    with get_conn() as conn:
        cur = conn.execute(
            "SELECT address_id, status, note, updated_at, par FROM address_status WHERE commune_slug = ? AND annee = ?",
            (commune_slug, annee),
        )
        return {row[0]: {"status": row[1], "note": row[2], "updated_at": row[3], "par": row[4]} for row in cur.fetchall()}


def set_status(commune_slug: str, address_id: str, status: str | None, note: str | None, par: str = "") -> dict:
    if status is not None and status not in VALID_STATUSES:
        raise ValueError(f"statut invalide: {status}")
    now = _now()
    annee = current_annee()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO address_status (commune_slug, address_id, annee, status, note, updated_at, par)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(commune_slug, address_id, annee)
            DO UPDATE SET status = excluded.status, note = excluded.note, updated_at = excluded.updated_at, par = excluded.par
            """,
            (commune_slug, address_id, annee, status, note, now, par),
        )
        conn.commit()
    return {"address_id": address_id, "status": status, "note": note, "updated_at": now, "par": par}


# ---- Immeubles : plusieurs logements à une même adresse ---------------------------

def get_units(commune_slug: str) -> dict[str, int]:
    """{address_id: nombre de logements} pour les adresses qui en ont plus d'un."""
    with get_conn() as conn:
        rows = conn.execute("SELECT address_id, logements FROM address_units WHERE commune_slug = ? AND logements > 1",
                            (commune_slug,)).fetchall()
    return {r[0]: r[1] for r in rows}


def set_units(commune_slug: str, address_id: str, logements: int) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO address_units (commune_slug, address_id, logements, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(commune_slug, address_id) DO UPDATE SET logements = excluded.logements, updated_at = excluded.updated_at",
            (commune_slug, address_id, logements, _now()),
        )
        conn.commit()


def get_unit_labels(commune_slug: str) -> dict[str, dict[int, str]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT address_id, logement, libelle FROM unit_labels WHERE commune_slug = ?", (commune_slug,)).fetchall()
    out: dict[str, dict[int, str]] = {}
    for aid, lg, lib in rows:
        out.setdefault(aid, {})[lg] = lib
    return out


def set_unit_label(commune_slug: str, address_id: str, logement: int, libelle: str) -> None:
    with get_conn() as conn:
        if libelle:
            conn.execute("INSERT INTO unit_labels (commune_slug, address_id, logement, libelle) VALUES (?, ?, ?, ?) "
                         "ON CONFLICT(commune_slug, address_id, logement) DO UPDATE SET libelle = excluded.libelle",
                         (commune_slug, address_id, logement, libelle))
        else:
            conn.execute("DELETE FROM unit_labels WHERE commune_slug = ? AND address_id = ? AND logement = ?",
                         (commune_slug, address_id, logement))
        conn.commit()


def get_unit_statuses(commune_slug: str, annee: int | None = None) -> dict[str, dict[int, dict]]:
    annee = annee or current_annee()
    with get_conn() as conn:
        rows = conn.execute("SELECT address_id, logement, status, updated_at, par FROM unit_status "
                            "WHERE commune_slug = ? AND annee = ? AND status IS NOT NULL", (commune_slug, annee)).fetchall()
    out: dict[str, dict[int, dict]] = {}
    for aid, lg, st, at, par in rows:
        out.setdefault(aid, {})[lg] = {"status": st, "updated_at": at, "par": par}
    return out


def set_unit_status(commune_slug: str, address_id: str, logement: int, status: str | None, par: str) -> None:
    if status is not None and status not in VALID_STATUSES:
        raise ValueError(f"statut invalide: {status}")
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO unit_status (commune_slug, address_id, annee, logement, status, updated_at, par) VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(commune_slug, address_id, annee, logement) DO UPDATE SET status = excluded.status, "
            "updated_at = excluded.updated_at, par = excluded.par",
            (commune_slug, address_id, current_annee(), logement, status, _now(), par),
        )
        conn.commit()


def building_status(logements: int, units: dict[int, dict]) -> str | None:
    """Statut de l'immeuble : « à faire » tant qu'un logement n'est pas passé ; ensuite absent s'il reste
    un absent (à repasser), fait si au moins un logement est fait, sinon refus."""
    sts = [(units.get(i) or {}).get("status") for i in range(1, logements + 1)]
    if any(s is None for s in sts):
        return None
    if "absent" in sts:
        return "absent"
    return "fait" if "fait" in sts else "refus"


def reset_statuses(commune_slug: str) -> None:
    """Efface les statuts de l'année en cours (les années passées restent pour l'historique)."""
    with get_conn() as conn:
        conn.execute("DELETE FROM address_status WHERE commune_slug = ? AND annee = ?",
                     (commune_slug, current_annee()))
        conn.execute("DELETE FROM unit_status WHERE commune_slug = ? AND annee = ?", (commune_slug, current_annee()))
        conn.commit()


def previous_year(commune_slug: str, annee: int) -> dict[str, dict]:
    """Ce qui s'est passé à chaque adresse lors de la dernière tournée avant `annee` :
    {address_id: {annee, status, montant_cents, nb_dons}}."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT MAX(a) FROM (SELECT MAX(annee) AS a FROM address_status WHERE commune_slug = ? AND annee < ? "
            "UNION SELECT MAX(annee) FROM dons WHERE commune_slug = ? AND annee < ?)",
            (commune_slug, annee, commune_slug, annee),
        ).fetchone()
        last = row[0] if row else None
        if not last:
            return {}
        out: dict[str, dict] = {}
        for aid, status in conn.execute(
                "SELECT address_id, status FROM address_status WHERE commune_slug = ? AND annee = ? AND status IS NOT NULL",
                (commune_slug, last)):
            out[aid] = {"annee": last, "status": status, "montant_cents": 0, "nb_dons": 0}
        for aid, total, nb in conn.execute(
                "SELECT address_id, SUM(montant_cents), COUNT(*) FROM dons WHERE commune_slug = ? AND annee = ? "
                "AND statut = 'ok' AND annule_le IS NULL GROUP BY address_id", (commune_slug, last)):
            item = out.setdefault(aid, {"annee": last, "status": "fait", "montant_cents": 0, "nb_dons": 0})
            item["montant_cents"], item["nb_dons"] = total, nb
    return out


# ---- Équipes : personnes et organisation de chaque secteur ----------------------

ROLES = ("responsable", "equipier")
STATUTS = ("a_faire", "en_cours", "termine")


_PERS_COLS = "id, nom, telephone, code, acces_envoye_le, superviseur"


def _personne(r) -> dict:
    return {"id": r[0], "nom": r[1], "telephone": r[2], "code": r[3], "acces_envoye_le": r[4], "superviseur": bool(r[5])}


def set_superviseur(personne_id: int, value: bool) -> dict | None:
    with get_conn() as conn:
        conn.execute("UPDATE personnes SET superviseur = ? WHERE id = ?", (int(value), personne_id))
        conn.commit()
    return get_personne(personne_id)


def list_personnes() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(f"SELECT {_PERS_COLS} FROM personnes ORDER BY nom COLLATE NOCASE, id").fetchall()
    return [_personne(r) for r in rows]


def get_personne(personne_id: int) -> dict | None:
    with get_conn() as conn:
        r = conn.execute(f"SELECT {_PERS_COLS} FROM personnes WHERE id = ?", (personne_id,)).fetchone()
    return _personne(r) if r else None


def mark_access_sent(personne_id: int) -> str:
    now = _now()
    with get_conn() as conn:
        conn.execute("UPDATE personnes SET acces_envoye_le = ? WHERE id = ?", (now, personne_id))
        conn.commit()
    return now


def get_personne_by_code(code: str) -> dict | None:
    code = normalize_code(code)
    if len(code) != CODE_LENGTH:
        return None
    with get_conn() as conn:
        r = conn.execute("SELECT id FROM personnes WHERE code = ?", (code,)).fetchone()
    return get_personne(r[0]) if r else None


def regenerate_code(personne_id: int) -> dict | None:
    with get_conn() as conn:
        # nouveau code : l'ancien envoi ne vaut plus
        cur = conn.execute("UPDATE personnes SET code = ?, acces_envoye_le = NULL WHERE id = ?", (_new_code(conn), personne_id))
        conn.commit()
    return get_personne(personne_id) if cur.rowcount else None


def memberships(personne_id: int) -> dict[int, str]:
    """Secteurs d'une personne : {sector_id: rôle}."""
    with get_conn() as conn:
        rows = conn.execute("SELECT t.sector_id, t.role FROM sector_team t JOIN sectors s ON s.id = t.sector_id "
                            "WHERE t.personne_id = ?", (personne_id,)).fetchall()
    return {r[0]: r[1] for r in rows}


def add_personnes(items: list[dict]) -> list[dict]:
    with get_conn() as conn:
        ids = [
            conn.execute("INSERT INTO personnes (nom, telephone, code, derniere_activite) VALUES (?, ?, ?, ?)",
                         (p["nom"], p.get("telephone") or "", _new_code(conn), _now())).lastrowid
            for p in items
        ]
        conn.commit()
    by_id = {p["id"]: p for p in list_personnes()}
    return [by_id[i] for i in ids]


def update_personne(personne_id: int, nom: str, telephone: str) -> dict | None:
    with get_conn() as conn:
        cur = conn.execute("UPDATE personnes SET nom = ?, telephone = ? WHERE id = ?", (nom, telephone, personne_id))
        conn.commit()
    return get_personne(personne_id) if cur.rowcount else None


def delete_personne(personne_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM personnes WHERE id = ?", (personne_id,))
        conn.execute("DELETE FROM sector_team WHERE personne_id = ?", (personne_id,))
        conn.commit()
    return bool(cur.rowcount)


def sector_communes() -> dict[str, set[int]]:
    """Secteurs par commune : {slug: {sector_id, ...}} (la tournée commune à toutes est dans chacune)."""
    out: dict[str, set[int]] = {}
    shared: set[int] = set()
    with get_conn() as conn:
        for slug, sid in conn.execute("SELECT commune_slug, id FROM sectors").fetchall():
            if slug == ALL_COMMUNES:
                shared.add(sid)
            else:
                out.setdefault(slug, set()).add(sid)
    for ids in out.values():
        ids |= shared
    return out


def existing_sector_ids() -> set[int]:
    with get_conn() as conn:
        return {r[0] for r in conn.execute("SELECT id FROM sectors").fetchall()}


def get_teams() -> dict[int, dict]:
    """Organisation de chaque secteur : {sector_id: {date, creneau, statut, note, membres}}."""
    with get_conn() as conn:
        plans = conn.execute("SELECT sector_id, date, creneau, statut, note FROM sector_plan").fetchall()
        members = conn.execute(
            "SELECT t.sector_id, t.personne_id, t.role FROM sector_team t "
            "JOIN personnes p ON p.id = t.personne_id "
            "ORDER BY t.sector_id, CASE t.role WHEN 'responsable' THEN 0 ELSE 1 END, t.position"
        ).fetchall()
    teams: dict[int, dict] = {}

    def team(sector_id: int) -> dict:
        return teams.setdefault(sector_id, {"date": "", "creneau": "", "statut": "a_faire", "note": "", "membres": []})

    for sector_id, date, creneau, statut, note in plans:
        team(sector_id).update({"date": date, "creneau": creneau, "statut": statut, "note": note})
    for sector_id, personne_id, role in members:
        team(sector_id)["membres"].append({"personne_id": personne_id, "role": role})
    return teams


def set_sector_statut(sector_id: int, statut: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO sector_plan (sector_id, statut) VALUES (?, ?) "
            "ON CONFLICT(sector_id) DO UPDATE SET statut = excluded.statut",
            (sector_id, statut),
        )
        conn.commit()


def set_team(sector_id: int, plan: dict, membres: list[dict]) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO sector_plan (sector_id, date, creneau, statut, note) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(sector_id) DO UPDATE SET date = excluded.date, creneau = excluded.creneau, "
            "statut = excluded.statut, note = excluded.note",
            (sector_id, plan["date"], plan["creneau"], plan["statut"], plan["note"]),
        )
        conn.execute("DELETE FROM sector_team WHERE sector_id = ?", (sector_id,))
        conn.executemany(
            "INSERT INTO sector_team (sector_id, personne_id, role, position) VALUES (?, ?, ?, ?)",
            [(sector_id, m["personne_id"], m["role"], i) for i, m in enumerate(membres)],
        )
        conn.commit()


def add_member(sector_id: int, personne_id: int, role: str) -> bool:
    """Ajoute une personne en fin d'équipe ; False si elle en fait déjà partie."""
    with get_conn() as conn:
        pos = conn.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM sector_team WHERE sector_id = ?",
                           (sector_id,)).fetchone()[0]
        cur = conn.execute("INSERT OR IGNORE INTO sector_team (sector_id, personne_id, role, position) VALUES (?, ?, ?, ?)",
                           (sector_id, personne_id, role, pos))
        conn.commit()
    return bool(cur.rowcount)


def remove_member(sector_id: int, personne_id: int, role: str) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM sector_team WHERE sector_id = ? AND personne_id = ? AND role = ?",
                           (sector_id, personne_id, role))
        conn.commit()
    return bool(cur.rowcount)


# ---- Notes des équipes sur les maisons ----------------------------------------------

def get_notes(commune_slug: str) -> dict[str, dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT address_id, note, personne_nom, updated_at FROM address_notes WHERE commune_slug = ?",
                            (commune_slug,)).fetchall()
    return {r[0]: {"note": r[1], "par": r[2], "le": r[3]} for r in rows}


def set_note(commune_slug: str, address_id: str, note: str, personne_nom: str) -> dict | None:
    with get_conn() as conn:
        if note:
            conn.execute(
                "INSERT INTO address_notes (commune_slug, address_id, note, personne_nom, updated_at) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(commune_slug, address_id) DO UPDATE SET note = excluded.note, "
                "personne_nom = excluded.personne_nom, updated_at = excluded.updated_at",
                (commune_slug, address_id, note, personne_nom, _now()),
            )
        else:
            conn.execute("DELETE FROM address_notes WHERE commune_slug = ? AND address_id = ?", (commune_slug, address_id))
        conn.commit()
    return get_notes(commune_slug).get(address_id)


# ---- Adresses ajoutées et signalements --------------------------------------------

ADDED_PREFIX = "ajout-"


def list_added_addresses(commune_slug: str) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT id, numero, nom_voie, lat, lon FROM adresses_ajoutees WHERE commune_slug = ? ORDER BY id",
                            (commune_slug,)).fetchall()
    return [{"id": f"{ADDED_PREFIX}{r[0]}", "numero": r[1], "nom_voie": r[2], "lat": r[3], "lon": r[4]} for r in rows]


def add_address(commune_slug: str, numero: str, nom_voie: str, lat: float, lon: float) -> str:
    with get_conn() as conn:
        aid = conn.execute("INSERT INTO adresses_ajoutees (commune_slug, numero, nom_voie, lat, lon, created_at) "
                           "VALUES (?, ?, ?, ?, ?, ?)", (commune_slug, numero, nom_voie, lat, lon, _now())).lastrowid
        conn.commit()
    return f"{ADDED_PREFIX}{aid}"


def list_corrections(commune_slug: str) -> dict[str, dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT address_id, numero, nom_voie, lat, lon, par, updated_at FROM adresses_corrigees "
                            "WHERE commune_slug = ?", (commune_slug,)).fetchall()
    return {r[0]: {"numero": r[1], "nom_voie": r[2], "lat": r[3], "lon": r[4], "par": r[5], "updated_at": r[6]} for r in rows}


def set_correction(commune_slug: str, address_id: str, numero: str, nom_voie: str, lat: float, lon: float, par: str) -> None:
    with get_conn() as conn:
        conn.execute("INSERT INTO adresses_corrigees (commune_slug, address_id, numero, nom_voie, lat, lon, par, updated_at) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (commune_slug, address_id) DO UPDATE SET "
                     "numero = excluded.numero, nom_voie = excluded.nom_voie, lat = excluded.lat, lon = excluded.lon, "
                     "par = excluded.par, updated_at = excluded.updated_at",
                     (commune_slug, address_id, numero, nom_voie, lat, lon, par, _now()))
        conn.commit()


def delete_correction(commune_slug: str, address_id: str) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM adresses_corrigees WHERE commune_slug = ? AND address_id = ?", (commune_slug, address_id))
        conn.commit()


def entreprise_sector(create: bool = False) -> int | None:
    """Id de la tournée des entreprises, commune à toutes les communes (créée au besoin, après les secteurs)."""
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM sectors WHERE kind = 'entreprises' ORDER BY id").fetchone()
        if row or not create:
            return row[0] if row else None
        sid = conn.execute("INSERT INTO sectors (commune_slug, position, nom, couleur, polygon, updated_at, kind) "
                           "VALUES (?, 1000, 'Entreprises', '#475569', '[]', ?, 'entreprises')", (ALL_COMMUNES, _now())).lastrowid
        conn.commit()
        return sid


def list_entreprises(commune_slug: str) -> dict[str, dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT address_id, nom, par, created_at FROM entreprises WHERE commune_slug = ?", (commune_slug,)).fetchall()
    return {r[0]: {"nom": r[1], "par": r[2], "created_at": r[3]} for r in rows}


def set_entreprise(commune_slug: str, address_id: str, nom: str, par: str) -> None:
    with get_conn() as conn:
        conn.execute("INSERT INTO entreprises (commune_slug, address_id, nom, par, created_at) VALUES (?, ?, ?, ?, ?) "
                     "ON CONFLICT (commune_slug, address_id) DO UPDATE SET nom = excluded.nom",
                     (commune_slug, address_id, nom, par, _now()))
        conn.commit()


def delete_entreprise(commune_slug: str, address_id: str) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM entreprises WHERE commune_slug = ? AND address_id = ?", (commune_slug, address_id))
        conn.commit()


SIGNAL_TYPES = ("manquante", "vide", "erreur", "entreprise", "autre")
SIGNAL_STATUTS = ("nouveau", "traite", "ignore", "auto")  # auto : appliqué tout de suite (réglage de l'admin)
_SIG_COLS = ("id", "commune_slug", "sector_id", "type", "address_id", "lat", "lon", "numero", "nom_voie", "note",
             "personne_nom", "statut", "created_at", "traite_le", "entreprise")


def add_signalement(s: dict) -> dict:
    with get_conn() as conn:
        sid = conn.execute(
            "INSERT INTO signalements (commune_slug, sector_id, type, address_id, lat, lon, numero, nom_voie, note, "
            "personne_nom, created_at, entreprise) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (s["commune_slug"], s.get("sector_id"), s["type"], s.get("address_id"), s.get("lat"), s.get("lon"),
             s.get("numero", ""), s.get("nom_voie", ""), s.get("note", ""), s.get("personne_nom", ""), _now(),
             s.get("entreprise")),
        ).lastrowid
        conn.commit()
    return get_signalement(sid)


def get_signalement(sig_id: int) -> dict | None:
    with get_conn() as conn:
        r = conn.execute(f"SELECT {', '.join(_SIG_COLS)} FROM signalements WHERE id = ?", (sig_id,)).fetchone()
    return dict(zip(_SIG_COLS, r)) if r else None


def list_signalements(sector_id: int | None = None, open_only: bool = False) -> list[dict]:
    sql = f"SELECT {', '.join(_SIG_COLS)} FROM signalements WHERE 1 = 1"
    args: list = []
    if sector_id is not None:
        sql += " AND sector_id = ?"
        args.append(sector_id)
    if open_only:
        sql += " AND statut = 'nouveau'"
    with get_conn() as conn:
        rows = conn.execute(sql + " ORDER BY CASE statut WHEN 'nouveau' THEN 0 ELSE 1 END, id DESC", args).fetchall()
    return [dict(zip(_SIG_COLS, r)) for r in rows]


def set_signalement_address(sig_id: int, address_id: str) -> None:
    """Maison manquante ajoutée : le signalement garde l'adresse créée (pour pouvoir revenir dessus)."""
    with get_conn() as conn:
        conn.execute("UPDATE signalements SET address_id = ? WHERE id = ?", (address_id, sig_id))
        conn.commit()


def set_signalement_statut(sig_id: int, statut: str) -> dict | None:
    with get_conn() as conn:
        conn.execute("UPDATE signalements SET statut = ?, traite_le = ? WHERE id = ?",
                     (statut, None if statut == "nouveau" else _now(), sig_id))
        conn.commit()
    return get_signalement(sig_id)


def save_photo(annee: int, rows: list[dict], par: str) -> None:
    """Remplace la photo des tournées d'une année : [{sector_id, data}] dans l'ordre."""
    now = _now()
    with get_conn() as conn:
        conn.execute("DELETE FROM tournees_annee WHERE annee = ?", (annee,))
        conn.executemany("INSERT INTO tournees_annee (annee, sector_id, position, data, saved_at, par) VALUES (?, ?, ?, ?, ?, ?)",
                         [(annee, r["sector_id"], i, json.dumps(r["data"], ensure_ascii=False), now, par) for i, r in enumerate(rows)])
        conn.commit()


def get_photo(annee: int) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT sector_id, data, saved_at, par FROM tournees_annee WHERE annee = ? ORDER BY position",
                            (annee,)).fetchall()
    return [{"sector_id": r[0], **json.loads(r[1]), "saved_at": r[2], "par": r[3]} for r in rows]


def photo_years() -> dict[int, dict]:
    """Années qui ont une photo des tournées : {annee: {saved_at, par, nb}}."""
    with get_conn() as conn:
        rows = conn.execute("SELECT annee, MAX(saved_at), MAX(par), COUNT(*) FROM tournees_annee GROUP BY annee").fetchall()
    return {r[0]: {"saved_at": r[1], "par": r[2], "nb": r[3]} for r in rows}


def last_activity(annee: int) -> str | None:
    """Dernier geste de la tournée d'une année sur le terrain (maison passée, don sur une maison), en heure ISO UTC.
    Les dons saisis après coup par le trésorier (hors tournée, sans maison) ne comptent pas."""
    with get_conn() as conn:
        a = conn.execute("SELECT MAX(updated_at) FROM address_status WHERE annee = ?", (annee,)).fetchone()[0]
        d = conn.execute("SELECT MAX(created_at) FROM dons WHERE annee = ? AND address_id != ''", (annee,)).fetchone()[0]
    return max((x for x in (a, d) if x), default=None)


def list_annees() -> list[int]:
    """Années pour lesquelles une tournée a laissé des traces (statuts ou dons)."""
    with get_conn() as conn:
        rows = conn.execute("SELECT annee FROM address_status UNION SELECT annee FROM dons").fetchall()
    return sorted({r[0] for r in rows})


# ---- Dons -------------------------------------------------------------------------

MODES = ("especes", "cheque", "cb")
DON_STATUTS = ("ok", "attente", "echec")
_DON_COLS = ("id", "annee", "commune_slug", "address_id", "sector_id", "montant_cents", "mode", "statut",
             "foreign_id", "tx_code", "note", "personne_id", "personne_nom", "created_at", "updated_at",
             "numero", "annule_le", "annule_par", "motif", "logement", "origine")


def _don(row) -> dict:
    return dict(zip(_DON_COLS, row))


def add_don(d: dict) -> tuple[dict, bool]:
    """Enregistre un don ; (don, False) s'il était déjà là (même identifiant du téléphone)."""
    now = _now()
    with get_conn() as conn:
        if d.get("client_id"):
            r = conn.execute("SELECT id FROM dons WHERE client_id = ?", (d["client_id"],)).fetchone()
            if r:
                return get_don(r[0]), False
        # numéro d'ordre suivant de l'année, pris dans la même écriture (pas de trou, pas de doublon)
        conn.execute("BEGIN IMMEDIATE")
        did = conn.execute(
            "INSERT INTO dons (annee, commune_slug, address_id, sector_id, montant_cents, mode, statut, foreign_id, "
            "tx_code, note, personne_id, personne_nom, created_at, updated_at, client_id, logement, origine, numero) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, (SELECT COALESCE(MAX(numero), 0) + 1 FROM dons WHERE annee = ?))",
            (d["annee"], d["commune_slug"], d["address_id"], d["sector_id"], d["montant_cents"], d["mode"],
             d["statut"], d.get("foreign_id"), d.get("tx_code", ""), d.get("note", ""), d.get("personne_id"),
             d.get("personne_nom", ""), now, now, d.get("client_id"), d.get("logement"), d.get("origine", ""), d["annee"]),
        ).lastrowid
        conn.commit()
    return get_don(did), True


def get_don(don_id: int) -> dict | None:
    with get_conn() as conn:
        r = conn.execute(f"SELECT {', '.join(_DON_COLS)} FROM dons WHERE id = ?", (don_id,)).fetchone()
    return _don(r) if r else None


def get_don_by_foreign(foreign_id: str) -> dict | None:
    with get_conn() as conn:
        r = conn.execute(f"SELECT {', '.join(_DON_COLS)} FROM dons WHERE foreign_id = ?", (foreign_id,)).fetchone()
    return _don(r) if r else None


def list_dons(annee: int, sector_id: int | None = None, avec_annules: bool = False) -> list[dict]:
    """Dons de l'année (sans les dons annulés, sauf pour le registre)."""
    sql = f"SELECT {', '.join(_DON_COLS)} FROM dons WHERE annee = ?"
    if not avec_annules:
        sql += " AND annule_le IS NULL"
    args: list = [annee]
    if sector_id is not None:
        sql += " AND sector_id = ?"
        args.append(sector_id)
    with get_conn() as conn:
        rows = conn.execute(sql + " ORDER BY id", args).fetchall()
    return [_don(r) for r in rows]


def set_don_statut(don_id: int, statut: str, tx_code: str | None = None) -> dict | None:
    with get_conn() as conn:
        if tx_code is None:
            conn.execute("UPDATE dons SET statut = ?, updated_at = ? WHERE id = ?", (statut, _now(), don_id))
        else:
            conn.execute("UPDATE dons SET statut = ?, tx_code = ?, updated_at = ? WHERE id = ?",
                         (statut, tx_code, _now(), don_id))
        conn.commit()
    return get_don(don_id)


def cancel_don(don_id: int, par: str, motif: str) -> dict | None:
    """Annule un don : il ne compte plus, mais reste dans le registre (qui, quand, pourquoi)."""
    with get_conn() as conn:
        conn.execute("UPDATE dons SET annule_le = ?, annule_par = ?, motif = ?, updated_at = ? WHERE id = ? AND annule_le IS NULL",
                     (_now(), par, motif, _now(), don_id))
        conn.commit()
    return get_don(don_id)


# ---- Remises de caisse ------------------------------------------------------------

_REMISE_COLS = ("id", "annee", "sector_id", "especes_cents", "cheques_cents", "nb_cheques", "attendu_especes_cents",
                "attendu_cheques_cents", "remis_par", "recu_par", "note", "created_at", "confirme_le",
                "annule_le", "annule_par")


def add_remise(r: dict) -> dict:
    with get_conn() as conn:
        rid = conn.execute(
            f"INSERT INTO remises ({', '.join(_REMISE_COLS[1:12])}) VALUES ({', '.join('?' * 11)})",
            tuple(r[k] for k in _REMISE_COLS[1:11]) + (_now(),),
        ).lastrowid
        conn.commit()
    return get_remise(rid)


def get_remise(remise_id: int) -> dict | None:
    with get_conn() as conn:
        r = conn.execute(f"SELECT {', '.join(_REMISE_COLS)} FROM remises WHERE id = ?", (remise_id,)).fetchone()
    return dict(zip(_REMISE_COLS, r)) if r else None


def list_remises(annee: int, sector_id: int | None = None, avec_annulees: bool = False) -> list[dict]:
    sql = f"SELECT {', '.join(_REMISE_COLS)} FROM remises WHERE annee = ?"
    if not avec_annulees:
        sql += " AND annule_le IS NULL"
    args: list = [annee]
    if sector_id is not None:
        sql += " AND sector_id = ?"
        args.append(sector_id)
    with get_conn() as conn:
        rows = conn.execute(sql + " ORDER BY id", args).fetchall()
    return [dict(zip(_REMISE_COLS, r)) for r in rows]


def confirm_remise(remise_id: int, confirmed: bool) -> dict | None:
    with get_conn() as conn:
        conn.execute("UPDATE remises SET confirme_le = ? WHERE id = ?", (_now() if confirmed else None, remise_id))
        conn.commit()
    return get_remise(remise_id)


def cancel_remise(remise_id: int, par: str) -> None:
    """Remise saisie par erreur : elle ne compte plus mais reste visible dans le dossier comptable."""
    with get_conn() as conn:
        conn.execute("UPDATE remises SET annule_le = ?, annule_par = ? WHERE id = ? AND annule_le IS NULL", (_now(), par, remise_id))
        conn.commit()


# ---- Dépôts en banque --------------------------------------------------------------

_DEPOT_COLS = ("id", "annee", "date_depot", "especes_cents", "cheques_cents", "nb_cheques", "reference", "note", "par",
               "created_at", "annule_le", "annule_par")


def add_depot(d: dict) -> dict:
    with get_conn() as conn:
        did = conn.execute(
            "INSERT INTO depots (annee, date_depot, especes_cents, cheques_cents, nb_cheques, reference, note, par, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (d["annee"], d["date_depot"], d["especes_cents"], d["cheques_cents"], d["nb_cheques"], d["reference"], d["note"],
             d["par"], _now()),
        ).lastrowid
        conn.commit()
    return get_depot(did)


def get_depot(depot_id: int) -> dict | None:
    with get_conn() as conn:
        r = conn.execute(f"SELECT {', '.join(_DEPOT_COLS)} FROM depots WHERE id = ?", (depot_id,)).fetchone()
    return dict(zip(_DEPOT_COLS, r)) if r else None


def list_depots(annee: int, avec_annules: bool = False) -> list[dict]:
    sql = f"SELECT {', '.join(_DEPOT_COLS)} FROM depots WHERE annee = ?" + ("" if avec_annules else " AND annule_le IS NULL")
    with get_conn() as conn:
        rows = conn.execute(sql + " ORDER BY date_depot, id", (annee,)).fetchall()
    return [dict(zip(_DEPOT_COLS, r)) for r in rows]


def cancel_depot(depot_id: int, par: str) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE depots SET annule_le = ?, annule_par = ? WHERE id = ? AND annule_le IS NULL", (_now(), par, depot_id))
        conn.commit()


# ---- Clôture d'une année --------------------------------------------------------------

_CLOT_COLS = ("id", "annee", "cloture_le", "par", "nb_dons", "total_cents", "sha256", "fichier", "rouvert_le",
              "rouvert_par", "motif_reouverture")


def list_clotures(annee: int | None = None) -> list[dict]:
    sql = f"SELECT {', '.join(_CLOT_COLS)} FROM clotures" + (" WHERE annee = ?" if annee else "")
    with get_conn() as conn:
        rows = conn.execute(sql + " ORDER BY id DESC", (annee,) if annee else ()).fetchall()
    return [dict(zip(_CLOT_COLS, r)) for r in rows]


def active_cloture(annee: int) -> dict | None:
    """Clôture en vigueur pour l'année (None si l'année est ouverte)."""
    return next((c for c in list_clotures(annee) if not c["rouvert_le"]), None)


def add_cloture(c: dict) -> dict:
    with get_conn() as conn:
        cid = conn.execute(
            "INSERT INTO clotures (annee, cloture_le, par, nb_dons, total_cents, sha256, fichier) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (c["annee"], _now(), c["par"], c["nb_dons"], c["total_cents"], c["sha256"], c["fichier"]),
        ).lastrowid
        conn.commit()
    return next(x for x in list_clotures(c["annee"]) if x["id"] == cid)


def reopen_cloture(cloture_id: int, par: str, motif: str) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE clotures SET rouvert_le = ?, rouvert_par = ?, motif_reouverture = ? WHERE id = ?",
                     (_now(), par, motif, cloture_id))
        conn.commit()


# ---- Sauvegardes ------------------------------------------------------------------

BACKUP_KEEP = 30


def backup_dir() -> str:
    if plateforme.current.get() is not None:  # chaque caserne garde ses sauvegardes à côté de sa base
        return os.path.join(os.path.dirname(db_path()), "sauvegardes")
    return os.environ.get("BACKUP_DIR") or os.path.join(os.path.dirname(DB_PATH) or ".", "sauvegardes")


def make_backup(tag: str | None = None) -> str:
    """Copie cohérente de la base (API de sauvegarde SQLite), même pendant l'utilisation."""
    os.makedirs(backup_dir(), exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    name = f"calendriers-{stamp}{'-' + tag if tag else ''}.db"
    target = os.path.join(backup_dir(), name)
    with get_conn() as conn:
        dest = sqlite3.connect(target)
        try:
            conn.backup(dest)
        finally:
            dest.close()
    prune_backups()
    return name


def list_backups() -> list[dict]:
    folder = backup_dir()
    if not os.path.isdir(folder):
        return []
    out = []
    for name in sorted(os.listdir(folder), reverse=True):
        if name.startswith("calendriers-") and name.endswith(".db"):
            st = os.stat(os.path.join(folder, name))
            out.append({"nom": name, "taille": st.st_size,
                        "date": datetime.fromtimestamp(st.st_mtime, timezone.utc).isoformat()})
    return out


def prune_backups(keep: int = BACKUP_KEEP) -> None:
    for item in list_backups()[keep:]:
        try:
            os.remove(os.path.join(backup_dir(), item["nom"]))
        except OSError:
            pass


def backup_done_today() -> bool:
    today = datetime.now().strftime("%Y-%m-%d")
    return any(b["nom"].startswith(f"calendriers-{today}") for b in list_backups())


# ---- Comptes et rôles de la console -------------------------------------------------

def _role(r) -> dict:
    return {"id": r[0], "nom": r[1], "permissions": [p for p in json.loads(r[2]) if p in PERMISSIONS], "fixe": bool(r[3])}


def list_roles() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT id, nom, permissions, fixe FROM roles ORDER BY fixe DESC, nom COLLATE NOCASE").fetchall()
    return [_role(r) for r in rows]


def get_role(role_id: int) -> dict | None:
    with get_conn() as conn:
        r = conn.execute("SELECT id, nom, permissions, fixe FROM roles WHERE id = ?", (role_id,)).fetchone()
    return _role(r) if r else None


def save_role(role_id: int | None, nom: str, permissions: list[str]) -> dict:
    perms = json.dumps([p for p in PERMISSIONS if p in permissions])
    with get_conn() as conn:
        if role_id is None:
            role_id = conn.execute("INSERT INTO roles (nom, permissions) VALUES (?, ?)", (nom, perms)).lastrowid
        else:
            conn.execute("UPDATE roles SET nom = ?, permissions = ? WHERE id = ? AND fixe = 0", (nom, perms, role_id))
        conn.commit()
    return get_role(role_id)


def delete_role(role_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM roles WHERE id = ? AND fixe = 0", (role_id,))
        conn.commit()


def role_in_use(role_id: int) -> int:
    with get_conn() as conn:
        return conn.execute("SELECT COUNT(*) FROM comptes WHERE role_id = ?", (role_id,)).fetchone()[0]


_COMPTE_COLS = "c.id, c.identifiant, c.nom, c.role_id, c.actif, c.version, c.created_at, c.derniere_connexion, r.nom, r.permissions"


def _compte(r) -> dict:
    return {"id": r[0], "identifiant": r[1], "nom": r[2], "role_id": r[3], "actif": bool(r[4]), "version": r[5],
            "created_at": r[6], "derniere_connexion": r[7], "role": r[8] or "",
            "permissions": [p for p in json.loads(r[9] or "[]") if p in PERMISSIONS]}


def list_comptes() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(f"SELECT {_COMPTE_COLS} FROM comptes c LEFT JOIN roles r ON r.id = c.role_id "
                            "ORDER BY c.nom COLLATE NOCASE").fetchall()
    return [_compte(r) for r in rows]


def get_compte(compte_id: int) -> dict | None:
    with get_conn() as conn:
        r = conn.execute(f"SELECT {_COMPTE_COLS} FROM comptes c LEFT JOIN roles r ON r.id = c.role_id WHERE c.id = ?",
                         (compte_id,)).fetchone()
    return _compte(r) if r else None


def compte_login(identifiant: str) -> tuple[dict, str] | None:
    """Compte et empreinte du mot de passe, pour la connexion."""
    with get_conn() as conn:
        r = conn.execute("SELECT id, mdp FROM comptes WHERE identifiant = ?", (identifiant.strip(),)).fetchone()
    return (get_compte(r[0]), r[1]) if r else None


def add_compte(identifiant: str, nom: str, mdp_hash: str, role_id: int) -> dict:
    with get_conn() as conn:
        cid = conn.execute("INSERT INTO comptes (identifiant, nom, mdp, role_id, created_at) VALUES (?, ?, ?, ?, ?)",
                           (identifiant, nom, mdp_hash, role_id, _now())).lastrowid
        conn.commit()
    return get_compte(cid)


def update_compte(compte_id: int, *, nom: str | None = None, role_id: int | None = None, actif: bool | None = None,
                  mdp_hash: str | None = None) -> dict | None:
    sets, args = [], []
    for col, val in (("nom", nom), ("role_id", role_id), ("actif", None if actif is None else int(actif)), ("mdp", mdp_hash)):
        if val is not None:
            sets.append(f"{col} = ?")
            args.append(val)
    if mdp_hash is not None or actif is False:
        sets.append("version = version + 1")  # coupe les sessions ouvertes
    if sets:
        with get_conn() as conn:
            conn.execute(f"UPDATE comptes SET {', '.join(sets)} WHERE id = ?", (*args, compte_id))
            conn.commit()
    return get_compte(compte_id)


def delete_compte(compte_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM comptes WHERE id = ?", (compte_id,))
        conn.commit()


def touch_compte(compte_id: int) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE comptes SET derniere_connexion = ? WHERE id = ?", (_now(), compte_id))
        conn.commit()


# ---- Journal des modifications ---------------------------------------------------------

def log(qui: str, source: str, action: str, objet: str = "", details: str = "") -> None:
    with get_conn() as conn:
        conn.execute("INSERT INTO journal (at, qui, source, action, objet, details) VALUES (?, ?, ?, ?, ?, ?)",
                     (_now(), qui[:80], source, action, objet[:200], details[:500]))
        conn.commit()


def list_journal(limit: int = 200, before: int | None = None, q: str = "", action: str = "", qui: str = "") -> list[dict]:
    sql = "SELECT id, at, qui, source, action, objet, details FROM journal WHERE 1 = 1"
    args: list = []
    if before:
        sql += " AND id < ?"
        args.append(before)
    if action:
        sql += " AND action LIKE ?"
        args.append(f"{action}%")
    if qui:
        sql += " AND qui = ?"
        args.append(qui)
    if q:
        sql += " AND (objet LIKE ? OR details LIKE ? OR qui LIKE ?)"
        args += [f"%{q}%"] * 3
    with get_conn() as conn:
        rows = conn.execute(sql + " ORDER BY id DESC LIMIT ?", (*args, limit)).fetchall()
    return [dict(zip(("id", "at", "qui", "source", "action", "objet", "details"), r)) for r in rows]


def journal_people() -> list[str]:
    with get_conn() as conn:
        return [r[0] for r in conn.execute("SELECT DISTINCT qui FROM journal ORDER BY qui COLLATE NOCASE").fetchall()]


def touch_personnes(ids: list[int]) -> None:
    """La personne participe (connexion, place dans une équipe) : ses données restent utiles."""
    if not ids:
        return
    with get_conn() as conn:
        conn.executemany("UPDATE personnes SET derniere_activite = ? WHERE id = ?", [(_now(), i) for i in ids])
        conn.commit()


# ---- Reçus de paiement ------------------------------------------------------------------

def don_receipt_token(don_id: int) -> str:
    with get_conn() as conn:
        tok = conn.execute("SELECT recu_token FROM dons WHERE id = ?", (don_id,)).fetchone()[0]
        if not tok:
            tok = secrets.token_urlsafe(18)
            conn.execute("UPDATE dons SET recu_token = ? WHERE id = ?", (tok, don_id))
            conn.commit()
    return tok


def get_don_by_receipt(token: str) -> dict | None:
    with get_conn() as conn:
        r = conn.execute(f"SELECT {', '.join(_DON_COLS)} FROM dons WHERE recu_token = ?", (token,)).fetchone()
    return _don(r) if r else None


# ---- Durées de conservation (RGPD) -------------------------------------------------------

def _ago(days: float) -> str:
    from datetime import timedelta
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()


def purge_personal_data(tel_ans: float, notes_ans: float, connexions_mois: float, journal_ans: float) -> dict:
    """Efface ce qui n'est plus utile : téléphones des personnes qui ne participent plus,
    vieilles notes sur les maisons, journal des connexions puis journal complet."""
    out = {}
    with get_conn() as conn:
        out["telephones"] = conn.execute(
            "UPDATE personnes SET telephone = '' WHERE telephone <> '' AND COALESCE(derniere_activite, '') < ? "
            "AND id NOT IN (SELECT personne_id FROM sector_team)", (_ago(tel_ans * 365.25),)).rowcount
        out["notes"] = conn.execute("DELETE FROM address_notes WHERE updated_at < ?", (_ago(notes_ans * 365.25),)).rowcount
        out["connexions"] = conn.execute("DELETE FROM journal WHERE action LIKE 'connexion%' AND at < ?",
                                         (_ago(connexions_mois * 30.44),)).rowcount
        out["journal"] = conn.execute("DELETE FROM journal WHERE at < ?", (_ago(journal_ans * 365.25),)).rowcount
        conn.commit()
    return out


def versions_between(commune_slug: str, start: str, end: str) -> list[list[dict]]:
    """Découpages en vigueur entre deux instants (ISO, UTC) : celui en place au début,
    puis ceux enregistrés pendant. Sert à savoir dans quel secteur était une maison à un moment donné."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT data FROM sector_versions WHERE commune_slug = ? AND id >= COALESCE("
            "(SELECT MAX(id) FROM sector_versions WHERE commune_slug = ? AND saved_at <= ?), 0) "
            "AND saved_at <= ? ORDER BY id",
            (commune_slug, commune_slug, start, end),
        ).fetchall()
    out = []
    for (data,) in rows:
        sectors = json.loads(data)
        for s in sectors:
            s["polygon"] = normalize_polys(s["polygon"])
        out.append(sectors)
    return out
