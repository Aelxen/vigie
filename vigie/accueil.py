"""Page affichée quand aucune modification n'est ouverte : une image et sa bulle."""

import shutil
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImageReader, QPainter, QPainterPath
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QCheckBox, QDialog, QFileDialog, QHBoxLayout, QWidget

from .composants import Bouton, etiquette
from .dialogues import Dialogue
from .reglages import dossier
from .theme import couleurs

POIRE = Path(__file__).with_name("poire.svg")
TEXTE = "Les poires vaincront"
TEXTE_MAX = 200
COTE_MAX = 1200  # une photo plus grande est réduite avant d'être gardée
HAUTEUR_IMAGE = 340
HAUTEUR_COTE = 110  # sous cette hauteur d'image, la bulle passe à côté
HABILLAGE = Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap


class ImageIllisible(ValueError):
    """Le fichier choisi n'est pas une image que Vigie sait lire."""


def lire_image(chemin):
    """QSvgRenderer pour un dessin SVG, QImage pour le reste."""
    if Path(chemin).suffix.lower() == ".svg":
        dessin = QSvgRenderer(str(chemin))
        if not dessin.isValid() or dessin.defaultSize().isEmpty():
            raise ImageIllisible
        return dessin
    lecteur = QImageReader(str(chemin))
    lecteur.setAutoTransform(True)  # photo prise téléphone tourné
    image = lecteur.read()
    if image.isNull():
        raise ImageIllisible
    if max(image.width(), image.height()) > COTE_MAX:
        image = image.scaled(COTE_MAX, COTE_MAX, Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
    return image


def garder_image(chemin):
    """Copie l'image à côté des réglages, pour qu'elle reste si l'original disparaît."""
    image = lire_image(chemin)
    dossier().mkdir(parents=True, exist_ok=True)
    if isinstance(image, QSvgRenderer):
        nom = "accueil.svg"
        if Path(chemin).resolve() != (dossier() / nom).resolve():
            shutil.copyfile(chemin, dossier() / nom)
    else:
        nom = "accueil.png"
        if not image.save(str(dossier() / nom)):
            raise OSError("l'image n'a pas pu être enregistrée")
    return nom


class Accueil(QWidget):
    """Image au centre, phrase dans une bulle au-dessus."""

    personnaliser = Signal()

    def __init__(self, modifiable=True):
        super().__init__()
        self.image, self.texte = None, ""
        self.setMinimumHeight(120)
        self.bouton = Bouton("Personnaliser", "crayon", description="Changer l'image et la phrase")
        self.bouton.setParent(self)
        self.bouton.setVisible(modifiable)
        self.bouton.clicked.connect(self.personnaliser)

    def regler(self, chemin, texte):
        """`chemin` : image à montrer, vide pour la poire, None pour rien."""
        self.texte = texte.strip()
        try:
            self.image = None if chemin is None else lire_image(chemin or POIRE)
        except ImageIllisible:  # fichier effacé ou abîmé depuis
            self.image = lire_image(POIRE)
        self.setAccessibleName(self.texte)
        self.update()

    def resizeEvent(self, evenement):
        super().resizeEvent(evenement)
        t = self.bouton.sizeHint()
        self.bouton.setGeometry(self.width() - t.width() - 14, self.height() - t.height() - 12,
                                t.width(), t.height())

    def _taille_image(self, place):
        if self.image is None:
            return QSize(0, 0)
        taille = (self.image.defaultSize() if isinstance(self.image, QSvgRenderer)
                  else self.image.size())
        return taille.scaled(place, Qt.AspectRatioMode.KeepAspectRatio)

    def _mesurer(self, police, largeur):
        if not self.texte:
            return QRectF()
        t = QFontMetricsF(police).boundingRect(
            QRectF(0, 0, max(60, largeur), 2000), int(HABILLAGE), self.texte)
        return QRectF(0, 0, t.width() + 48, t.height() + 30)

    def _disposer(self, police):
        """Rectangles de la bulle et de l'image ; la bulle passe à droite si la hauteur manque."""
        large, haut = self.width(), self.height()
        # Le bouton garde sa place en bas.
        libre = haut - 24 - (52 if self.bouton.isVisibleTo(self) else 0)
        bulle = self._mesurer(police, min(420, large - 100))
        ecart = 18 if self.texte and self.image is not None else 0
        reste = libre - bulle.height() - ecart
        if ecart and reste < HAUTEUR_COTE:
            image = self._taille_image(QSize(max(1, large // 2 - 20), max(1, haut - 24)))
            bulle = self._mesurer(police, large - image.width() - 48 - ecart - 40)
            x = max(8, (large - image.width() - ecart - bulle.width()) / 2)
            bulle.moveTo(x + image.width() + ecart, 12 + max(0, (libre - bulle.height()) / 2))
            return bulle, QRectF(x, (haut - image.height()) / 2, image.width(), image.height()), True
        image = self._taille_image(QSize(max(1, large - 60), max(1, int(min(HAUTEUR_IMAGE, reste)))))
        y = 12 + max(0, (reste - image.height()) / 2)
        bulle.moveTo((large - bulle.width()) / 2, y)
        return bulle, QRectF((large - image.width()) / 2, y + bulle.height() + ecart,
                             image.width(), image.height()), False

    def paintEvent(self, _):
        c, p = couleurs(), QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        police = QFont(self.font())
        police.setPointSizeF(self.font().pointSizeF() + 5)
        police.setWeight(QFont.Weight.DemiBold)
        bulle, cadre, a_cote = self._disposer(police)
        if self.texte:
            forme = QPainterPath()
            forme.addRoundedRect(bulle, 18, 18)
            if self.image is not None:
                if a_cote:
                    x, y = bulle.left(), bulle.center().y()
                    points = (x + 1, y - 9), (x - 13, y + 5), (x + 1, y + 9)
                else:
                    x, y = bulle.center().x(), bulle.bottom()
                    points = (x - 4, y - 1), (x + 2, y + 14), (x + 20, y - 1)
                forme = forme.united(self._pointe(points))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(c["haut"]))
            p.drawPath(forme)
            p.setPen(QColor(c["texte"]))
            p.setFont(police)
            p.drawText(bulle.adjusted(20, 0, -20, 0), int(HABILLAGE), self.texte)
        if isinstance(self.image, QSvgRenderer):
            self.image.render(p, cadre)
        elif self.image is not None:
            p.drawImage(cadre, self.image, QRectF(self.image.rect()))

    @staticmethod
    def _pointe(points):
        queue = QPainterPath(QPointF(*points[0]))
        for point in points[1:]:
            queue.lineTo(QPointF(*point))
        queue.closeSubpath()
        return queue


class DialogueAccueil(Dialogue):
    """Choix de l'image et de la phrase, avec un aperçu."""

    def __init__(self, parent, visible, image, texte):
        super().__init__(parent, "Page d'attente", "Page affichée quand rien n'est ouvert")
        self.image = image  # chemin, vide pour la poire
        self.apercu = Accueil(modifiable=False)
        self.apercu.setFixedHeight(280)
        self.corps.addWidget(self.apercu)
        self.phrase = self.champ("Phrase de la bulle, vide pour aucune", texte)
        self.phrase.setMaxLength(TEXTE_MAX)
        rang = QHBoxLayout()
        choisir = Bouton("Choisir une image…", "dossier", genre="secondaire")
        choisir.clicked.connect(self._choisir)
        self.origine = Bouton("Remettre la poire")
        self.origine.clicked.connect(self._remettre)
        rang.addWidget(choisir)
        rang.addWidget(self.origine)
        rang.addStretch(1)
        self.corps.addLayout(rang)
        self.montrer = QCheckBox("Afficher l'image et la phrase")
        self.montrer.setChecked(visible)
        self.corps.addWidget(self.montrer)
        self.erreur = etiquette("", "eleve", True)
        self.erreur.hide()
        self.corps.addWidget(self.erreur)
        self.boutons("Annuler", "Enregistrer")
        self.phrase.textChanged.connect(self._actualiser)
        self.montrer.toggled.connect(self._actualiser)
        self._actualiser()

    def _actualiser(self, *_):
        if self.montrer.isChecked():
            self.apercu.regler(self.image, self.phrase.text())
        else:
            self.apercu.regler(None, "")

    def _choisir(self):
        chemin, _ = QFileDialog.getOpenFileName(
            self, "Choisir une image", "", "Images (*.png *.jpg *.jpeg *.gif *.webp *.bmp *.svg)")
        if chemin:
            self.prendre(chemin)

    def prendre(self, chemin):
        try:
            lire_image(chemin)
        except ImageIllisible:
            self._signaler("Vigie ne sait pas lire cette image.")
            return
        self.image = chemin
        self._signaler("")
        self.montrer.setChecked(True)
        self._actualiser()

    def _signaler(self, texte):
        self.erreur.setText(texte)
        self.erreur.setVisible(bool(texte))
        self.ajuster()

    def _remettre(self):
        self.image = ""
        self.phrase.setText(TEXTE)
        self._signaler("")
        self.montrer.setChecked(True)
        self._actualiser()

    def accept(self):
        """N'est acceptée qu'une fois l'image copiée ; `nom` est alors celui du fichier."""
        try:
            self.nom = garder_image(self.image) if self.image else ""
        except (ImageIllisible, OSError) as e:
            self._signaler(f"L'image n'a pas pu être gardée : {e}." if str(e)
                           else "Vigie ne sait plus lire cette image.")
            return
        super().accept()


def chemin_image(nom):
    """Chemin de l'image gardée ; `nom` vient des réglages, vide pour la poire."""
    return str(dossier() / Path(nom).name) if nom else ""


def personnaliser(parent, reglages):
    """Vrai si l'opérateur a enregistré un changement."""
    boite = DialogueAccueil(parent, reglages.accueil, chemin_image(reglages.accueil_image),
                            reglages.accueil_texte)
    if boite.exec() != QDialog.DialogCode.Accepted:
        return False
    reglages.accueil = boite.montrer.isChecked()
    reglages.accueil_image = boite.nom
    reglages.accueil_texte = boite.phrase.text().strip()
    reglages.enregistrer()
    return True
