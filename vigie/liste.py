"""Liste des modifications : vue, modèle et dessin des lignes."""

from datetime import datetime, timezone

from PySide6.QtCore import QAbstractListModel, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QAbstractScrollArea, QListView, QStyle, QStyledItemDelegate

from . import genres
from .composants import bulle
from .icones import dessiner
from .theme import couleurs

GRAND_ECART = 1000  # octets, écrits en gras
NIVEAUX = {"eleve": "risque élevé", "moyen": "risque moyen", "faible": "risque faible"}


def il_y_a(date):
    s = max(0, int((datetime.now(timezone.utc) - date).total_seconds()))
    if s < 60:
        return f"{s} s"
    if s < 3600:
        return f"{s // 60} min"
    if s < 86400:
        return f"{s // 3600} h"
    jours = s // 86400
    if jours < 60:
        return f"{jours} j"
    return f"{jours // 30} mois" if jours < 730 else f"{jours // 365} ans"


def ecart(n):
    signe = "+" if n > 0 else "−" if n < 0 else "±"
    return signe + nombre(abs(n))


def style_ecart(n):
    """Clé de couleur d'un écart d'octets, et s'il s'écrit en gras."""
    return ("octets_plus" if n > 0 else "octets_moins" if n < 0 else "discret",
            abs(n) >= GRAND_ECART)


def nombre(n):
    return f"{n:,}".replace(",", "\u202f")


class ModeleListe(QAbstractListModel):
    ROLE = Qt.ItemDataRole.UserRole

    def __init__(self, file, parent=None):
        super().__init__(parent)
        self.file = file
        self.lignes = []

    def remplacer(self, lignes):
        self.beginResetModel()
        self.lignes = lignes
        self.endResetModel()

    def genres(self, m):
        suivi = (genres.SUIVI,) if self.file.suivis.suit(m) else ()
        auteur = self.file.auteurs.get(m.auteur)
        annulees = self.file.annulees.get(m.auteur)
        # Robots et comptes de confiance s'annulent souvent eux-mêmes : la fiche suffit.
        alerter = annulees and not (auteur and auteur.de_confiance)
        recent = (genres.revoque(annulees),) if alerter else ()
        return (*suivi, genres.contribution(m), genres.contributeur(m, auteur), *recent)

    def rang(self, revid):
        return next((i for i, m in enumerate(self.lignes) if m.revid == revid), -1)

    def rowCount(self, parent=None):
        return 0 if parent and parent.isValid() else len(self.lignes)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        m = self.lignes[index.row()]
        if role == self.ROLE:
            return m
        risque = self.file.risque(m)
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.AccessibleTextRole):
            types = ", ".join(g.libelle for g in self.genres(m))
            return (f"{m.page}, par {m.auteur}, {NIVEAUX[risque.niveau]} : {risque.score}. "
                    f"{types}")
        if role == Qt.ItemDataRole.ToolTipRole:
            return bulle("\n".join([m.page, f"{m.auteur}, {ecart(m.ecart)} octets",
                                    *(g.libelle for g in self.genres(m))]))
        return None


