"""Boîtes de dialogue annexes : aperçu d'un message, signalement d'un problème, filtres, suivis."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit,
    QTextBrowser,
)

from . import seuils, source
from .composants import Bouton, Case, Choix, Segments, etiquette
from .dialogues import Dialogue
from .filtres import (
    COMPTES, CREATIONS, EDITIONS, EDITIONS_MAX, NOM_MAX, PROFILS_MAX, Filtres, composer_profil,
    filtres_du_profil, nommer_profil, profil_actif,
)
from .liste import nombre
from .suivis import normaliser


class DialogueApercu(Dialogue):
    """Message tel que frwiki l'affichera. `envoyer` : demande aussi s'il faut l'envoyer."""

    def __init__(self, parent, client, executeur, message, compte, envoyer=False):
        super().__init__(parent, "Aperçu", f"Message à «\u00a0{compte}\u00a0»")
        self.setFixedWidth(680)
        self.envoyer = envoyer
        if message.resume:
            self.corps.addWidget(etiquette(f"Résumé : {message.resume}", "discret", True))
        self.texte = QTextBrowser(objectName="apercu")
        self.texte.setOpenLinks(False)
        self.texte.setFixedHeight(340)
        self.texte.setAccessibleName("Aperçu du message")
        self.texte.setPlainText("Chargement de l'aperçu…")
        self.corps.addWidget(self.texte)
        self.alerte = etiquette("", "eleve", True)
        self.alerte.hide()
        self.corps.addWidget(self.alerte)
        self.boutons("Ne rien faire", "Envoyer" if envoyer else "Fermer")
        self.refus.setVisible(envoyer)
        titre = f"Discussion utilisateur:{compte}"
        executeur.lancer(lambda: source.apercu(client, message.wikicode, titre),
                         self._recevoir, self._echouer, priorite=4)

    def _recevoir(self, apercu):
        self.texte.setHtml(apercu.html)
        if apercu.manquants:
            s = "s" if len(apercu.manquants) > 1 else ""
            self._alerter(f"Modèle{s} introuvable{s} sur frwiki : {', '.join(apercu.manquants)}.")

    def _echouer(self, erreur):
        self.texte.setPlainText("")
        self._alerter(f"Aperçu impossible : {erreur}.")

    def _alerter(self, texte):
        self.alerte.setText(texte)
        self.alerte.show()
        if self.envoyer:
            self.accord.changer(texte="Envoyer quand même")
        self.ajuster()


class DialogueProbleme(Dialogue):
    """Montre le rapport en entier avant tout envoi."""

    def __init__(self, parent, rapport, ouvrir):
        super().__init__(parent, "Signaler un problème", "Signaler un problème")
        self.setFixedWidth(620)
        self.rapport = rapport
        self.corps.addWidget(etiquette(
            "Ce rapport ne contient ni mot de passe, ni session, ni nom de compte. Relis-le, "
            "puis ouvre un ticket : rien n'est publié avant que tu ne l'envoies sur GitHub.",
            "discret", True))
        texte = QPlainTextEdit(rapport, objectName="message")
        texte.setReadOnly(True)
        texte.setFixedHeight(260)
        self.corps.addWidget(texte)
        self.corps.addWidget(etiquette(
            "Ne joins jamais de fichier .crash, .dmp ou core : il contient la mémoire de "
            "Vigie, donc ton mot de passe et ta session.", "fort", True))
        self.copie = Bouton("Copier le rapport", "article")
        self.copie.clicked.connect(self._copier)
        self.corps.addWidget(self.copie, 0, Qt.AlignmentFlag.AlignLeft)
        self.boutons("Fermer", "Ouvrir un ticket")
        self.accord.clicked.connect(ouvrir)

    def _copier(self):
        QApplication.clipboard().setText(self.rapport)
        self.copie.changer(texte="Copié")


