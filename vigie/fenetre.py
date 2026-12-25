"""Fenêtre principale."""

import re
import time
import urllib.parse
from dataclasses import replace
from datetime import datetime
from html import escape

from PySide6.QtCore import QByteArray, QEvent, QItemSelectionModel, QPoint, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QActionGroup, QDesktopServices, QIcon, QKeySequence, QPainter, QPixmap, QShortcut,
    QTextLength, QTextOption, QTextTable,
)
from PySide6.QtWidgets import (
    QAbstractScrollArea, QApplication, QDialog, QGridLayout, QHBoxLayout, QListView,
    QMainWindow, QMenu, QMenuBar, QSizePolicy, QStackedWidget, QTextBrowser, QVBoxLayout, QWidget, QScrollArea,
)

from . import VERSION, coffre, genres, journal, maj, messages, plantage, source
from .actions import (
    MOTIFS, Demande, Envoi, Motif, Retablissement, envoyer, executer, marquer_relues, message_accueil,
    message_motif, message_prevu, message_vandalisme, retablir,
)
from .actes import Acte, PanneauActes, fusionner, marquer
from .accueil import Accueil, chemin_image, personnaliser
from .api import ErreurApi, LimiteAtteinte
from .attente import FileAttente
from .commandes import TEINTES, Commandes, icone_menu
from .composants import Annonce, BarreOnglets, Bouton, Flot, Icone, Point, PoigneeFenetre, Puce, Segments, cadre, etiquette, vider
from .console import Console
from .configuration import configurer
from .dialogues import (
    ROBOTS, Authentification, DialogueBlocage, DialogueBrouillon, DialogueDemandeProtection,
    DialogueMotif, DialogueProtection, DialogueRetablissement, DialogueSignalement, DialogueSuppression, DialogueVersion,
    Fugace, confirmer,
)
from .diff import en_html
from .direct import SOURCES
from .droits import Action, choisir_action
from .icones import dessiner
from .liste import DessinLigne, ModeleListe, ecart, il_y_a
from .modele import AUTEUR_MASQUE, Auteur, Avertissements
from .panneaux import Atelier
from .moderation import (
    DemandeBrouillon, DemandeSuppression, Signalement, bloquer, createur, est_creation, refus_brouillon,
    demander_protection, proteger, renvoyer_au_brouillon, signaler, supprimer,
)
from .nouveautes import DialogueNouveautes, depuis, versions
from .outils import DialogueApercu, DialogueProbleme, DialogueSuivis
from .suivis import Suivis
from .taches import Executeur
from .theme import CLAIR, accorder, feuille
from .volet import VERSIONS_MONTREES, Volet

WIKI = "https://fr.wikipedia.org"
FICHES = [("score", "Score"), ("retour", "Agir"), ("compte", "Compte"),
          ("contributions", "Contributions"), ("versions", "Versions")]
LIBELLES = {  # sous les icônes de la barre
    "precedente": "Précédente", "suivante": "Suivante", "relue": "Relue", "onglet": "Onglet",
    "revoquer": "Révoquer", "avertir": "Avertir", "motiver": "Motif",
    "discussion": "Discussion", "contributions": "Contributions",
    "bloquer": "Bloquer", "brouillon": "Brouillon", "proteger": "Protéger",
    "supprimer": "Supprimer",
    "diff": "Diff", "article": "Article", "historique": "Historique", "recharger": "Actualiser",
}
PLACE_ETAT = 90  # largeur gardée pour « En direct »
DELAI_LECTURE = 0.6  # une touche tapée trop tôt visait la modification précédente
ONGLETS_MAX = 12
FRAICHEUR = 60  # durée de validité d'un dossier préchargé, en secondes
FILTRES = [
    ("Score", "score_min", [("Tous", 0), ("35 ou plus", 35), ("60 ou plus", 60)]),
    ("Pages", "articles_seuls", [("Articles", True), ("Toutes les pages", False)]),
    ("Contributions", "creations_seules", [("Toutes", False), ("Nouvelles pages", True)]),
    ("Comptes", "confiance", [("Sans les comptes de confiance", False), ("Tous", True)]),
]
RACCOURCIS = [
    ("Espace", "Marquer comme vue et passer à la suivante"),
    ("K", "Marquer comme relue, sur frwiki si ton compte le permet"),
    ("Retour arrière", "Revenir à la précédente"),
    ("↑ ↓", "Parcourir la liste sans marquer"),
    ("Ctrl+T", "Ouvrir la suivante de la liste dans un nouvel onglet"),
    ("O", "Garder la modification dans un onglet"),
    ("Ctrl+Tab", "Passer à l'onglet suivant"),
    ("Ctrl+W", "Fermer l'onglet affiché"),
    ("R", "Révoquer, ou annuler si la révocation est impossible"),
    ("E", "Faire de même et avertir le compte pour vandalisme"),
    ("M", "Choisir un motif et laisser un message de bonne foi"),
    ("L", "Avertir sans révoquer"),
    ("N", "Accueillir un nouveau compte"),
    ("S", "Supprimer une nouvelle page, ou demander sa suppression"),
    ("Maj+B", "Renvoyer un article au brouillon de son créateur"),
    ("Maj+P", "Protéger la page, ou demander sa protection"),
    ("B", "Bloquer le compte, ou le signaler aux administrateurs"),
    ("I", "Ignorer ce compte jusqu'à la fermeture"),
    ("V", "Diff côte à côte ou sur une colonne"),
    ("F5", "Actualiser la liste et la modification affichée"),
    ("P", "Mettre le flux en pause ou le reprendre"),
    ("C", "Afficher ou masquer la console"),
    ("D", "Ouvrir le diff dans le navigateur"),
    ("A", "Ouvrir l'article"),
    ("H", "Ouvrir l'historique"),
    ("U", "Ouvrir les contributions du compte"),
    ("T", "Ouvrir la page de discussion du compte"),
    ("Maj+U, Maj+A", "Suivre le compte ou la page"),
    ("Ctrl+L", "Comptes et pages suivis"),
    ("Ctrl+J", "Voir tes actions"),
    ("Ctrl+Z", "Annuler ta dernière révocation, faite par erreur"),
    ("Ctrl+,", "Ajouter tes messages et tes motifs"),
    ("F1", "Afficher cette aide"),
]


def icone_application():
    image = QPixmap(128, 128)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(Qt.GlobalColor.black)
    p.drawRoundedRect(4, 4, 120, 120, 28, 28)
    dessiner(p, "phare", image.rect().adjusted(18, 16, -18, -20), "#ffffff", 1.8)
    p.end()
    return QIcon(image)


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


