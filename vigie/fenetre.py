"""Fenêtre principale : son état et sa durée de vie. Le reste vient des classes réunies."""

import time

from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMainWindow
from shiboken6 import isValid

from . import messages, mots, seuils, source
from .assistance import Assistance
from .attente import FileAttente
from .disposition import Disposition
from .flux import Flux
from .gestes import Gestes
from .icones import dessiner
from .lecture import Lecture
from .veille import Veille
from .suivis import Suivis
from .taches import Executeur
from .theme import CLAIR


def peindre_icone(p):
    """L'icône de Vigie, dans un carré de 128 de côté."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(Qt.GlobalColor.black)
    p.drawRoundedRect(4, 4, 120, 120, 28, 28)
    dessiner(p, "phare", QRect(18, 16, 92, 92), "#ffffff", 1.8)


def icone_application():
    image = QPixmap(128, 128)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    peindre_icone(p)
    p.end()
    return QIcon(image)


class Fenetre(Disposition, Flux, Gestes, Lecture, Veille, Assistance, QMainWindow):
    def __init__(self, client, reglages, demo=False):
        super().__init__()
        self.client, self.reglages, self.demo = client, reglages, demo
        seuils.regler(reglages.seuils())
        mots.regler(reglages.mots, reglages.points_mots)
        if reglages.ouvrir_en_essai:
            reglages.essai = True
        self.file = FileAttente()
        self.executeur = Executeur(self)
        self.reconnecter = False  # fermée pour revenir à la connexion
        self.courante = None  # modification affichée : toutes les actions portent sur elle
        self.dossier_affiche = None
        self.messages = messages.charger()
        messages.regler_caches(reglages.caches)
        self.file.suivis = Suivis.charger()
        self.file.reunir = reglages.reunir
        self.file.robots = "robot" in reglages.comptes
        self.vue_apercu = False  # la page elle-même au lieu du diff
        self._vue_choisie = False  # l'opérateur a changé de vue pour cette modification
        self.rendus = {}  # version -> page simplifiée
        self._rendus_demandes = set()
        self.contributions = {}  # compte -> (instant, dernières modifications)
        self.filtres = {}  # compte -> (instant, filtres anti-abus déclenchés)
        self.pages_traitees = set()  # protégées, ou protection demandée
        self.actes = []  # actions de la session, de la plus ancienne à la plus récente
        self.retours_anciens = []  # annulations du compte déjà sur frwiki
        self._notifications_refusees = False  # droit absent : seule la page de discussion est vue
        self._message_annonce = False
        self._envois = set()  # comptes à qui un message est en train de partir
        self._nettoyages = set()  # comptes dont le nettoyage se prépare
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
        self._mots_occupe = False
        self._mots_reprise = 0.0
        self._mots_lus = set()  # diffs où les mots surveillés ont été cherchés
        self._precharge_occupee = False
        self._precharge_cible = None  # modification en cours de chargement d'avance
        self._precharge_reprise = 0.0  # après un refus, on patiente
        self._precharge_echecs = set()
        self._passage_vu = 0  # dernière modification signalée sur la page affichée
        self._diff_visible_depuis = 0.0
        self._relecture_expliquee = False
        self._actions_encours = 0
        self._echecs = []  # à montrer dans une même alerte
        self._alerte_echec = None  # gardée en vie tant qu'elle est ouverte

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

    def closeEvent(self, evenement):
        QApplication.styleHints().colorSchemeChanged.disconnect(self._appliquer_theme)
        self.reglages.disposition = self.atelier.etat()
        self.reglages.fenetre = bytes(self.saveGeometry().toBase64()).decode()
        self.reglages.enregistrer()
        for m in self._minuteries:
            m.stop()
        if self._alerte_echec and isValid(self._alerte_echec):
            self._alerte_echec.close()  # restée ouverte, elle bloquerait la fenêtre suivante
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