class DialogueFiltres(Dialogue):
    """Ce que la liste montre. Chaque changement vaut tout de suite."""

    AUTRE = -1

    def __init__(self, parent, reglages, changer):
        super().__init__(parent, "Filtres", "Que montrer dans la liste ?")
        self.setFixedWidth(560)
        self.reglages, self.changer = reglages, changer
        self.corps.addWidget(etiquette(
            "Un compte ou une page que tu suis reste toujours visible.", "discret", True))
        s = seuils.actuels()
        self.score = self._rang("Score", Choix([("Tous", 0), *(
            (f"{n} ou plus", n) for n in (s.moyen, s.eleve))]))
        self.pages = self._rang("Pages", Choix([("Articles seulement", True),
                                                ("Toutes les pages", False)]))
        self.creations = self._rang("Nouvelles pages", Choix(list(CREATIONS)))
        self.corps.addSpacing(4)
        self.corps.addWidget(etiquette("Comptes", "fort"))
        self.comptes = {}
        for cle, nom in COMPTES:
            self.comptes[cle] = case = Case(nom)
            self.corps.addWidget(case)
        self.corps.addSpacing(4)
        self.editions = self._rang("Contributions du compte", Choix([
            ("Sans limite", 0), *((f"{nombre(n)} au plus", n) for n in EDITIONS if n),
            ("Un autre maximum…", self.AUTRE)]))
        self.saisie = QLineEdit()
        self.saisie.setValidator(QIntValidator(1, EDITIONS_MAX, self))
        self.saisie.setPlaceholderText("Nombre de contributions au plus")
        self.saisie.setAccessibleName("Nombre de contributions au plus")
        self.corps.addWidget(self.saisie)
        self.corps.addSpacing(4)
        self.corps.addWidget(etiquette("Profils", "fort"))
        self.corps.addWidget(etiquette(
            "Un bouton au-dessus de la liste remettra ces filtres en un clic.",
            "discret", True))
        rang = QHBoxLayout()
        self.nom = QLineEdit()
        self.nom.setMaxLength(NOM_MAX)
        self.nom.setPlaceholderText("Nom du profil, « Nouvelles pages » par exemple")
        self.nom.setAccessibleName("Nom du profil")
        self.nom.textChanged.connect(self._accorder_profils)
        self.nom.returnPressed.connect(self._garder_profil)
        rang.addWidget(self.nom, 1)
        self.garder = Bouton("Enregistrer", genre="secondaire",
                             description="Garder ces filtres sous ce nom")
        self.garder.clicked.connect(self._garder_profil)
        rang.addWidget(self.garder)
        self.corps.addLayout(rang)
        rang = QHBoxLayout()
        self.profils = Choix([])
        self.profils.setAccessibleName("Profils enregistrés")
        self.profils.activated.connect(self._choisir_profil)
        rang.addWidget(self.profils, 1)
        self.retrait = Bouton("Supprimer", genre="secondaire",
                              description="Supprimer le profil choisi, sans changer les filtres")
        self.retrait.clicked.connect(self._retirer_profil)
        rang.addWidget(self.retrait)
        self.corps.addLayout(rang)
        self.boutons("Filtres d'origine", "Fermer")
        self.refus.clicked.disconnect()
        self.refus.clicked.connect(self._remettre)
        self.montrer()
        for champ, choix in (("score_min", self.score), ("articles_seuls", self.pages),
                             ("creations", self.creations)):
            choix.currentIndexChanged.connect(
                lambda _, c=champ, x=choix: self._changer(c, x.currentData()))
        for case in self.comptes.values():
            case.toggled.connect(self._changer_comptes)
        self.editions.currentIndexChanged.connect(self._changer_editions)
        self.saisie.textEdited.connect(self._lire_saisie)

    def _rang(self, nom, choix):
        rang = QHBoxLayout()
        rang.addWidget(etiquette(nom), 1)
        choix.setFixedWidth(270)
        choix.setAccessibleName(nom)
        rang.addWidget(choix)
        self.corps.addLayout(rang)
        return choix

    def montrer(self):
        r = self.reglages
        elements = [self.score, self.pages, self.creations, self.editions, *self.comptes.values()]
        for e in elements:
            e.blockSignals(True)
        for choix, valeur in ((self.score, r.score_min), (self.pages, r.articles_seuls),
                              (self.creations, r.creations)):
            choix.setCurrentIndex(max(0, choix.findData(valeur)))
        for cle, case in self.comptes.items():
            case.setChecked(cle in r.comptes)
        connu = r.editions_max in EDITIONS
        self.editions.setCurrentIndex(self.editions.findData(
            r.editions_max if connu else self.AUTRE))
        self.saisie.setText("" if connu else str(r.editions_max))
        self.saisie.setVisible(not connu)
        for e in elements:
            e.blockSignals(False)
        self._montrer_profils()

    def _changer(self, champ, valeur):
        self.changer(champ, valeur)
        self._montrer_profils()

    # --- profils --------------------------------------------------------------

    def _montrer_profils(self):
        """Remplit la liste et y montre le profil en service, s'il y en a un."""
        profils, actif = self.reglages.profils, profil_actif(self.reglages)
        self.profils.clear()
        if not actif:
            self.profils.addItem("Mes profils…" if profils
                                 else "Aucun profil enregistré", None)
        for p in profils:
            self.profils.addItem(p["nom"], p["nom"])
        self.profils.setCurrentIndex(max(0, self.profils.findData(actif["nom"] if actif else None)))
        self.profils.setEnabled(bool(profils))
        self._accorder_profils()

    def _accorder_profils(self, *_):
        nom = nommer_profil(self.nom.text())
        noms = [p["nom"] for p in self.reglages.profils]
        plein = len(noms) >= PROFILS_MAX and nom not in noms
        self.garder.setEnabled(bool(nom) and not plein)
        self.garder.setToolTip(f"{PROFILS_MAX} profils au plus : supprimes-en un d'abord." if plein
                               else "Garder ces filtres sous ce nom")
        self.garder.changer("Remplacer" if nom in noms else "Enregistrer")
        self.retrait.setEnabled(self.profils.currentData() is not None)

    def _garder_profil(self):
        if not self.garder.isEnabled():
            return
        profil = composer_profil(nommer_profil(self.nom.text()), self.reglages)
        profils = list(self.reglages.profils)
        rang = next((i for i, p in enumerate(profils) if p["nom"] == profil["nom"]), len(profils))
        profils[rang:rang + 1] = [profil]
        self.nom.clear()
        self._changer("profils", profils)

    def _choisir_profil(self, *_):
        nom = self.profils.currentData()
        profil = next((p for p in self.reglages.profils if p["nom"] == nom), None)
        if profil:
            for champ, valeur in filtres_du_profil(profil, self.reglages).items():
                self.changer(champ, valeur)
            self.montrer()
            self.ajuster()

    def _retirer_profil(self):
        nom = self.profils.currentData()
        self._changer("profils", [p for p in self.reglages.profils if p["nom"] != nom])

    def _changer_comptes(self, *_):
        self._changer("comptes", [cle for cle, case in self.comptes.items() if case.isChecked()])

    def _changer_editions(self, *_):
        autre = self.editions.currentData() == self.AUTRE
        self.saisie.setVisible(autre)
        self.ajuster()
        if autre:
            self.saisie.setFocus()
            self._lire_saisie()
        else:
            self._changer("editions_max", self.editions.currentData())

    def _lire_saisie(self, *_):
        if self.saisie.hasAcceptableInput():
            self._changer("editions_max", int(self.saisie.text()))

    def _remettre(self):
        origine = Filtres()
        for champ in ("score_min", "articles_seuls", "creations", "editions_max"):
            self.changer(champ, getattr(origine, champ))
        self.changer("comptes", list(origine.comptes))
        self.montrer()
        self.ajuster()


