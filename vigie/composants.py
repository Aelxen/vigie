"""Éléments d'interface dessinés par Vigie."""

from html import escape

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen, Qt as QtTexte
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QButtonGroup, QCheckBox, QComboBox, QFrame, QHBoxLayout,
    QLabel, QLayout, QLineEdit, QSizePolicy, QTabBar, QVBoxLayout, QWidget,
)

from .icones import dessiner
from .raccourcis import avec, nom as nom_touche
from .theme import couleurs


def etiquette(texte="", nom=None, retour_ligne=False):
    label = QLabel(texte)
    label.setTextFormat(Qt.TextFormat.PlainText)
    if nom:
        label.setObjectName(nom)
    label.setWordWrap(retour_ligne)
    return label


def bulle(texte):
    """Infobulle dont le texte vient d'ailleurs : Qt lirait comme du HTML ce qui y ressemble."""
    if not QtTexte.mightBeRichText(texte):
        return texte
    return f"<p>{escape(texte).replace(chr(10), '<br>')}</p>"


def cadre(nom, marges=(14, 12, 14, 12), espace=6, horizontal=False):
    """Cadre stylé par son nom, avec sa disposition."""
    c = QFrame(objectName=nom)
    d = QHBoxLayout(c) if horizontal else QVBoxLayout(c)
    d.setContentsMargins(*marges)
    d.setSpacing(espace)
    return c, d


def _police(base, delta=0.0, graisse=None):
    f = QFont(base)
    f.setPointSizeF(max(7.0, f.pointSizeF() + delta))
    if graisse:
        f.setWeight(graisse)
    return f


