"""Fenêtre du mode administrateur : genres à gauche, demandes au milieu, détail à droite."""

from datetime import datetime, timedelta

from PySide6.QtCore import QByteArray, QItemSelectionModel, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QButtonGroup, QHBoxLayout, QLineEdit, QListView, QMainWindow, QMenu,
    QSizePolicy, QSplitter, QVBoxLayout, QWidget,
)

from .. import VERSION
from ..api import LimiteAtteinte
from ..composants import Bouton, Icone, Puce, Segments, cadre, etiquette
from ..icones import dessiner
from ..liste import il_y_a
from ..systeme import touche
from ..taches import Executeur
from ..theme import accorder, couleurs, feuille
from .demandes import A_TRAITER, ATTENTE, GENRES
from .detail import Detail
from .liste import DessinLigne, ModeleListe
from .source import charger, contexte

ACTUALISATION = 120_000  # millisecondes
CLOSES, TOUTES, MASQUEES = "closes", "toutes", "masquees"
VUES = [("À traiter", A_TRAITER), ("En examen", ATTENTE), ("Closes", CLOSES), ("Toutes", TOUTES),
        ("Masquées", MASQUEES)]


class LigneGenre(QAbstractButton):
    """Un genre de demandes et le nombre de celles que la vue montre."""

    def __init__(self, texte, icone, teinte="texte"):
        super().__init__()
        self.icone, self.teinte, self.nombre = icone, teinte, 0
        self.setText(texte)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def compter(self, nombre):
        self.nombre = nombre
        self.setAccessibleName(f"{self.text()} : {nombre}")
        self.update()

    def sizeHint(self):
        return QSize(230, 38)

    def paintEvent(self, _):
        c, p = couleurs(), QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        zone = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self.isChecked() or self.underMouse():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(c["choisi" if self.isChecked() else "survol"]))
            p.drawRoundedRect(zone, 9, 9)
        if self.hasFocus():
            p.setPen(QColor(c["focus"]))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(zone, 9, 9)
        eteint = not self.nombre
        dessiner(p, self.icone, QRectF(11, (self.height() - 18) / 2, 18, 18),
                 c["discret" if eteint else self.teinte], 1.9)
        police = QFont(self.font())
        police.setWeight(QFont.Weight.DemiBold if self.isChecked() else QFont.Weight.Medium)
        p.setFont(police)
        p.setPen(QColor(c["discret" if eteint else "texte"]))
        droite = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight
        p.drawText(zone.adjusted(38, 0, -36, 0), Qt.AlignmentFlag.AlignVCenter, self.text())
        p.drawText(zone.adjusted(0, 0, -12, 0), droite, str(self.nombre))


