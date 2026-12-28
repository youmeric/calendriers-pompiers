from __future__ import annotations

import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from .geo import normalize_polys


class StatusUpdate(BaseModel):
    status: Literal["fait", "absent", "refus", None] = None
    note: str | None = Field(default=None, max_length=500)
    logement: int | None = Field(default=None, ge=1, le=500)  # immeuble : un seul logement
    # contexte du marquage : secteur où l'équipe voyait la maison et heure du geste (envois hors réseau)
    sector_id: int | None = None
    fait_le: datetime | None = None


class LogementsIn(BaseModel):
    slug: str = Field(max_length=80)
    address_id: str = Field(max_length=120)
    logements: int = Field(ge=1, le=500)  # 1 = maison individuelle
    # noms des logements à changer, ex. {"3": "Apt 12"} ; vide = « Logement 3 »
    libelles: dict[int, str] = Field(default_factory=dict, max_length=500)
    # contexte du marquage : secteur où l'équipe voyait la maison et heure du geste (envois hors réseau)
    sector_id: int | None = None
    fait_le: datetime | None = None

    @field_validator("libelles")
    @classmethod
    def clean_labels(cls, v: dict[int, str]) -> dict[int, str]:
        out = {}
        for k, lib in v.items():
            if not 1 <= k <= 500:
                raise ValueError("numéro de logement invalide")
            lib = " ".join(str(lib).split())
            if len(lib) > 40:
                raise ValueError("nom de logement trop long (40 caractères au plus)")
            out[k] = lib
        return out


class LoginIn(BaseModel):
    identifiant: str = Field(default="", max_length=60)  # vide : compte principal (ADMIN_PASSWORD)
    password: str = Field(max_length=200)


PERMISSION_KEYS = Literal["secteurs", "equipes", "suivi", "dons", "reglages", "journal", "comptes"]