class Bouton(QAbstractButton):
    """Bouton à icône, texte et touche. Genres : plein, secondaire, info, inverse ou nu."""

    def __init__(self, texte="", icone=None, touche="", genre="nu", description="", teinte=None):
        super().__init__()
        self.icone, self.genre = icone, genre
        self.cle_touche = touche  # touche d'origine, qui désigne l'action
        self.teinte = teinte  # couleur du thème pour l'icône, sinon celle du texte
        self.repliable = False  # texte et touche, ou icône seule si la place manque
        self.compact = False
        self.libelle, self.empile = "", False  # nom court, sous l'icône si `empile`
        self.setText(texte)
        self.setAccessibleName(description or texte)
        if description:
            self.setToolTip(description)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        # Sans cela, Espace activerait le dernier bouton cliqué.
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)

    @property
    def touche(self):
        """Touche à montrer, qui suit les choix de l'opérateur."""
        return nom_touche(self.cle_touche) if self.cle_touche else ""

    def changer(self, texte=None, icone=None):
        if texte is not None:
            self.setText(texte)
        if icone is not None:
            self.icone = icone
        self.updateGeometry()
        self.update()

    def nommer(self, libelle):
        if libelle != self.libelle:
            self.libelle = libelle
            self.updateGeometry()
            self.update()

    def empiler(self, empile):
        if empile != self.empile:
            self.empile = empile
            self.updateGeometry()
            self.update()

    def _police_libelle(self):
        self.ensurePolished()
        return _police(self.font(), -2, QFont.Weight.Medium)

    def largeur_empilee(self):
        f = QFontMetricsF(self._police_libelle())
        return max(40, int(f.horizontalAdvance(self.libelle or self.text())) + 11)

    def compacter(self, compact):
        if compact != self.compact:
            self.compact = compact
            self.updateGeometry()
            self.update()

    def _polices(self):
        self.ensurePolished()
        texte = _police(self.font(), 0, QFont.Weight.DemiBold)
        return texte, _police(self.font(), -1.5, QFont.Weight.DemiBold)

    def _largeurs(self):
        if self.compact:
            return 18, 0, 0
        texte, touche = self._polices()
        lt = QFontMetricsF(texte).horizontalAdvance(self.text()) + 1 if self.text() else 0
        lk = max(20, QFontMetricsF(touche).horizontalAdvance(self.touche) + 12) if self.touche else 0
        return (18 if self.icone and not self.repliable else 0), lt, lk

    def sizeHint(self):
        if self.empile:
            return QSize(self.largeur_empilee(), 50)
        parts = [x for x in self._largeurs() if x]
        if len(parts) == 1 and self.icone:
            return QSize(36, 36)
        return QSize(int(sum(parts) + 8 * (len(parts) - 1) + 24), 36)

    minimumSizeHint = sizeHint

    def paintEvent(self, _):
        c, p = couleurs(), QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        actif = self.isEnabled()
        survol = actif and self.underMouse()
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        fond, encre = None, c["texte"] if actif else c["discret"]
        if not actif and (self.empile or not self.text()):  # une icône seule doit paraître éteinte
            p.setOpacity(0.45)
        if self.genre == "plein" and not actif:
            fond = c["haut"]
        elif self.genre == "plein":
            fond, encre = c["primaire"], c["sur_primaire"]
        elif self.genre == "inverse":  # sur le fond contrasté d'une annonce
            fond, encre = c["bulle_survol"] if survol else None, c["sur_bulle"]
        elif self.genre == "info":  # nouveauté à voir, sans l'éclat du bouton principal
            fond, encre = c["info_fond"], c["info"]
        elif self.genre == "secondaire":
            fond = c["trait"] if survol else c["haut"]
        elif survol or self.isChecked():
            fond = c["haut"]
        if fond:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(fond))
            p.setOpacity(0.86 if self.genre in ("plein", "info") and survol else 1)
            p.drawRoundedRect(r, 9, 9)
            p.setOpacity(1)
        if self.hasFocus():
            p.setPen(QPen(QColor(c["focus"]), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r, 9, 9)

        if self.empile:
            couleur = c[self.teinte] if self.teinte and actif else encre
            dessiner(p, self.icone, QRectF((self.width() - 20) / 2, 7, 20, 20), couleur, 2)
            p.setFont(self._police_libelle())
            p.setPen(QColor(encre))
            p.drawText(QRectF(0, 29, self.width(), 16), Qt.AlignmentFlag.AlignCenter,
                       self.libelle or self.text())
            return
        li, lt, lk = self._largeurs()
        parts = [x for x in (li, lt, lk) if x]
        x = (self.width() - sum(parts) - 8 * (len(parts) - 1)) / 2
        police, petite = self._polices()
        if li:
            couleur = c[self.teinte] if self.teinte and actif and self.genre != "plein" else encre
            cote = 20 if self.teinte and not lt else 18  # une icône seule et colorée ressort
            dessiner(p, self.icone, QRectF(x - (cote - 18) / 2, (self.height() - cote) / 2, cote, cote),
                     couleur, 2 if self.teinte else 1.7)
            x += li + 8
        if lt:
            p.setFont(police)
            p.setPen(QColor(encre))
            p.drawText(QRectF(x, 0, lt + 2, self.height()), Qt.AlignmentFlag.AlignVCenter, self.text())
            x += lt + 8
        if lk:
            cle = QRectF(x, (self.height() - 20) / 2, lk, 20)
            teinte = QColor(encre)
            teinte.setAlphaF(0.55)
            p.setPen(QPen(teinte, 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(cle, 5, 5)
            teinte.setAlphaF(0.85)
            p.setPen(teinte)
            p.setFont(petite)
            p.drawText(cle, Qt.AlignmentFlag.AlignCenter, self.touche)


class _Segment(QAbstractButton):
    def __init__(self, texte):
        super().__init__()
        self.setText(texte)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def sizeHint(self):
        self.ensurePolished()
        f = _police(self.font(), 0, QFont.Weight.DemiBold)
        return QSize(int(QFontMetricsF(f).horizontalAdvance(self.text())) + 24, 30)

    def paintEvent(self, _):
        c, p = couleurs(), QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.isChecked() or self.hasFocus():
            fond = c["segment"]
            p.setBrush(QColor(fond) if self.isChecked() else Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(c["focus"] if self.hasFocus() else fond), 1.5))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 7, 7)
        p.setFont(_police(self.font(), 0, QFont.Weight.DemiBold))
        p.setPen(QColor(c["texte"] if self.isChecked() else c["discret"]))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.text())


