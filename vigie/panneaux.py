"""Panneaux déplaçables autour du diff : déplacer, détacher, empiler, masquer."""

from PySide6.QtCore import QByteArray, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QDockWidget, QFrame, QHBoxLayout, QMainWindow, QScrollArea, QStackedWidget, QTabWidget,
    QVBoxLayout, QWidget,
)

from .composants import Bouton, etiquette

FORMAT = 1  # à augmenter si les panneaux changent : l'ancienne disposition est alors ignorée
Zone = Qt.DockWidgetArea


class Fiche(QStackedWidget):
    """Contenu d'un panneau, ou une phrase tant qu'il n'a rien à montrer."""

    def __init__(self, invite, largeur):
        super().__init__(objectName="transparent")
        self.setMinimumWidth(largeur)  # en dessous, le contenu serait coupé
        self.invite = invite
        self.vide = etiquette(invite, "discret", True)
        self.vide.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.vide.setMargin(16)
        self.addWidget(self.vide)
        defilement = QScrollArea()
        defilement.setWidgetResizable(True)
        defilement.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        defilement.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        corps = QWidget(objectName="transparent")
        exterieur = QVBoxLayout(corps)
        exterieur.setContentsMargins(16, 4, 14, 14)
        self.corps = QVBoxLayout()
        self.corps.setSpacing(7)
        exterieur.addLayout(self.corps)
        exterieur.addStretch(1)
        defilement.setWidget(corps)
        self.addWidget(defilement)

    def montrer(self, visible, invite=None):
        self.vide.setText(invite or self.invite)
        self.setCurrentIndex(1 if visible else 0)


class _Titre(QFrame):
    """Barre par laquelle le panneau se saisit. Un double-clic le détache.

    Faute de place, les `repliables` disparaissent, le dernier d'abord.
    """

    def __init__(self, panneau, contenu, repliables):
        super().__init__(objectName="titre_panneau")
        self.repliables = repliables
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        h = QHBoxLayout(self)
        h.setContentsMargins(16, 6, 6, 4)
        h.setSpacing(4)
        for w in contenu:
            h.addWidget(w)
        h.addStretch(1)
        self.detacher = Bouton("", "detacher")
        self.detacher.clicked.connect(lambda: panneau.setFloating(not panneau.isFloating()))
        fermer = Bouton("", "fermer", description=f"Masquer « {panneau.windowTitle()} »")
        fermer.clicked.connect(panneau.close)
        for b in (self.detacher, fermer):
            b.setFixedSize(26, 26)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            h.addWidget(b)
        for b in self.findChildren(Bouton):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
        panneau.topLevelChanged.connect(self._accorder)
        self._accorder(False)

    def minimumSizeHint(self):
        taille = super().minimumSizeHint()
        visibles = [w for w in self.repliables if not w.isHidden()]
        ecart = self.layout().spacing()
        return taille - QSize(sum(w.minimumSizeHint().width() + ecart for w in visibles), 0)

    def resizeEvent(self, evenement):
        super().resizeEvent(evenement)
        reste = self.width() - self.minimumSizeHint().width()
        for w in self.repliables:
            reste -= w.minimumSizeHint().width() + self.layout().spacing()
            w.setVisible(reste >= 0)

    def _accorder(self, detache):
        self.detacher.changer(icone="rattacher" if detache else "detacher")
        texte = "Remettre dans la fenêtre" if detache else "Détacher dans sa propre fenêtre"
        self.detacher.setToolTip(texte)
        self.detacher.setAccessibleName(texte)


class Panneau(QDockWidget):
    def __init__(self, nom, titre, contenu, parent, entete=(), repliables=()):
        """`entete` : ce qui remplace le titre dans la barre du panneau."""
        super().__init__(titre, parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)  # coins arrondis
        self.setObjectName(nom)  # clé de la disposition enregistrée
        cadre = QFrame(objectName="corps_panneau")
        v = QVBoxLayout(cadre)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(contenu)
        self.setWidget(cadre)
        self.nom_affiche = None if entete else etiquette(titre, "fort")
        self.setTitleBarWidget(_Titre(self, entete or [self.nom_affiche], repliables))
        self.topLevelChanged.connect(self._border)

    def _border(self, detache):
        """Un filet entoure le panneau détaché, qui n'a pas de cadre de fenêtre."""
        for w in (self.widget(), self.titleBarWidget()):
            w.setProperty("detache", detache)
            w.style().unpolish(w)
            w.style().polish(w)


