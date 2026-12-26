"""Score de risque de 0 à 100, avec le détail de ce qui le compose.

La base est la moyenne de deux modèles de Wikimedia : « damaging » d'ORES,
entraîné pour frwiki, et « revert risk » de Lift Wing. Les correctifs ne portent
que sur ce que l'interface peut expliquer en une ligne.
"""

from dataclasses import dataclass

from . import mots, seuils


@dataclass(frozen=True)
class Risque:
    score: int
    bases: tuple  # couples (libellé, points) tirés des modèles
    correctifs: tuple  # couples (libellé, points) tirés des règles

    @property
    def niveau(self):
        s = seuils.actuels()
        if self.score >= s.eleve:
            return "eleve"
        return "moyen" if self.score >= s.moyen else "faible"


def _pourcent(p):
    return f"{round(100 * p)}\u00a0%"


def evaluer(m, auteur=None):
    bases, correctifs = [], []
    if m.ores is not None and m.revocation is not None:
        bases.append((f"ORES : dommageable à {_pourcent(m.ores)}", 50 * m.ores))
        bases.append((f"Lift Wing : à révoquer à {_pourcent(m.revocation)}", 50 * m.revocation))
    elif m.ores is not None:
        bases.append((f"ORES seul : dommageable à {_pourcent(m.ores)}", 100 * m.ores))
    elif m.revocation is not None:
        bases.append((f"Lift Wing seul : à révoquer à {_pourcent(m.revocation)}", 100 * m.revocation))
    else:
        bases.append(("Aucun score disponible pour l'instant", 0))

    if "mw-blank" in m.balises:
        correctifs.append(("Page blanchie", 15))
    elif "mw-replace" in m.balises:
        correctifs.append(("Contenu remplacé", 15))
    elif m.taille_avant - m.taille_apres > 500 and m.taille_apres < m.taille_avant / 2:
        correctifs.append(("Plus de la moitié de la page retirée", 10))
    if m.balises & {"suppression de section", "suppression de références"}:
        correctifs.append(("Section ou références supprimées", 5))
    if m.mots and mots.points():
        s = "s" if len(m.mots) > 1 else ""
        suite = "…" if len(m.mots) > 3 else ""
        correctifs.append((f"Mot{s} surveillé{s} : {', '.join(m.mots[:3])}{suite}", mots.points()))
    if m.est_retour:
        correctifs.append(("Retour à une version antérieure", -15))
    if auteur is not None:
        if auteur.de_confiance:
            correctifs.append(("Compte de confiance", -30))
        elif (auteur.editions or 0) >= 1000:
            correctifs.append(("Plus de 1 000 modifications", -10))

    # Arrondi avant la somme : le total affiché est celui des lignes affichées.
    bases = tuple((libelle, round(points)) for libelle, points in bases)
    total = sum(p for _, p in bases) + sum(p for _, p in correctifs)
    return Risque(max(0, min(100, total)), bases, tuple(correctifs))
