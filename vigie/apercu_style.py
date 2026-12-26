"""Aperçu d'un style dans la configuration : une liste et un diff inventés, avant « Enregistrer »."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QTextDocument
from PySide6.QtWidgets import QSizePolicy, QStyle, QStyleOptionViewItem, QWidget

from .diff import Ligne, en_html
from .liste import DessinLigne, ModeleListe
from .modele import Modification
from .risque import Risque

SCORES = {1: 72, 2: 41, 3: 8, 4: 3}
DIFF = [Ligne("change", [("La tour mesure ", False), ("330 mètres", True), (" de haut.", False)],
              [("La tour mesure ", False), ("3 mètres lol", True), (" de haut.", False)]),
        Ligne("contexte", [("Elle date de 1889.", False)], [("Elle date de 1889.", False)])]


def _exemples():
    def m(revid, page, auteur, minutes, ecart, **autres):
        return Modification(revid, revid, revid - 1, page, 0, auteur,
                            datetime.now(timezone.utc) - timedelta(minutes=minutes), "",
                            5000, 5000 + ecart, **autres)
    return [m(1, "Tour Eiffel", "~2026-90001-12", 1, -7, temporaire=True),
            m(2, "Gare de Lyon", "Exemple", 2, 1840, creation=True),
            m(3, "Jean Moulin", "Exemple 2", 4, -212, balises=frozenset(["mw-undo"])),
            m(4, "Loire", "Exemple 3", 6, 35)]


class ApercuStyle(QWidget):
    """Se dessine avec ses propres couleurs, sans toucher à celles de Vigie."""

    def __init__(self):
        super().__init__()
        self.setMinimumWidth(320)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName("Aperçu du style")
        fichier = SimpleNamespace(
            risque=lambda m: Risque(SCORES[m.revid], (), ()), auteurs={}, annulees={},
            suivis=SimpleNamespace(suit=lambda m: False))
        self.modele = ModeleListe(fichier, self)
        self.modele.remplacer(_exemples())
        self.dessin = DessinLigne(fichier, self)
        self.texte = QTextDocument(self)
        self.texte.setDocumentMargin(0)
        self.c = None

    def montrer(self, c, compacte, fonds):
        self.c = self.dessin.couleurs = c
        self.dessin.compacte, self.dessin.fonds = compacte, fonds
        police = QFont(self.font())
        police.setPointSizeF(10.5 * c["diff_taille"] / 100)
        self.texte.setDefaultFont(police)
        self.texte.setHtml(en_html(DIFF, c, False))
        self.update()

    def paintEvent(self, _):
        c = self.c
        if not c:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cadre = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(c["trait"]), 1))
        p.setBrush(QColor(c["fond"]))
        p.drawRoundedRect(cadre, 12, 12)
        panneau = cadre.adjusted(9, 9, -9, -9)
        p.setPen(QPen(QColor(c["trait"]), 1) if c["contour"] else Qt.PenStyle.NoPen)
        p.setBrush(QColor(c["panneau"]))
        p.drawRoundedRect(panneau, 9, 9)

        x, large = int(panneau.left()) + 2, int(panneau.width()) - 4
        y = int(panneau.top()) + 6
        # Deux lignes hautes ou quatre lignes compactes : la même place.
        for rang in range(4 if self.dessin.compacte else 2):
            option = QStyleOptionViewItem()
            option.font = self.font()
            option.state = QStyle.StateFlag.State_Enabled
            if rang == (3 if self.dessin.compacte else 0):
                option.state |= QStyle.StateFlag.State_Selected
            haut = self.dessin.sizeHint(option, self.modele.index(rang)).height()
            option.rect = QRect(x, y, large, haut)
            self.dessin.paint(p, option, self.modele.index(rang))
            y += haut
        y += 8
        p.fillRect(QRect(x, y, large, 1), QColor(c["trait"]))
        y += 9

        bouton = QRectF(panneau.right() - 112, panneau.bottom() - 42, 102, 32)
        p.save()
        p.setClipRect(QRectF(x, y, large, bouton.top() - 8 - y))
        p.translate(x + 4, y)
        self.texte.setTextWidth(large - 8)
        self.texte.drawContents(p)
        p.restore()

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(c["primaire"]))
        p.drawRoundedRect(bouton, 9, 9)
        gras = QFont(self.font())
        gras.setWeight(QFont.Weight.DemiBold)
        p.setFont(gras)
        p.setPen(QColor(c["sur_primaire"]))
        p.drawText(bouton, Qt.AlignmentFlag.AlignCenter, "Suivante")
