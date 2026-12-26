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
