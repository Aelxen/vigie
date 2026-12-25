"""Boîtes de dialogue annexes : aperçu d'un message, journal des actions, suivis."""

from dataclasses import dataclass
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit,
    QTextBrowser,
)

from . import source
from .composants import Bouton, Segments, etiquette
from .dialogues import Dialogue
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


@dataclass(frozen=True)
class Acte:
    """Une ligne du journal des actions ; `lien` : paramètres de la page à ouvrir."""

    texte: str
    lien: dict
    echec: bool = False
    heure: datetime = None


class DialogueActes(Dialogue):
    """Ce que l'opérateur a fait depuis l'ouverture de Vigie."""

    def __init__(self, parent, actes, ouvrir):
        super().__init__(parent, "Journal", "Tes actions depuis l'ouverture")
        self.setFixedWidth(760)
        self.actes, self.ouvrir = actes[::-1], ouvrir
        self.liste = QListWidget(objectName="messages")
        self.liste.setFixedHeight(360)
        self.liste.setWordWrap(True)
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.liste.setAccessibleName("Actions, de la plus récente à la plus ancienne")
        for a in self.actes:
            self.liste.addItem(f"{a.heure:%H:%M}   {'Échec. ' if a.echec else ''}{a.texte}")
        self.liste.itemActivated.connect(lambda _: self._ouvrir())
        self.corps.addWidget(self.liste)
        self.corps.addWidget(etiquette(
            "Choisis une ligne pour la voir sur frwiki. Ce journal s'efface à la fermeture de "
            "Vigie." if actes else "Aucune action pour l'instant.", "discret", True))
        self.boutons("Voir sur frwiki", "Fermer")
        self.refus.clicked.disconnect()
        self.refus.clicked.connect(self._ouvrir)
        self.refus.setEnabled(bool(actes))
        self.liste.setCurrentRow(0)

    def _ouvrir(self):
        if self.liste.currentRow() >= 0:
            self.ouvrir(**self.actes[self.liste.currentRow()].lien)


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
