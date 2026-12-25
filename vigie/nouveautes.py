"""Journal des versions, montré dans Vigie."""

import re
from pathlib import Path

from PySide6.QtWidgets import QTextBrowser

from . import VERSION
from .dialogues import Dialogue
from .maj import plus_recente

FICHIER = Path(__file__).parent.parent / "CHANGELOG.md"  # à la racine, aussi une fois installée


def versions():
    """[(numéro, texte)], de la plus récente à la plus ancienne ; vide sans le fichier."""
    try:
        journal = FICHIER.read_text("utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    parties = re.split(r"^## (\d+(?:\.\d+)*)[^\n]*\n", journal, flags=re.MULTILINE)
    return [(n, texte.strip()) for n, texte in zip(parties[1::2], parties[2::2], strict=True)]


def depuis(vue):
    """Versions installées depuis `vue` ; la version actuelle seule si `vue` est vide."""
    return [(n, texte) for n, texte in versions()
            if not plus_recente(n) and (plus_recente(n, vue) if vue else n == VERSION)]


class DialogueNouveautes(Dialogue):
    def __init__(self, parent, liste, mise_a_jour=False):
        super().__init__(parent, "Nouveautés",
                         f"Vigie est à jour : version {VERSION}" if mise_a_jour
                         else "Nouveautés de Vigie")
        self.setFixedWidth(660)
        self.texte = QTextBrowser(objectName="apercu")
        self.texte.setOpenExternalLinks(True)
        self.texte.setFixedHeight(420)
        self.texte.setAccessibleName("Journal des versions")
        self.texte.setMarkdown("\n\n".join(f"### {n}\n\n{texte}" for n, texte in liste)
                               or "Le journal des versions est introuvable.")
        self.corps.addWidget(self.texte)
        self.boutons("", "Fermer")
        self.refus.hide()
