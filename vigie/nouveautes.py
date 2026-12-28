"""Journal des versions, montré dans Vigie."""

import re
from pathlib import Path

from PySide6.QtWidgets import QTextBrowser
from shiboken6 import isValid

from . import VERSION, maj
from .dialogues import Dialogue
from .maj import plus_recente

FICHIER = Path(__file__).parent.parent / "CHANGELOG.md"  # à la racine, aussi une fois installée


def versions(journal=None):
    """[(numéro, texte)], de la plus récente à la plus ancienne ; vide sans le fichier.

    `journal` : texte lu sur GitHub, au lieu de la copie livrée avec Vigie.
    """
    if journal is None:
        try:
            journal = FICHIER.read_text("utf-8")
        except (OSError, UnicodeDecodeError):
            return []
    parties = re.split(r"^## (\d+(?:\.\d+)*)[^\n]*\n", journal, flags=re.MULTILINE)
    return [(n, texte.strip()) for n, texte in zip(parties[1::2], parties[2::2], strict=True)]


def sorties(journal=None):
    """Tout le journal, sans la version en préparation."""
    return [(n, texte) for n, texte in versions(journal) if not plus_recente(n)]


def depuis(vue, journal=None):
    """Versions installées depuis `vue` ; la version actuelle seule si `vue` est vide."""
    return [(n, texte) for n, texte in versions(journal)
            if not plus_recente(n) and (plus_recente(n, vue) if vue else n == VERSION)]


class _Journal(QTextBrowser):
    def loadResource(self, _genre, _adresse):
        """Le texte vient du réseau : aucune image, même locale, n'est cherchée."""


class DialogueNouveautes(Dialogue):
    """`choisir` rend les versions à montrer, dans la copie livrée ou dans le texte donné.

    La copie s'affiche tout de suite, puis laisse la place au journal de GitHub.
    """

    def __init__(self, parent, choisir, mise_a_jour=False, executeur=None):
        super().__init__(parent, "Nouveautés",
                         f"Vigie est à jour : version {VERSION}" if mise_a_jour
                         else "Nouveautés de Vigie")
        self.setFixedWidth(660)
        self.texte = _Journal(objectName="apercu")
        self.texte.setOpenExternalLinks(True)
        self.texte.setFixedHeight(420)
        self.texte.setAccessibleName("Journal des versions")
        self._montrer(choisir())
        self.corps.addWidget(self.texte)
        self.boutons("", "Fermer")
        self.refus.hide()
        if executeur:
            executeur.lancer(maj.lire_journal, lambda lu: self._actualiser(choisir(lu)),
                             lambda _: None, priorite=4)

    def _montrer(self, liste):
        self._liste = liste
        self.texte.setMarkdown("\n\n".join(f"### {n}\n\n{texte}" for n, texte in liste)
                               or "Le journal des versions est introuvable.")

    def _actualiser(self, liste):
        if not liste or liste == self._liste or not isValid(self):  # fermée entre-temps
            return
        barre = self.texte.verticalScrollBar()
        position = barre.value()
        self._montrer(liste)
        barre.setValue(position)