class Atelier(QMainWindow):
    """Le diff au centre, les panneaux autour."""

    change = Signal()  # un panneau a été montré, masqué, déplacé ou détaché

    def __init__(self, centre):
        super().__init__(objectName="atelier")
        self.setWindowFlags(Qt.WindowType.Widget)
        self.setDockOptions(QMainWindow.DockOption.AllowNestedDocks
                            | QMainWindow.DockOption.AllowTabbedDocks
                            | QMainWindow.DockOption.AnimatedDocks)
        self.setTabPosition(Zone.AllDockWidgetAreas, QTabWidget.TabPosition.North)
        # Les colonnes vont jusqu'en bas : la console reste sous le diff.
        for coin, zone in ((Qt.Corner.BottomLeftCorner, Zone.LeftDockWidgetArea),
                           (Qt.Corner.BottomRightCorner, Zone.RightDockWidgetArea)):
            self.setCorner(coin, zone)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.setCentralWidget(centre)
        self.panneaux = {}
        self.change.connect(lambda: QTimer.singleShot(0, self._nommer))

    def ajouter(self, nom, titre, contenu, entete=(), repliables=()):
        p = self.panneaux[nom] = Panneau(nom, titre, contenu, self, entete, repliables)
        p.toggleViewAction().toggled.connect(lambda _: self.change.emit())
        p.topLevelChanged.connect(lambda _: self.change.emit())
        p.dockLocationChanged.connect(lambda _: self.change.emit())
        return p

    def _nommer(self):
        """Un panneau empilé a déjà son nom sur l'onglet."""
        for p in self.panneaux.values():
            if p.nom_affiche:
                empile = any(not x.isHidden() for x in self.tabifiedDockWidgets(p))
                p.nom_affiche.setVisible(p.isFloating() or not empile)

    def origine(self, console=True):
        """Disposition de départ."""
        p = self.panneaux
        for x in p.values():
            x.setFloating(False)
            self.removeDockWidget(x)
        self.addDockWidget(Zone.LeftDockWidgetArea, p["liste"])
        self.addDockWidget(Zone.BottomDockWidgetArea, p["console"])
        self.addDockWidget(Zone.LeftDockWidgetArea, p["actes"])
        for nom in ("score", "retour", "compte"):
            self.addDockWidget(Zone.RightDockWidgetArea, p[nom])
        for nom in ("contributions", "versions"):
            self.addDockWidget(Zone.RightDockWidgetArea, p[nom])
            self.tabifyDockWidget(p["compte"], p[nom])
        for nom, x in p.items():
            # « Agir » répète la barre du haut : il ne s'ouvre qu'à la demande.
            x.setVisible(nom != "retour" and (nom != "console" or console))
        p["compte"].raise_()
        self.resizeDocks([p["liste"], p["score"]], [320, 330], Qt.Orientation.Horizontal)
        self.resizeDocks([p["score"], p["compte"]], [200, 512],
                         Qt.Orientation.Vertical)
        self.resizeDocks([p["liste"], p["actes"]], [500, 212], Qt.Orientation.Vertical)
        self.resizeDocks([p["console"]], [170], Qt.Orientation.Vertical)
        self.change.emit()

    def etat(self):
        return bytes(self.saveState(FORMAT).toBase64()).decode()

    def restaurer(self, etat):
        """Faux si l'état est vide, abîmé ou d'une autre version."""
        donnees = QByteArray.fromBase64(etat.encode("ascii", "ignore"))
        if not etat or not self.restoreState(donnees, FORMAT):
            return False
        for nom, p in self.panneaux.items():
            # Panneau apparu depuis l'enregistrement : Qt ne saurait pas où le mettre.
            if nom.encode("utf-16-be") not in bytes(donnees):
                self.addDockWidget(Zone.LeftDockWidgetArea, p)
                p.show()
                self.resizeDocks([self.panneaux["liste"], p], [500, 212], Qt.Orientation.Vertical)
        return True
