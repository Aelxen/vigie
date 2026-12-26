"""Filtres de la liste : ce que l'opérateur veut voir. Aucune dépendance à l'interface."""

from dataclasses import dataclass

from .modele import AUTEUR_MASQUE

COMPTES = (
    ("temporaire", "Comptes temporaires et adresses IP"),
    ("debutant", "Non autoconfirmés"),
    ("confirme", "Autoconfirmés, mais pas autopatrouillés"),
    ("confiance", "Autopatrouillés, révocateurs et administrateurs"),
    ("robot", "Robots"),
)
COMPTES_ORIGINE = ("temporaire", "debutant", "confirme")
CREATIONS = (("Avec", "avec"), ("Sans", "sans"), ("Seulement elles", "seules"))
EDITIONS = (0, 10, 50, 100, 500, 1000)  # 0 : sans limite
EDITIONS_MAX = 9_999_999
PROFILS_MAX = 8
NOM_MAX = 24
CONFIRMES = {"autoconfirmed", "confirmed"}


def type_compte(m, auteur):
    """Clé de COMPTES, ou None si le compte n'est pas connu."""
    if m.robot or auteur and "bot" in auteur.groupes:
        return "robot"
    if m.temporaire or m.anonyme or m.auteur.startswith("~2"):
        return "temporaire"
    if auteur is None or not auteur.groupes:
        return None
    if auteur.de_confiance:
        return "confiance"
    return "confirme" if auteur.groupes & CONFIRMES else "debutant"


@dataclass(frozen=True)
class Filtres:
    score_min: int = 0
    articles_seuls: bool = True
    comptes: tuple = COMPTES_ORIGINE
    editions_max: int = 0
    creations: str = "avec"

    @classmethod
    def depuis(cls, reglages):
        return cls(reglages.score_min, reglages.articles_seuls, tuple(reglages.comptes),
                   reglages.editions_max, reglages.creations)

    def page(self, m):
        """La page et la nature de `m` conviennent-elles ?"""
        if self.creations != "avec" and m.creation != (self.creations == "seules"):
            return False
        return m.espace == 0 or not self.articles_seuls

    def doit_attendre(self, m, auteur):
        """Montrée avant que son compte soit lu, la ligne pourrait disparaître aussitôt."""
        return (auteur is None and m.auteur != AUTEUR_MASQUE
                and bool(self.editions_max
                         or not {"debutant", "confirme", "confiance"} <= set(self.comptes)))

    def compte(self, m, auteur):
        genre = type_compte(m, auteur)
        if genre is None:  # sans réponse de frwiki, la ligne ne doit pas se perdre
            admis = bool({"debutant", "confirme"} & set(self.comptes))
        else:
            admis = genre in self.comptes
        if not admis:
            return False
        editions = auteur.editions if auteur else None
        return not self.editions_max or editions is None or editions <= self.editions_max


def composer_profil(nom, r):
    """Filtres de `r` sous un nom. Le score y est un niveau : ses seuils peuvent changer."""
    score = "" if not r.score_min else "eleve" if r.score_min == r.seuil_eleve else "moyen"
    return {"nom": nom, "score": score, "articles_seuls": r.articles_seuls,
            "comptes": list(r.comptes), "editions_max": r.editions_max, "creations": r.creations}


def filtres_du_profil(profil, r):
    """Réglages que ce profil choisit."""
    score = {"moyen": r.seuil_moyen, "eleve": r.seuil_eleve}.get(profil["score"], 0)
    return {"score_min": score, **{c: profil[c] for c in (
        "articles_seuls", "comptes", "editions_max", "creations")}}


def nommer_profil(texte):
    return " ".join(texte.split())[:NOM_MAX].strip()


def verifier_profils(lus):
    """Profils valides de `lus`, qui a pu être écrit par quelqu'un d'autre."""
    profils = {}
    for p in lus:
        if not isinstance(p, dict) or not isinstance(p.get("nom"), str):
            continue
        nom, comptes, editions = nommer_profil(p["nom"]), p.get("comptes"), p.get("editions_max")
        if (nom and isinstance(comptes, list) and type(editions) is int
                and p.get("score") in ("", "moyen", "eleve")
                and type(p.get("articles_seuls")) is bool
                and p.get("creations") in [cle for _, cle in CREATIONS]):
            profils.setdefault(nom, {
                "nom": nom, "score": p["score"], "articles_seuls": p["articles_seuls"],
                "comptes": [cle for cle, _ in COMPTES if cle in comptes],
                "editions_max": max(0, min(editions, EDITIONS_MAX)), "creations": p["creations"]})
    return list(profils.values())[:PROFILS_MAX]


def profil_actif(r):
    """Profil dont les filtres sont ceux en service, ou None."""
    return next((p for p in r.profils
                 if all(getattr(r, c) == v for c, v in filtres_du_profil(p, r).items())), None)