class Fenetre(QMainWindow):
    def __init__(self, client, reglages, demo=False):
        super().__init__()
        self.client, self.reglages, self.demo = client, reglages, demo
        self.file = FileAttente()
        self.executeur = Executeur(self)
        self.courante = None  # modification affichée : toutes les actions portent sur elle
        self.dossier_affiche = None
        self.messages = messages.charger()
        self.file.suivis = Suivis.charger()
        self.contributions = {}  # compte -> (instant, dernières modifications)
        self.filtres = {}  # compte -> (instant, filtres anti-abus déclenchés)
        self.pages_traitees = set()  # protégées, ou protection demandée
        self.actes = []  # actions de la session, de la plus ancienne à la plus récente
        self.retours_anciens = []  # annulations du compte déjà sur frwiki
        self._notifications_refusees = False  # droit absent : seule la page de discussion est vue
        self._message_annonce = False
        self._envois = set()  # comptes à qui un message est en train de partir
        self.onglets = []  # modifications gardées, en plus du flux
        self.onglet = None  # celle dont l'onglet est affiché, None pour le flux
        self.en_flux = None  # modification du flux, pendant qu'un onglet est affiché
        self.operateur = None
        self.parcours = []  # modifications déjà vues, pour revenir en arrière
        self.dossiers = {}  # revid -> (instant, dossier)
        self.a_noter = []  # revids en attente d'un score Lift Wing
        self.depuis = None  # date de la dernière modification lue par l'API
        self.direct = None  # source en temps réel, s'il y en a une
        self.direct_actif = False
        self._recues = 0  # modifications poussées depuis la dernière lecture de l'API
        self.a_completer = {}  # revid -> instant d'arrivée, sans balises ni score
        self._completion_occupee = False
        self._derniere_completion = 0.0
        self.pause = False
        self._flux_occupe = self._auteurs_occupe = False
        self._scores_encours = 0
        self._prechargements = set()
        self._diff_visible_depuis = 0.0
        self._relecture_expliquee = False
        self._actions_encours = 0

        self.setWindowTitle("Vigie" + (" : démonstration" if demo else ""))
        self.setWindowIcon(icone_application())
        self.resize(1400, 860)
        self.setMinimumSize(1050, 560)
        self.c = CLAIR
        self._construire()
        self._raccourcis()
        self._montrer_details(False)
        self._appliquer_theme()
        QApplication.styleHints().colorSchemeChanged.connect(self._appliquer_theme)

        self._minuteries = [self.console.minuterie]
        self.minuterie_flux = self._minuterie(self._lire_flux)
        self.minuterie_fond = self._minuterie(self._completer, 1500)
        self.minuterie_relecture = self._minuterie(self._relire, 60_000)
        self.minuterie_affichage = self._minuterie(self._rafraichir_ages, 10_000)
        self.minuterie_version = self._minuterie(self._verifier_version, 3_600_000)
        self.minuterie_annules = self._minuterie(self._lire_annules, 120_000)
        self.minuterie_notifications = self._minuterie(self._lire_notifications, 60_000)
        self._version_annoncee = None

    def _minuterie(self, action, delai=None):
        m = QTimer(self)
        m.timeout.connect(action)
        if delai:
            m.setInterval(delai)
        self._minuteries.append(m)
        return m

    def demarrer(self):
        self.setFocus()  # sinon le premier bouton de l'en-tête paraît sélectionné
        self._regler_cadence()
        for m in (self.minuterie_flux, self.minuterie_fond, self.minuterie_relecture,
                  self.minuterie_affichage, self.minuterie_annules, self.minuterie_notifications):
            m.start()
        if not self.demo:
            self.minuterie_version.start()
            self._verifier_version()
        self._charger_operateur()
        self._ouvrir_source()
        self._lire_flux()
        self._lire_creations()
        self._lire_annules()

    def _lire_creations(self):
        """Sans elles, la retouche d'une page créée avant l'ouverture passe pour ordinaire."""
        def recevoir(creations):
            self.file.noter_creations(creations)
            self._actualiser_liste()

        self.executeur.lancer(
            lambda: source.creations_recentes(self.client), recevoir,
            lambda _: QTimer.singleShot(30_000, self._lire_creations), priorite=1)

    def _regler_cadence(self):
        if self.direct_actif:  # l'API ne sert plus qu'à rattraper les oublis
            self.minuterie_flux.setInterval(60_000)
        else:
            self.minuterie_flux.setInterval(4000 if self.client.identifie else 30_000)

    # --- construction ---------------------------------------------------------

    def _construire(self):
        corps = QWidget()
        v = QVBoxLayout(corps)
        v.setContentsMargins(10, 6, 10, 10)
        v.setSpacing(6)
        self._definir_commandes()
        entete = self._entete()
        v.addWidget(entete)
        v.addWidget(self._barre_outils())
        liste, entete_liste = self._panneau_liste()
        self.panneau_diff = self._panneau_diff()
        self.panneau_diff.installEventFilter(self)
        self.barre_outils.installEventFilter(self)
        self.volet = Volet({t: self._action(t) for t in (*"UTREMSBLN", "Maj+B", "Maj+P", "connexion")})
        self.volet.contribution.connect(self._ouvrir_dans_onglet)
        self.volet.filtre.connect(self._ouvrir_filtre)
        self.console = Console()
        a = self.atelier = Atelier(self.panneau_diff)
        a.ajouter("liste", "Liste", liste, entete_liste)
        for nom, titre in FICHES:
            a.ajouter(nom, titre, self.volet.fiches[nom])
        a.ajouter("console", "Console", self.console.panneau, self.console.entete,
                  self.console.entete[1:])
        self.panneau_actes = PanneauActes()
        self.panneau_actes.choisi.connect(lambda acte: self._ouvrir(**acte.lien))
        self.panneau_actes.annulation.connect(self._retablir)
        self.panneau_actes.tout_voir.connect(self._ouvrir_mes_contributions)
        a.ajouter("actes", "Tes actions", self.panneau_actes)
        a.change.connect(self._panneaux_changes)
        v.addWidget(a, 1)
        self.setCentralWidget(corps)
        self._poignee = PoigneeFenetre(self, entete, self.barre_menus)
        self.annonce = Annonce(self.panneau_diff)
        self.annonce.hide()
        self.notification = Annonce(self.panneau_diff, "message", en_haut=True)
        if self.reglages.fenetre:
            self.restoreGeometry(QByteArray.fromBase64(self.reglages.fenetre.encode("ascii", "ignore")))
        self._disposer()

    def _disposer(self):
        if not self.atelier.restaurer(self.reglages.disposition):
            self.atelier.origine(self.reglages.console)

    def _panneaux_changes(self):
        visible = not self.atelier.panneaux["console"].isHidden()
        self.bouton_console.setChecked(visible)
        if visible:
            self.console.redessiner()
        QTimer.singleShot(0, self._ajuster_largeur)

    def _ajuster_largeur(self):
        """Des panneaux côte à côte demandent parfois une fenêtre plus large."""
        voulue = self.atelier.minimumSizeHint().width() + 20
        self.setMinimumWidth(max(1050, min(voulue, self.screen().availableGeometry().width())))

    def _remplir_panneaux(self, menu):
        for p in self.atelier.panneaux.values():
            a = menu.addAction(p.windowTitle())
            a.setCheckable(True)
            a.setChecked(not p.isHidden())
            if a.isChecked():
                a.setIcon(self._coche())
            a.triggered.connect(lambda _=False, p=p: self._montrer_panneau(p, p.isHidden()))
        menu.addSeparator()
        menu.addAction("Disposition d'origine").triggered.connect(
            lambda: self.atelier.origine())

    def _montrer_panneau(self, panneau, visible):
        panneau.setVisible(visible)
        if visible:
            panneau.raise_()  # devant ceux avec lesquels il est empilé

    def eventFilter(self, objet, evenement):
        if objet is self.barre_outils and evenement.type() == QEvent.Type.Resize:
            self._ajuster_libelles()
        if objet is self.panneau_diff and evenement.type() == QEvent.Type.Resize:
            QTimer.singleShot(0, self._ajuster_barre)
            QTimer.singleShot(0, self.annonce.placer)
            QTimer.singleShot(0, self.notification.placer)
        return super().eventFilter(objet, evenement)

    def _entete(self):
        entete, h = cadre("transparent", (8, 4, 0, 4), 8, horizontal=True)
        h.addWidget(Icone("phare", 24))
        h.addWidget(etiquette("Vigie", "marque"))
        self.bouton_version = Bouton(VERSION, description=f"Vigie {VERSION} : voir les mises à jour")
        self.bouton_version.clicked.connect(self._montrer_version)
        h.addWidget(self.bouton_version)
        self.barre_menus = self._barre_menus()
        h.addWidget(self.barre_menus, 1)
        self.segments_essai = Segments([("Essai", True), ("Réel", False)],
                                       self.reglages.essai, self._choisir_essai)
        self.segments_essai.setToolTip("En essai, Vigie décrit chaque action sans rien publier.")
        self.segments_essai.hide()
        h.addWidget(self.segments_essai)
        self.bouton_theme = Bouton("", "lune", description="Changer de thème")
        self.bouton_theme.clicked.connect(self._basculer_theme)
        h.addWidget(self.bouton_theme)
        aide = Bouton("", "aide", description="Raccourcis et icônes (F1)")
        aide.clicked.connect(self._aide)
        h.addWidget(aide)
        self.bouton_compte = Bouton("Compte", "compte")
        self.bouton_compte.clicked.connect(self._menu_compte)
        h.addWidget(self.bouton_compte)
        return entete

    def _definir_commandes(self):
        self.commandes = c = Commandes(self)
        for cle, texte, action, touche, icone in (
            ("compte", "Se connecter…", self._demander_compte, "", None),
            ("deconnecter", "Se déconnecter", self._deconnecter, "", None),
            ("version", "Rechercher une mise à jour…", self._montrer_version, "", None),
            ("configurer", "Configuration…", self._configurer, "Ctrl+,", "configurer"),
            ("actes", "Tes actions", self._montrer_actes, "Ctrl+J", "liste"),
            ("annuler_dernier", "Annuler ma dernière révocation…", self._annuler_dernier, "Ctrl+Z",
             "precedente"),
            ("suivis", "Comptes et pages suivis…", self._montrer_suivis, "Ctrl+L", "oeil"),
            ("message", "Avertir sans révoquer", self._action("L"), "L", "discussion"),
            ("accueillir", "Accueillir", self._action("N"), "N", "accueil"),
            ("suivre_compte", "Suivre ce compte", lambda: self._suivre("comptes"), "Maj+U", "oeil"),
            ("suivre_page", "Suivre cette page", lambda: self._suivre("pages"), "Maj+A", "oeil"),
            ("quitter", "Quitter Vigie", self.close, "", None),
            ("precedente", "Précédente", self._precedente, "⌫", "precedente"),
            ("suivante", "Suivante", self._suivante, "Espace", "suivante"),
            ("relue", "Marquer comme relue", self._action("K"), "K", "relue"),
            ("vider", "Vider la liste", self._vider_liste, "", None),
            ("nouvel_onglet", "Nouvel onglet", self._ouvrir_onglet, "Ctrl+T", "plus"),
            ("onglet", "Garder dans un onglet", lambda: self._garder_onglet(self.courante), "O",
             "onglet"),
            ("fermer_onglet", "Fermer l'onglet", self._fermer_affiche, "Ctrl+W", None),
            ("revoquer", "Révoquer", self._action("R"), "R", "retour"),
            ("avertir", "Révoquer et avertir", self._action("E"), "E", "avertir"),
            ("motiver", "Avec un motif", self._motiver_sous_icone, "M", "message"),
            ("recharger", "Actualiser", self._actualiser, "F5", "recharger"),
            ("diff", "Ouvrir le diff", self._action("D"), "D", "comparer"),
            ("article", "Ouvrir la page", self._action("A"), "A", "article"),
            ("historique", "Ouvrir l'historique", self._action("H"), "H", "historique"),
            ("supprimer", "Supprimer la page", self._action("S"), "S", "corbeille"),
            ("brouillon", "Renvoyer au brouillon", self._action("Maj+B"), "Maj+B", "brouillon"),
            ("proteger", "Protéger la page…", self._action("Maj+P"), "Maj+P", "proteger"),
            ("contributions", "Ouvrir ses contributions", self._action("U"), "U", "liste"),
            ("discussion", "Ouvrir sa discussion", self._action("T"), "T", "discussion"),
            ("ignorer", "Ignorer jusqu'à la fermeture", self._action("I"), "I", "ignorer"),
            ("bloquer", "Bloquer", self._action("B"), "B", "bloquer"),
            ("accueil", "Page d'attente…", self._personnaliser_accueil, "", None),
            ("aide", "Raccourcis et icônes", self._aide, "F1", None),
            ("nouveautes", "Nouveautés…", self._montrer_nouveautes, "", None),
            ("probleme", "Signaler un problème…",
             lambda: self._signaler_probleme(plantage.composer()), "", None),
            ("code", "Code source sur GitHub",
             lambda: QDesktopServices.openUrl(QUrl(maj.DEPOT)), "", None),
        ):
            c.ajouter(cle, texte, action, touche, icone, libelle=LIBELLES.get(cle, ""))
        for cle, texte, action, touche in (
            ("pause", "Flux en pause", lambda: self.bouton_pause.click(), "P"),
            ("cote_a_cote", "Diff côte à côte", self._basculer_vue, "V"),
            ("apercu", "Aperçu avant chaque message", self._basculer_apercu, ""),
            ("notifications", "Prévenir des notifications", self._basculer_notifications, ""),
            ("console", "Console", self._basculer_console, "C"),
            ("sombre", "Thème sombre", self._basculer_theme, ""),
            ("libelles", "Noms sous les icônes", self._basculer_libelles, ""),
        ):
            c.ajouter(cle, texte, action, touche, a_cocher=True)

    def _barre_menus(self):
        barre = QMenuBar()
        barre.setNativeMenuBar(False)
        barre.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        c = self.commandes

        def menu(titre, *cles):
            m = self._menu()
            m.setTitle(titre)
            for cle in cles:
                if callable(cle):
                    cle(m)
                elif cle:
                    m.addAction(c[cle])
                else:
                    m.addSeparator()
            m.aboutToShow.connect(self._cocher_menus)
            barre.addMenu(m)

        def a_remplir(titre, remplir):
            """Sous-menu reconstruit à chaque ouverture, d'après les réglages du moment."""
            def poser(parent):
                m = self._menu()
                m.setObjectName("choix")
                m.setTitle(titre)
                m.aboutToShow.connect(lambda: (m.clear(), remplir(m)))
                parent.addMenu(m)
                return m
            return poser

        def motifs(parent):
            self.menu_motifs = a_remplir("Avec un motif\tM", self._remplir_motifs)(parent)

        filtres = a_remplir("Filtres", lambda m: self._remplir(m, self._choix_filtres()))
        sources = a_remplir("Source du flux", lambda m: self._remplir(m, self._choix_sources()))
        menu("&Vigie", "compte", "deconnecter", None, "actes", "notifications", "configurer", "version", None, "quitter")
        menu("&File", "suivante", "relue", "precedente", None, "nouvel_onglet", "onglet", "fermer_onglet", None, "vider", "pause", filtres,
             "suivis",
             *(() if self.demo else (sources,)))
        menu("&Modification", "revoquer", "avertir", motifs, "annuler_dernier", None, "apercu", None, "diff", "recharger")
        menu("&Page", "article", "historique", None, "suivre_page", "brouillon", "proteger", "supprimer")
        menu("&Contributeur", "contributions", "discussion", None, "message", "accueillir", None,
             "suivre_compte", "ignorer", "bloquer")
        menu("&Affichage", "cote_a_cote", "console", "libelles", "sombre", None,
             a_remplir("Panneaux", self._remplir_panneaux), "accueil")
        menu("A&ide", "aide", "nouveautes", "probleme", "code")
        return barre

    def _barre_outils(self):
        barre, h = cadre("panneau", (8, 4, 8, 4), 2, horizontal=True)
        self.icones, self.groupes_icones = {}, []
        for groupe in (("precedente", "suivante", "relue", "onglet"), ("revoquer", "avertir", "motiver"),
                       ("discussion", "contributions", "bloquer"), ("brouillon", "proteger", "supprimer"),
                       ("diff", "article", "historique", "recharger")):
            if self.icones:
                h.addSpacing(6)
                filet, _ = cadre("filet", (0, 0, 0, 0))
                filet.setFixedSize(1, 20)
                h.addWidget(filet)
                h.addSpacing(6)
            for cle in groupe:
                self.icones[cle] = self.commandes.bouton(cle)
                h.addWidget(self.icones[cle])
            self.groupes_icones.append([self.icones[cle] for cle in groupe])
        h.addSpacing(14)
        self.etat = etiquette("Connexion…", "discret")
        self.etat.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        # Un message long se coupe au lieu d'élargir la fenêtre.
        self.etat.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        h.addWidget(self.etat, 1)
        h.addSpacing(6)
        self.point = Point()
        h.addWidget(self.point)
        h.addSpacing(6)
        self.bouton_source = Bouton("", "source", description="Choisir la source du flux")
        self.bouton_source.clicked.connect(self._ouvrir_sources)
        self.bouton_source.setVisible(not self.demo)
        h.addWidget(self.bouton_source)
        self.bouton_pause = Bouton("", "pause", description="Mettre le flux en pause (P)")
        self.bouton_pause.setCheckable(True)
        self.bouton_pause.clicked.connect(self._basculer_pause)
        h.addWidget(self.bouton_pause)
        self.bouton_console = Bouton("", "console", description="Afficher ou masquer la console (C)")
        self.bouton_console.setCheckable(True)
        self.bouton_console.clicked.connect(self._basculer_console)
        h.addWidget(self.bouton_console)
        self.bouton_pause.nommer("Pause")
        self.bouton_console.nommer("Console")
        self.barre_outils = barre
        return barre

    def _basculer_libelles(self):
        self.reglages.libelles = not self.reglages.libelles
        self.reglages.enregistrer()
        self._ajuster_libelles()

    def _ajuster_libelles(self):
        """Écrit les noms sous les icônes ; faute de place, les groupes de droite s'en passent."""
        reglages = [b for b in (self.bouton_source, self.bouton_pause, self.bouton_console)
                    if not b.isHidden()]
        groupes = [reglages, *self.groupes_icones]
        boutons = [b for g in groupes for b in g]
        separations = 13 * (len(self.groupes_icones) - 1) + 2 * len(self.barre_outils.children())
        reste = self.barre_outils.width() - 36 * len(boutons) - separations - PLACE_ETAT
        ouvert = self.reglages.libelles
        for groupe in groupes:
            reste -= sum(b.largeur_empilee() - 36 for b in groupe)
            ouvert = ouvert and reste >= 0
            for b in groupe:
                b.empiler(ouvert)

    def _cocher_menus(self):
        """Accorde coches et noms du menu qui s'ouvre avec l'état de Vigie."""
        c = self.commandes
        for cle, actif in (("pause", self.pause), ("apercu", self.reglages.apercu),
                           ("notifications", self.reglages.notifications), ("console", not self.atelier.panneaux["console"].isHidden()),
                           ("cote_a_cote", self.reglages.cote_a_cote),
                           ("sombre", self.c["sombre"]), ("libelles", self.reglages.libelles)):
            c[cle].setChecked(actif)
            c[cle].setIcon(self._coche() if actif else QIcon())
        c.nommer("compte", "Changer de compte…" if self.client.connecte else "Se connecter…")
        c.permettre(compte=not self.demo, deconnecter=self.client.connecte and not self.demo)

    def _actualiser_commandes(self):
        """Grise ce qui est impossible pour la modification affichée et les droits du compte."""
        m, dossier, operateur = self.courante, self.dossier_affiche, self.operateur
        serie = dossier.serie if m and dossier and not m.supprimee else None
        identifie = bool(operateur and self.client.connecte)
        agir = bool(m and identifie)
        retour = choisir_action(operateur.droits, serie).action if agir and serie else Action.AUCUNE
        possible = retour is not Action.AUCUNE
        compte = m and m.auteur != AUTEUR_MASQUE
        c = self.commandes
        # Les noms suivent les droits du compte, même quand rien n'est affiché.
        annuler = (retour is Action.ANNULER if possible
                   else identifie and not self._peut("rollback"))
        verbe = "Annuler" if annuler else "Révoquer"
        c.nommer("revoquer", verbe, verbe)
        c.nommer("relue", "Marquer comme relue" if self._peut("patrol") else "Marquer comme lue",
                 "Relue" if self._peut("patrol") else "Lue")
        c.nommer("avertir", f"{verbe} et avertir")
        supprimer = not identifie or self._peut("delete")
        c.nommer("supprimer", "Supprimer la page" if supprimer else "Demander la suppression",
                 "Supprimer" if supprimer else "Demander")
        bloquer = "Bloquer" if not identifie or self._peut("block") else "Signaler"
        c.nommer("bloquer", bloquer, bloquer)
        proteger = not identifie or self._peut("protect")
        c.nommer("proteger", "Protéger la page" if proteger else "Demander la protection",
                 "Protéger" if proteger else "Protection")
        c.permettre(
            proteger=agir and (proteger or not m.supprimee),
            vider=self.modele.lignes, precedente=self.parcours, suivante=m or self.modele.lignes,
            relue=m, onglet=m and not self.onglet, fermer_onglet=self.onglet,
            revoquer=possible, avertir=possible, motiver=possible,
            supprimer=agir and est_creation(serie),
            brouillon=agir and est_creation(serie) and self._peut("move")
            and refus_brouillon(m, dossier.versions) is None,
            bloquer=agir and compte and m.auteur != operateur.nom,
            contributions=compte, discussion=compte, suivre_compte=compte, suivre_page=m,
            message=agir and compte and m.auteur != operateur.nom,
            accueillir=agir and compte and m.auteur != operateur.nom,
            **dict.fromkeys(("ignorer", "diff", "article", "historique"), m))
        suivis = self.file.suivis
        c.nommer("suivre_compte", "Ne plus suivre ce compte" if m and m.auteur in suivis.comptes
                 else "Suivre ce compte")
        c.nommer("suivre_page", "Ne plus suivre cette page" if m and m.page in suivis.pages
                 else "Suivre cette page")
        self.menu_motifs.menuAction().setEnabled(possible)
        c.nommer("suivante", "Fermer et passer à la suite" if self.onglet else "Suivante")
        self.bouton_relue.changer(c["relue"].property("libelle"))
        self.bouton_suivante.changer("Fermer" if self.onglet else "Suivante",
                                     "fermer" if self.onglet else "suivante")

    def _panneau_liste(self):
        panneau, v = cadre("transparent", (0, 4, 0, 8), 10)
        panneau.setMinimumWidth(250)
        self.compteur = etiquette("À examiner", "entete")
        self.bouton_filtres = Bouton("Filtres", "filtre", description="Choisir ce qui s'affiche")
        self.bouton_filtres.clicked.connect(self._ouvrir_filtres)
        self.bouton_vider = Bouton("Vider", "vider", description="Retirer toutes ces modifications")
        self.bouton_vider.clicked.connect(self._vider_liste)
        tri = QHBoxLayout()
        tri.setContentsMargins(14, 0, 14, 0)
        tri.addWidget(Segments([("Par risque", True), ("Par date", False)],
                               self.reglages.par_risque,
                               lambda x: self._regler("par_risque", x)))
        v.addLayout(tri)

        self.modele = ModeleListe(self.file, self)
        self.vue = Liste()
        self.vue.setModel(self.modele)
        self.vue.setUniformItemSizes(True)
        self.vue.setMouseTracking(True)
        self.vue.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.vue.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.vue.setAccessibleName("Modifications à examiner")
        self.vue.setItemDelegate(DessinLigne(self.file, self.vue))
        self.vue.selectionModel().currentChanged.connect(self._selection)
        self.vue.garder.connect(self._garder_onglet)
        self.vue.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.vue.customContextMenuRequested.connect(self._menu_ligne)
        self.liste_vide = etiquette("Chargement du flux…", "discret", True)
        self.liste_vide.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.liste_vide.setMargin(24)
        self.pile_liste = QStackedWidget(objectName="transparent")
        self.pile_liste.addWidget(self.liste_vide)
        self.pile_liste.addWidget(self.vue)
        v.addWidget(self.pile_liste, 1)
        return panneau, [self.compteur, self.bouton_filtres, self.bouton_vider]

    def _panneau_diff(self):
        panneau, v = cadre("panneau", (0, 0, 0, 0), 0)
        panneau.setMinimumWidth(380)
        self.barre_onglets = BarreOnglets()
        self.barre_onglets.choisi.connect(self._afficher_onglet)
        self.barre_onglets.ferme.connect(self._fermer_onglet)
        rang = QHBoxLayout()
        rang.setContentsMargins(14, 10, 14, 0)
        rang.setSpacing(2)
        rang.addWidget(self.barre_onglets)
        plus = self.bouton_plus = Bouton(
            "", "plus", description="Ouvrir la suivante dans un nouvel onglet (Ctrl+T)")
        plus.setFixedSize(30, 30)
        plus.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        plus.clicked.connect(self._ouvrir_onglet)
        rang.addWidget(plus)
        rang.addStretch(1)
        v.addLayout(rang)
        tete = QVBoxLayout()
        tete.setContentsMargins(26, 20, 20, 14)
        tete.setSpacing(8)
        haut = QHBoxLayout()
        haut.setSpacing(10)
        self.titre = etiquette("Choisis une modification", "titre", True)
        self.titre.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        haut.addWidget(self.titre, 1)
        self.segments_vue = Segments([("Côte à côte", True), ("Unifié", False)],
                                     self.reglages.cote_a_cote, self._choisir_vue)
        self.segments_vue.setToolTip("Raccourci : V")
        haut.addWidget(self.segments_vue, 0, Qt.AlignmentFlag.AlignTop)
        tete.addLayout(haut)
        self.sous_titre = etiquette("", "discret", True)
        tete.addWidget(self.sous_titre)
        self.puces = Flot()
        tete.addLayout(self.puces)
        self.cadre_avis, d = cadre("avis", (14, 9, 14, 9))
        self.avis = etiquette("", None, True)
        d.addWidget(self.avis)
        self.cadre_avis.hide()
        tete.addWidget(self.cadre_avis)
        v.addLayout(tete)
        v.addWidget(self._filet())
        self.texte = QTextBrowser()
        self.texte.setOpenLinks(False)
        self.texte.setViewportMargins(18, 10, 8, 10)
        self.texte.document().setDocumentMargin(0)
        self.texte.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.texte.setAccessibleName("Différence entre les versions")
        self.accueil = Accueil()
        self.accueil.personnaliser.connect(self._personnaliser_accueil)
        self._regler_accueil()
        self.pile_texte = QStackedWidget(objectName="transparent")
        self.pile_texte.addWidget(self.accueil)
        self.pile_texte.addWidget(self.texte)
        v.addWidget(self.pile_texte, 1)
        v.addWidget(self._filet())

        self.barre_actions, h = cadre("transparent", (14, 10, 14, 10), 2, horizontal=True)
        self.boutons_repliables = []

        icones = {"precedente": "precedente", "suivante": "suivante",
                  "comparer": "diff", "relue": "relue", "article": "article", "historique": "historique"}

        def ajouter(texte, icone, touche, genre="nu", action=None):
            b = Bouton(texte, icone, touche, genre, teinte=TEINTES[icones[icone]])
            b.clicked.connect(action or self._action(touche))
            h.addWidget(b)
            if genre != "plein":
                b.repliable = True
                self.boutons_repliables.append(b)
            return b

        ajouter("Précédente", "precedente", "⌫", action=self._precedente).setToolTip("Revenir à la précédente")
        h.addStretch(1)
        ajouter("Diff", "comparer", "D").setToolTip("Ouvrir le diff dans le navigateur")
        ajouter("Article", "article", "A").setToolTip("Ouvrir l'article dans le navigateur")
        ajouter("Historique", "historique", "H").setToolTip("Ouvrir l'historique dans le navigateur")
        h.addStretch(1)
        self.bouton_relue = ajouter("Relue", "relue", "K")
        self.bouton_relue.setToolTip("Marquer comme relue et passer à la suite")
        h.addSpacing(6)
        self.bouton_suivante = ajouter("Suivante", "suivante", "Espace", "plein", self._suivante)
        v.addWidget(self.barre_actions)
        return panneau

    def _ajuster_barre(self, *_):
        """Faute de place, les boutons déjà présents dans la barre du haut se replient d'abord."""
        disponible = self.barre_actions.parentWidget().width() - 36
        boutons = [self.bouton_suivante, *self.boutons_repliables]
        for b in boutons:
            b.compacter(False)
        reste = disponible - sum(b.sizeHint().width() + 3 for b in boutons)
        precedente, *centre, relue = self.boutons_repliables
        for b in (*centre, precedente, relue, self.bouton_suivante):
            if reste >= 0:
                break
            large = b.sizeHint().width()
            b.compacter(True)
            reste += large - b.sizeHint().width()
        self._equilibrer_colonnes()

    def _regler_accueil(self):
        r = self.reglages
        self.accueil.regler(chemin_image(r.accueil_image) if r.accueil else None,
                            r.accueil_texte if r.accueil else "")

    def _personnaliser_accueil(self):
        if personnaliser(self, self.reglages):
            self._regler_accueil()

    def _filet(self):
        filet, _ = cadre("filet", (0, 0, 0, 0))
        filet.setFixedHeight(1)
        return filet

    def _action(self, touche):
        m = lambda: self.courante  # noqa: E731
        return {
            "D": lambda: m() and self._ouvrir(diff=m().revid, oldid=m().parent or None),
            "A": lambda: m() and self._ouvrir(title=m().page),
            "H": lambda: m() and self._ouvrir(title=m().page, action="history"),
            "U": lambda: self._ouvrir_compte("Spécial:Contributions/"),
            "T": lambda: self._ouvrir_compte("Discussion utilisateur:"),
            "I": lambda: m() and self._ignorer(),
            "R": self._agir,
            "E": lambda: self._agir(vandalisme=True),
            "M": self._choisir_motif,
            "L": self._choisir_message,
            "N": self._accueillir,
            "S": self._supprimer,
            "K": self._marquer_relue,
            "Maj+B": self._renvoyer_au_brouillon,
            "Maj+P": self._proteger,
            "B": lambda: self._bloquer(m()),
            "connexion": self._demander_compte,
        }[touche]

    def _raccourcis(self):
        def lier(touche, action, besoin=False):
            r = QShortcut(QKeySequence(touche), self)
            r.setAutoRepeat(False)  # une touche maintenue n'agit qu'une fois
            r.activated.connect(lambda: action() if self.courante or not besoin else None)

        lier(Qt.Key.Key_Space, self._suivante)
        lier(Qt.Key.Key_Backspace, self._precedente)
        lier("V", self._basculer_vue)
        lier("P", lambda: self.bouton_pause.click())
        lier("C", self._basculer_console)
        lier("F1", self._aide)
        lier("F5", self._actualiser)
        lier("O", lambda: self._garder_onglet(self.courante), True)
        lier("Ctrl+W", self._fermer_affiche)
        lier("Ctrl+,", self._configurer)
        lier("Ctrl+T", self._ouvrir_onglet)
        lier("Ctrl+Tab", lambda: self.barre_onglets.decaler(1))
        lier("Ctrl+Shift+Tab", lambda: self.barre_onglets.decaler(-1))
        lier("Ctrl+J", self._montrer_actes)
        lier("Ctrl+Z", self._annuler_dernier)
        lier("Ctrl+L", self._montrer_suivis)
        lier("Shift+U", lambda: self._suivre("comptes"), True)
        lier("Shift+A", lambda: self._suivre("pages"), True)
        lier("Shift+B", self._action("Maj+B"), True)
        lier("Shift+P", self._action("Maj+P"), True)
        for t in "DAHUTIREMLNSBK":
            lier(t, self._action(t), True)

    # --- thème et réglages ----------------------------------------------------

    def _appliquer_theme(self, *_):
        self.c = accorder(self.reglages.theme)
        sombre = self.c["sombre"]
        self.setStyleSheet(feuille(self.c))
        self.commandes.peindre(self.c)
        self.menu_motifs.setIcon(icone_menu("message", self.c[TEINTES["motiver"]]))
        self.bouton_theme.changer(icone="soleil" if sombre else "lune")
        self.vue.viewport().update()
        self._afficher_diff()
        self._afficher_fiche()
        self.console.redessiner()

    def _basculer_theme(self):
        self.reglages.theme = "clair" if self.c["sombre"] else "sombre"
        self.reglages.enregistrer()
        self._appliquer_theme()

    def _menu(self):
        menu = QMenu(self)
        menu.setWindowFlags(menu.windowFlags() | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.NoDropShadowWindowHint)
        menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        return menu

    def _proposer(self, bouton, groupes):
        """Menu à cocher sous `bouton`."""
        menu = self._menu()
        menu.setObjectName("choix")
        self._remplir(menu, groupes)
        menu.exec(bouton.mapToGlobal(QPoint(0, bouton.height() + 4)))
        menu.deleteLater()

    def _coche(self):
        image = QPixmap(16, 16)
        image.fill(Qt.GlobalColor.transparent)
        p = QPainter(image)
        dessiner(p, "coche", image.rect(), self.c["texte"], 2.4)
        p.end()
        return QIcon(image)

    def _remplir(self, menu, groupes):
        """`groupes` : (titre, options, choix actuel, action)."""
        for titre, options, actuel, action in groupes:
            menu.addAction(titre).setEnabled(False)
            groupe = QActionGroup(menu)
            for texte, valeur in options:
                a = menu.addAction(texte)
                a.setCheckable(True)
                a.setChecked(valeur == actuel)
                if valeur == actuel:
                    a.setIcon(self._coche())
                groupe.addAction(a)
                a.triggered.connect(lambda _=False, f=action, v=valeur: f(v))

    def _choix_filtres(self):
        return [
            (titre, options, getattr(self.reglages, champ),
             lambda valeur, c=champ: self._regler(c, valeur))
            for titre, champ, options in FILTRES
        ]

    def _choix_sources(self):
        options = [(complet, cle) for cle, (_, complet, _) in SOURCES.items()]
        return [("Source du flux", options, self.reglages.source, self._choisir_source)]

    def _ouvrir_filtres(self):
        self._proposer(self.bouton_filtres, self._choix_filtres())

    def _ouvrir_sources(self):
        self._proposer(self.bouton_source, self._choix_sources())

    def _regler(self, champ, valeur):
        setattr(self.reglages, champ, valeur)
        self.reglages.enregistrer()
        self._actualiser_liste()
        self.vue.scrollToTop()

    def _choisir_vue(self, cote_a_cote):
        self.reglages.cote_a_cote = cote_a_cote
        self.reglages.enregistrer()
        self._afficher_diff()

    def _basculer_vue(self):
        self._choisir_vue(not self.reglages.cote_a_cote)
        self.segments_vue.choisir(self.reglages.cote_a_cote)

    def _basculer_console(self):
        p = self.atelier.panneaux["console"]
        self._montrer_panneau(p, p.isHidden())
        self.reglages.console = not p.isHidden()
        self.reglages.enregistrer()

    def _basculer_pause(self):
        self.pause = self.bouton_pause.isChecked()
        self.bouton_pause.changer(icone="lecture" if self.pause else "pause")
        self.bouton_pause.nommer("Reprendre" if self.pause else "Pause")
        self._ajuster_libelles()
        self.a_completer.clear()
        self._annoncer("Flux en pause" if self.pause else "Reprise du flux…", "discret")
        if not self.pause:
            self._lire_flux()

    def _annoncer(self, texte, couleur):
        if texte != self.etat.text():
            journal.noter("Flux", texte, "texte" if couleur == "discret" else couleur)
        self.etat.setText(texte)
        self.etat.setToolTip(texte)
        self.point.regler(couleur)

    # --- source en temps réel -------------------------------------------------

    def _choisir_source(self, cle):
        if cle == self.reglages.source:
            return
        self.reglages.source = cle
        self.reglages.enregistrer()
        self._ouvrir_source()
        self._lire_flux()

    def _ouvrir_source(self):
        if self.direct:
            self.direct.arreter()
        self.direct, self.direct_actif = None, False
        if self.reglages.source not in SOURCES:
            self.reglages.source = "api"
        nom, _, classe = SOURCES[self.reglages.source]
        self.bouton_source.changer(nom)
        if classe and not self.demo:
            self.direct = classe(self.client.utilisateur, self)
            self.direct.recue.connect(self._recevoir_direct)
            self.direct.connecte.connect(self._changer_direct)
            self.direct.demarrer()
            self._annoncer(f"Connexion à {nom}…", "discret")
        self._regler_cadence()

    def _changer_direct(self, actif):
        self.direct_actif = actif
        self._recues = 0
        self._regler_cadence()
        self._annoncer_flux()
        self._lire_flux()  # ce qui a été publié pendant la coupure

    def _recevoir_direct(self, m):
        if self.pause:  # la reprise relira tout par l'API
            return
        if not self.direct_actif:
            self._changer_direct(True)
        self._recues += 1
        journal.noter(SOURCES[self.reglages.source][0],
                      f"« {m.page} » par {m.auteur}, {ecart(m.ecart)}")
        if self.file.ajouter([m]):
            self.a_completer[m.revid] = time.monotonic()
            self._actualiser_liste()
            self._signaler_suivis([m])

    def _completer_direct(self):
        """Demande balises et scores ORES des modifications poussées par la source."""
        maintenant = time.monotonic()
        attente = 3 if self.client.identifie else 30
        if self._completion_occupee or maintenant - self._derniere_completion < attente:
            return
        # Une version toute fraîche n'est pas encore lisible sur tous les serveurs.
        revids = [r for r, arrivee in self.a_completer.items() if maintenant - arrivee > 2][:50]
        if not revids:
            return
        self._completion_occupee, self._derniere_completion = True, maintenant
        self.executeur.lancer(
            lambda: source.relire(self.client, revids), self._recevoir_completion,
            lambda _: setattr(self, "_completion_occupee", False), priorite=1,
        )

    def _recevoir_completion(self, resultat):
        self._completion_occupee = False
        versions, _ = resultat
        for v in versions:
            if self.a_completer.pop(v["revid"], None):
                self.a_noter.append(v["revid"])
        # Introuvable au bout d'une minute : la relecture générale tranchera.
        limite = time.monotonic() - 60
        self.a_completer = {r: t for r, t in self.a_completer.items() if t > limite}
        self.file.actualiser(versions)
        self._actualiser_liste()
        self._travail_de_fond()

    # --- requêtes périodiques -------------------------------------------------

    def _lire_flux(self):
        if self.pause or self._flux_occupe:
            return
        self._flux_occupe = True
        depuis = self.depuis
        self.executeur.lancer(
            lambda: source.modifications_recentes(self.client, depuis),
            lambda r: self._recevoir_flux(*r), self._flux_en_echec, priorite=2,
        )

    def _recevoir_flux(self, entrees, suppressions=()):
        self._flux_occupe = False
        recentes = [m for m in entrees if self.depuis and m.date > self.depuis]
        if self.direct_actif and not self._recues and len(recentes) >= 5:
            # Connectée mais muette : l'API reprend jusqu'au prochain envoi.
            self.direct_actif = False
            self._regler_cadence()
        self._recues = 0
        if self.depuis is None and not self.demo:
            # Première lecture : la liste part vide. Elle sert seulement de repère, pris
            # sur le serveur car l'horloge du PC peut être décalée.
            self.file.passer(entrees)
        if entrees:
            self.depuis = max([m.date for m in entrees] + ([self.depuis] if self.depuis else []))
        nouvelles = self.file.ajouter(entrees)
        self.file.noter_suppressions(suppressions)
        for m in nouvelles:
            journal.noter("Flux", f"« {m.page} » par {m.auteur}, {ecart(m.ecart)}")
        self.a_noter += [m.revid for m in nouvelles]
        self._annoncer_flux()
        self._actualiser_liste()
        self._signaler_suivis(nouvelles)
        self._travail_de_fond()

    def _annoncer_flux(self):
        if self.pause:
            return
        if self.direct and not self.direct_actif:
            nom = SOURCES[self.reglages.source][0]
            self._annoncer(f"{nom} ne répond pas, l'API prend le relais", "moyen")
        elif self.client.identifie:
            self._annoncer("En direct", "direct")
        elif self.direct:
            self._annoncer("En direct, scores au ralenti : indique ton compte", "moyen")
        else:
            self._annoncer("Au ralenti : indique ton compte pour lever la limite", "moyen")

    def _flux_en_echec(self, erreur):
        self._flux_occupe = False
        self._annoncer(f"{erreur}. Nouvel essai automatique.", "eleve")
        if not self.modele.lignes:
            self.liste_vide.setText(f"{erreur}.\nVigie réessaie automatiquement.")

    def _completer(self):
        if self.client.par_navigateur:
            self.client.verifier_echeance()
        if self.client.expiree:
            self.client.expiree = False
            self._compte_change()
            self.annonce.montrer("Ta connexion a expiré. Tu peux encore consulter.",
                                 "Se connecter", self._demander_compte, durable=True)
        if not self.pause:
            self._completer_direct()
        # En mode ralenti, les comptes sont demandés une fois par lecture du flux.
        if self.client.identifie:
            self._travail_de_fond()

    def _travail_de_fond(self):
        """Complète les comptes inconnus, puis les scores Lift Wing."""
        if self.pause:
            return
        inconnus = {m.auteur for m in self.file.modifications.values()
                    if m.auteur not in self.file.auteurs and m.auteur != AUTEUR_MASQUE}
        if inconnus and not self._auteurs_occupe:
            self._auteurs_occupe = True
            noms = sorted(inconnus)[:50]
            self.executeur.lancer(
                lambda: source.auteurs(self.client, noms),
                lambda comptes: self._recevoir_auteurs(noms, comptes),
                lambda _: setattr(self, "_auteurs_occupe", False),
            )
        if not self.client.identifie:
            return
        while self._scores_encours < 2 and (revid := self._prochain_score()):
            self._scores_encours += 1
            self.executeur.lancer(
                lambda r=revid: self.client.score_revocation(r),
                lambda p, r=revid: self._recevoir_score(r, p),
                lambda e, r=revid: self._score_en_echec(r, e),
                priorite=-1,
            )

    def _prochain_score(self):
        """Modification la plus suspecte dont l'auteur n'est pas de confiance."""
        candidats = []
        for revid in self.a_noter:
            m = self.file.trouver(revid)
            if m is None or not m.parent:  # Lift Wing compare à la version précédente
                continue
            auteur = self.file.auteurs.get(m.auteur)
            if auteur is None and m.auteur != AUTEUR_MASQUE:
                candidats.append((False, 0, revid))  # compte pas encore lu : attendre
            elif auteur is None or not auteur.de_confiance:
                candidats.append((True, m.ores or 0, revid))
        self.a_noter = [r for *_, r in candidats]
        prets = [c for c in candidats if c[0]]
        if not prets:
            return None
        revid = max(prets)[2]
        self.a_noter.remove(revid)
        return revid

    def _recevoir_auteurs(self, noms, comptes):
        self._auteurs_occupe = False
        self._noter_auteurs(noms, comptes)
        if self.client.identifie:
            self._travail_de_fond()

    def _noter_auteurs(self, noms, comptes):
        recus = {a.nom for a in comptes}
        # Sans réponse (adresse IP, compte renommé) : noté pour ne plus demander.
        self.file.noter_auteurs([*comptes, *(Auteur(n) for n in noms if n not in recus)])
        self._actualiser_liste()
        self._afficher_fiche()

    def _recevoir_score(self, revid, probabilite):
        self._scores_encours -= 1
        self.file.noter_score(revid, probabilite)
        if m := self.file.trouver(revid):
            journal.noter("Score", f"« {m.page} » : {self.file.risque(m).score} sur 100")
        self._actualiser_liste()
        if self.courante and self.courante.revid == revid:
            self._afficher_fiche()
        self._travail_de_fond()

    def _score_en_echec(self, revid, erreur):
        self._scores_encours -= 1
        # Seule une limite passagère mérite un nouvel essai.
        if isinstance(erreur, LimiteAtteinte):
            self.a_noter.append(revid)

    def _relire(self):
        """Retire ce qui a été annulé ou supprimé ailleurs, le plus risqué d'abord."""
        if self.pause:
            return
        # Sans connexion, le budget de requêtes ne permet qu'un lot par minute.
        self._relire_lots(None if self.client.connecte else 50)

    def _relire_lots(self, limite=None):
        revids = [*self.file.de_cote, *(m.revid for m in self.file.visibles())][:limite]
        for i in range(0, len(revids), 50):
            lot = revids[i:i + 50]
            self.executeur.lancer(
                lambda lot=lot: source.relire(self.client, lot), self._recevoir_relecture
            )

    def _actualiser(self):
        """F5 : relit le flux, la liste entière et la modification affichée."""
        self._lire_flux()
        self._relire_lots()
        if self.courante and not self.courante.supprimee:
            self._recharger()

    def _recevoir_relecture(self, resultat):
        self.file.actualiser(*resultat)
        self._actualiser_liste()

    def _charger_operateur(self):
        """Lit les droits du compte, déjà connecté par la fenêtre d'authentification."""
        nom = "Démonstration" if self.demo else self.reglages.utilisateur
        self.operateur = None
        self.bouton_compte.changer(
            texte=nom if self.client.connecte else "Se connecter")
        self.segments_essai.hide()
        self._actualiser_commandes()
        if not nom:
            return
        if not self.client.connecte:
            nom = nom.split("@")[0]

        def recevoir(compte):
            if connecte != self.client.connecte:  # déconnexion entre-temps
                return
            self.operateur = compte
            if compte is None:
                self.bouton_compte.changer(texte=f"{nom} : introuvable")
            elif self.client.connecte:
                self.bouton_compte.changer(texte=compte.nom)
                self.segments_essai.setVisible(not self.demo)
                self._lire_retours()
                self._lire_notifications()
                if "edit" not in compte.droits:
                    self.annonce.montrer(
                        "Cette connexion par le navigateur ne permet pas de modifier."
                        if self.client.par_navigateur else
                        "Ce mot de passe de robot ne permet pas de modifier. Coche ses droits "
                        "sur Spécial:BotPasswords.", durable=True)
            self._afficher_fiche()

        connecte = self.client.connecte
        self.executeur.lancer(
            lambda: source.compte_connecte(self.client) if connecte
            else source.compte_operateur(self.client, nom),
            recevoir,
            lambda _: QTimer.singleShot(15_000, self._charger_operateur),
        )

    # --- actions sur frwiki ---------------------------------------------------

    def _choisir_essai(self, essai):
        self.reglages.essai = essai
        self.reglages.enregistrer()
        self.annonce.montrer(
            "Mode essai : les actions sont décrites, rien n'est publié." if essai
            else "Mode réel : tes actions sont publiées tout de suite sur frwiki."
        )

    def _agir(self, vandalisme=False, motif=None):
        m, dossier = self.courante, self.dossier_affiche
        if not m:
            return
        if not self.client.connecte or not self.operateur:
            self._demander_compte()
            return
        if not dossier or time.monotonic() - self._diff_visible_depuis < DELAI_LECTURE:
            return
        if m.supprimee:
            self.annonce.montrer("Cette page n'existe plus.")
            return
        if not dossier.serie:
            self.annonce.montrer("Modification trop ancienne : passe par l'historique.")
            return
        decision = choisir_action(self.operateur.droits, dossier.serie)
        if decision.action is Action.AUCUNE:
            self.annonce.montrer(decision.motif)
            return
        auteur = self.file.auteurs.get(m.auteur)
        soi_meme = m.auteur == self.operateur.nom
        if soi_meme:
            question = "C'est ta propre modification. L'annuler ?"
        elif auteur and auteur.de_confiance:
            question = f"«\u00a0{m.auteur}\u00a0» est un compte de confiance. Continuer ?"
        else:
            question = ""
        if question and not confirmer(self, question):
            return
        if self.courante is not m:  # la liste a pu changer pendant la question
            return
        demande = Demande(m, dossier.serie, dossier.avertissements,
                          vandalisme and not soi_meme, None if soi_meme else motif)
        droits = self.operateur.droits
        essai = self.demo or self.reglages.essai
        if not self._message_accepte(m, message_prevu(demande)) or self.courante is not m:
            return
        self._suivante()
        self._publier(lambda: executer(self.client, demande, droits, essai),
                      lambda bilan: self._action_faite(m, bilan),
                      lambda erreur: self._action_en_echec(m, erreur))

    def _marquer_relue(self):
        """Relue sur frwiki avec le droit `patrol`, sinon seulement dans Vigie."""
        m, dossier = self.courante, self.dossier_affiche
        if not m:
            return
        if not self.client.connecte or not self._peut("patrol") or m.supprimee:
            m.relue = True
            self._suivante()
            texte = "Marquée comme lue dans Vigie."
            if self.client.connecte and not m.supprimee and not self._relecture_expliquee:
                self._relecture_expliquee = True  # une fois suffit
                texte += (" Pour l'indiquer aussi sur frwiki, il faut le droit de relire : les "
                          "autopatrouillés et les administrateurs l'ont, un mot de passe de robot "
                          "doit l'accorder.")
            self.annonce.montrer(texte)
            return
        if not dossier or time.monotonic() - self._diff_visible_depuis < DELAI_LECTURE:
            return
        revids = m.versions_lues(dossier.versions, dossier.serie) if dossier.serie else [m.revid]
        essai = self.demo or self.reglages.essai
        m.relue = True
        self._suivante()
        self._publier(lambda: marquer_relues(self.client, m.page, revids, essai),
                      lambda bilan: self._action_faite(m, bilan, "relue"),
                      lambda erreur: self._relecture_en_echec(m, erreur))

    def _relecture_en_echec(self, m, erreur):
        m.relue = False
        self._action_en_echec(m, erreur, "relue")

    def _publier(self, fonction, suite, echec):
        self._actions_encours += 1
        self.executeur.lancer(fonction, suite, echec, priorite=5)

    def _noter_acte(self, cible, icone, texte, lien, echec=False, incident=False, retour=None):
        self.actes.append(Acte(cible, texte, lien, icone, echec, incident, datetime.now(), retour))
        self._remplir_actes()

    def _remplir_actes(self):
        self.panneau_actes.remplir(self.actes, self.retours_anciens)
        self.commandes.permettre(annuler_dernier=self._dernier_retour())

    def _dernier_retour(self):
        return next((a for a in fusionner(self.actes, self.retours_anciens) if a.retour), None)

    def _annuler_dernier(self):
        acte = self._dernier_retour()
        if acte:
            self._retablir(acte)
        else:
            self.annonce.montrer("Aucune de tes révocations récentes ne peut être annulée.")

    def _retablir(self, acte):
        """Revient sur une révocation de l'opérateur, et sur le message qui l'accompagnait."""
        if not self._autorise("edit"):
            return
        essai = self.demo or self.reglages.essai
        boite = DialogueRetablissement(self, acte, essai)
        if boite.exec() != QDialog.DialogCode.Accepted:
            return
        r = acte.retour
        if not any(a.retour == r for a in [*self.actes, *self.retours_anciens]):
            return  # la liste a pu changer pendant la question
        demande = r if boite.retrait.isChecked() else replace(r, message=None)
        operateur = self.operateur.nom
        lien = {"title": r.page, "action": "history"}
        self._marquer_acte(r, retour=None)  # un seul départ

        def fait(bilan):
            self._actions_encours -= 1
            if essai:
                self._marquer_acte(r, retour=r)
            else:
                self._marquer_acte(r, revenu=True)
                self._oublier_compte(r.compte)
            self._noter_bilan(r.page, "retour", bilan, lien)
            voir = ("Voir", lambda: self._ouvrir(diff=bilan.revid)) if bilan.revid else ()
            self.annonce.montrer(bilan.texte, *voir, durable=bilan.incident)

        def rate(erreur):
            self._actions_encours -= 1
            if getattr(erreur, "code", "") != "perime":
                self._marquer_acte(r, retour=r)
            journal.noter("Action", f"« {r.page} » : {erreur}", "eleve")
            self._noter_acte(r.page, "retour", f"{erreur}.", lien, True)
            self.annonce.montrer(f"«\u00a0{r.page}\u00a0» : {erreur}.", "Historique",
                                 lambda: self._ouvrir(**lien), durable=True)

        self._publier(lambda: retablir(self.client, demande, operateur, essai), fait, rate)

    def _marquer_acte(self, r, **etat):
        self.actes = marquer(self.actes, r, **etat)
        self.retours_anciens = marquer(self.retours_anciens, r, **etat)
        self._remplir_actes()

    def _noter_bilan(self, cible, icone, bilan, lien, retour=None):
        """`lien` : page à ouvrir depuis le panneau si rien n'a été publié."""
        self._noter_acte(cible, icone, bilan.texte,
                         {"diff": bilan.revid} if bilan.revid else lien, incident=bilan.incident,
                         retour=retour)
        journal.noter("Action", bilan.texte, "moyen" if bilan.incident else "direct")

    def _action_faite(self, m, bilan, icone="retour"):
        self._actions_encours -= 1
        retour = (Retablissement(m.page, bilan.revid, m.auteur if bilan.message else "", bilan.message)
                  if icone == "retour" and bilan.revid else None)
        self._noter_bilan(m.page, icone, bilan, {"title": bilan.page or m.page, "action": "history"},
                          retour)
        self.contributions.pop(m.auteur, None)
        if bilan.a_bloquer:
            bouton = "Bloquer" if self._peut("block") else "Signaler"
            self.annonce.montrer(
                f"{bilan.texte} Ce compte avait déjà reçu un dernier avertissement.", bouton,
                lambda: self._bloquer(m), durable=True)
        elif bilan.revid:
            self.annonce.montrer(bilan.texte, "Voir", lambda: self._ouvrir(diff=bilan.revid),
                                 durable=bilan.incident)
        else:
            self.annonce.montrer(bilan.texte, durable=bilan.incident)

    def _action_en_echec(self, m, erreur, icone="retour"):
        """Rien n'est sûr d'être publié : la modification revient dans la liste."""
        self._actions_encours -= 1
        journal.noter("Action", f"« {m.page} » : {erreur}", "eleve")
        self._noter_acte(m.page, icone, f"{erreur}.", {"title": m.page, "action": "history"}, True)
        self.dossiers.pop(m.revid, None)
        self.parcours = [x for x in self.parcours if x is not m]
        self.file.remettre(m)
        self._actualiser_liste()
        self.annonce.montrer(f"«\u00a0{m.page}\u00a0» : {erreur}.", "Historique",
                             lambda: self._ouvrir(title=m.page, action="history"), durable=True)

    def _motiver_sous_icone(self):
        self._choisir_motif(self.icones["motiver"])

    def _derouler(self, menu, bouton):
        """Ouvre `menu` sous `bouton`, ou sur le diff si son panneau est masqué."""
        if bouton.isVisible() and not bouton.visibleRegion().isEmpty():
            point = bouton.mapToGlobal(QPoint(0, bouton.height() + 4))
        else:
            point = self.texte.mapToGlobal(QPoint(26, 16))
        menu.exec(point)

    def _choisir_motif(self, bouton=None):
        if not self.client.connecte:
            self._demander_compte()
            return
        m = self.courante
        if not m or not self.dossier_affiche:
            return
        menu = self._menu()
        menu.setObjectName("choix")
        self._remplir_motifs(menu)
        self._derouler(menu, bouton or self.volet.motiver)
        menu.deleteLater()

    def _remplir_motifs(self, menu):
        m = self.courante
        menu.addAction("Retour et message de bonne foi").setEnabled(False)
        for i, motif in enumerate(self._motifs(), 1):
            a = menu.addAction(self._numeroter(i, motif.libelle))
            a.triggered.connect(lambda _=False, x=motif: self._agir_si(m, x))
        a = menu.addAction("&0   Autre motif…")
        a.triggered.connect(lambda: self._rediger_motif(m))
        menu.addSeparator()
        menu.addAction("Ajouter un message…").triggered.connect(self._configurer)

    def _motifs(self):
        return MOTIFS + [Motif(p.nom, p.motif, message=p.message)
                         for p in self._personnels("avertissement")]

    @staticmethod
    def _numeroter(i, libelle):
        # Une esperluette seule soulignerait la lettre suivante.
        return f"{'&' if i < 10 else ''}{i}   {libelle.replace('&', '&&')}"

    def _personnels(self, genre):
        return [p for p in self.messages if p.genre == genre]

    def _configurer(self):
        self.messages = configurer(self, self.messages, self._apercevoir)

    def _agir_si(self, m, motif):
        if self.courante is m:
            self._agir(motif=motif)

    def _rediger_motif(self, m):
        boite = DialogueMotif(self)
        if boite.exec() == QDialog.DialogCode.Accepted:
            self._agir_si(m, boite.motif)

    # --- messages seuls -------------------------------------------------------

    def _apercevoir(self, parent, message, compte="Exemple", envoyer=False):
        boite = DialogueApercu(parent, self.client, self.executeur, message, compte, envoyer)
        return boite.exec() == QDialog.DialogCode.Accepted

    def _message_accepte(self, m, message):
        """Montre le message avant l'envoi, si l'opérateur l'a demandé."""
        if not message or not self.reglages.apercu:
            return True
        return self._apercevoir(self, message, m.auteur, envoyer=True)

    def _apercu_pour(self, m):
        return lambda parent, message: self._apercevoir(parent, message, m.auteur)

    def _basculer_apercu(self):
        self.reglages.apercu = not self.reglages.apercu
        self.reglages.enregistrer()

    def _peut_ecrire_a(self, m):
        if not self.client.connecte or not self.operateur:
            self._demander_compte()
            return False
        return bool(m) and m.auteur not in (AUTEUR_MASQUE, self.operateur.nom)

    def _choisir_message(self):
        """Menu des messages envoyés sans revenir sur la modification."""
        m, dossier = self.courante, self.dossier_affiche
        if not self._peut_ecrire_a(m) or not dossier:
            return
        revid = dossier.serie.derniere if dossier.serie else m.revid
        menu = self._menu()
        menu.setObjectName("choix")
        menu.addAction("Message seul, sans toucher à la page").setEnabled(False)
        vandalisme = message_vandalisme(m.page, dossier.avertissements)
        a = menu.addAction(f"&1   {vandalisme.titre}" if vandalisme
                           else "Dernier avertissement déjà reçu")
        a.setEnabled(bool(vandalisme))
        a.triggered.connect(lambda: self._envoyer(m, vandalisme, dossier.avertissements))
        for i, motif in enumerate(self._motifs(), 2):
            a = menu.addAction(self._numeroter(i, motif.libelle))
            a.triggered.connect(lambda _=False, x=motif: self._envoyer(
                m, message_motif(m, revid, x), dossier.avertissements))

        def libre():
            boite = DialogueMotif(self, retour=False)
            if boite.exec() == QDialog.DialogCode.Accepted:
                self._envoyer(m, message_motif(m, revid, boite.motif), dossier.avertissements)

        menu.addAction("&0   Autre motif…").triggered.connect(libre)
        self._derouler(menu, self.volet.message)
        menu.deleteLater()

    def _accueillir(self):
        m = self.courante
        if (not self._peut_ecrire_a(m) or not self.dossier_affiche
                or time.monotonic() - self._diff_visible_depuis < DELAI_LECTURE):
            return
        personnels = self._personnels("accueil")
        if not personnels:
            self._envoyer(m, message_accueil(m), accueil=True)
            return
        menu = self._menu()
        menu.setObjectName("choix")
        menu.addAction("Message d'accueil").setEnabled(False)
        for i, p in enumerate([*personnels, None], 1):
            message = message_accueil(m, p)
            menu.addAction(self._numeroter(i, message.titre)).triggered.connect(
                lambda _=False, x=message: self._envoyer(m, x, accueil=True))
        self._derouler(menu, self.volet.accueillir)
        menu.deleteLater()

    def _envoyer(self, m, message, recus=None, accueil=False):
        if m.auteur in self._envois:
            self.annonce.montrer(f"Un message à «\u00a0{m.auteur}\u00a0» est déjà en train de partir.")
            return
        auteur = self.file.auteurs.get(m.auteur)
        if auteur and auteur.de_confiance and not confirmer(
                self, f"«\u00a0{m.auteur}\u00a0» est un compte de confiance. Continuer ?"):
            return
        if not self._message_accepte(m, message):
            return
        envoi = Envoi(m.auteur, message, recus or Avertissements(), accueil)
        essai = self.demo or self.reglages.essai
        discussion = f"Discussion utilisateur:{m.auteur}"
        self._envois.add(m.auteur)

        def fait(bilan):
            self._actions_encours -= 1
            self._envois.discard(m.auteur)
            self._noter_bilan(m.auteur, "discussion", bilan, {"title": discussion})
            if not bilan.revid:
                self.annonce.montrer(bilan.texte)
                return
            self.annonce.montrer(bilan.texte, "Voir", lambda: self._ouvrir(diff=bilan.revid))
            self._oublier_compte(m.auteur)

        def rate(erreur):
            self._actions_encours -= 1
            self._envois.discard(m.auteur)
            journal.noter("Action", f"{m.auteur} : {erreur}", "eleve")
            self._noter_acte(m.auteur, "discussion", f"{erreur}.", {"title": discussion}, True)
            self.annonce.montrer(f"«\u00a0{m.auteur}\u00a0» : {erreur}.", "Discussion",
                                 lambda: self._ouvrir(title=discussion), durable=True)

        self._publier(lambda: envoyer(self.client, envoi, essai), fait, rate)

    def _oublier_compte(self, nom):
        """Relit ce compte : ses avertissements ont changé."""
        if not nom:
            return
        for revid in list(self.dossiers):
            connue = self.file.trouver(revid)
            if connue is None or connue.auteur == nom:
                del self.dossiers[revid]
        if self.courante and self.courante.auteur == nom:
            self._montrer(self.courante)

    # --- journal et suivis ----------------------------------------------------

    def _montrer_actes(self):
        self._montrer_panneau(self.atelier.panneaux["actes"], True)

    def _ouvrir_mes_contributions(self):
        if self.operateur:
            self._ouvrir(title=f"Spécial:Contributions/{self.operateur.nom}")

    def _lire_retours(self):
        """Tes annulations d'avant l'ouverture, pour que le panneau ne parte pas de rien."""
        compte = self.client.utilisateur

        def recevoir(liste):
            if self.client.connecte and self.client.utilisateur == compte:
                self.retours_anciens = [Acte.depuis_retour(m) for m in liste]
                self._remplir_actes()

        self.executeur.lancer(
            lambda: source.retours(self.client, self.operateur.nom), recevoir,
            lambda e: journal.noter("Compte", f"tes retours précédents non lus : {e}", "moyen"))

    # --- contributeurs annulés et notifications -------------------------------

    def _lire_annules(self):
        if not self.client.identifie:
            return

        def recevoir(annulees):
            self.file.annulees = annulees
            self.vue.viewport().update()
            self._afficher_fiche()

        self.executeur.lancer(
            lambda: source.comptes_annules(self.client), recevoir,
            lambda e: journal.noter("Compte", f"comptes annulés récemment non lus : {e}", "moyen"))

    def _basculer_notifications(self):
        self.reglages.notifications = not self.reglages.notifications
        self.reglages.enregistrer()
        self.notification.hide()
        self._lire_notifications()

    def _lire_notifications(self):
        if not self.client.connecte or not self.reglages.notifications:
            return
        compte, refusees = self.client.utilisateur, self._notifications_refusees

        def lire():
            if not refusees:
                try:
                    return source.notifications(self.client), False
                except ErreurApi as e:
                    if e.code != "permissiondenied":
                        raise
            return None, source.message_recu(self.client)

        def recevoir(lu):
            if not self.client.connecte or self.client.utilisateur != compte:
                return
            liste, message = lu
            if liste is not None:
                self._annoncer_notifications(liste)
                return
            if not self._notifications_refusees:
                self._notifications_refusees = True
                journal.noter("Compte", "cette connexion ne donne pas accès à tes notifications "
                              "(droit « Afficher mes notifications ») : seuls les messages sur ta "
                              "page de discussion sont signalés", "moyen")
            if message and not self._message_annonce:
                self._notifier("Tu as un nouveau message sur ta page de discussion.",
                               self._ouvrir_ma_discussion)
            self._message_annonce = message

        self.executeur.lancer(
            lire, recevoir,
            lambda e: journal.noter("Compte", f"notifications non lues : {e}", "moyen"))

    def _annoncer_notifications(self, liste):
        vue = self.reglages.notification_vue
        nouvelles = [n for n in liste if n.numero > vue]
        if not nouvelles:
            return
        self.reglages.notification_vue = nouvelles[0].numero
        self.reglages.enregistrer()
        derniere = next((n for n in nouvelles if n.message), nouvelles[0])
        if len(nouvelles) == 1:
            self._notifier(derniere.texte, lambda: self._ouvrir_notification(derniere))
        else:
            nombre = "Au moins 20" if len(nouvelles) >= 20 else len(nouvelles)
            self._notifier(f"{nombre} notifications non lues. {derniere.texte}",
                           lambda: self._ouvrir(title="Spécial:Notifications"))

    def _notifier(self, texte, action):
        journal.noter("Compte", texte, "direct")
        self.notification.montrer(texte, "Voir", action, durable=True)
        QApplication.alert(self)  # signale la fenêtre si une autre est devant

    def _ouvrir_notification(self, n):
        if n.adresse and not self.demo:
            QDesktopServices.openUrl(QUrl(n.adresse))
        else:
            self._ouvrir(title="Spécial:Notifications")

    def _ouvrir_ma_discussion(self):
        self._ouvrir(title=f"Discussion utilisateur:{self.client.utilisateur.split('@')[0]}")

    def _montrer_suivis(self):
        DialogueSuivis(self, self.file.suivis, self._changer_suivi).exec()

    def _changer_suivi(self, genre, nom):
        suivi = self.file.suivis.basculer(genre, nom)
        if suivi and genre == "comptes":
            self.file.ignores.discard(nom)
        try:
            self.file.suivis.enregistrer()
        except OSError as e:
            self.annonce.montrer(f"Suivi non enregistré : {e.strerror or e}.", durable=True)
        self._actualiser_liste()
        self._actualiser_commandes()
        return suivi

    def _suivre(self, genre):
        m = self.courante
        nom = m and (m.auteur if genre == "comptes" else m.page)
        if not nom or nom == AUTEUR_MASQUE:
            return
        suivi = self._changer_suivi(genre, nom)
        self.annonce.montrer(f"Tu suis «\u00a0{nom}\u00a0»." if suivi
                             else f"Tu ne suis plus «\u00a0{nom}\u00a0».")

    def _signaler_suivis(self, nouvelles):
        for m in nouvelles:
            if self.file.suivis.suit(m):
                texte = f"«\u00a0{m.page}\u00a0» vient d'être modifiée par «\u00a0{m.auteur}\u00a0»"
                journal.noter("Suivi", texte, "direct")
                if not self.annonce.isVisible():  # un compte rendu d'action passe avant
                    self.annonce.montrer(f"{texte}.", "Ouvrir",
                                         lambda m=m: self._ouvrir_dans_onglet(m))

    # --- contributions du compte ----------------------------------------------

    def _lire_contributions(self, m):
        self._lire_du_compte(
            m, self.contributions, "contributions",
            lambda: source.contributions(self.client, m.auteur, m.temporaire),
            lambda liste: self.volet.montrer_contributions(m, liste))

    def _lire_filtres(self, m):
        self._lire_du_compte(m, self.filtres, "filtres déclenchés",
                             lambda: source.filtres(self.client, m.auteur),
                             self.volet.montrer_filtres)

    def _ouvrir_filtre(self, declenchement):
        if declenchement:
            self._ouvrir(title=f"Special:AbuseLog/{declenchement.numero}")
        elif self.courante:
            self._ouvrir(title="Special:AbuseLog", wpSearchUser=self.courante.auteur)

    def _lire_du_compte(self, m, cache, quoi, lire, montrer):
        """Montre ce que `lire` donne du compte affiché, lu au plus une fois par minute."""
        garde = cache.get(m.auteur)
        montrer(garde and garde[1])
        if (m.auteur == AUTEUR_MASQUE or not self.client.identifie
                or garde and time.monotonic() - garde[0] < FRAICHEUR):
            return

        def recevoir(liste):
            cache[m.auteur] = (time.monotonic(), liste)
            while len(cache) > 50:
                cache.pop(next(iter(cache)))
            if self.courante is m:
                montrer(liste)

        self.executeur.lancer(
            lire, recevoir,
            lambda e: journal.noter("Compte", f"{quoi} de {m.auteur} : lecture impossible, {e}",
                                    "moyen"), priorite=1)

    # --- suppression et blocage -----------------------------------------------

    def _peut(self, droit):
        return bool(self.operateur) and droit in self.operateur.droits

    def _autorise(self, droit):
        """Vrai si l'action, ou sa demande aux administrateurs, est possible."""
        if not self.client.connecte or not self.operateur:
            self._demander_compte()
            return False
        if "sysop" in self.operateur.groupes and not self._peut(droit):
            nom = {"delete": "supprimer", "block": "bloquer", "move": "renommer une page",
                   "protect": "protéger une page", "edit": "modifier une page"}[droit]
            if self.client.par_navigateur:
                self.annonce.montrer(
                    f"La connexion par le navigateur ne permet pas de {nom}. Connecte-toi avec "
                    "ton mot de passe pour cette action.",
                    "Changer de compte", self._demander_compte, durable=True)
                return False
            self.annonce.montrer(
                f"Ton mot de passe de robot ne permet pas de {nom}. Coche ce droit puis "
                "reconnecte-toi.", "Ouvrir", lambda: QDesktopServices.openUrl(QUrl(ROBOTS)),
                durable=True)
            return False
        return True

    def _supprimer(self):
        m, dossier = self.courante, self.dossier_affiche
        if not self._autorise("delete") or not m or not dossier:
            return
        if m.supprimee:
            self.annonce.montrer("Cette page n'existe plus.")
            return
        if not dossier.serie or dossier.serie.base != 0:
            self.annonce.montrer("S ne sert qu'aux pages créées par le compte affiché.")
            return
        droits, essai = self.operateur.droits, self.demo or self.reglages.essai
        boite = DialogueSuppression(self, m, dossier.versions, dossier.avertissements,
                                    "delete" in droits, essai, self._personnels("suppression"),
                                    self._apercu_pour(m))
        if boite.exec() != QDialog.DialogCode.Accepted:
            return
        demande = DemandeSuppression(
            m, dossier.versions[0]["revid"], boite.critere(), self.operateur.nom,
            boite.prevenir.isChecked(), dossier.avertissements)
        if self.courante is m:
            self._suivante()
        self._publier(lambda: supprimer(self.client, demande, droits, essai),
                      lambda bilan: self._action_faite(m, bilan, "corbeille"),
                      lambda erreur: self._action_en_echec(m, erreur, "corbeille"))

    def _renvoyer_au_brouillon(self):
        m, dossier = self.courante, self.dossier_affiche
        if not self._autorise("move") or not m or not dossier:
            return
        refus = ("Cette page n'existe plus." if m.supprimee
                 else "Ton compte n'a pas le droit de renommer une page." if not self._peut("move")
                 else "Maj+B ne sert que pour une création de page."
                 if not est_creation(dossier.serie) else refus_brouillon(m, dossier.versions))
        if refus:
            self.annonce.montrer(refus)
            return
        droits, essai = self.operateur.droits, self.demo or self.reglages.essai
        nom = createur(dossier.versions)
        boite = DialogueBrouillon(self, m, dossier.versions, nom, "suppressredirect" in droits,
                                  essai)
        if boite.exec() != QDialog.DialogCode.Accepted:
            return
        demande = DemandeBrouillon(m, dossier.versions[0]["revid"], nom, boite.motif(),
                                   self.operateur.nom, boite.redirection.isChecked())
        if self.courante is m:
            self._suivante()
        self._publier(lambda: renvoyer_au_brouillon(self.client, demande, droits, essai),
                      lambda bilan: self._action_faite(m, bilan, "brouillon"),
                      lambda erreur: self._action_en_echec(m, erreur, "brouillon"))

    def _proteger(self):
        """Lit la protection en place, puis demande laquelle poser."""
        m = self.courante
        if not self._autorise("protect") or not m:
            return
        if not self._peut("protect"):
            if m.supprimee:
                self.annonce.montrer("Cette page n'existe plus.")
                return
            essai = self.demo or self.reglages.essai
            instable = self._instabilite(m)
            boite = DialogueDemandeProtection(self, m.page, essai, str(instable or ""))
            if boite.exec() == QDialog.DialogCode.Accepted:
                motif = boite.motif()
                self._publier_protection(
                    m, lambda: demander_protection(self.client, m.page, motif, essai))
            return

        def lire():
            return source.protections(self.client, m.page), not source.existe(self.client, m.page)

        self.executeur.lancer(
            lire, lambda lu: self._choisir_protection(m, *lu),
            lambda e: self.annonce.montrer(f"«\u00a0{m.page}\u00a0» : {e}."), priorite=4)

    def _choisir_protection(self, m, vues, creation):
        # L'opérateur a pu passer à autre chose ou ouvrir une boîte pendant la lecture.
        if self.courante is not m or QApplication.activeModalWidget() or not self._peut("protect"):
            return
        essai = self.demo or self.reglages.essai
        boite = DialogueProtection(self, m.page, creation, vues, essai)
        if boite.exec() == QDialog.DialogCode.Accepted:
            demande = boite.demande()
            self._publier_protection(m, lambda: proteger(self.client, demande, essai))

    def _instabilite(self, m):
        """Révocations répétées qui justifient de proposer une protection, ou None."""
        dossier = self.dossier_affiche
        if not dossier or m.supprimee or m.page in self.pages_traitees:
            return None
        return dossier.instabilite

    def _publier_protection(self, m, fonction):
        lien = {"title": "Spécial:Journal/protect", "page": m.page}
        essai = self.demo or self.reglages.essai

        def fait(bilan):
            self._actions_encours -= 1
            self._noter_bilan(m.page, "proteger", bilan, lien)
            self.annonce.montrer(bilan.texte, durable=bilan.incident)
            if not essai:
                self.pages_traitees.add(m.page)
                self._afficher_fiche()

        def echec(erreur):
            self._actions_encours -= 1
            texte = f"«\u00a0{m.page}\u00a0» : {erreur}."
            journal.noter("Action", texte, "eleve")
            self._noter_acte(m.page, "proteger", f"{erreur}.", lien, True)
            self.annonce.montrer(texte, "Journal", lambda: self._ouvrir(**lien), durable=True)

        self._publier(fonction, fait, echec)

    def _bloquer(self, m):
        if not self._autorise("block") or not m or m.auteur == AUTEUR_MASQUE:
            return
        if m.auteur == self.operateur.nom:
            self.annonce.montrer("C'est ton propre compte.")
            return
        auteur = self.file.auteurs.get(m.auteur)
        if auteur and auteur.de_confiance and not confirmer(
                self, f"«\u00a0{m.auteur}\u00a0» est un compte de confiance. Continuer ?"):
            return
        essai = self.demo or self.reglages.essai
        directe = self._peut("block")
        boite = (DialogueBlocage(self, m, essai, self._personnels("blocage"),
                                 self._apercu_pour(m)) if directe
                 else DialogueSignalement(self, m, essai, self._personnels("signalement")))
        if boite.exec() != QDialog.DialogCode.Accepted:
            return
        if directe:
            demande = boite.demande()
            fonction = lambda: bloquer(self.client, demande, essai)  # noqa: E731
        else:
            signalement = Signalement(m, boite.motif())
            fonction = lambda: signaler(self.client, signalement, essai)  # noqa: E731
        self._publier(fonction, lambda bilan: self._blocage_fait(m, bilan),
                      lambda erreur: self._blocage_en_echec(m, erreur))

    def _blocage_fait(self, m, bilan):
        self._actions_encours -= 1
        self._noter_bilan(m.auteur, "bloquer", bilan, {
            "title": "Spécial:Journal/block", "page": f"Utilisateur:{m.auteur}"})
        self.file.auteurs.pop(m.auteur, None)  # relu, pour afficher son nouvel état
        self.annonce.montrer(bilan.texte, durable=bilan.incident)

    def _blocage_en_echec(self, m, erreur):
        self._actions_encours -= 1
        journal.noter("Action", f"{m.auteur} : {erreur}", "eleve")
        self._noter_acte(m.auteur, "bloquer", f"{erreur}.", {
            "title": "Spécial:Journal/block", "page": f"Utilisateur:{m.auteur}"}, True)
        self.annonce.montrer(f"«\u00a0{m.auteur}\u00a0» : {erreur}.", "Journal", lambda: self._ouvrir(
            title="Spécial:Journal/block", page=f"Utilisateur:{m.auteur}"), durable=True)

    # --- liste ----------------------------------------------------------------

    def _actualiser_liste(self):
        r = self.reglages
        lignes = self.file.visibles(r.par_risque, r.score_min, r.articles_seuls, r.confiance,
                                    r.creations_seules)
        barre = self.vue.verticalScrollBar()
        position = barre.value()
        choix = self.vue.selectionModel()
        choix.blockSignals(True)
        self.modele.remplacer(lignes)
        rang = self.modele.rang(self.courante.revid) if self.courante else -1
        if rang >= 0:
            choix.setCurrentIndex(
                self.modele.index(rang), QItemSelectionModel.SelectionFlag.ClearAndSelect
            )
        choix.blockSignals(False)
        barre.setValue(position)
        self.vue.viewport().update()
        if not lignes:
            self.liste_vide.setText(
                "Rien à examiner pour l'instant.\nLes nouvelles modifications s'afficheront ici."
            )
        if lignes and self.pile_liste.currentIndex() == 0:
            self.pile_liste.setCurrentIndex(1)
            self.vue.setFocus()
        elif not lignes:
            self.pile_liste.setCurrentIndex(0)
        if lignes and not self.courante:
            self.titre.setText("Choisis une modification")
            self.sous_titre.setText("Espace ouvre la première de la liste.")
        self._rafraichir_ages()
        self._signaler_changement()
        self._actualiser_commandes()

    def _rafraichir_ages(self):
        n = len(self.modele.lignes)
        s = "s" if n > 1 else ""
        self.compteur.setText(f"{n} nouvelle{s} page{s}" if self.reglages.creations_seules
                              else f"{n} à examiner")
        self.bouton_vider.setEnabled(n > 0)
        limite = self.client.limiteur
        self.compteur.setToolTip(
            f"{limite.utilises()} requêtes sur {limite.budget} dans la dernière minute"
        )
        self.vue.viewport().update()

    def _signaler_changement(self):
        """Prévient si la modification affichée a été dépassée entre-temps."""
        m = self.courante
        if not m or m.revid in self.file.modifications or m in self.parcours:
            return
        if m.supprimee:
            self._avertir("Cette page vient d'être supprimée.")
            self._afficher_fiche()  # sans les boutons qui n'ont plus d'objet
            return
        if self.file.suite(m):
            self._avertir("Ce compte vient de modifier encore la page. F5 affiche la suite.")
        elif m.revid not in self.file.de_cote:
            self._avertir("Cette modification vient d'être annulée ou dépassée.")
        elif m.deja_annulee:
            self._avertir("Cette modification est déjà annulée.")

    def _avertir(self, texte):
        self.avis.setText(texte)
        self.cadre_avis.setVisible(bool(texte))

    def _selection(self, index, _ancien=None):
        m = index.data(ModeleListe.ROLE) if index.isValid() else None
        if m and (not self.courante or m.revid != self.courante.revid):
            if self.onglet:  # une ligne choisie s'affiche toujours dans le flux
                self.onglet = None
                self.barre_onglets.regler(self.onglets, None)
            self._montrer(m)

    def _aller_au_rang(self, rang):
        if self.modele.lignes:
            rang = min(rang, len(self.modele.lignes) - 1)
            self.vue.setCurrentIndex(self.modele.index(rang))
        else:
            self._montrer(None)

    # --- onglets --------------------------------------------------------------

    def _menu_ligne(self, point):
        index = self.vue.indexAt(point)
        if not index.isValid():
            return
        m = index.data(ModeleListe.ROLE)
        menu = self._menu()
        menu.addAction("Garder dans un onglet").triggered.connect(lambda: self._garder_onglet(m))
        menu.exec(self.vue.viewport().mapToGlobal(point))
        menu.deleteLater()

    def _ouvrir_onglet(self):
        """Ouvre et affiche la suivante de la liste ; l'onglet quitté garde son contenu."""
        en_flux = self.en_flux if self.onglet else self.courante
        rang = self.modele.rang(en_flux.revid) if en_flux else -1
        lignes = self.modele.lignes
        # Après celle du flux, sinon la plus haute de la liste.
        suivantes = lignes[rang + 1:] + lignes[:max(0, rang)]
        if not suivantes:
            self.annonce.montrer("Rien d'autre à ouvrir dans la liste pour l'instant.")
            return
        self._ouvrir_dans_onglet(suivantes[0])

    def _ouvrir_dans_onglet(self, m):
        m = self.file.trouver(m.revid) or m
        if not any(x is m for x in self.onglets):
            self._garder_onglet(m)
        if any(x is m for x in self.onglets):  # sauf si le nombre d'onglets est atteint
            self._afficher_onglet(m)

    def _garder_onglet(self, m):
        """Sort `m` de la liste vers un onglet, sans changer ce qui est affiché."""
        if not m or m is self.onglet:
            return
        if len(self.onglets) >= ONGLETS_MAX:
            self.annonce.montrer(f"{ONGLETS_MAX} onglets au plus. Fermes-en un d'abord.")
            return
        rang = max(0, self.modele.rang(m.revid))
        self.file.mettre_de_cote(m)
        self.onglets.append(m)
        self.barre_onglets.regler(self.onglets, self.onglet)
        if self.en_flux is m:
            self.en_flux = None
        if self.courante is m:  # le flux passe à la suivante
            self._quitter_puis(rang)
        else:
            self._actualiser_liste()

    def _afficher_onglet(self, m):
        """Affiche l'onglet de `m`, ou le flux si `m` vaut None."""
        if m is self.onglet:
            return
        if self.onglet is None:
            self.en_flux = self.courante
        self._basculer_vers(m)

    def _basculer_vers(self, m):
        self.onglet = m
        self.barre_onglets.regler(self.onglets, m)
        cible = m or self.en_flux
        if m is None:
            self.en_flux = None
        self._montrer(cible)
        self._actualiser_liste()

    def _fermer_onglet(self, m):
        i = next(i for i, x in enumerate(self.onglets) if x is m)
        del self.onglets[i]
        self.file.de_cote.pop(m.revid, None)
        self.parcours = [x for x in self.parcours if x.revid != m.revid][-99:] + [m]
        if self.onglet is m:
            self._basculer_vers(self.onglets[min(i, len(self.onglets) - 1)]
                                if self.onglets else None)
        else:
            self.barre_onglets.regler(self.onglets, self.onglet)
            self._actualiser_commandes()

    def _fermer_affiche(self):
        if self.onglet:
            self._fermer_onglet(self.onglet)

    def _suivante(self):
        if self.onglet:
            self._fermer_onglet(self.onglet)
            return
        if not self.courante:
            self._aller_au_rang(0)
            return
        m = self.courante
        rang = max(0, self.modele.rang(m.revid))
        self.parcours = [x for x in self.parcours if x.revid != m.revid][-99:] + [m]
        self.file.retirer(m.revid)
        self._quitter_puis(rang)

    def _vider_liste(self):
        """Retire ce que la liste montre. Les onglets et ce que les filtres cachent restent."""
        retirees = list(self.modele.lignes)
        if not retirees:
            return
        for m in retirees:
            self.file.retirer(m.revid)
        if self.onglet:
            self.en_flux = None
            self._actualiser_liste()
        else:
            self._quitter_puis(0)

        def retablir():
            self.file.retablir(retirees)
            self._actualiser_liste()

        n = len(retirees)
        self.annonce.montrer("1 modification retirée de la liste." if n == 1
                             else f"{n} modifications retirées de la liste.", "Annuler", retablir)

    def _quitter_puis(self, rang):
        """Actualise la liste sans sélection, puis choisit la ligne `rang`."""
        self.courante = None
        self._actualiser_liste()
        self._aller_au_rang(rang)

    def _precedente(self):
        if not self.parcours:
            return
        m = self.parcours.pop()
        self.file.remettre(m)
        if self.onglet:
            self.onglet = None
            self.barre_onglets.regler(self.onglets, None)
        self._montrer(m)
        self._actualiser_liste()
        rang = self.modele.rang(m.revid)
        if rang >= 0:
            self.vue.scrollTo(self.modele.index(rang))

    def _ignorer(self):
        if self.onglet:
            self.file.ignorer(self.onglet.auteur)
            self._fermer_onglet(self.onglet)
            self._actualiser_liste()
            return
        rang = max(0, self.modele.rang(self.courante.revid))
        self.file.ignorer(self.courante.auteur)
        self._quitter_puis(rang)

    # --- modification affichée ------------------------------------------------

    def _montrer(self, m):
        self.courante = m
        self.dossier_affiche = None
        self._avertir("")
        if m is None:
            self.titre.setText("Tout est examiné")
            self.sous_titre.setText("Les nouvelles modifications apparaîtront dans la liste.")
            self.texte.clear()
            self.pile_texte.setCurrentWidget(self.accueil)
            self._montrer_details(False)
            return
        self.pile_texte.setCurrentWidget(self.texte)
        self._montrer_details(True)
        self.titre.setText(m.page)
        self.volet.montrer_contributions(m, None)
        self.volet.montrer_filtres(None)
        self.sous_titre.setText(m.commentaire or "Sans résumé de modification")
        self._poser_puces(m)
        self._afficher_fiche()
        garde = self.dossiers.get(m.revid)
        if garde and time.monotonic() - garde[0] < FRAICHEUR:
            self._recevoir_dossier(m, garde[1])
            return
        self.texte.setHtml(f'<p style="color:{self.c["discret"]}">Chargement du diff…</p>')
        self.executeur.lancer(
            lambda: source.dossier(self.client, m),
            lambda d: self._recevoir_dossier(m, d),
            lambda e: self._dossier_en_echec(m, e),
            priorite=3,
        )

    def _poser_puces(self, m):
        vider(self.puces)
        for genre in (genres.contribution(m), genres.espace(m)):
            self.puces.addWidget(Puce(genre.libelle, genre.ton, genre.icone))
        if m.relue:
            self.puces.addWidget(Puce("Relue", "faible", "coche"))
        self.puces.addWidget(Puce(f"il y a {il_y_a(m.date)}"))
        self.puces.addWidget(Puce(f"{ecart(m.ecart)} octets"))
        if m.mineure:
            self.puces.addWidget(Puce("Mineure"))
        for balise in sorted(m.balises):
            self.puces.addWidget(Puce(balise))

    def _montrer_details(self, visible):
        """Sans modification choisie, rien d'inutile ne reste à l'écran."""
        if not visible:
            vider(self.puces)
            self.volet.vider()
        self.segments_vue.setVisible(visible)
        self.barre_actions.setVisible(visible)
        self._actualiser_commandes()

    def _recevoir_dossier(self, m, dossier):
        self._garder(m, dossier)
        if not self.courante or self.courante.revid != m.revid:
            return
        self.dossier_affiche = dossier
        self._diff_visible_depuis = time.monotonic()
        self._poser_puces(m)
        self._afficher_diff()
        self._afficher_fiche()
        self._lire_statuts(dossier)
        self._lire_contributions(m)
        self._lire_filtres(m)
        self.texte.verticalScrollBar().setValue(0)
        serie = dossier.serie
        if serie and serie.nombre > 1:
            n = f"{serie.nombre}" if serie.complete else f"{serie.nombre} ou plus"
            self.puces.addWidget(Puce(f"{n} modifications réunies", "moyen"))
        instable = self._instabilite(m)
        if instable:  # visible même si le panneau « Agir » est replié
            puce = Puce("Page souvent annulée", "eleve", "proteger")
            puce.setToolTip(f"{instable}. Maj+P pour la protection.")
            self.puces.addWidget(puce)
        if m.supprimee:
            self._avertir("Cette page vient d'être supprimée.")
        elif serie and serie.annulee:
            self._avertir("Cette modification est déjà annulée.")
        elif serie and not serie.au_sommet:
            self._avertir("Un autre compte a modifié la page depuis. "
                          "Le diff montre seulement les modifications de ce compte.")
        self._precharger()

    def _lire_statuts(self, dossier):
        """Lit les comptes de l'historique affiché, pour y montrer leur statut."""
        noms = sorted({
            v["user"] for v in dossier.versions[:VERSIONS_MONTREES]
            if v.get("user") and not v.get("temp") and not v.get("anon")
            and v["user"] not in self.file.auteurs
        })
        if noms:
            self.executeur.lancer(lambda: source.auteurs(self.client, noms),
                                  lambda comptes: self._noter_auteurs(noms, comptes), priorite=2)

    def _dossier_en_echec(self, m, erreur):
        if self.courante is not m:
            return
        if isinstance(erreur, LimiteAtteinte):
            suite = "Le diff s'affichera tout seul."
            QTimer.singleShot(int(erreur.attente * 1000) + 500, lambda: self._reessayer(m))
        else:
            suite = "F5 pour réessayer."
        self.texte.setHtml(f"<p>{escape(str(erreur))}.</p><p>{suite}</p>")

    def _reessayer(self, m):
        if self.courante is m and not self.dossier_affiche:
            self._montrer(m)

    def _garder(self, m, dossier):
        self.dossiers[m.revid] = (time.monotonic(), dossier)
        if dossier.serie and m.creation != (dossier.serie.base == 0):
            m.creation = not m.creation  # l'historique fait foi
            QTimer.singleShot(0, self._actualiser_liste)
        while len(self.dossiers) > 30:
            self.dossiers.pop(next(iter(self.dossiers)))

    def _precharger(self):
        """Charge d'avance le diff que la touche Espace affichera."""
        if not self.client.identifie or not self.courante:
            return
        rang = self.modele.rang(self.courante.revid) + 1
        if rang >= len(self.modele.lignes):
            return
        m = self.modele.lignes[rang]
        if m.revid in self.dossiers or m.revid in self._prechargements:
            return
        self._prechargements.add(m.revid)

        def recevoir(d):
            self._prechargements.discard(m.revid)
            self._garder(m, d)

        self.executeur.lancer(
            lambda: source.dossier(self.client, m, fond=True), recevoir,
            lambda _: self._prechargements.discard(m.revid),
        )

    def _recharger(self):
        m = self.courante
        cible = self.file.suite(m) or m
        if self.onglet and cible is not m:  # l'onglet garde la version la plus récente
            self.file.de_cote.pop(m.revid, None)
            self.file.mettre_de_cote(cible)
            self.onglets = [cible if x is m else x for x in self.onglets]
            self.onglet = cible
            self.barre_onglets.regler(self.onglets, cible)
        self.dossiers.pop(cible.revid, None)
        self._montrer(cible)
        self._actualiser_liste()

    def _afficher_diff(self):
        if self.dossier_affiche:
            position = self.texte.verticalScrollBar().value()
            self.texte.setHtml(
                en_html(self.dossier_affiche.lignes, self.c, self.reglages.cote_a_cote)
            )
            self._equilibrer_colonnes()
            # Une fois la barre de défilement apparue, la place a pu changer.
            QTimer.singleShot(0, self._equilibrer_colonnes)
            self.texte.verticalScrollBar().setValue(position)

    def _equilibrer_colonnes(self):
        """Donne la même largeur aux deux versions, quel que soit leur contenu."""
        signe = QTextLength(QTextLength.Type.FixedLength, 26)
        place = (self.texte.viewport().width() - 2 * 26 - 6) // 2
        texte = QTextLength(QTextLength.Type.FixedLength, max(80, place))
        gouttiere = QTextLength(QTextLength.Type.FixedLength, 6)
        for table in self.texte.document().rootFrame().childFrames():
            if isinstance(table, QTextTable) and table.columns() == 5:
                f = table.format()
                f.setColumnWidthConstraints([signe, texte, gouttiere, signe, texte])
                table.setFormat(f)

    def _afficher_fiche(self):
        self._actualiser_commandes()
        m = self.courante
        if m:
            self.volet.montrer(m, self.file.risque(m), self.file.auteurs,
                               None if m.supprimee else self.dossier_affiche, self.operateur,
                               self.client.connecte, self._instabilite(m),
                               self.file.annulees.get(m.auteur, 0))

    # --- navigateur et boîtes de dialogue -------------------------------------

    def _ouvrir(self, **parametres):
        if self.demo:
            return
        requete = urllib.parse.urlencode({k: v for k, v in parametres.items() if v is not None})
        QDesktopServices.openUrl(QUrl.fromEncoded(f"{WIKI}/w/index.php?{requete}".encode()))

    def _ouvrir_compte(self, prefixe):
        if self.courante and self.courante.auteur != AUTEUR_MASQUE:
            self._ouvrir(title=prefixe + self.courante.auteur)

    def _aide(self):
        def entiere(puce):
            puce.reductible = False
            return puce

        boite = Fugace(self)
        boite.setWindowTitle("Aide")
        v = QVBoxLayout(boite)
        v.setContentsMargins(26, 22, 14, 20)
        v.setSpacing(16)
        contenu = QWidget(objectName="transparent")
        colonnes = QHBoxLayout(contenu)
        colonnes.setContentsMargins(0, 0, 12, 0)
        colonnes.setSpacing(44)
        defilement = QScrollArea()
        defilement.setWidgetResizable(True)
        defilement.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        defilement.setWidget(contenu)
        v.addWidget(defilement)
        gauche, droite = QVBoxLayout(), QVBoxLayout()
        gauche.setSpacing(16)
        droite.setSpacing(8)
        colonnes.addLayout(gauche)
        colonnes.addLayout(droite)
        gauche.addWidget(etiquette("Raccourcis clavier", "entete"))
        droite.addWidget(etiquette("Icônes", "entete"))
        for titre, liste in genres.LEGENDE:
            droite.addSpacing(8)
            droite.addWidget(etiquette(titre, "discret"))
            for g in liste:
                droite.addWidget(entiere(Puce(g.libelle, g.ton, g.icone)))
        droite.addStretch(1)
        grille = QGridLayout()
        grille.setHorizontalSpacing(18)
        grille.setVerticalSpacing(8)
        for i, (touche, effet) in enumerate(RACCOURCIS):
            grille.addWidget(entiere(Puce(touche)), i, 0, Qt.AlignmentFlag.AlignRight)
            grille.addWidget(etiquette(effet), i, 1)
        gauche.addLayout(grille)
        gauche.addStretch(1)
        fermer = Bouton("Fermer", genre="plein")
        fermer.clicked.connect(boite.accept)
        v.addWidget(fermer, 0, Qt.AlignmentFlag.AlignRight)
        boite.ensurePolished()
        taille = contenu.sizeHint()
        defilement.setMinimumWidth(taille.width() + 12)  # place de la barre de défilement
        place = self.screen().availableGeometry().height() - 100  # barre de titre comprise
        boite.resize(boite.sizeHint().width(), min(640, place, taille.height() + 110))
        defilement.setFocus()  # les flèches font défiler
        boite.exec()

    def _menu_compte(self):
        if self.demo:
            return
        if not self.client.connecte:
            self._demander_compte()
            return
        menu = self._menu()
        menu.addAction(f"Connecté : {self.reglages.utilisateur}").setEnabled(False)
        menu.addAction("Changer de compte").triggered.connect(self._demander_compte)
        menu.addAction("Se déconnecter").triggered.connect(self._deconnecter)
        # Aligné à droite : le bouton touche le bord de la fenêtre.
        coin = QPoint(self.bouton_compte.width() - menu.sizeHint().width(),
                      self.bouton_compte.height() + 4)
        menu.exec(self.bouton_compte.mapToGlobal(coin))
        menu.deleteLater()

    def _deconnecter(self):
        """Ferme la session dans Vigie seulement.

        L'API de déconnexion n'est pas appelée : elle fermerait aussi la session du
        navigateur et des autres appareils.
        """
        if self._actions_encours:
            self.annonce.montrer("Une action est en cours. Réessaie dans un instant.")
            return
        self.client.identifier(self.reglages.utilisateur.split("@")[0])
        self._compte_change()
        self.annonce.montrer("Tu es déconnecté. Tu peux encore consulter.",
                             "Se connecter", self._demander_compte)

    def _montrer_nouveautes(self):
        DialogueNouveautes(self, versions()).exec()

    def annoncer_nouveautes(self):
        """Montre une seule fois ce qu'une mise à jour apporte."""
        vue = self.reglages.version_vue
        if vue == VERSION:
            return
        self.reglages.version_vue = VERSION
        self.reglages.enregistrer()
        # `disposition` est vide à la toute première ouverture : rien n'y est nouveau.
        connue = re.fullmatch(r"\d+(\.\d+)*", vue)
        liste = depuis(vue if connue else "") if vue or self.reglages.disposition else []
        if liste:
            DialogueNouveautes(self, liste, mise_a_jour=True).exec()

    def signaler_plantage(self, rapport):
        self.annonce.montrer("Vigie s'est arrêtée brutalement la dernière fois.", "Voir",
                             lambda: self._signaler_probleme(rapport), durable=True)

    def _signaler_probleme(self, rapport):
        DialogueProbleme(self, rapport, lambda: QDesktopServices.openUrl(
            QUrl.fromEncoded(plantage.adresse_ticket(rapport).encode()))).exec()

    def _montrer_version(self):
        if self.demo:
            self.annonce.montrer("Démonstration : les mises à jour ne sont pas vérifiées.")
            return
        dialogue = DialogueVersion(self, self.executeur, self._redemarrer)
        dialogue.exec()
        if dialogue.version.derniere:
            self._annoncer_version(dialogue.version.derniere)

    def _verifier_version(self):
        self.executeur.lancer(maj.derniere_version, self._annoncer_version, lambda _: None)

    def _annoncer_version(self, version):
        """Garde la proposition dans l'en-tête jusqu'à ce que l'opérateur réponde."""
        proposer = maj.plus_recente(version) and version not in maj.reportees
        self.bouton_version.genre = "info" if proposer else "nu"
        self.bouton_version.changer(
            texte=f"{VERSION} · {version} disponible" if proposer else VERSION)
        if proposer and version != self._version_annoncee:
            self._version_annoncee = version
            self.annonce.montrer(f"La version {version} de Vigie est disponible.",
                                 "Voir", self._montrer_version, durable=True)

    def _redemarrer(self):
        maj.relancer()
        self.close()

    def _demander_compte(self):
        if self.demo:
            return
        boite = Authentification(self.client, self.reglages, self.executeur, self)
        boite.exec()
        if boite.non_gardee:
            self.signaler_non_gardee()
        # Même refusée, une tentative a fermé la session précédente.
        self._compte_change()

    def _compte_change(self):
        self.retours_anciens = []
        self._remplir_actes()
        self._notifications_refusees = self._message_annonce = False
        self.notification.hide()
        self.dossiers.clear()  # chargés avec ou sans les avertissements du compte
        self._regler_cadence()
        self._charger_operateur()
        if self.courante:
            self._recharger()

    def signaler_non_gardee(self):
        self.annonce.montrer(f"Connexion faite, mais {coffre.NOM} n'a pas pu garder ton mot de passe. "
                             "Il faudra le ressaisir au prochain lancement.")

    def closeEvent(self, evenement):
        self.reglages.disposition = self.atelier.etat()
        self.reglages.fenetre = bytes(self.saveGeometry().toBase64()).decode()
        self.reglages.enregistrer()
        for m in self._minuteries:
            m.stop()
        # Une révocation demandée juste avant de fermer doit aller à son terme.
        self.hide()
        if self._actions_encours:
            self.executeur.presser()
        limite = time.monotonic() + 40
        while self._actions_encours and time.monotonic() < limite:
            QApplication.processEvents()
            time.sleep(0.02)
        if self.direct:
            self.direct.arreter()
        self.executeur.arreter()
        super().closeEvent(evenement)
