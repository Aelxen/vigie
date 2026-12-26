"""Classement d'une modification : contribution, espace de noms et contributeur."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

# Un compte est « nouveau » sous l'un de ces deux seuils.
NOUVEAU_EDITIONS = 10
NOUVEAU_AGE = timedelta(days=4)


@dataclass(frozen=True)
class Genre:
    icone: str
    libelle: str
    ton: str = "neutre"  # couleur : seuls les cas à remarquer en ont une


MODIFICATION = Genre("crayon", "Modification")
CREATION = Genre("creation", "Création de page", "info")
REVOCATION = Genre("retour", "Révocation ou annulation", "violet")
RETOUR = Genre("retour", "Retour à une version précédente", "violet")

ARTICLE = Genre("livre", "Espace principal")
UTILISATEUR = Genre("carte", "Espace utilisateur", "vert")
MODELE = Genre("accolades", "Espace modèle", "brun")
MODULE = Genre("accolades", "Espace module", "brun")
CATEGORIE = Genre("etiquette", "Espace catégorie")
DISCUSSION = Genre("discussion", "Page de discussion", "turquoise")
AUTRE = Genre("dossier", "Autre espace")
ESPACES = {
    0: ARTICLE, 1: DISCUSSION, 2: UTILISATEUR, 3: UTILISATEUR, 10: MODELE, 11: MODELE,
    14: CATEGORIE, 15: CATEGORIE, 828: MODULE, 829: MODULE,
}

TEMPORAIRE = Genre("temporaire", "Compte temporaire", "moyen")
NOUVEAU = Genre("nouveau", "Nouveau compte", "info")
AUTOPATROUILLE = Genre("confiance", "Autopatrouillé", "faible")
ADMINISTRATEUR = Genre("confiance", "Administrateur", "faible")
REVOCATEUR = Genre("confiance", "Révocateur", "faible")
ROBOT = Genre("robot", "Robot", "info")
ENREGISTRE = Genre("compte", "Compte enregistré")
ADRESSE_IP = Genre("temporaire", "Adresse IP", "moyen")

SUIVI = Genre("oeil", "Suivi par toi", "info")

REVOQUE = Genre("revoque", "Contributeur annulé dans les dernières 24 h", "eleve")

LEGENDE = [
    ("Surveillance", [SUIVI]),
    ("Contributeur", [TEMPORAIRE, NOUVEAU, AUTOPATROUILLE, ROBOT, ENREGISTRE, REVOQUE]),
    ("Contribution", [MODIFICATION, CREATION, REVOCATION]),
    ("Espace de noms", [ARTICLE, UTILISATEUR, Genre("accolades", "Espace modèle ou module", "brun"),
                        CATEGORIE, DISCUSSION, AUTRE]),
]


def contribution(m):
    if m.creation:
        return CREATION
    return REVOCATION if m.est_revocation else RETOUR if m.est_retour else MODIFICATION


def mot(m):
    """Mot écrit dans la liste pour ce qui n'est pas une modification ordinaire."""
    return "Nouvelle page" if m.creation else "Révocation" if m.est_revocation else (
        "Retour" if m.est_retour else "")


def espace(m):
    return ESPACES.get(m.espace, AUTRE)


def contributeur(m, auteur=None):
    """`auteur` vaut None tant que le compte n'a pas été lu."""
    return statut(m.temporaire, m.anonyme, auteur)


def statut(temporaire, anonyme, auteur):
    if temporaire:
        return TEMPORAIRE
    if anonyme:
        return ADRESSE_IP
    if auteur is None:
        return ENREGISTRE
    for groupe, genre in (("sysop", ADMINISTRATEUR), ("bot", ROBOT), ("autopatrolled", AUTOPATROUILLE),
                          ("rollbacker", REVOCATEUR)):
        if groupe in auteur.groupes:
            return genre
    recent = (auteur.inscription is not None
              and datetime.now(timezone.utc) - auteur.inscription < NOUVEAU_AGE)
    if recent or (auteur.editions is not None and auteur.editions < NOUVEAU_EDITIONS):
        return NOUVEAU
    return ENREGISTRE


def revoque(nombre):
    """`nombre` : modifications du compte annulées dans les dernières 24 heures."""
    s = "s" if nombre > 1 else ""
    return Genre(REVOQUE.icone, f"{nombre} modification{s} annulée{s} en 24 h", REVOQUE.ton)


def couleur(genre, c):
    return c["discret"] if genre.ton == "neutre" else c[genre.ton]