class Segments(QFrame):
    """Choix exclusif entre quelques options visibles."""

    def __init__(self, options, valeur, action):
        super().__init__(objectName="segments")
        d = QHBoxLayout(self)
        d.setContentsMargins(3, 3, 3, 3)
        d.setSpacing(0)
        self._boutons = {}
        groupe = QButtonGroup(self)
        for texte, v in options:
            b = _Segment(texte)
            b.setChecked(v == valeur)
            b.clicked.connect(lambda _=False, v=v: action(v))
            groupe.addButton(b)
            d.addWidget(b, 1)
            self._boutons[v] = b
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    def choisir(self, valeur):
        self._boutons[valeur].setChecked(True)

    def expliquer(self, textes):
        """`textes` : valeur -> infobulle de l'option."""
        for valeur, texte in textes.items():
            self._boutons[valeur].setToolTip(texte)
        return self


class BarreOnglets(QTabBar):
    """« Flux », puis les modifications gardées."""

    choisi = Signal(object)  # Modification, ou None pour le flux
    ferme = Signal(object)

    def __init__(self):
        super().__init__()
        self.setDrawBase(False)
        self.setExpanding(False)
        self.setUsesScrollButtons(True)
        self.setElideMode(Qt.TextElideMode.ElideRight)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # Espace et les flèches restent à Vigie
        self.setAccessibleName("Modifications ouvertes")
        self.contenus = []
        self.currentChanged.connect(self._annoncer)
        self.regler([], None)

    def regler(self, modifications, active):
        rang = next(i for i, m in enumerate([None, *modifications]) if m is active)
        self.blockSignals(True)
        # Pendant un clic, Qt n'admet pas que les onglets soient refaits.
        if [id(m) for m in self.contenus] != [id(m) for m in (None, *modifications)]:
            self._remplir(modifications)
        self.setCurrentIndex(rang)
        self.blockSignals(False)

    def _remplir(self, modifications):
        while self.count():
            self.removeTab(0)
        self.contenus = [None, *modifications]
        for i, m in enumerate(self.contenus):
            # Une esperluette seule soulignerait la lettre suivante.
            self.addTab(m.page.replace("&", "&&") if m else "Flux")
            if m:
                self.setTabToolTip(i, bulle(f"{m.page}, par {m.auteur}"))
                croix = Bouton("", "fermer", description=avec("Fermer l'onglet", "Ctrl+W"))
                croix.setFixedSize(22, 22)
                croix.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                croix.clicked.connect(lambda _=False, m=m: self.ferme.emit(m))
                self.setTabButton(i, QTabBar.ButtonPosition.RightSide, croix)

    def _annoncer(self, i):
        if 0 <= i < len(self.contenus):
            self.choisi.emit(self.contenus[i])

    def minimumSizeHint(self):
        """Pas plus large que les onglets, pour que « + » suive toujours le dernier."""
        return super().minimumSizeHint().boundedTo(self.sizeHint())

    def decaler(self, pas):
        self.setCurrentIndex((self.currentIndex() + pas) % self.count())

    def mouseReleaseEvent(self, evenement):
        i = self.tabAt(evenement.position().toPoint())
        if evenement.button() == Qt.MouseButton.MiddleButton and i > 0:
            self.ferme.emit(self.contenus[i])
            return
        super().mouseReleaseEvent(evenement)


class Jauge(QWidget):
    """Anneau de 0 à 100 avec le score au centre."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(76, 76)
        self.score, self.niveau = 0, "faible"

    def regler(self, score, niveau):
        self.score, self.niveau = score, niveau
        self.setAccessibleName(f"Score de risque : {score} sur 100")
        self.update()

    def paintEvent(self, _):
        c, p = couleurs(), QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(5, 5, -5, -5)
        trait = QPen(QColor(c["haut"]), 7)
        trait.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(trait)
        p.drawEllipse(r)
        if self.score:
            trait.setColor(QColor(c[self.niveau]))
            p.setPen(trait)
            p.drawArc(r, 90 * 16, round(-self.score / 100 * 360 * 16))
        p.setPen(QColor(c["texte"]))
        p.setFont(_police(self.font(), 9, QFont.Weight.Bold))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, str(self.score))


class Saisie(QLineEdit):
    """Motif de révocation. Échap l'efface et rend le clavier à la liste."""

    abandon = Signal()

    def __init__(self):
        super().__init__()
        self.setMaxLength(400)
        self.setAccessibleName("Motif de la révocation")

    def keyPressEvent(self, evenement):
        if evenement.key() == Qt.Key.Key_Escape:
            self.clear()
            self.abandon.emit()
        else:
            super().keyPressEvent(evenement)