class DessinLigne(QStyledItemDelegate):
    HAUTEUR, HAUTEUR_COMPACTE = 66, 32
    AVEC_AUTEUR = 460  # largeur à partir de laquelle une ligne compacte nomme le compte

    def __init__(self, file, parent=None):
        super().__init__(parent)
        self.file = file
        self.couleurs = None  # celles du style affiché, sauf pour un aperçu
        self.compacte = False  # une seule ligne par modification
        self.fonds = True  # teinte et mot des nouvelles pages et des révocations

    def sizeHint(self, option, index):
        return QSize(240, self.HAUTEUR_COMPACTE if self.compacte else self.HAUTEUR)

    def paint(self, p, option, index):
        m = index.data(ModeleListe.ROLE)
        risque = self.file.risque(m)
        c = self.couleurs or couleurs()
        r = QRectF(option.rect).adjusted(8, 1, -6, -1)
        mot = genres.mot(m) if self.fonds else ""
        ton = genres.contribution(m).ton  # du fond et du mot, s'il y en a un
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        fond = (c["choisi"] if option.state & QStyle.StateFlag.State_Selected
                else c["survol"] if option.state & QStyle.StateFlag.State_MouseOver else None)
        if mot and fond:  # la ligne choisie garde sa teinte, plus soutenue
            fond = c[ton + "_fond"]
        elif mot:
            fond = c["ligne_" + ton]
        if fond:
            p.setBrush(QColor(fond))
            p.drawRoundedRect(r, 10, 10)
        if mot and option.state & QStyle.StateFlag.State_Selected:
            p.setPen(QPen(QColor(c[ton]), 1.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(0.6, 0.6, -0.6, -0.6), 10, 10)
            p.setPen(Qt.PenStyle.NoPen)

        # Le chiffre porte l'information, la couleur ne fait que l'accompagner.
        large, haut = (34, 22) if self.compacte else (40, 40)
        pastille = QRectF(r.left() + (6 if self.compacte else 10),
                          r.top() + (r.height() - haut) / 2, large, haut)
        p.setBrush(QColor(c[risque.niveau + "_fond"]))
        p.drawRoundedRect(pastille, *((6, 6) if self.compacte else (10, 10)))
        chiffre = QFont(option.font)
        if not self.compacte:
            chiffre.setPointSizeF(option.font.pointSizeF() + 1.5)
        chiffre.setWeight(QFont.Weight.Bold)
        p.setFont(chiffre)
        p.setPen(QColor(c[risque.niveau]))
        p.drawText(pastille, Qt.AlignmentFlag.AlignCenter, str(risque.score))

        gauche, droite = pastille.right() + 12, r.right() - 12
        titre = QFont(option.font)
        titre.setWeight(QFont.Weight.DemiBold)
        petit = QFont(option.font)
        petit.setPointSizeF(option.font.pointSizeF() - 1)

        if self.compacte:
            self._ligne_compacte(p, index, m, c, QRectF(pastille.right() + 8, r.top(),
                                 r.right() - pastille.right() - 16, r.height()), titre, petit)
            p.restore()
            return

        def ligne(y, police, couleur, texte, a_droite, retrait=0, ton="discret", gras=False):
            zone = QRectF(gauche + retrait, y, droite - gauche - retrait, 22)
            centre = Qt.AlignmentFlag.AlignVCenter
            appuyee = QFont(petit)
            if gras:
                appuyee.setWeight(QFont.Weight.Bold)
            p.setFont(appuyee)
            p.setPen(QColor(c[ton]))
            p.drawText(zone, Qt.AlignmentFlag.AlignRight | centre, a_droite)
            place = zone.width() - p.fontMetrics().horizontalAdvance(a_droite) - 10
            p.setFont(police)
            p.setPen(QColor(couleur))
            texte = p.fontMetrics().elidedText(texte, Qt.TextElideMode.ElideRight, int(place))
            p.drawText(zone, Qt.AlignmentFlag.AlignLeft | centre, texte)

        ligne(r.top() + 10, titre, c["texte"], m.page, il_y_a(m.date))
        auteur = m.auteur + (" · modifiée depuis" if m.recouverte else "")
        x = gauche
        for genre in index.model().genres(m):
            dessiner(p, genre.icone, QRectF(x, r.top() + 35, 16, 16), genres.couleur(genre, c), 1.9)
            x += 21
        retrait = x - gauche + 3
        if mot:
            gras = QFont(petit)
            gras.setWeight(QFont.Weight.DemiBold)
            p.setFont(gras)
            largeur = p.fontMetrics().horizontalAdvance(mot)
            p.setPen(QColor(c[ton]))
            p.drawText(QRectF(gauche + retrait, r.top() + 32, largeur + 2, 22),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, mot)
            retrait += largeur + 8
        ligne(r.top() + 32, petit, c["discret"], auteur, ecart(m.ecart), retrait,
              *style_ecart(m.ecart))
        p.restore()

    def _ligne_compacte(self, p, index, m, c, zone, titre, petit):
        """Icônes à remarquer, page, compte si la place le permet, octets et ancienneté."""
        milieu = Qt.AlignmentFlag.AlignVCenter
        ton, gras = style_ecart(m.ecart)
        appuyee = QFont(petit)
        appuyee.setWeight(QFont.Weight.Bold if gras else QFont.Weight.Normal)
        droite = zone.right()
        for police, encre, texte, place in ((petit, "discret", il_y_a(m.date), 46),
                                            (appuyee, ton, ecart(m.ecart), 52)):
            p.setFont(police)
            p.setPen(QColor(c[encre]))
            place = max(place, p.fontMetrics().horizontalAdvance(texte) + 6)
            p.drawText(QRectF(droite - place, zone.top(), place, zone.height()),
                       Qt.AlignmentFlag.AlignRight | milieu, texte)
            droite -= place
        x = zone.left()
        for genre in index.model().genres(m):
            if genre.ton != "neutre":
                dessiner(p, genre.icone, QRectF(x, zone.center().y() - 7.5, 15, 15),
                         genres.couleur(genre, c), 1.9)
                x += 19
        x += 3
        if m.recouverte:
            titre = QFont(titre)
            titre.setItalic(True)
        reste = droite - 8 - x
        auteur = min(reste * 0.4, 190) if zone.width() >= self.AVEC_AUTEUR else 0
        for police, encre, texte, debut, place in (
                (titre, "texte", m.page, x, reste - auteur),
                (petit, "discret", m.auteur, x + reste - auteur + 8, auteur - 8)):
            if place <= 0:
                continue
            p.setFont(police)
            p.setPen(QColor(c[encre]))
            texte = p.fontMetrics().elidedText(texte, Qt.TextElideMode.ElideRight, int(place))
            p.drawText(QRectF(debut, zone.top(), place, zone.height()),
                       Qt.AlignmentFlag.AlignLeft | milieu, texte)


class Liste(QListView):
    garder = Signal(object)  # clic du milieu sur une ligne

    def mousePressEvent(self, evenement):
        # Seul le clic gauche choisit une ligne ; les autres n'ouvrent rien d'eux-mêmes.
        if evenement.button() == Qt.MouseButton.LeftButton:
            super().mousePressEvent(evenement)
        elif evenement.button() == Qt.MouseButton.MiddleButton:
            index = self.indexAt(evenement.position().toPoint())
            if index.isValid():
                self.garder.emit(index.data(ModeleListe.ROLE))

    def focusInEvent(self, evenement):
        # QListView choisirait ici la première ligne, avant même que les scores
        # l'aient classée. On garde le reste du comportement.
        QAbstractScrollArea.focusInEvent(self, evenement)
        self.viewport().update()
