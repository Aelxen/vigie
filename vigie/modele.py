"""Objets manipulés par l'application, construits depuis les réponses de l'API."""

import math
import re
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone

from . import seuils

BALISES_REVOCATION = {"mw-undo", "mw-rollback", "app-rollback"}
BALISES_RETOUR = BALISES_REVOCATION | {"mw-manual-revert"}
GROUPES_CONFIANCE = {"autopatrolled", "rollbacker", "sysop", "bureaucrat", "bot"}
AUTEUR_MASQUE = "(nom masqué)"
EFFETS_BLOQUANTS = {"disallow", "block", "rangeblock", "blockautopromote", "degroup"}
DUREE_AVERTISSEMENT = timedelta(days=7)  # comme la configuration Huggle de frwiki
MOIS = ("janvier février mars avril mai juin juillet août septembre octobre novembre "
        "décembre").split()
DATE = re.compile(r"(\d{1,2})(?:er)? (" + "|".join(MOIS) + r") (\d{4}) à (\d{2}):(\d{2}) \((CES?T)\)")
MARQUE = re.compile(r"<!--\s*avertissement-niveau-(\d)\s*-->")


def lire_date(texte):
    return datetime.strptime(texte, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def lire_ores(entree):
    """Probabilité « damaging » d'ORES, ou None si elle n'est pas calculée."""
    scores = entree.get("oresscores")
    if not isinstance(scores, dict):  # l'API renvoie [] quand il n'y a rien
        return None
    return scores.get("damaging", {}).get("true")


@dataclass
class Auteur:
    nom: str
    editions: int | None = None
    inscription: datetime | None = None
    groupes: frozenset = frozenset()
    droits: frozenset = frozenset()
    bloque: bool = False
    blocage_partiel: bool = False

    @classmethod
    def depuis_api(cls, u):
        inscription = u.get("registration")
        return cls(
            nom=u["name"],
            editions=u.get("editcount"),
            inscription=lire_date(inscription) if inscription else None,
            groupes=frozenset(u.get("groups", ())),
            droits=frozenset(u.get("rights", ())),
            bloque="blockid" in u,
            blocage_partiel=bool(u.get("blockpartial")),
        )

    @property
    def de_confiance(self):
        return bool(self.groupes & GROUPES_CONFIANCE)

    @property
    def lecture_seule(self):
        """Vigie n'agit que pour un compte autopatrouillé, ou d'un statut supérieur."""
        return not self.de_confiance


@dataclass
class Modification:
    rcid: int
    revid: int
    parent: int
    page: str
    espace: int
    auteur: str
    date: datetime
    commentaire: str
    taille_avant: int
    taille_apres: int
    creation: bool = False
    mineure: bool = False
    robot: bool = False
    temporaire: bool = False
    anonyme: bool = False
    balises: frozenset = field(default_factory=frozenset)
    ores: float | None = None
    revocation: float | None = None
    mots: tuple = ()  # mots surveillés que le diff ajoute
    relue: bool = False  # marquée comme relue pendant cette session
    supprimee: bool = False  # la page n'existe plus
    recouverte: bool = False  # un autre compte a modifié la page depuis
    au_sommet: bool = False  # version actuelle de la page, connu pour les contributions seulement
    # Modifications plus anciennes du même compte, que cette ligne représente aussi.
    absorbees: list = field(default_factory=list, compare=False, repr=False)

    @classmethod
    def depuis_api(cls, e):
        return cls(
            rcid=e["rcid"],
            revid=e["revid"],
            parent=e.get("old_revid", 0),
            page=e.get("title", "(titre masqué)"),
            espace=e.get("ns", 0),
            auteur=e.get("user", AUTEUR_MASQUE),
            date=lire_date(e["timestamp"]),
            commentaire=e.get("comment", ""),
            taille_avant=e.get("oldlen", 0),
            taille_apres=e.get("newlen", 0),
            creation=e.get("type") == "new",
            mineure=bool(e.get("minor")),
            robot=bool(e.get("bot")),
            temporaire=bool(e.get("temp")),
            anonyme=bool(e.get("anon")),
            balises=frozenset(e.get("tags", ())),
            ores=lire_ores(e),
        )

    @classmethod
    def depuis_contribution(cls, c, temporaire):
        """Ligne de usercontribs, qui n'a ni rcid ni type."""
        ligne = {**c, "rcid": 0, "old_revid": c.get("parentid", 0), "temp": temporaire,
                 "newlen": c.get("size", 0), "oldlen": c.get("size", 0) - c.get("sizediff", 0),
                 "type": "edit" if c.get("parentid") else "new"}
        m = cls.depuis_api(ligne)
        m.au_sommet = bool(c.get("top"))
        return m

    def versions_lues(self, versions, serie):
        """Numéros des versions que le diff cumulé de `serie` réunit."""
        return [v["revid"] for v in versions if serie.base < v["revid"] <= serie.derniere
                and v.get("user", AUTEUR_MASQUE) == self.auteur]

    @property
    def ecart(self):
        return self.taille_apres - self.taille_avant

    @property
    def est_retour(self):
        return bool(self.balises & BALISES_RETOUR)

    @property
    def est_revocation(self):
        """Révocation ou annulation, et non un simple retour fait à la main."""
        return bool(self.balises & BALISES_REVOCATION)

    @property
    def deja_annulee(self):
        return "mw-reverted" in self.balises


@dataclass
class Serie:
    """Modifications successives du même compte autour de la version étudiée."""

    base: int  # dernière version d'un autre compte, 0 si la page n'en a pas
    derniere: int
    nombre: int
    complete: bool  # False si le début de la série dépasse l'historique lu
    au_sommet: bool
    auteur_precedent: str | None
    annulee: bool

    @property
    def compte(self):
        """« 3 modifications », ou « 30 modifications ou plus » si le début n'est pas lu."""
        s = "s" if self.nombre > 1 else ""
        return f"{self.nombre} modification{s}" + ("" if self.complete else " ou plus")

    def reduite_a(self, m):
        """La même série, ramenée à la seule modification `m`."""
        return replace(self, base=m.parent, derniere=m.revid, nombre=1, complete=True,
                       annulee=m.deja_annulee)

    @classmethod
    def depuis_historique(cls, versions, revid):
        """`versions` : prop=revisions, de la plus récente à la plus ancienne."""
        i = next((n for n, v in enumerate(versions) if v["revid"] == revid), None)
        if i is None:
            return None
        nom = versions[i].get("user")

        def meme_compte(v):
            # Un nom masqué ne peut être rattaché à aucun autre.
            return nom is not None and v.get("user") == nom

        debut = fin = i
        while debut + 1 < len(versions) and meme_compte(versions[debut + 1]):
            debut += 1
        while fin > 0 and meme_compte(versions[fin - 1]):
            fin -= 1
        plus_ancienne = versions[debut]
        base = plus_ancienne.get("parentid", 0)
        precedent = versions[debut + 1] if debut + 1 < len(versions) else None
        return cls(
            base=base,
            derniere=versions[fin]["revid"],
            nombre=debut - fin + 1,
            complete=precedent is not None or base == 0,
            au_sommet=fin == 0,
            auteur_precedent=precedent.get("user", AUTEUR_MASQUE) if precedent else None,
            annulee="mw-reverted" in versions[fin].get("tags", ()),
        )


DELAI_PASSAGE = timedelta(minutes=10)


def _est_retour(version, nom):
    return (bool(BALISES_RETOUR & set(version.get("tags", ())))
            and version.get("user", AUTEUR_MASQUE) != nom)


def _auteur(versions, serie):
    return next((v.get("user") for v in versions if v["revid"] == serie.derniere), None)


def retour_apres(versions, serie):
    """Version qui a annulé `serie`, faite par un autre compte, ou None."""
    nom = _auteur(versions, serie)
    return next((v for v in reversed(versions)
                 if v["revid"] > serie.derniere and _est_retour(v, nom)), None)


def retour_juste_avant(versions, serie, maintenant=None):
    """Annulation faite sur la page dans les minutes qui précèdent, ou None."""
    maintenant = maintenant or datetime.now(timezone.utc)
    nom = _auteur(versions, serie)
    return next((v for v in versions if v["revid"] <= serie.base and _est_retour(v, nom)
                 and maintenant - lire_date(v["timestamp"]) < DELAI_PASSAGE), None)


@dataclass(frozen=True)
class Instabilite:
    """Page souvent révoquée ces derniers jours, sans protection en place."""

    annulees: int
    comptes: int
    jours: int

    def __str__(self):
        jours = f"{self.jours} jours" if self.jours > 1 else "24 heures"
        return f"{self.annulees} modifications annulées en {jours}, de {self.comptes} comptes"

    @classmethod
    def lire(cls, versions, protections, maintenant=None):
        """None si la page est calme, ou déjà protégée en modification."""
        if any(p["type"] == "edit" for p in protections):
            return None
        s = seuils.actuels()
        maintenant = maintenant or datetime.now(timezone.utc)
        recentes = [v for v in versions
                    if maintenant - lire_date(v["timestamp"]) <= timedelta(days=s.jours)]
        annulees = [v for v in recentes if "mw-reverted" in v.get("tags", ())]
        comptes = {v["user"] for v in annulees if "user" in v}
        # Un seul retour peut annuler d'un coup une longue série de modifications.
        retours = sum(bool(BALISES_RETOUR & set(v.get("tags", ()))) for v in recentes)
        if not s.jours or len(comptes) < s.comptes or retours < s.retours:
            return None
        duree = maintenant - min(lire_date(v["timestamp"]) for v in annulees)
        return cls(len(annulees), len(comptes), max(1, math.ceil(duree / timedelta(days=1))))


@dataclass(frozen=True)
class Declenchement:
    """Entrée du journal des filtres anti-abus."""

    numero: int
    filtre: str
    page: str
    date: datetime
    effets: frozenset

    @property
    def bloquee(self):
        return bool(self.effets & EFFETS_BLOQUANTS)

    @property
    def etat(self):
        if self.bloquee:
            return "bloquée"
        return ("avertie" if "warn" in self.effets else "balisée" if "tag" in self.effets
                else "notée")

    @classmethod
    def depuis_api(cls, e):
        return cls(e["id"], e.get("filter") or "Filtre sans nom", e.get("title", "(titre masqué)"),
                   lire_date(e["timestamp"]),
                   frozenset(filter(None, e.get("result", "").split(","))))


@dataclass(frozen=True)
class Avertissements:
    """Messages préformatés récents d'une page de discussion."""

    nombre: int = 0
    niveau: int = 0

    @classmethod
    def lire(cls, wikicode, maintenant=None):
        maintenant = maintenant or datetime.now(timezone.utc)
        niveaux = []
        for marque in MARQUE.finditer(wikicode):
            # La signature suit la marque ; le message suivant borne la recherche.
            fin = wikicode.find("\n==", marque.end())
            date = DATE.search(wikicode, marque.end(), fin if fin >= 0 else len(wikicode))
            if date and maintenant - _lire_signature(date) <= DUREE_AVERTISSEMENT:
                niveaux.append(int(marque[1]))
        return cls(len(niveaux), max(niveaux, default=0))


def _lire_signature(date):
    jour, mois, annee, heure, minute, fuseau = date.groups()
    decalage = timezone(timedelta(hours=2 if fuseau == "CEST" else 1))
    try:
        return datetime(int(annee), MOIS.index(mois) + 1, int(jour), int(heure), int(minute),
                        tzinfo=decalage)
    except ValueError:  # date impossible saisie à la main
        return datetime.min.replace(tzinfo=timezone.utc)
