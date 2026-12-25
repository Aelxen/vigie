"""Fenêtre de configuration : messages et motifs ajoutés par l'opérateur."""

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLineEdit, QListWidget, QPlainTextEdit, QVBoxLayout, QWidget,
)

from .composants import Bouton, Segments, etiquette
from .dialogues import Dialogue, confirmer
from .messages import GENRES, PAR_CLE, Personnel, enregistrer

VARIABLES = {
    "avertissement": "$page, $compte et $version (numéro de la modification)",
    "suppression": "$page et $compte",
    "blocage": "$compte et $duree",
}
EXEMPLES = {
    "avertissement": "{{subst:Mon modèle|1=$page}}\nou un texte : Bonjour $compte, …",
    "suppression": "Bonjour, la page « $page » a été supprimée car…",
    "blocage": "Bonjour $compte, ton compte est bloqué ($duree) car…",
}


class Configuration(Dialogue):
    """Un onglet par genre : la liste à gauche, le message choisi à droite."""

    def __init__(self, parent, messages, genre="avertissement"):
        super().__init__(parent, "Configuration", "Messages et motifs personnels")
        self.setFixedWidth(780)
        self.depart = messages
        self.messages = [replace(m) for m in messages]
        self.genre = genre
        self.actuel = None
        self.segments = Segments([(g.titre, g.cle) for g in GENRES], genre, self._changer_genre)
        self.corps.addWidget(self.segments)
        self.usage = etiquette("", "discret", True)
        self.corps.addWidget(self.usage)

        rang = QHBoxLayout()
        rang.setSpacing(18)
        gauche = QVBoxLayout()
        self.liste = QListWidget(objectName="messages")
        self.liste.setFixedWidth(230)
        self.liste.setAccessibleName("Messages ajoutés")
        self.liste.currentRowChanged.connect(self._choisir)
        gauche.addWidget(self.liste, 1)
        self.ajout = Bouton("Ajouter", "plus", genre="secondaire")
        self.ajout.clicked.connect(self._ajouter)
        gauche.addWidget(self.ajout)
        rang.addLayout(gauche)

        cote = QWidget(objectName="transparent")
        cote.setFixedHeight(400)
        droite = QVBoxLayout(cote)
        droite.setContentsMargins(0, 0, 0, 0)
        self.vide = etiquette("", "discret", True)
        self.vide.setAlignment(Qt.AlignmentFlag.AlignCenter)
        droite.addWidget(self.vide, 1)
        self.fiche = QWidget(objectName="transparent")
        f = QVBoxLayout(self.fiche)
        f.setContentsMargins(0, 0, 0, 0)
        f.setSpacing(6)
        self.nom = self._ligne(f, "Nom dans Vigie")
        self.titre_motif = etiquette("", "fort")
        self.motif = self._ligne(f, "Motif", self.titre_motif)
        self.titre_message = etiquette("", "fort")
        self.message = QPlainTextEdit(objectName="message")
        self.message.setAccessibleName("Message")
        self.message.setTabChangesFocus(True)
        self.message.textChanged.connect(self._noter)
        self.variables = etiquette("", "petit", True)
        f.addWidget(self.titre_message)
        f.addWidget(self.message, 1)
        f.addWidget(self.variables)
        self.retrait = Bouton("Retirer", "corbeille", teinte="eleve")
        self.retrait.clicked.connect(self._retirer)
        self.reste = QWidget(objectName="transparent")  # tient la place du message absent
        f.addWidget(self.reste, 1)
        f.addWidget(self.retrait, 0, Qt.AlignmentFlag.AlignRight)
        droite.addWidget(self.fiche, 1)
        rang.addWidget(cote, 1)
        self.corps.addLayout(rang)
        self.erreur = etiquette("", "eleve", True)
        self.corps.addWidget(self.erreur)
        self.boutons("Annuler", "Enregistrer")
        self._changer_genre(genre)
        self.liste.setFocus()

    def _ligne(self, disposition, nom, titre=None):
        disposition.addWidget(titre or etiquette(nom, "fort"))
        champ = QLineEdit()
        champ.setAccessibleName(nom)
        champ.textEdited.connect(self._noter)
        disposition.addWidget(champ)
        return champ

    def _du_genre(self):
        return [m for m in self.messages if m.genre == self.genre]

    def _changer_genre(self, cle, choisi=None):
        self.genre, g = cle, PAR_CLE[cle]
        self.usage.setText(g.usage)
        self.titre_motif.setText(f"Motif ({g.motif[0].lower()}{g.motif[1:]})")
        for w in (self.titre_message, self.message, self.variables):
            w.setVisible(bool(g.message))
        self.reste.setVisible(not g.message)
        if g.message:
            self.titre_message.setText(f"Message ({g.message[0].lower()}{g.message[1:]})")
            self.message.setPlaceholderText(EXEMPLES[cle])
            self.variables.setText(
                f"Vigie remplace {VARIABLES[cle]}, et signe le message s'il ne l'est pas.")
        self.vide.setText("Aucun ajout pour l'instant.\nLes choix habituels de frwiki restent "
                          "proposés à côté des tiens.")
        self.liste.blockSignals(True)
        self.liste.clear()
        siens = self._du_genre()
        self.liste.addItems([m.nom or "Sans nom" for m in siens])
        rang = next((i for i, m in enumerate(siens) if m is choisi), 0 if siens else -1)
        self.liste.setCurrentRow(rang)
        self.liste.blockSignals(False)
        self._choisir(rang)

    def _choisir(self, rang):
        siens = self._du_genre()
        self.actuel = None  # le remplissage ci-dessous n'est pas une saisie
        m = siens[rang] if 0 <= rang < len(siens) else None
        self.fiche.setVisible(m is not None)
        self.vide.setVisible(m is None)
        self.erreur.setText("")
        if m:
            self.nom.setText(m.nom)
            self.motif.setText(m.motif)
            self.message.setPlainText(m.message)
            self.actuel = m

    def _noter(self, *_):
        m = self.actuel
        if not m:
            return
        m.nom, m.motif = self.nom.text().strip(), self.motif.text().strip()
        m.message = self.message.toPlainText().strip()
        self.liste.currentItem().setText(m.nom or "Sans nom")
        self.erreur.setText("")

    def _ajouter(self):
        m = Personnel(self.genre)
        self.messages.append(m)
        self._changer_genre(self.genre, m)
        self.nom.setFocus()

    def _retirer(self):
        self.messages = [m for m in self.messages if m is not self.actuel]
        self._changer_genre(self.genre)

    def accept(self):
        for m in self.messages:
            if m.erreur():
                self.segments.choisir(m.genre)
                self._changer_genre(m.genre, m)
                self.erreur.setText(m.erreur())
                return
        try:
            enregistrer(self.messages)
        except OSError as e:
            self.erreur.setText(f"L'enregistrement a échoué : {e.strerror or e}.")
            return
        super().accept()

    def reject(self):
        if self.messages == self.depart or confirmer(
                self, "Fermer sans enregistrer tes changements ?"):
            super().reject()


def configurer(parent, messages, genre="avertissement"):
    """Messages enregistrés, ou `messages` inchangés si l'opérateur renonce."""
    boite = Configuration(parent, messages, genre)
    accepte = boite.exec() == QDialog.DialogCode.Accepted
    return boite.messages if accepte else messages
