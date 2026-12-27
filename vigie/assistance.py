"""Compte, aide, nouveautés, mises à jour et liens vers le navigateur."""

import logging
import re
import urllib.parse

from PySide6.QtCore import QPoint, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from . import VERSION, bureau, coffre, genres, maj, plantage, source
from .composants import Bouton, Puce, etiquette
from .dialogues import Authentification, DialogueVersion, Fugace
from .modele import AUTEUR_MASQUE
from .nouveautes import DialogueNouveautes, depuis, versions
from .outils import DialogueProbleme
from .raccourcis import EFFETS, FIXES, nom
from .source import WIKI
from .systeme import touche as nom_fixe

ETIQUETTES = (
    ("3 modifications d'affilée, réunies", "Le compte les a faites à la suite. Le diff les montre "
     "ensemble, et la révocation les enlève toutes."),
    ("30 modifications d'affilée ou plus", "Vigie lit les 30 dernières versions d'une page. La série "
     "du compte a pu commencer avant : la révocation l'enlève en entier, y compris ce que le diff "
     "ne montre pas. Vigie te prévient d'abord."),
)


class Assistance:
    """Partie de `Fenetre`, qui réunit toutes ces classes."""

    # --- requêtes périodiques -------------------------------------------------

    def _charger_operateur(self):
        """Lit les droits du compte, déjà connecté par la fenêtre d'authentification."""
        nom = "Démonstration" if self.demo else self.reglages.utilisateur
        self.operateur = None
        self.bouton_compte.changer(
            texte=nom if self.client.connecte else "Se connecter")
        self._accorder_essai()
        self.bouton_lecture.hide()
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
                self.client.lecture_seule = compte.lecture_seule
                self._accorder_essai()
                self.bouton_lecture.setVisible(compte.lecture_seule)
                self._lire_retours()
                self._lire_notifications()
                if compte.lecture_seule:
                    self._dire_lecture_seule()
                elif "edit" not in compte.droits:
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
        gauche.addWidget(etiquette("Une touche épinglée reste écrite en bas de la fenêtre.",
                                   "discret"))
        droite.addWidget(etiquette("Icônes", "entete"))
        for titre, liste in genres.LEGENDE:
            droite.addSpacing(8)
            droite.addWidget(etiquette(titre, "discret"))
            for g in liste:
                droite.addWidget(entiere(Puce(g.libelle, g.ton, g.icone)))
        droite.addSpacing(8)
        droite.addWidget(etiquette("Étiquettes du diff", "discret"))
        for texte, sens in ETIQUETTES:
            droite.addWidget(entiere(Puce(texte, "moyen")))
            explication = etiquette(sens, "petit", True)
            explication.setFixedWidth(330)
            droite.addWidget(explication)
        droite.addStretch(1)
        grille = QGridLayout()
        grille.setHorizontalSpacing(18)
        grille.setVerticalSpacing(8)
        touches = [*((nom(t), e, t) for t, e in EFFETS.items() if nom(t)),
                   *((nom_fixe(t), e, None) for t, e in FIXES)]
        for i, (touche, effet, cle) in enumerate(touches):
            if cle:
                grille.addWidget(self._bouton_epingle(cle, effet), i, 2)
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

    def _bouton_epingle(self, cle, effet):
        b = Bouton("", "epingle")
        b.setFixedSize(26, 26)
        b.setCheckable(True)

        def accorder(oui):
            b.genre = "info" if oui else "nu"
            b.setToolTip("Retirer du bas de la fenêtre" if oui else "Garder en bas de la fenêtre")
            b.setAccessibleName(f"{effet} : {b.toolTip().lower()}")
            b.update()

        b.setChecked(cle in self.reglages.epinglees)
        accorder(b.isChecked())
        b.toggled.connect(accorder)
        b.toggled.connect(lambda oui: self._epingler(cle, oui))
        return b

    def _menu_compte(self):
        if self.demo:
            return
        if not self.client.connecte:
            self._demander_compte()
            return
        menu = self._menu()
        menu.addAction(f"Connecté : {self.reglages.utilisateur}").setEnabled(False)
        menu.addAction("Changer de compte").triggered.connect(self._demander_compte)
        menu.addAction("Changer de mode").triggered.connect(self._changer_mode)
        menu.addAction("Se déconnecter").triggered.connect(self._deconnecter)
        # Aligné à droite : le bouton touche le bord de la fenêtre.
        coin = QPoint(self.bouton_compte.width() - menu.sizeHint().width(),
                      self.bouton_compte.height() + 4)
        menu.exec(self.bouton_compte.mapToGlobal(coin))
        menu.deleteLater()

    def _changer_mode(self):
        """Revient à l'écran de connexion, une fois les publications en cours terminées."""
        self.changer_mode = True
        self.close()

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
                             lambda: self._signaler_probleme(rapport), permanente=True)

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

    def signaler_emplacement(self):
        """Ouverte depuis l'image disque ou les téléchargements d'un Mac."""
        self.annonce.montrer("Vigie ne peut pas se mettre à jour ici. Ferme-la, puis glisse-la "
                             "dans le dossier Applications.", permanente=True)

    def _ajouter_au_menu(self):
        try:
            bureau.ajouter_au_menu(maj.appimage())
        except OSError as e:
            logging.warning("Menu des applications : %s", e)
            self.annonce.montrer("Vigie n'a pas pu être ajoutée au menu des applications.",
                                 durable=True)
        else:
            self.annonce.montrer("Vigie est dans le menu des applications. Si tu déplaces son "
                                 "fichier, ajoute-la de nouveau.")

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