class Mesure(QWidget):
    """Libellé, valeur en pourcentage et barre."""

    def __init__(self, libelle, description):
        super().__init__()
        self.libelle, self.valeur, self.absence = libelle, None, ""
        self.setToolTip(description)
        self.setFixedHeight(32)

    def regler(self, valeur, absence="en attente"):
        """`absence` : texte montré quand `valeur` vaut None."""
        self.valeur, self.absence = valeur, absence
        self.setAccessibleName(f"{self.libelle} : {self._texte()}")
        self.update()

    def _texte(self):
        return self.absence if self.valeur is None else f"{round(100 * self.valeur)}\u00a0%"

    def paintEvent(self, _):
        c, p = couleurs(), QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        haut = QRectF(0, 0, self.width(), 20)
        p.setPen(QColor(c["discret"]))
        p.drawText(haut, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.libelle)
        if self.valeur is not None:
            p.setPen(QColor(c["texte"]))
            p.setFont(_police(self.font(), 0, QFont.Weight.DemiBold))
        p.drawText(haut, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, self._texte())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(c["haut"]))
        p.drawRoundedRect(QRectF(0, 25, self.width(), 5), 2.5, 2.5)
        if self.valeur:
            p.setBrush(QColor(c["texte"]))
            p.drawRoundedRect(QRectF(0, 25, max(5, self.width() * self.valeur), 5), 2.5, 2.5)


class Avatar(QWidget):
    """Initiale du compte ; un tiret bas pour un compte temporaire."""

    def __init__(self, taille=40):
        super().__init__()
        self.setFixedSize(taille, taille)
        self.nom = ""

    def regler(self, nom):
        self.nom = nom
        self.update()

    def paintEvent(self, _):
        c, p = couleurs(), QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(c["haut"]))
        p.drawEllipse(QRectF(self.rect()))
        lettre = next((x for x in self.nom if x.isalpha()), "")
        if not lettre:
            m = self.width() * 0.24
            dessiner(p, "compte", QRectF(self.rect()).adjusted(m, m, -m, -m), c["discret"])
            return
        p.setPen(QColor(c["texte"]))
        p.setFont(_police(self.font(), 3, QFont.Weight.DemiBold))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, lettre.upper())


class Puce(QWidget):
    """Petite étiquette arrondie. Tons : neutre, info, eleve, moyen, faible."""

    def __init__(self, texte, ton="neutre", icone=None):
        super().__init__()
        self.icone = icone
        self.reductible = True  # un texte trop long peut être coupé
        self.texte, self.ton = texte, ton
        self.setAccessibleName(texte)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)

    def _fonte(self):
        self.ensurePolished()
        return _police(self.font(), -1, QFont.Weight.DemiBold)

    def sizeHint(self):
        return QSize(int(QFontMetricsF(self._fonte()).horizontalAdvance(self.texte)) + 18
                     + (19 if self.icone else 0), 23)

    def minimumSizeHint(self):
        largeur = self.sizeHint().width()
        return QSize(min(60, largeur) if self.reductible else largeur, 23)

    def paintEvent(self, _):
        c, p = couleurs(), QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        neutre = self.ton == "neutre"
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(c["haut"] if neutre else c[self.ton + "_fond"]))
        p.drawRoundedRect(QRectF(self.rect()), 6, 6)
        p.setPen(QColor(c["discret"] if neutre else c[self.ton]))
        p.setFont(self._fonte())
        zone = QRectF(self.rect())
        if self.icone:
            dessiner(p, self.icone, QRectF(7, 4, 15, 15), c["discret"] if neutre else c[self.ton], 1.9)
            zone.setLeft(19)
        texte = QFontMetricsF(self._fonte()).elidedText(
            self.texte, Qt.TextElideMode.ElideRight, zone.width() - 14
        )
        p.drawText(zone, Qt.AlignmentFlag.AlignCenter, texte)


