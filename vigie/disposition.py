"""Construction de la fenêtre : menus, barres, panneaux, thème et réglages."""


from PySide6.QtCore import QByteArray, QEvent, QPoint, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QActionGroup,
    QDesktopServices,
    QIcon,
    QKeySequence,
    QPainter,
    QPixmap,
    QShortcut,
    QTextOption,
)
from PySide6.QtWidgets import (
    QHBoxLayout,
    QListView,
    QMenu,
    QMenuBar,
    QSizePolicy,
    QStackedWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from . import VERSION, journal, maj, messages, plantage, raccourcis, seuils
from .actions import message_vandalisme
from .accueil import Accueil, chemin_image, personnaliser
from .actes import PanneauActes
from .commandes import TEINTES, Commandes, icone_menu
from .composants import (
    Annonce,
    BarreOnglets,
    Bouton,
    Flot,
    Icone,
    PoigneeFenetre,
    Point,
    Saisie,
    Segments,
    bulle,
    cadre,
    etiquette,
    vider,
)
from .console import Console
from .direct import SOURCES
from .droits import Action, choisir_action
from .filtres import composer_profil, filtres_du_profil, profil_actif
from .icones import dessiner
from .liste import DessinLigne, Liste, ModeleListe
from .modele import AUTEUR_MASQUE
from .moderation import est_creation, refus_brouillon
from .outils import DialogueFiltres
from .panneaux import Atelier
from .raccourcis import avec
from .reglages import Reglages
from .systeme import MACOS
from .theme import accorder, feuille
from .volet import Volet

LECTURE_SEULE = "Lecture seule : il faut le statut d'autopatrouillé."
FICHES = [("score", "Score"), ("retour", "Agir"), ("compte", "Compte"),
          ("contributions", "Contributions"), ("versions", "Historique")]
LIBELLES = {  # sous les icônes de la barre
    "precedente": "Précédente", "suivante": "Suivante", "relue": "Relue", "onglet": "Onglet",
    "revoquer": "Révoquer", "avertir": "Avertir", "motiver": "Motif", "message": "Message", "accueillir": "Accueillir",
    "discussion": "Discussion", "contributions": "Contributions",
    "bloquer": "Bloquer", "brouillon": "Brouillon", "proteger": "Protéger",
    "supprimer": "Supprimer",
    "diff": "Diff", "article": "Article", "historique": "Historique", "recharger": "Actualiser",
}
PLACE_ETAT = 90  # largeur gardée pour « En direct »


class Disposition:
    """Partie de `Fenetre`, qui réunit toutes ces classes."""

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
        v.addWidget(self._bandeau_essai())
        liste, entete_liste = self._panneau_liste()
        self.panneau_diff = self._panneau_diff()
        self.panneau_diff.installEventFilter(self)
        self.barre_outils.installEventFilter(self)
        self.volet = Volet({t: self._action(t) for t in (*"UTREMSBLN", "Maj+B", "Maj+P", "connexion")})
        self.saisie.returnPressed.connect(
            lambda: self._agir() if self.saisie.text().strip() else None)
        self.saisie.abandon.connect(self._quitter_motif)
        self._motif_demande = False  # le champ reste caché jusqu'à « Motif »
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
        a.ajouter("actes", "Mes actions", self.panneau_actes)
        a.change.connect(self._panneaux_changes)
        v.addWidget(a, 1)
        self.barre_touches, zone = cadre("panneau", (10, 3, 10, 3), 0)
        self.touches_epinglees = Flot(2)
        zone.addLayout(self.touches_epinglees)
        v.addWidget(self.barre_touches)
        self._montrer_epinglees()
        self.setCentralWidget(corps)
        self._poignee = PoigneeFenetre(self, entete, self.barre_menus)
        self.annonce = Annonce(self.panneau_diff)
        self.annonce.hide()
        self.notification = Annonce(self.panneau_diff, "message", en_haut=True)
        if self.reglages.fenetre:
            self.restoreGeometry(QByteArray.fromBase64(self.reglages.fenetre.encode("ascii", "ignore")))
        self._disposer()

    def _bandeau_essai(self):
        """Rappelle, tant que dure le mode Essai, que rien ne part sur frwiki."""
        self.bandeau_essai, h = cadre("avis", (14, 3, 5, 3), 10, horizontal=True)
        texte = etiquette("Mode Essai : tes actions sont seulement décrites, rien n'est publié "
                          "sur Wikipédia.")
        h.addWidget(texte, 1)
        reel = Bouton("Passer en mode Réel", genre="secondaire")
        reel.setToolTip("Publier tes actions tout de suite sur frwiki")
        reel.clicked.connect(lambda: self._choisir_essai(False))
        h.addWidget(reel)
        self.bandeau_essai.hide()
        return self.bandeau_essai

    def _accorder_essai(self):
        """Montre le choix du mode à qui peut agir, et le bandeau en mode Essai."""
        agir = bool(self.client.connecte and self.operateur and not self.demo
                    and not self.operateur.lecture_seule)
        self.segments_essai.setVisible(agir)
        self.segments_essai.choisir(self.reglages.essai)
        self.bandeau_essai.setVisible(agir and self.reglages.essai)

    def _montrer_epinglees(self):
        """Touches épinglées dans l'aide, en bas de la fenêtre."""
        while (e := self.touches_epinglees.takeAt(0)) is not None:
            e.widget().hide()
            e.widget().deleteLater()
        for cle in self.reglages.epinglees:
            b = Bouton(raccourcis.COURTS[cle], touche=cle)
            b.setToolTip(f"{raccourcis.EFFETS[cle]}. L'aide permet de retirer cette touche d'ici")
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(lambda _=False, cle=cle: self.liaisons[cle].activated.emit())
            self.touches_epinglees.addWidget(b)
        self.barre_touches.setVisible(bool(self.reglages.epinglees))

    def _epingler(self, cle, oui):
        gardees = {*self.reglages.epinglees} - {cle} | ({cle} if oui else set())
        self.reglages.epinglees = [c for c in raccourcis.EFFETS if c in gardees]
        self.reglages.enregistrer()
        self._montrer_epinglees()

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
        self.barre_menus.show()  # sous macOS, Qt la cache en attendant celle du système
        self.segments_essai = Segments([("Essai", True), ("Réel", False)],
                                       self.reglages.essai, self._choisir_essai)
        self.segments_essai.setToolTip("En essai, Vigie décrit chaque action sans rien publier.")
        self.segments_essai.hide()
        h.addWidget(self.segments_essai)
        self.bouton_lecture = Bouton("Lecture seule", "oeil", genre="secondaire",
                                     description="Pourquoi Vigie ne peut rien publier")
        self.bouton_lecture.clicked.connect(self._dire_lecture_seule)
        self.bouton_lecture.hide()
        h.addWidget(self.bouton_lecture)
        self.bouton_theme = Bouton("", "lune", description="Changer de thème")
        self.bouton_theme.clicked.connect(self._basculer_theme)
        h.addWidget(self.bouton_theme)
        aide = self.bouton_aide = Bouton("", "aide", description=avec("Raccourcis et icônes", "F1"))
        aide.clicked.connect(self._aide)
        h.addWidget(aide)
        self.bouton_compte = Bouton("Compte", "compte", description="Se connecter, changer de compte ou se déconnecter")
        self.bouton_compte.clicked.connect(self._menu_compte)
        h.addWidget(self.bouton_compte)
        return entete

    def _definir_commandes(self):
        self.commandes = c = Commandes(self)
        for cle, texte, action, touche, icone in (
            ("compte", "Se connecter…", self._revenir_connexion, "", None),
            ("deconnecter", "Se déconnecter", self._revenir_connexion, "", None),
            ("version", "Rechercher une mise à jour…", self._montrer_version, "", None),
            ("bureau", "Ajouter au menu des applications", self._ajouter_au_menu, "", None),
            ("configurer", "Configuration…", self._configurer, "Ctrl+,", "configurer"),
            ("actes", "Mes actions", self._montrer_actes, "Ctrl+J", "liste"),
            ("annuler_dernier", "Annuler ma dernière révocation…", self._annuler_dernier, "Ctrl+Z",
             "precedente"),
            ("suivis", "Comptes et pages suivis…", self._montrer_suivis, "Ctrl+L", "oeil"),
            ("message", "Laisser un message", lambda: self._choisir_message(
                self.icones["message"]), "L", "message"),
            ("accueillir", "Accueillir", lambda: self._accueillir(
                self.icones["accueillir"]), "N", "accueil"),
            ("suivre_compte", "Suivre ce compte", lambda: self._suivre("comptes"), "Maj+U", "oeil"),
            ("suivre_page", "Suivre cette page", lambda: self._suivre("pages"), "Maj+A", "oeil"),
            ("quitter", "Quitter Vigie", self.close, "", None),
            ("precedente", "Précédente", self._precedente, "⌫", "precedente"),
            ("suivante", "Suivante", self._suivante, "Espace", "suivante"),
            ("relue", "Marquer comme relue", self._action("K"), "K", "relue"),
            ("vider", "Vider la liste", self._vider_liste, "", None),
            ("filtres", "Filtres…", self._ouvrir_filtres, "", "filtre"),
            ("nouvel_onglet", "Nouvel onglet", self._ouvrir_onglet, "Ctrl+T", "plus"),
            ("onglet", "Garder dans un onglet", lambda: self._garder_onglet(self.courante), "O",
             "onglet"),
            ("fermer_onglet", "Fermer l'onglet", self._fermer_affiche, "Ctrl+W", None),
            ("revoquer", "Révoquer", self._action("R"), "R", "retour"),
            ("avertir", "Révoquer et avertir", self._action("E"), "E", "avertir"),
            ("motiver", "Avec un motif", self._motiver_sous_icone, "M", "crayon"),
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
            ("masquer", "Masquer ce compte", lambda: self._masquer(self.courante), "", "ignorer"),
            ("masquer_page", "Masquer cette page",
             lambda: self._masquer(self.courante, "pages_masquees"), "", "ignorer"),
            ("nettoyer", "Nettoyer ses modifications…",
             lambda: self._nettoyer(self.courante), "", "vider"),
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
            ("cote_a_cote", "Diff côte à côte", self._basculer_colonnes, ""),
            ("apercu_page", "Aperçu de la page", self._basculer_apercu_page, ""),
            ("reunir", "Réunir les modifications d'un même compte", self._basculer_reunion, ""),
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
            self.menu_motifs = a_remplir("Avec un motif", self._remplir_motifs)(parent)

        sources = a_remplir("Source du flux", lambda m: self._remplir(m, self._choix_sources()))
        menu("&Vigie", "compte", "deconnecter", None, "actes", "notifications", "configurer", "version",
             *(("bureau",) if maj.appimage() else ()), None, "quitter")
        menu("&File", "suivante", "relue", "precedente", None, "nouvel_onglet", "onglet", "fermer_onglet", None, "vider", "pause", "filtres",
             "suivis",
             *(() if self.demo else (sources,)))
        menu("&Modification", "revoquer", "avertir", motifs, "annuler_dernier", None, "apercu", None, "diff", "recharger")
        menu("&Page", "article", "historique", None, "suivre_page", "masquer_page", "brouillon", "proteger", "supprimer")
        menu("&Contributeur", "contributions", "discussion", None, "message", "accueillir", None,
             "suivre_compte", "ignorer", "masquer", "bloquer", "nettoyer")
        menu("&Affichage", "cote_a_cote", "apercu_page", "reunir", None, "console", "libelles", "sombre", None,
             a_remplir("Panneaux", self._remplir_panneaux), "accueil")
        menu("A&ide", "aide", "nouveautes", "probleme", "code")
        return barre

    def _barre_outils(self):
        barre, h = cadre("panneau", (8, 4, 8, 4), 2, horizontal=True)
        self.icones, self.groupes_icones = {}, []
        for groupe in (("precedente", "suivante", "relue", "onglet"), ("revoquer", "avertir", "motiver", "message"),
                       ("discussion", "contributions", "accueillir", "bloquer"), ("brouillon", "proteger", "supprimer"),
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
        self.bouton_pause = Bouton("", "pause", description="Mettre le flux en pause")
        self.bouton_pause.setCheckable(True)
        self.bouton_pause.clicked.connect(self._basculer_pause)
        h.addWidget(self.bouton_pause)
        self.bouton_console = Bouton("", "console", description="Afficher ou masquer la console")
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
                           ("cote_a_cote", self.reglages.cote_a_cote and not self.vue_apercu),
                           ("apercu_page", self.vue_apercu), ("reunir", self.reglages.reunir),
                           ("sombre", self.c["sombre"]), ("libelles", self.reglages.libelles)):
            c[cle].setChecked(actif)
            c[cle].setIcon(self._coche() if actif else QIcon())
        c.permettre(apercu_page=self.courante)
        c.nommer("compte", "Changer de compte…" if self.client.connecte else "Se connecter…")
        c.permettre(compte=not self.demo, deconnecter=self.client.connecte and not self.demo)

    def _actualiser_commandes(self):
        """Grise ce qui est impossible pour la modification affichée et les droits du compte."""
        m, dossier, operateur = self.courante, self.dossier_affiche, self.operateur
        serie = dossier.serie if m and dossier and not m.supprimee else None
        identifie = bool(operateur and self.client.connecte)
        lecture = self._lecture_seule()
        agir = bool(m and identifie and not lecture)
        decision = choisir_action(operateur.droits, serie) if agir and serie else None
        retour = decision.action if decision else Action.AUCUNE
        possible = retour is not Action.AUCUNE
        compte = m and m.auteur != AUTEUR_MASQUE
        c = self.commandes
        # Les noms suivent les droits du compte, même quand rien n'est affiché.
        annuler = (retour is Action.ANNULER if possible
                   else identifie and not self._peut("rollback"))
        verbe = "Annuler" if annuler else "Révoquer"
        c.nommer("revoquer", verbe, verbe)
        for cle in ("motiver", "message", "accueillir", "bloquer", "brouillon", "proteger", "supprimer"):
            c.expliquer(cle, LECTURE_SEULE if lecture else "")
        refus = LECTURE_SEULE if lecture else ""
        if agir and dossier and not possible and not m.supprimee:
            refus = (decision.motif if decision
                     else "Modification trop ancienne : passe par l'historique.")
        c.expliquer("revoquer", refus)
        prevu = message_vandalisme(m.page, dossier.avertissements) if possible else None
        c.expliquer("avertir", refus or (
            f"Message prévu : «\u00a0{prevu.titre}\u00a0»" if prevu else
            "Sans message : ce compte a déjà reçu un dernier avertissement." if possible else ""))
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
            contributions=compte, discussion=compte, suivre_compte=compte, suivre_page=m, masquer=compte,
            masquer_page=m,
            message=agir and compte and m.auteur != operateur.nom,
            nettoyer=agir and compte and m.auteur != operateur.nom,
            accueillir=agir and compte and m.auteur != operateur.nom,
            **dict.fromkeys(("ignorer", "diff", "article", "historique"), m))
        suivis = self.file.suivis
        c.nommer("suivre_compte", "Ne plus suivre ce compte" if m and m.auteur in suivis.comptes
                 else "Suivre ce compte")
        c.nommer("suivre_page", "Ne plus suivre cette page" if m and m.page in suivis.pages
                 else "Suivre cette page")
        masque = bool(m) and m.auteur in suivis.masques
        c.nommer("masquer", "Réafficher ce compte" if masque else "Masquer ce compte")
        c.nommer("masquer_page", "Réafficher cette page" if m and m.page in suivis.pages_masquees
                 else "Masquer cette page")
        self.bouton_masquer.changer("Réafficher ce compte" if masque else "Masquer ce compte")
        self.bouton_masquer.setEnabled(bool(compte))
        self.bouton_masquer.setToolTip(
            "" if not compte else f"Montrer de nouveau les modifications de «\u00a0{m.auteur}\u00a0»"
            if masque else f"Ne plus montrer les modifications de «\u00a0{m.auteur}\u00a0», même "
            "après la fermeture")
        self.rang_motif.setVisible(possible and (self.reglages.champ_motif or self._motif_demande))
        self.saisie.setPlaceholderText("Motif personnalisé (facultatif)")
        self.bouton_motif.changer(f"{verbe} avec ce motif")
        self.saisie.setToolTip("Le motif va dans le résumé, sans message au compte. Il vaut aussi "
                               f"pour « {verbe} » et « {verbe} et avertir ».")
        self.menu_motifs.menuAction().setEnabled(possible)
        c.nommer("suivante", "Fermer et passer à la suite" if self.onglet else "Suivante")
        self.bouton_relue.changer(c["relue"].property("libelle"))
        self.bouton_suivante.setToolTip("Fermer cet onglet et passer à la suite" if self.onglet
                                        else "Passer à la modification suivante")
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
                               lambda x: self._regler("par_risque", x)).expliquer({
                                   True: "Les modifications les plus suspectes d'abord",
                                   False: "Les modifications les plus récentes d'abord"}))
        v.addLayout(tri)

        self.barre_profils, zone = cadre("transparent", (14, 0, 14, 0), 0)
        self.profils = Flot(4)
        zone.addLayout(self.profils)
        v.addWidget(self.barre_profils)
        self._profils_montres = None
        self._montrer_profils()

        self.modele = ModeleListe(self.file, self)
        self.vue = Liste()
        self.vue.setModel(self.modele)
        self.vue.setUniformItemSizes(True)
        self.vue.setMouseTracking(True)
        self.vue.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.vue.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.vue.setAccessibleName("Modifications à examiner")
        self.dessin = DessinLigne(self.file, self.vue)
        self.dessin.fonds = self.reglages.fonds
        self.dessin.compacte = self.reglages.compacte
        self.vue.setItemDelegate(self.dessin)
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
        panneau.setMinimumWidth(410)  # le bouton « Masquer ce compte » garde son texte
        self.barre_onglets = BarreOnglets()
        self.barre_onglets.choisi.connect(self._afficher_onglet)
        self.barre_onglets.ferme.connect(self._fermer_onglet)
        rang = QHBoxLayout()
        rang.setContentsMargins(14, 10, 14, 0)
        rang.setSpacing(2)
        rang.addWidget(self.barre_onglets)
        plus = self.bouton_plus = Bouton(
            "", "plus", description="Ouvrir la suivante dans un nouvel onglet")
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
        self.segments_vue = Segments([("Côte à côte", True), ("Unifié", False),
                                      ("Aperçu", "apercu")],
                                     self.reglages.cote_a_cote, self._choisir_vue)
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
        self.texte.setProperty("diff", True)  # taille réglée dans Configuration > Apparence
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
        self.pile_texte.setMinimumHeight(60)  # fenêtre basse : le titre reste entier
        v.addWidget(self.pile_texte, 1)
        v.addWidget(self._filet())

        self.rang_motif, h = cadre("transparent", (18, 8, 18, 0), 0, horizontal=True)
        self.saisie = Saisie()
        h.addWidget(self.saisie)
        h.addSpacing(8)
        self.bouton_motif = Bouton("Révoquer avec ce motif", genre="secondaire")
        self.bouton_motif.setToolTip("Mettre ce motif dans le résumé, sans message au compte")
        self.bouton_motif.clicked.connect(self.saisie.returnPressed)
        h.addWidget(self.bouton_motif)
        self.bouton_motif.hide()  # rien à envoyer tant que le champ est vide
        self.saisie.textChanged.connect(lambda t: self.bouton_motif.setVisible(bool(t.strip())))
        self.rang_motif.hide()
        v.addWidget(self.rang_motif)
        self.barre_actions, h = cadre("transparent", (14, 10, 14, 10), 2, horizontal=True)
        # Jamais replié : son effet dure, il doit se lire en entier.
        self.bouton_masquer = Bouton("Masquer ce compte")
        self.bouton_masquer.clicked.connect(lambda: self._masquer(self.courante))
        self.bouton_relue = Bouton("Relue", "relue", "K", teinte=TEINTES["relue"])
        self.bouton_relue.setToolTip("Marquer comme relue et passer à la suite")
        self.bouton_relue.clicked.connect(self._action("K"))
        self.bouton_relue.repliable = True
        self.bouton_suivante = Bouton("Suivante", "suivante", "Espace", "plein")
        self.bouton_suivante.clicked.connect(self._suivante)
        h.addWidget(self.bouton_masquer)
        h.addStretch(1)
        h.addWidget(self.bouton_relue)
        h.addSpacing(6)
        h.addWidget(self.bouton_suivante)
        v.addWidget(self.barre_actions)
        return panneau

    def _ajuster_barre(self, *_):
        """Faute de place, les boutons déjà présents dans la barre du haut se replient."""
        boutons = (self.bouton_relue, self.bouton_suivante)
        for b in boutons:
            b.compacter(False)
        reste = self.barre_actions.parentWidget().width() - 45 - sum(
            b.sizeHint().width() + 3 for b in (self.bouton_masquer, *boutons))
        for b in boutons:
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
        liaisons = {
            "Espace": self._suivante, "⌫": self._precedente, "V": self._basculer_vue,
            "P": lambda: self.bouton_pause.click(), "C": self._basculer_console,
            "F1": self._aide, "F5": self._actualiser, "Ctrl+W": self._fermer_affiche,
            "Ctrl+,": self._configurer, "Ctrl+T": self._ouvrir_onglet,
            "Ctrl+J": self._montrer_actes, "Ctrl+Z": self._annuler_dernier,
            "Ctrl+L": self._montrer_suivis,
        }
        affichee = {  # sans effet tant qu'aucune modification n'est affichée
            "O": lambda: self._garder_onglet(self.courante),
            "Maj+U": lambda: self._suivre("comptes"), "Maj+A": lambda: self._suivre("pages"),
            "Maj+M": self._ecrire_motif,
            **{t: self._action(t) for t in (*"DAHUTIREMLNSBK", "Maj+B", "Maj+P")},
        }

        def lier(action, besoin=False):
            r = QShortcut(self)
            r.setAutoRepeat(False)  # une touche maintenue n'agit qu'une fois
            r.activated.connect(lambda: action() if self.courante or not besoin else None)
            return r

        self.liaisons = {**{t: lier(a) for t, a in liaisons.items()},
                         **{t: lier(a, True) for t, a in affichee.items()}}
        controle = "Meta" if MACOS else "Ctrl"  # la vraie touche Contrôle, sur les deux
        for touche, pas in ((f"{controle}+Tab", 1), (f"{controle}+Shift+Tab", -1)):
            lier(lambda pas=pas: self.barre_onglets.decaler(pas)).setKey(QKeySequence(touche))
        self._regler_touches()

    def _regler_touches(self):
        """Accorde les raccourcis, et tout ce qui les nomme, aux touches choisies."""
        raccourcis.regler(self.reglages.raccourcis)
        for r in self.liaisons.values():  # d'abord toutes libres : deux ont pu s'échanger
            r.setKey(QKeySequence())
        for cle, sequence in raccourcis.actuelles().items():
            self.liaisons[cle].setKey(QKeySequence(sequence))
        self.commandes.renommer_touches()
        self._actualiser_commandes()
        self.menu_motifs.setTitle(f"Avec un motif\t{raccourcis.nom('M')}".rstrip())
        for bouton, texte, cle in (
                (self.bouton_aide, "Raccourcis et icônes", "F1"),
                (self.bouton_pause, "Mettre le flux en pause", "P"),
                (self.bouton_console, "Afficher ou masquer la console", "C"),
                (self.bouton_plus, "Ouvrir la suivante dans un nouvel onglet", "Ctrl+T"),
                (self.segments_vue, "Diff côte à côte, diff sur une colonne ou page elle-même", "V")):
            bouton.setToolTip(raccourcis.avec(texte, cle))
            bouton.setAccessibleName(raccourcis.avec(texte, cle))
        for b in self.findChildren(Bouton):
            if b.cle_touche:
                b.changer()
        self._ajuster_barre()

    def _appliquer_configuration(self, avant, apres):
        """Met en service ce que la fenêtre de configuration vient d'accepter."""
        r = self.reglages
        source = apres.reglages["source"]
        if r.score_min:  # le filtre suit le seuil qu'il désignait
            r.score_min = apres.reglages["seuil_eleve" if r.score_min == r.seuil_eleve
                                         else "seuil_moyen"]
        for champ, valeur in apres.reglages.items():
            if champ != "source":
                setattr(r, champ, valeur)
        r.retenir_style()
        self.messages, self.file.suivis = apres.messages, apres.suivis
        try:
            r.enregistrer()
            if apres.messages != avant.messages:
                messages.enregistrer(apres.messages)
            if apres.suivis != avant.suivis:
                apres.suivis.enregistrer()
        except OSError as e:
            self.annonce.montrer(f"L'enregistrement a échoué : {e.strerror or e}. Tes choix ne "
                                 "valent que jusqu'à la fermeture.", durable=True)
        else:
            if r.taille != avant.reglages["taille"]:
                self.annonce.montrer("La nouvelle taille s'appliquera à la prochaine ouverture.")
        seuils.regler(r.seuils())
        messages.regler_caches(r.caches)
        self._regler_mots()
        self._montrer_profils()
        self.dessin.fonds = r.fonds
        if self.dessin.compacte != r.compacte:
            self.dessin.compacte = r.compacte
            self.vue.scheduleDelayedItemsLayout()  # les lignes changent de hauteur
        self._actualiser_commandes()
        self._regler_reunion()
        self._regler_touches()
        self._ajuster_libelles()
        self._choisir_source(source)
        if r.notifications != avant.reglages["notifications"]:
            self.notification.hide()
            self._lire_notifications()
        self._actualiser_liste()
        self._appliquer_theme()  # redessine aussi le diff et les fiches, avec leurs scores
        if r.seuils().alerte() != avant.seuils().alerte():
            self.dossiers.clear()  # l'alerte de protection y est déjà calculée
            if self.courante:
                self._recharger()

    # --- thème et réglages ----------------------------------------------------

    def _appliquer_theme(self, *_):
        self.c = accorder(**self.reglages.apparence())
        sombre = self.c["sombre"]
        self.setStyleSheet(feuille(self.c))
        self.commandes.peindre(self.c)
        self.menu_motifs.setIcon(icone_menu("crayon", self.c[TEINTES["motiver"]]))
        self.bouton_theme.changer(icone="soleil" if sombre else "lune")
        self.vue.viewport().update()
        self._afficher_diff()
        self._afficher_fiche()
        self.console.redessiner()

    def _basculer_theme(self):
        self.reglages.basculer_style(self.c["sombre"])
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

    def _choix_sources(self):
        options = [(complet, cle) for cle, (_, complet, _) in SOURCES.items()]
        return [("Source du flux", options, self.reglages.source, self._choisir_source)]

    def _ouvrir_filtres(self):
        DialogueFiltres(self, self.reglages, self._regler).exec()

    def _ouvrir_sources(self):
        self._proposer(self.bouton_source, self._choix_sources())

    def _regler(self, champ, valeur):
        self._regler_tous({champ: valeur})

    def _regler_tous(self, valeurs):
        for champ, valeur in valeurs.items():
            setattr(self.reglages, champ, valeur)
        self.reglages.enregistrer()
        self.file.robots = "robot" in self.reglages.comptes
        self._montrer_profils()
        self._actualiser_liste()
        self.vue.scrollToTop()

    def _montrer_profils(self):
        """Un bouton par profil de filtres, celui en service mis en avant."""
        r = self.reglages
        actif = profil_actif(r)
        etat = [(p["nom"], p is actif) for p in r.profils]
        if etat == self._profils_montres:
            return
        self._profils_montres = etat
        vider(self.profils)
        for p in r.profils:
            nom, choisi = p["nom"], p is actif
            b = Bouton(nom, genre="info" if choisi else "secondaire", description=(
                f"Quitter «\u00a0{nom}\u00a0» et revenir aux filtres d'origine" if choisi
                else f"Passer aux filtres «\u00a0{nom}\u00a0»"))
            b.clicked.connect(lambda _=False, p=p: self._basculer_profil(p))
            self.profils.addWidget(b)
        self.barre_profils.setVisible(bool(etat))

    def _basculer_profil(self, profil):
        r = self.reglages
        if profil_actif(r) == profil:
            profil = composer_profil("", Reglages())
        self._regler_tous(filtres_du_profil(profil, r))

    def _choisir_vue(self, vue):
        """`vue` : diff côte à côte (True), unifié (False), ou « apercu »."""
        self._vue_choisie = True
        if vue != "apercu":
            self.reglages.cote_a_cote = vue
            self.reglages.enregistrer()
        self._montrer_apercu(vue == "apercu")
        if self.courante:
            self._afficher_diff()

    def _basculer_vue(self):
        vues = [True, False, "apercu"]
        actuelle = "apercu" if self.vue_apercu else self.reglages.cote_a_cote
        self._choisir_vue(vues[(vues.index(actuelle) + 1) % 3])

    def _basculer_colonnes(self):
        self._choisir_vue(self.vue_apercu or not self.reglages.cote_a_cote)

    def _basculer_apercu_page(self):
        self._choisir_vue(self.reglages.cote_a_cote if self.vue_apercu else "apercu")

    def _basculer_reunion(self):
        self.reglages.reunir = not self.reglages.reunir
        self.reglages.enregistrer()
        self._regler_reunion()
        self.annonce.montrer(
            "Les modifications d'un même compte à la suite sont réunies." if self.reglages.reunir
            else "Chaque modification a maintenant sa ligne et son diff.")

    def _regler_reunion(self):
        if self.file.reunir == self.reglages.reunir:
            return
        self.file.regler_reunion(self.reglages.reunir)
        self.dossiers.clear()  # leurs diffs suivent l'ancien choix
        if self.courante:
            self._recharger()
        else:
            self._actualiser_liste()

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
        self.etat.setToolTip(bulle(texte))
        self.point.regler(couleur)
