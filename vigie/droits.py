"""Choix entre révocation et annulation, selon les droits réels du compte.

On teste le droit `rollback`, pas le nom du groupe : administrateurs et
révocateurs l'ont tous les deux, et la règle suit si frwiki change ses groupes.
"""

from dataclasses import dataclass
from enum import Enum


class Action(Enum):
    REVOQUER = "Révocation"
    ANNULER = "Annulation"
    AUCUNE = "Aucune"


@dataclass(frozen=True)
class Decision:
    action: Action
    motif: str


def choisir_action(droits, serie):
    """`droits` : droits du compte de l'opérateur ; `serie` : modele.Serie."""
    if "edit" not in droits:
        return Decision(Action.AUCUNE, "Ce compte ne peut pas modifier.")
    if serie.annulee:
        return Decision(Action.AUCUNE, "Ces modifications sont déjà annulées.")
    if serie.base == 0:
        return Decision(
            Action.AUCUNE, "Ce compte a créé la page : aucune version à rétablir."
        )
    if not serie.complete and not (serie.au_sommet and "rollback" in droits):
        return Decision(
            Action.AUCUNE, "Trop de modifications successives : passe par l'historique."
        )
    if not serie.au_sommet:
        return Decision(
            Action.ANNULER,
            "Un autre compte a modifié la page depuis : la révocation est impossible.",
        )
    if "rollback" in droits:
        return Decision(Action.REVOQUER, "Ton compte a le droit de révocation.")
    return Decision(Action.ANNULER, "Ton compte n'a pas le droit de révocation.")


def annuler_seule(droits, m):
    """Même choix pour la seule modification `m`, prise au milieu d'une série."""
    if "edit" not in droits:
        return Decision(Action.AUCUNE, "Ce compte ne peut pas modifier.")
    if m.deja_annulee:
        return Decision(Action.AUCUNE, "Cette modification est déjà annulée.")
    if not m.parent:
        return Decision(Action.AUCUNE, "Cette modification a créé la page.")
    return Decision(Action.ANNULER, "Les autres modifications du compte restent en place.")