class DialogueSuivis(Dialogue):
    """Liste des comptes et pages suivis. Chaque changement vaut tout de suite."""

    def __init__(self, parent, suivis, changer):
        super().__init__(parent, "Surveillance", "Comptes et pages suivis")
        self.setFixedWidth(560)
        self.suivis, self.changer = suivis, changer
        self.genre = "comptes"
        self.corps.addWidget(etiquette(
            "Leurs modifications passent en haut de la liste, malgré les filtres.",
            "discret", True))
        self.corps.addWidget(Segments([("Comptes", "comptes"), ("Pages", "pages")], self.genre,
                                      self._montrer))
        rang = QHBoxLayout()
        self.saisie = QLineEdit()
        self.saisie.returnPressed.connect(self._ajouter)
        rang.addWidget(self.saisie, 1)
        ajout = Bouton("Suivre", "plus", genre="secondaire")
        ajout.clicked.connect(self._ajouter)
        rang.addWidget(ajout)
        self.corps.addLayout(rang)
        self.liste = QListWidget(objectName="messages")
        self.liste.setFixedHeight(230)
        self.corps.addWidget(self.liste)
        self.boutons("Ne plus suivre", "Fermer")
        self.refus.clicked.disconnect()
        self.refus.clicked.connect(self._retirer)
        self._montrer(self.genre)

    def _montrer(self, genre):
        self.genre = genre
        invite = "Nom du compte" if genre == "comptes" else "Titre de la page"
        self.saisie.setPlaceholderText(invite)
        self.saisie.setAccessibleName(invite)
        self.liste.clear()
        for nom in sorted(getattr(self.suivis, genre)):
            self.liste.addItem(QListWidgetItem(nom))
        self.liste.setCurrentRow(0)
        self.refus.setEnabled(self.liste.count() > 0)

    def _ajouter(self):
        nom = normaliser(self.saisie.text())
        if nom and nom not in getattr(self.suivis, self.genre):
            self.changer(self.genre, nom)
        self.saisie.clear()
        self._montrer(self.genre)

    def _retirer(self):
        if self.liste.currentItem():
            self.changer(self.genre, self.liste.currentItem().text())
            self._montrer(self.genre)