class RoleIn(BaseModel):
    nom: str = Field(min_length=1, max_length=60)
    permissions: list[PERMISSION_KEYS] = Field(default_factory=list, max_length=20)

    @field_validator("nom")
    @classmethod
    def strip_nom(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("nom obligatoire")
        return v


class CompteIn(BaseModel):
    identifiant: str = Field(min_length=2, max_length=60, pattern=r"^[A-Za-z0-9._@\-]+$")
    nom: str = Field(min_length=1, max_length=80)
    role_id: int
    password: str = Field(min_length=8, max_length=200)

    @field_validator("nom")
    @classmethod
    def strip_nom(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("nom obligatoire")
        return v


class CompteUpdateIn(BaseModel):
    nom: str | None = Field(default=None, min_length=1, max_length=80)
    role_id: int | None = None
    actif: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=200)


class MotDePasseIn(BaseModel):
    actuel: str = Field(max_length=200)
    nouveau: str = Field(min_length=8, max_length=200)


MAX_POINTS = 30000


class SectorIn(BaseModel):
    id: int | None = None
    nom: str = Field(min_length=1, max_length=120)
    couleur: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    # morceaux avec enclaves (voir geo.normalize_polys) ; un contour seul est aussi accepté
    polygon: list

    @field_validator("nom")
    @classmethod
    def strip_nom(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("le nom du secteur est obligatoire")
        return v

    @field_validator("polygon")
    @classmethod
    def check_polys(cls, v: list) -> list:
        if not v:
            raise ValueError("le secteur n'a pas de contour")
        polys = normalize_polys(v)
        try:
            clean = []
            for poly in polys:
                rings = [[[float(lat), float(lon)] for lat, lon in ring] for ring in poly]
                rings = [r for r in rings if len(r) >= 3]
                if rings:
                    clean.append(rings)
        except (TypeError, ValueError):
            raise ValueError("contour illisible") from None
        if not clean:
            raise ValueError("le contour doit avoir au moins 3 points")
        if sum(len(r) for poly in clean for r in poly) > MAX_POINTS:
            raise ValueError("contour trop détaillé")
        for poly in clean:
            for ring in poly:
                for lat, lon in ring:
                    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                        raise ValueError("coordonnées hors limites")
        return clean


class ExclusionIn(BaseModel):
    address_ids: list[str] = Field(min_length=1, max_length=2000)
    excluded: bool


class SettingsIn(BaseModel):
    # champs facultatifs : on n'enregistre que ce qui est envoyé
    suivi_adresses: bool | None = None
    annee: int | None = Field(default=None, ge=2000, le=2100)
    equipes_public: bool | None = None
    telephones_public: bool | None = None
    dons_actifs: bool | None = None
    sumup_actif: bool | None = None
    sumup_affiliate_key: str | None = Field(default=None, max_length=200)
    sumup_app_id: str | None = Field(default=None, max_length=200)
    # bot WhatsApp (wppconnect) : adresse de son « POST /send », clé facultative, modèle du message d'accès
    whatsapp_bot_url: str | None = Field(default=None, max_length=300)
    whatsapp_bot_key: str | None = Field(default=None, max_length=200)
    whatsapp_message: str | None = Field(default=None, max_length=1500)
    # en-tête du dossier comptable
    asso_nom: str | None = Field(default=None, max_length=150)
    asso_adresse: str | None = Field(default=None, max_length=300)
    asso_siret: str | None = Field(default=None, max_length=60)

    # mentions légales
    editeur: str | None = Field(default=None, max_length=150)  # directeur(rice) de la publication
    contact_email: str | None = Field(default=None, max_length=150)
    contact_tel: str | None = Field(default=None, max_length=40)
    hebergeur: str | None = Field(default=None, max_length=300)
    # durées de conservation (RGPD)
    retention_tel_ans: float | None = Field(default=None, ge=0.5, le=20)
    retention_notes_ans: float | None = Field(default=None, ge=0.5, le=20)
    retention_connexions_mois: float | None = Field(default=None, ge=1, le=120)
    retention_journal_ans: float | None = Field(default=None, ge=1, le=30)
    recus_actifs: bool | None = None
    # identité de la caserne : nom affiché partout et couleur principale du site
    caserne_nom: str | None = Field(default=None, max_length=120)
    caserne_couleur: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    # pourcentage d'avancement : maisons passées (avec les absents à repasser), terminées (faites + refus) ou faites seulement
    avancement: Literal["passees", "terminees", "faites"] | None = None
    # ce que les équipes peuvent faire (non / proposé à l'admin / appliqué tout de suite ; tous / responsable)
    droit_maison: Literal["non", "valider", "direct"] | None = None
    droit_correction: Literal["non", "valider", "direct"] | None = None
    droit_vide: Literal["non", "valider", "direct"] | None = None
    droit_entreprise: Literal["non", "valider", "direct"] | None = None
    droit_autre: Literal["non", "oui"] | None = None
    droit_adresses_qui: Literal["tous", "responsable"] | None = None
    droit_logements: Literal["non", "tous", "responsable"] | None = None
    droit_notes: Literal["non", "tous", "responsable"] | None = None
    droit_annuler_dons: Literal["tous", "responsable"] | None = None
    droit_remplacants: Literal["non", "oui"] | None = None
    droit_avancement: Literal["non", "oui"] | None = None
    droit_argent_plus: Literal["non", "oui"] | None = None
    # copie chiffrée hors du serveur
    offsite_mode: Literal["", "webdav", "dossier"] | None = None
    offsite_url: str | None = Field(default=None, max_length=300)
    offsite_user: str | None = Field(default=None, max_length=150)
    offsite_password: str | None = Field(default=None, max_length=300)
    offsite_dossier: str | None = Field(default=None, max_length=300)
    offsite_passphrase: str | None = Field(default=None, max_length=300)
    offsite_garder: int | None = Field(default=None, ge=1, le=365)

    @field_validator("asso_nom", "asso_adresse", "asso_siret", "editeur", "contact_email", "contact_tel", "hebergeur",
                     "offsite_user", "offsite_dossier")
    @classmethod
    def clean_asso(cls, v: str | None) -> str | None:
        return " ".join(v.split()) if v is not None else v

    @field_validator("offsite_url")
    @classmethod
    def check_offsite_url(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip()
        if v and not re.fullmatch(r"https?://\S+", v):
            raise ValueError("adresse WebDAV invalide (https://…)")
        return v

    @field_validator("offsite_passphrase")
    @classmethod
    def check_passphrase(cls, v: str | None) -> str | None:
        if v and len(v) < 12:
            raise ValueError("phrase secrète trop courte (12 caractères au moins)")
        return v

    @field_validator("whatsapp_bot_url")
    @classmethod
    def check_bot_url(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip().rstrip("/")
        if v and not re.fullmatch(r"https?://[A-Za-z0-9.\-_:\[\]]+(/[A-Za-z0-9._~\-/]*)?", v):
            raise ValueError("adresse du bot invalide (ex. http://192.168.1.20:3000)")
        return v

    @field_validator("whatsapp_bot_key")
    @classmethod
    def check_bot_key(cls, v: str | None) -> str | None:
        return v.strip() if v is not None else v

    @field_validator("sumup_affiliate_key", "sumup_app_id")
    @classmethod
    def clean_key(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip()
        if v and not re.fullmatch(r"[A-Za-z0-9._\-]+", v):
            raise ValueError("caractères non autorisés")
        return v


# ---- Équipes -----------------------------------------------------------------

class PersonneIn(BaseModel):
    nom: str = Field(min_length=1, max_length=80)
    telephone: str = Field(default="", max_length=30)

    @field_validator("nom")
    @classmethod
    def strip_nom(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("le nom est obligatoire")
        return v

    @field_validator("telephone")
    @classmethod
    def check_tel(cls, v: str) -> str:
        v = v.strip()
        if v and not re.fullmatch(r"[0-9+ .()\-]{4,30}", v):
            raise ValueError("numéro de téléphone invalide")
        return v


class PersonnesIn(BaseModel):
    personnes: list[PersonneIn] = Field(min_length=1, max_length=200)


class MembreIn(BaseModel):
    personne_id: int
    role: Literal["responsable", "equipier"]


class EquipeIn(BaseModel):
    date: str = ""
    creneau: str = Field(default="", max_length=40)
    statut: Literal["a_faire", "en_cours", "termine"] = "a_faire"
    note: str = Field(default="", max_length=500)
    membres: list[MembreIn] = Field(default_factory=list, max_length=40)

    @field_validator("date")
    @classmethod
    def check_date(cls, v: str) -> str:
        v = v.strip()
        if v:
            try:
                date.fromisoformat(v)
            except ValueError:
                raise ValueError("date invalide (AAAA-MM-JJ)") from None
        return v

    @field_validator("creneau", "note")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return v.strip()

    @field_validator("membres")
    @classmethod
    def unique_membres(cls, v: list[MembreIn]) -> list[MembreIn]:
        ids = [m.personne_id for m in v]
        if len(ids) != len(set(ids)):
            raise ValueError("une même personne apparaît deux fois dans l'équipe")
        return v


class SectorsIn(BaseModel):
    sectors: list[SectorIn] = Field(max_length=50)


# ---- Accès des équipes et dons ----------------------------------------------------

class CodeIn(BaseModel):
    code: str = Field(min_length=1, max_length=40)


class DonIn(BaseModel):
    slug: str = Field(max_length=80)
    address_id: str = Field(max_length=120)
    montant: float = Field(gt=0, le=1000)
    mode: Literal["especes", "cheque", "cb"]
    note: str = Field(default="", max_length=200)
    tx_code: str = Field(default="", max_length=64)
    sumup: bool = False  # paiement CB lancé dans l'appli SumUp (en attente de son retour)
    # identifiant donné par le téléphone : un don saisi hors réseau et renvoyé deux fois n'est compté qu'une fois
    client_id: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    logement: int | None = Field(default=None, ge=1, le=500)  # immeuble : logement qui a donné
    # contexte du marquage : secteur où l'équipe voyait la maison et heure du geste (envois hors réseau)
    sector_id: int | None = None
    fait_le: datetime | None = None

    @field_validator("note", "tx_code")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return v.strip()


class DonAnnexeIn(BaseModel):
    """Don hors tournée, saisi par le trésorier : adresse inconnue (don reçu après la tournée),
    déposé dans la boîte aux lettres de la caserne… Compté dans tous les totaux."""
    montant: float = Field(gt=0, le=10000)
    mode: Literal["especes", "cheque", "cb"]
    origine: Literal["boite", "decale", "caserne", "autre"]
    note: str = Field(default="", max_length=200)  # nom du donateur, précisions (facultatif)
    tx_code: str = Field(default="", max_length=64)  # n° du chèque

    @field_validator("note", "tx_code")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return " ".join(v.split())


class DonSansAdresseIn(BaseModel):
    """Argent en plus sur une tournée, sans savoir de quelle maison il vient : compté dans le secteur
    (totaux, registre), sans valider de maison. « chez » : l'argent est encore chez l'équipe (à remettre)
    ou déjà chez le trésorier (remise confirmée d'office)."""
    montant: float = Field(gt=0, le=10000)
    mode: Literal["especes", "cheque", "cb"]
    note: str = Field(default="", max_length=200)
    tx_code: str = Field(default="", max_length=64)  # n° du chèque
    chez: Literal["equipe", "tresorier"] = "equipe"

    @field_validator("note", "tx_code")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return " ".join(v.split())


class DonStatutIn(BaseModel):
    statut: Literal["ok", "echec"]
    tx_code: str = Field(default="", max_length=64)


class SumupRetourIn(BaseModel):
    foreign_id: str = Field(min_length=8, max_length=128)
    status: str = Field(default="", max_length=30)
    tx_code: str = Field(default="", max_length=64)


class RemiseIn(BaseModel):
    especes: float = Field(ge=0, le=100000)
    cheques: float = Field(ge=0, le=100000)
    nb_cheques: int = Field(default=0, ge=0, le=2000)
    recu_par: str = Field(min_length=1, max_length=80)
    note: str = Field(default="", max_length=300)

    @field_validator("note")
    @classmethod
    def strip_note(cls, v: str) -> str:
        return " ".join(v.split())

    @field_validator("recu_par")
    @classmethod
    def strip_recu(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("indiquez à qui la caisse est remise")
        return v


class ConfirmIn(BaseModel):
    confirme: bool


class AvancementIn(BaseModel):
    statut: Literal["a_faire", "en_cours", "termine"]


class RenfortIn(BaseModel):
    """Équipier ajouté par le responsable : une personne de la liste, ou une nouvelle."""
    personne_id: int | None = None
    personne: PersonneIn | None = None

    @model_validator(mode="after")
    def one_of(self):
        if (self.personne_id is None) == (self.personne is None):
            raise ValueError("choisir une personne ou en saisir une nouvelle")
        return self


class NoteIn(BaseModel):
    slug: str = Field(max_length=80)
    address_id: str = Field(max_length=120)
    note: str = Field(default="", max_length=300)
    # contexte du marquage : secteur où l'équipe voyait la maison et heure du geste (envois hors réseau)
    sector_id: int | None = None
    fait_le: datetime | None = None

    @field_validator("note")
    @classmethod
    def strip_note(cls, v: str) -> str:
        return " ".join(v.split())


class SignalementIn(BaseModel):
    """Problème d'adresse vu sur le terrain : maison manquante (position), maison vide, erreur…"""
    slug: str = Field(max_length=80)
    type: Literal["manquante", "vide", "erreur", "entreprise", "autre"]
    address_id: str | None = Field(default=None, max_length=120)
    # « c'est une entreprise » : nom (peut être vide) ; avec une maison manquante, elle ira dans la tournée des entreprises
    entreprise: str | None = Field(default=None, max_length=120)
    sector_id: int | None = None
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    numero: str = Field(default="", max_length=12)
    nom_voie: str = Field(default="", max_length=120)
    note: str = Field(default="", max_length=300)
    fait_le: datetime | None = None  # heure du signalement (envoi hors réseau)

    @field_validator("numero", "nom_voie", "note")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return " ".join(v.split())

    @field_validator("entreprise")
    @classmethod
    def strip_ent(cls, v: str | None) -> str | None:
        return None if v is None else " ".join(v.split())

    @model_validator(mode="after")
    def check_target(self):
        if self.type == "entreprise" and self.entreprise is None:
            self.entreprise = ""
        if self.type == "manquante":
            if self.lat is None or self.lon is None or self.sector_id is None:
                raise ValueError("placer la maison manquante sur la carte")
        elif not self.address_id:
            raise ValueError("choisir la maison concernée")
        return self


class SignalementActionIn(BaseModel):
    action: Literal["ajouter", "exclure", "corriger", "entreprise", "traite", "ignore", "rouvrir", "defaire"]
    numero: str = Field(default="", max_length=20)
    nom_voie: str = Field(default="", max_length=120)
    entreprise: str | None = Field(default=None, max_length=120)  # nom (ajout à la tournée des entreprises)

    @field_validator("numero", "nom_voie")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return " ".join(v.split())


class EntrepriseIn(BaseModel):
    """Passer une adresse à la tournée des entreprises (avec le nom de l'entreprise, facultatif)."""
    nom: str = Field(default="", max_length=120)

    @field_validator("nom")
    @classmethod
    def strip_nom(cls, v: str) -> str:
        return " ".join(v.split())


class EntrepriseAjoutIn(BaseModel):
    """Entreprise absente de la liste des adresses : placée sur la carte par l'admin."""
    nom: str = Field(default="", max_length=120)
    numero: str = Field(default="", max_length=20)
    nom_voie: str = Field(min_length=1, max_length=120)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)

    @field_validator("nom", "numero", "nom_voie")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return " ".join(v.split())


class LogoIn(BaseModel):
    """Logo de la caserne, envoyé par l'admin (image en base64, 1 Mo au plus)."""
    type: Literal["image/png", "image/jpeg", "image/webp", "image/svg+xml"]
    data: str = Field(min_length=10, max_length=1_400_000)


class AdresseCorrectionIn(BaseModel):
    """Correction d'une adresse fausse : numéro, rue et, si besoin, position sur la carte."""
    numero: str = Field(default="", max_length=20)
    nom_voie: str = Field(min_length=1, max_length=120)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("numero", "nom_voie")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return " ".join(v.split())


class EnvoiAccesIn(BaseModel):
    personne_id: int
    # adresse du site telle que l'admin la voit (pour le lien personnel du message)
    origin: str = Field(max_length=200, pattern=r"^https?://[A-Za-z0-9.\-:\[\]]+$")
    modele: str | None = Field(default=None, max_length=1500)  # aperçu d'un modèle pas encore enregistré


class DepotIn(BaseModel):
    """Dépôt en banque des espèces et chèques (bordereau de remise)."""
    date_depot: date
    especes: float = Field(ge=0, le=1000000)
    cheques: float = Field(ge=0, le=1000000)
    nb_cheques: int = Field(default=0, ge=0, le=5000)
    reference: str = Field(default="", max_length=80)
    note: str = Field(default="", max_length=300)
    annee: int | None = Field(default=None, ge=2000, le=2100)

    @field_validator("reference", "note")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return " ".join(v.split())


class ClotureIn(BaseModel):
    annee: int = Field(ge=2000, le=2100)


class ReouvertureIn(BaseModel):
    motif: str = Field(min_length=5, max_length=300)


class SuperviseurIn(BaseModel):
    superviseur: bool