class Flot(QLayout):
    """Dispose ses éléments en ligne et passe à la ligne au besoin."""

    def __init__(self, espace=6):
        super().__init__()
        self._elements, self._espace = [], espace
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, element):
        self._elements.append(element)

    def count(self):
        return len(self._elements)

    def itemAt(self, i):
        return self._elements[i] if 0 <= i < len(self._elements) else None

    def takeAt(self, i):
        return self._elements.pop(i) if 0 <= i < len(self._elements) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, largeur):
        return self._placer(QRectF(0, 0, largeur, 0), False)

    def setGeometry(self, zone):
        super().setGeometry(zone)
        self._placer(QRectF(zone), True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        taille = QSize()
        for e in self._elements:
            taille = taille.expandedTo(e.minimumSize())
        return taille

    def _placer(self, zone, appliquer):
        x, y, haut = zone.x(), zone.y(), 0
        for e in self._elements:
            t = e.sizeHint()
            largeur = min(t.width(), int(zone.width()))
            if x > zone.x() and x + largeur > zone.right() + 1:
                x, y, haut = zone.x(), y + haut + self._espace, 0
            if appliquer:
                e.setGeometry(QRectF(x, y, largeur, t.height()).toRect())
            x += largeur + self._espace
            haut = max(haut, t.height())
        return int(y + haut - zone.y())


def vider(disposition):
    """Retire tous les éléments d'une disposition, y compris imbriquée."""
    while (e := disposition.takeAt(0)) is not None:
        if e.widget():
            e.widget().hide()
            e.widget().deleteLater()
        elif e.layout():
            vider(e.layout())


class Frise(QWidget):
    """Dernières versions de la page, reliées par un fil vertical."""

    def __init__(self):
        super().__init__()
        self.versions = []

    def regler(self, versions):
        """`versions` : (nom, statut ou None, date, résumé, écart, est la version étudiée)."""
        self.versions = versions
        self.setFixedHeight(sum(map(self._hauteur, versions)))
        self.setAccessibleName("; ".join(
            ", ".join(filter(None, (nom, statut and statut.libelle, quand, resume, ecart)))
            for nom, statut, quand, resume, ecart, _ in versions))
        self.update()

    @staticmethod
    def _hauteur(version):
        return 62 if version[3] else 44

    def paintEvent(self, _):
        c, p = couleurs(), QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        gauche, centre = Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignVCenter
        petite = _police(self.font(), -1)
        mesure = QFontMetricsF(petite)
        largeur = self.width() - 22
        y = 0
        for i, version in enumerate(self.versions):
            nom, statut, quand, resume, ecart, etudiee = version
            hauteur = self._hauteur(version)
            if i + 1 < len(self.versions):
                p.setPen(QPen(QColor(c["trait"]), 2))
                p.drawLine(QPointF(6, y + 18), QPointF(6, y + hauteur + 5))
            p.setPen(QPen(QColor(c["texte"] if etudiee else c["discret"]), 2))
            p.setBrush(QColor(c["texte"] if etudiee else c["panneau"]))
            p.drawEllipse(QPointF(6, y + 12), 4, 4)
            le = mesure.horizontalAdvance(ecart) + 8
            fonte = _police(self.font(), 0, QFont.Weight.DemiBold if etudiee else None)
            p.setFont(fonte)
            p.setPen(QColor(c["texte"]))
            nom = QFontMetricsF(fonte).elidedText(nom, Qt.TextElideMode.ElideRight, largeur - le)
            p.drawText(QRectF(22, y + 2, largeur, 20), gauche | centre, nom)
            p.setFont(petite)
            p.setPen(QColor(c["discret"]))
            p.drawText(QRectF(22, y + 2, largeur, 20), Qt.AlignmentFlag.AlignRight | centre, ecart)
            x = 22.0
            if statut:
                teinte = c[statut.ton] if statut.ton != "neutre" else c["discret"]
                dessiner(p, statut.icone, QRectF(x, y + 22, 14, 14), teinte, 2)
                x += 18
                p.setPen(QColor(teinte))
                p.drawText(QRectF(x, y + 20, largeur, 18), gauche | centre, statut.libelle)
                x += mesure.horizontalAdvance(statut.libelle)
                p.setPen(QColor(c["discret"]))
                quand = f" · {quand}"
            p.drawText(QRectF(x, y + 20, self.width() - x, 18), gauche | centre, quand)
            if resume:
                resume = mesure.elidedText(resume, Qt.TextElideMode.ElideRight, largeur)
                p.drawText(QRectF(22, y + 38, largeur, 18), gauche | centre, resume)
            y += hauteur


class Point(QWidget):
    """Témoin de l'état du flux."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(10, 20)
        self.cle = "discret"

    def regler(self, cle):
        self.cle = cle
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(couleurs()[self.cle]))
        p.drawEllipse(QPointF(5, 10), 4, 4)


class Case(QCheckBox):
    """Case à cocher aux couleurs du thème : celle de Qt perd son contour en sombre."""

    COTE = 18

    def sizeHint(self):
        t = self.fontMetrics().size(0, self.text())
        return QSize(self.COTE + 10 + t.width() + 4, max(self.COTE, t.height()) + 6)

    minimumSizeHint = sizeHint

    def hitButton(self, point):
        return self.rect().contains(point)

    def paintEvent(self, _):
        c, p = couleurs(), QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.5)
        case = QRectF(1, (self.height() - self.COTE) / 2, self.COTE, self.COTE)
        coche = self.isChecked()
        bord = c["focus"] if coche or self.hasFocus() else c["discret"]
        p.setPen(QPen(QColor(bord), 2 if self.hasFocus() else 1.4))
        p.setBrush(QColor(c["focus"] if coche else c["carte"]))
        p.drawRoundedRect(case.adjusted(1, 1, -1, -1), 4, 4)
        if coche:
            dessiner(p, "coche", case.adjusted(2, 2, -2, -2), c["panneau"], 3)
        p.setPen(QColor(c["texte"]))
        p.drawText(QRectF(self.COTE + 10, 0, self.width() - self.COTE - 10, self.height()),
                   Qt.AlignmentFlag.AlignVCenter, self.text())


class Annonce(QFrame):
    """Message posé sur la fenêtre : en bas pour une action, en haut pour une notification.

    Il disparaît seul, sauf sous la souris."""

    DUREE, DUREE_LONGUE, REPRISE = 7000, 15_000, 4000  # millisecondes

    def __init__(self, parent, icone=None, en_haut=False):
        super().__init__(parent, objectName="annonce")
        self.en_haut = en_haut
        d = QHBoxLayout(self)
        d.setContentsMargins(18, 8, 8, 8)
        d.setSpacing(8)
        if icone:
            d.addWidget(Icone(icone, 20, "sur_bulle"))
        self.texte = etiquette("", None, True)
        d.addWidget(self.texte, 1)
        self.bouton = Bouton("", genre="inverse")
        self.bouton.clicked.connect(self._cliquer)
        d.addWidget(self.bouton)
        fermer = Bouton("", "fermer", genre="inverse", description="Fermer")
        fermer.clicked.connect(self.hide)
        d.addWidget(fermer)
        self._action = None
        self._passagere = True
        self._minuterie = QTimer(self, singleShot=True)
        self._minuterie.timeout.connect(self.hide)
        self.hide()

    def montrer(self, texte, bouton="", action=None, durable=False, permanente=False):
        """`durable` : plus long à lire ou plus grave. `permanente` : rien d'autre ne le rappelle."""
        self.texte.setText(texte)
        self.bouton.setVisible(bool(bouton))
        self.bouton.changer(texte=bouton)
        self._action = action
        self.show()
        self.placer()
        self.raise_()
        self._passagere = not permanente
        self._minuterie.stop()
        if self._passagere:
            self._minuterie.start(self.DUREE_LONGUE if durable else self.DUREE)

    def enterEvent(self, evenement):
        self._minuterie.stop()
        super().enterEvent(evenement)

    def leaveEvent(self, evenement):
        if self._passagere:
            self._minuterie.start(self.REPRISE)
        super().leaveEvent(evenement)

    def _cliquer(self):
        self.hide()
        if self._action:
            self._action()

    def placer(self):
        zone = self.parentWidget().rect()
        largeur = min(640, zone.width() - 40)
        self.setFixedWidth(largeur)
        hauteur = self.layout().heightForWidth(largeur)
        self.setFixedHeight(max(52, hauteur))
        self.move((zone.width() - largeur) // 2,
                  12 if self.en_haut else zone.height() - self.height() - 84)


class Icone(QWidget):
    def __init__(self, nom, taille=20, cle="texte"):
        super().__init__()
        self.nom, self.cle = nom, cle
        self.setFixedSize(taille, taille)

    def paintEvent(self, _):
        dessiner(QPainter(self), self.nom, QRectF(self.rect()), couleurs()[self.cle])


class Choix(QComboBox):
    """Liste déroulante. `invite` : première ligne, qui ne vaut pas un choix."""

    def __init__(self, options, invite="", valeur=None):
        super().__init__()
        self.setMaxVisibleItems(14)
        if invite:
            self.addItem(invite, None)
            self.setAccessibleName(invite)
        for texte, donnee in options:
            self.addItem(texte, donnee)
            if valeur is not None and donnee == valeur:
                self.setCurrentIndex(self.count() - 1)

    def showPopup(self):
        super().showPopup()
        # Le cadre de la liste ignore la feuille de style : sinon, deux bandes claires.
        self.view().window().setStyleSheet(
            f".QComboBoxPrivateContainer {{ background: {couleurs()['panneau']}; }}")

    def wheelEvent(self, evenement):
        evenement.ignore()  # la molette changerait le choix sans qu'on le voie

    def paintEvent(self, evenement):
        super().paintEvent(evenement)
        zone = QRectF(self.width() - 30, (self.height() - 18) / 2, 18, 18)
        dessiner(QPainter(self), "chevron", zone, couleurs()["discret"])


class PoigneeFenetre(QObject):
    """L'en-tête de Vigie agit comme une barre de titre : double-clic et glisser.

    Sous Wayland, GNOME laisse Qt dessiner la barre de titre, et des doubles-clics s'y perdent.
    """

    def __init__(self, fenetre, entete, menus):
        super().__init__(fenetre)
        self.fenetre, self.menus = fenetre, menus
        self._appui = None
        for w in (entete, menus):
            w.installEventFilter(self)

    def basculer(self):
        if self.fenetre.isMaximized() or self.fenetre.isFullScreen():
            self.fenetre.showNormal()
        else:
            self.fenetre.showMaximized()

    def eventFilter(self, objet, evenement):
        genre = evenement.type()
        if genre not in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick,
                         QEvent.Type.MouseMove, QEvent.Type.MouseButtonRelease):
            return False
        point = evenement.position().toPoint()
        if objet is self.menus and (self.menus.actionAt(point) or self.menus.activeAction()):
            self._appui = None
            return False
        if genre == QEvent.Type.MouseMove:
            if self._appui is None or (
                    point - self._appui).manhattanLength() < QApplication.startDragDistance():
                return False
            self._appui = None
            self.fenetre.windowHandle().startSystemMove()
            return True
        self._appui = None
        if evenement.button() == Qt.MouseButton.LeftButton:
            if genre == QEvent.Type.MouseButtonDblClick:
                self.basculer()
                return True
            if genre == QEvent.Type.MouseButtonPress:
                self._appui = point
                # Accepté, sinon le mouvement et le second clic n'arriveraient pas ici.
                return objet is not self.menus
        return False