class FenetreAdmins(QMainWindow):
    def __init__(self, client, reglages):
        super().__init__()
        self.client, self.reglages = client, reglages
        self.executeur = Executeur(self)
        self.demandes = []
        self.genre, self.vue = None, A_TRAITER  # genre None : tous
        self.choisie = None  # clé de la demande affichée
        self.contextes = {}  # clé -> (texte lu, Contexte)
        self.attendus = set()  # clés dont le contexte est en cours de lecture
        self.reconnecter = False  # fermée pour revenir à la connexion
        self.lecture, self.lue_le, self.erreur = False, None, ""
        self.setWindowTitle(f"Vigie {VERSION} : demandes à traiter (bêta)")
        self.setMinimumSize(1020, 600)
        self.resize(1360, 820)
        if reglages.fenetre_admins:
            self.restoreGeometry(QByteArray.fromBase64(reglages.fenetre_admins.encode()))
        self._construire()
        self._raccourcis()
        self._habiller()
        QApplication.styleHints().colorSchemeChanged.connect(self._habiller)
        self._minuterie = QTimer(self, interval=ACTUALISATION)
        self._minuterie.timeout.connect(self.actualiser)
        self._horloge = QTimer(self, interval=15_000)
        self._horloge.timeout.connect(self._dire_etat)

    def demarrer(self):
        self._minuterie.start()
        self._horloge.start()
        self.liste.setFocus()
        self.actualiser()

    # Construction

    def _construire(self):
        centre = QWidget()
        self.setCentralWidget(centre)
        d = QVBoxLayout(centre)
        d.setContentsMargins(12, 10, 12, 12)
        d.setSpacing(10)

        haut = QHBoxLayout()
        haut.setSpacing(8)
        haut.addWidget(Icone("phare", 26))
        haut.addWidget(etiquette("Demandes à traiter", "marque"))
        beta = Puce("Bêta", "info")
        beta.setToolTip("Ce mode est en cours de mise au point : il peut encore se tromper ou changer.")
        haut.addWidget(beta)
        self.etat = etiquette("", "discret")
        haut.addSpacing(8)
        haut.addWidget(self.etat, 1)
        self.bouton_actualiser = Bouton("Actualiser", "recharger", "F5", "secondaire")
        self.bouton_actualiser.clicked.connect(self.actualiser)
        haut.addWidget(self.bouton_actualiser)
        self.bouton_theme = Bouton("", "lune", description="Changer de thème")
        self.bouton_theme.clicked.connect(self._changer_theme)
        haut.addWidget(self.bouton_theme)
        self.compte = Bouton("", "compte", description="Changer de compte ou de mode")
        self.compte.clicked.connect(self._changer_compte)
        haut.addWidget(self.compte)
        d.addLayout(haut)

        corps = QHBoxLayout()
        corps.setSpacing(8)
        gauche, g = cadre("panneau", (10, 12, 10, 12), 2)
        gauche.setFixedWidth(268)
        self.groupe = QButtonGroup(self)
        self.lignes = {}
        for cle, nom, icone, teinte in [(None, "Toutes les demandes", "liste", "texte"),
                                        *((x.cle, x.nom, x.icone, x.teinte) for x in GENRES)]:
            ligne = LigneGenre(nom, icone, teinte)
            ligne.setChecked(cle is None)
            ligne.clicked.connect(lambda _=False, cle=cle: self._choisir_genre(cle))
            self.groupe.addButton(ligne)
            self.lignes[cle] = ligne
            g.addWidget(ligne)
        g.addStretch(1)
        g.addWidget(etiquette("Lecture seule : ce mode ne publie rien.", "petit", True))
        corps.addWidget(gauche)

        partage = QSplitter(Qt.Orientation.Horizontal)
        partage.setHandleWidth(8)
        partage.setChildrenCollapsible(False)
        milieu, m = cadre("panneau", (12, 12, 6, 8), 10)
        milieu.setMinimumWidth(390)
        filtres = QVBoxLayout()
        filtres.setContentsMargins(0, 0, 6, 0)
        filtres.setSpacing(8)
        self.recherche = QLineEdit()
        self.recherche.setPlaceholderText(f"Chercher une page ou un compte ({touche('Ctrl+F')})")
        self.recherche.setAccessibleName("Chercher une page ou un compte")
        self.recherche.setClearButtonEnabled(True)
        self.recherche.textChanged.connect(self._filtrer)
        filtres.addWidget(self.recherche)
        self.segments = Segments(VUES, self.vue, self._choisir_vue)
        filtres.addWidget(self.segments)
        rang = QHBoxLayout()
        self.compte_rendu = etiquette("", "petit")
        rang.addWidget(self.compte_rendu, 1)
        self.tri = Bouton("", "retour")
        self.tri.clicked.connect(self._changer_tri)
        rang.addWidget(self.tri)
        filtres.addLayout(rang)
        m.addLayout(filtres)
        self.modele = ModeleListe(self)
        self.liste = QListView()
        self.liste.setModel(self.modele)
        self.liste.setItemDelegate(DessinLigne(self.liste))
        self.liste.setMouseTracking(True)
        self.liste.setUniformItemSizes(True)
        self.liste.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.liste.setAccessibleName("Demandes")
        self.liste.selectionModel().currentChanged.connect(self._choisir)
        self.liste.doubleClicked.connect(lambda _: self.detail.ouvrir_demande())
        self.liste.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.liste.customContextMenuRequested.connect(self._menu)
        m.addWidget(self.liste, 1)
        self.vide = etiquette("", "discret", True)
        self.vide.setAlignment(Qt.AlignmentFlag.AlignCenter)
        m.addWidget(self.vide, 1)
        partage.addWidget(milieu)
        self.detail = Detail()
        self.detail.setMinimumWidth(320)
        self.detail.reessayer.connect(self._lire_contexte)
        self.detail.masquer.connect(self._basculer_masque)
        partage.addWidget(self.detail)
        partage.setSizes([430, 640])
        partage.setStretchFactor(1, 1)
        corps.addWidget(partage, 1)
        d.addLayout(corps, 1)

    def _raccourcis(self):
        for sequence, action in (("F5", self.actualiser), ("Ctrl+R", self.actualiser),
                                 ("Ctrl+F", self._chercher)):
            QShortcut(QKeySequence(sequence), self, action)
        for cle in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            QShortcut(QKeySequence(cle), self.liste, lambda: self.detail.ouvrir_demande(),
                      context=Qt.ShortcutContext.WidgetShortcut)
        QShortcut(QKeySequence("M"), self.liste, self._basculer_masque,
                  context=Qt.ShortcutContext.WidgetShortcut)

    def _habiller(self, *_):
        c = accorder(**self.reglages.apparence())
        self.setStyleSheet(feuille(c))
        self.bouton_theme.changer(icone="soleil" if c["sombre"] else "lune")
        self.tri.changer("Plus récentes d'abord" if self.reglages.demandes_recentes
                         else "Plus anciennes d'abord", "historique")
        self.compte.changer(self.client.utilisateur)
        self.detail.repeindre()

    # Lecture

    def actualiser(self):
        if self.lecture:
            return
        self.lecture = True
        self.bouton_actualiser.setEnabled(False)
        self._dire_etat()
        client = self.client
        self.executeur.lancer(lambda: charger(client), self._recevoir, self._echouer)

    def _finir_lecture(self, erreur=""):
        self.lecture, self.erreur = False, erreur
        self.bouton_actualiser.setEnabled(True)
        self._dire_etat()

    def _recevoir(self, resultat):
        self.demandes, absentes = resultat
        self.lue_le = datetime.now().astimezone()
        cles = {d.cle for d in self.demandes}
        self.contextes = {k: v for k, v in self.contextes.items() if k in cles}
        if not absentes:  # celles qui ont quitté leur page n'ont plus à être retenues
            presentes = {d.empreinte for d in self.demandes}
            self.reglages.demandes_masquees = [
                x for x in self.reglages.demandes_masquees if x in presentes]
        self._finir_lecture(f"Pages illisibles : {', '.join(absentes)}" if absentes else "")
        self._filtrer()

    def _echouer(self, erreur):
        self._finir_lecture(str(erreur))
        self._filtrer()
        if isinstance(erreur, LimiteAtteinte):
            QTimer.singleShot(int(erreur.attente * 1000) + 500, self, self.actualiser)

    def _dire_etat(self):
        if self.lecture:
            texte = "Lecture des demandes…"
        elif self.erreur:
            texte = self.erreur
        elif self.lue_le:
            recente = datetime.now().astimezone() - self.lue_le < timedelta(minutes=1)
            texte = "Actualisé à l'instant" if recente else f"Actualisé il y a {il_y_a(self.lue_le)}"
        else:
            texte = ""
        nom = "eleve" if self.erreur and not self.lecture else "discret"
        if self.etat.objectName() != nom:
            self.etat.setObjectName(nom)
            self.etat.style().polish(self.etat)
        self.etat.setText(texte)

    # Filtres

    def _dans_la_vue(self, d):
        if self._masquee(d) or self.vue == MASQUEES:
            return self._masquee(d) and self.vue == MASQUEES
        return (self.vue == TOUTES or d.etat == self.vue or (self.vue == CLOSES and d.close))

    def _filtrer(self):
        mots = self.recherche.text().casefold().split()
        vues = [d for d in self.demandes if self._dans_la_vue(d)
                and all(m in f"{d.titre} {d.cible} {d.auteur}".casefold() for m in mots)]
        for cle, ligne in self.lignes.items():
            ligne.compter(sum(cle in (None, d.genre.cle) for d in vues))
        montrees = [d for d in vues if self.genre in (None, d.genre.cle)]
        # Une demande sans date reste en fin de liste, dans les deux sens.
        datees = sorted((d for d in montrees if d.date), key=lambda d: d.date,
                        reverse=self.reglages.demandes_recentes)
        montrees = datees + [d for d in montrees if not d.date]
        n = len(montrees)
        self.compte_rendu.setText(f"{n} demande{'s' if n > 1 else ''}")
        self.liste.setVisible(bool(n))
        self.vide.setVisible(not n)
        self.vide.setText("" if not self.demandes and not self.lue_le
                          else "Aucune demande ne correspond." if mots
                          else "Aucune demande masquée." if self.vue == MASQUEES
                          else "Rien ici pour le moment.")
        self._remplir(montrees)

    def _remplir(self, demandes):
        """Refait la liste sans perdre la demande affichée, même si elle vient d'en sortir."""
        position = self.liste.verticalScrollBar().value()
        choix = self.liste.selectionModel()
        choix.blockSignals(True)
        self.modele.remplir(demandes)
        rang = self.modele.rang(self.choisie) if self.choisie else -1
        if rang >= 0:
            choix.setCurrentIndex(self.modele.index(rang),
                                  QItemSelectionModel.SelectionFlag.ClearAndSelect)
        choix.blockSignals(False)
        self.liste.verticalScrollBar().setValue(position)
        self.liste.viewport().update()
        if self.choisie:
            self._montrer()

    def _choisir_genre(self, cle):
        self.genre = cle
        self._filtrer()

    def _choisir_vue(self, vue):
        self.vue = vue
        self._filtrer()

    def _changer_tri(self):
        self.reglages.demandes_recentes = not self.reglages.demandes_recentes
        self._habiller()
        self._filtrer()

    def _chercher(self):
        self.recherche.setFocus()
        self.recherche.selectAll()

    # Détail

    def _choisir(self, index, _=None):
        d = index.data(ModeleListe.ROLE) if index.isValid() else None
        self.choisie = d.cle if d else None
        self._montrer()

    def _montrer(self):
        d = next((d for d in self.demandes if d.cle == self.choisie), None)
        if d is None:  # retirée de sa page depuis la dernière lecture
            self.choisie = None
            self.detail.montrer(None)
            return
        texte, contexte_lu = self.contextes.get(d.cle, (None, None))
        self.detail.montrer(d, contexte_lu, masquee=self._masquee(d))
        if texte != d.texte:
            self._lire_contexte()

    def _lire_contexte(self):
        d, client = self.detail.demande, self.client
        if d is None or d.cle in self.attendus:
            return
        self.attendus.add(d.cle)

        def recevoir(resultat):
            self.attendus.discard(d.cle)
            self.contextes[d.cle] = (d.texte, resultat)
            self._montrer_si(d, resultat)

        def echouer(erreur):
            self.attendus.discard(d.cle)
            self._montrer_si(d, None, str(erreur))

        self.executeur.lancer(lambda: contexte(client, d), recevoir, echouer, priorite=2)

    def _montrer_si(self, d, resultat, erreur=""):
        """Affiche ce qui vient d'être lu, si la demande est toujours choisie."""
        if self.choisie == d.cle:
            actuelle = next((x for x in self.demandes if x.cle == d.cle), d)
            self.detail.montrer(actuelle, resultat, erreur, self._masquee(actuelle))

    # Demandes masquées

    def _masquee(self, d):
        return d.empreinte in self.reglages.demandes_masquees

    def _basculer_masque(self):
        """Masque la demande affichée, ou la réaffiche, puis passe à la suivante de la liste."""
        d = self.detail.demande
        if d is None:
            return
        rang, masquees = self.modele.rang(d.cle), self.reglages.demandes_masquees
        if self._masquee(d):
            masquees.remove(d.empreinte)
        else:
            masquees.append(d.empreinte)
        self.reglages.enregistrer()
        if rang >= 0:
            self.choisie = None
        self._filtrer()
        if rang >= 0:
            reste = self.modele.rowCount()
            if reste:
                self.liste.setCurrentIndex(self.modele.index(min(rang, reste - 1)))
            else:
                self._montrer()

    def _menu(self, point):
        if not self.liste.indexAt(point).isValid() or self.detail.demande is None:
            return
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        menu.addAction("Voir la demande", self.detail.ouvrir_demande)
        menu.addAction("Réafficher cette demande" if self._masquee(self.detail.demande)
                       else "Masquer cette demande", self._basculer_masque)
        menu.popup(self.liste.viewport().mapToGlobal(point))

    # Réglages

    def _changer_theme(self):
        self.reglages.basculer_style(couleurs()["sombre"])
        self.reglages.enregistrer()
        self._habiller()

    def _changer_compte(self):
        """Revient à l'écran de connexion, qui propose aussi l'autre mode."""
        self.reconnecter = True
        self.close()

    def closeEvent(self, evenement):
        QApplication.styleHints().colorSchemeChanged.disconnect(self._habiller)
        self._minuterie.stop()
        self._horloge.stop()
        self.executeur.arreter()
        self.reglages.fenetre_admins = bytes(self.saveGeometry().toBase64()).decode()
        self.reglages.enregistrer()
        super().closeEvent(evenement)
