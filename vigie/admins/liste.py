"""Liste des demandes : modèle et dessin des lignes."""

from PySide6.QtCore import QAbstractListModel, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QStyle, QStyledItemDelegate

from ..icones import dessiner
from ..liste import il_y_a
from ..theme import couleurs
from .demandes import A_TRAITER, ATTENTE, NOMS_ETATS, REFUSEE, TRAITEE

TONS_ETATS = {A_TRAITER: "info", ATTENTE: "moyen", TRAITEE: "faible", REFUSEE: "eleve"}


class ModeleListe(QAbstractListModel):
    ROLE = Qt.ItemDataRole.UserRole

    def __init__(self, parent=None):
        super().__init__(parent)
        self.demandes = []

    def remplir(self, demandes):
        self.beginResetModel()
        self.demandes = demandes
        self.endResetModel()

    def rowCount(self, _=None):
        return len(self.demandes)

    def data(self, index, role):
        if not index.isValid():
            return None
        d = self.demandes[index.row()]
        if role == self.ROLE:
            return d
        if role == Qt.ItemDataRole.AccessibleTextRole:
            return f"{self.nature(d)} : {d.titre}, {NOMS_ETATS[d.etat].lower()}"
        if role == Qt.ItemDataRole.ToolTipRole:
            return d.titre
        return None

    @staticmethod
    def nature(d):
        return d.genre.nom + (", sans admin" if d.sans_admin else "")

    def rang(self, cle):
        return next((i for i, d in enumerate(self.demandes) if d.cle == cle), -1)


class DessinLigne(QStyledItemDelegate):
    HAUTEUR = 62

    def sizeHint(self, option, _):
        return QSize(option.rect.width(), self.HAUTEUR)

    def paint(self, p, option, index):
        d, c = index.data(ModeleListe.ROLE), couleurs()
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        zone = QRectF(option.rect).adjusted(4, 2, -8, -2)
        choisie = bool(option.state & QStyle.StateFlag.State_Selected)
        if choisie or option.state & QStyle.StateFlag.State_MouseOver:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(c["choisi" if choisie else "survol"]))
            p.drawRoundedRect(zone, 9, 9)
        dessiner(p, d.genre.icone, QRectF(zone.x() + 12, zone.center().y() - 10, 20, 20),
                 c["discret" if d.close else d.genre.teinte], 1.9)

        gras, petite = QFont(option.font), QFont(option.font)
        gras.setPointSizeF(option.font.pointSizeF() + 0.5)
        gras.setWeight(QFont.Weight.DemiBold)
        petite.setPointSizeF(option.font.pointSizeF() - 1)
        gauche, droite = zone.x() + 44, zone.right() - 12
        haut = QRectF(gauche, zone.y() + 8, droite - gauche, 22)
        bas = QRectF(gauche, zone.y() + 31, droite - gauche, 18)

        age = il_y_a(d.date) if d.date else ""
        p.setFont(petite)
        p.setPen(QColor(c["discret"]))
        p.drawText(haut, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, age)
        haut.setRight(haut.right() - QFontMetricsF(petite).horizontalAdvance(age) - 10)
        if d.etat != A_TRAITER:
            self._puce(p, bas, petite, NOMS_ETATS[d.etat], c[TONS_ETATS[d.etat]])
        p.setFont(petite)
        p.setPen(QColor(c["discret"]))
        details = ModeleListe.nature(d) + (f" · {d.auteur}" if d.auteur else "")
        self._couper(p, bas, petite, details)
        p.setFont(gras)
        p.setPen(QColor(c["discret" if d.close else "texte"]))
        self._couper(p, haut, gras, d.titre)
        p.restore()

    @staticmethod
    def _couper(p, zone, police, texte):
        texte = QFontMetricsF(police).elidedText(texte, Qt.TextElideMode.ElideRight, zone.width())
        p.drawText(zone, Qt.AlignmentFlag.AlignVCenter, texte)

    @staticmethod
    def _puce(p, zone, police, texte, couleur):
        """Dessine l'état à droite et réduit `zone` d'autant."""
        largeur = QFontMetricsF(police).horizontalAdvance(texte)
        p.setFont(police)
        p.setPen(QPen(QColor(couleur)))
        p.drawText(zone, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, texte)
        zone.setRight(zone.right() - largeur - 10)
