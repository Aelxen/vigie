"""Page de la configuration : messages et motifs ajoutés par l'opérateur."""

from dataclasses import replace
from types import SimpleNamespace

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QVBoxLayout,
    QWidget,
)

from .actions import MOTIFS, Message, message_accueil, message_motif, message_vandalisme
from .composants import Bouton, Segments, etiquette
from .messages import GENRES, PAR_CLE, Personnel, cle_native, completer
from .modele import Avertissements
from .moderation import (
    CRITERES, DUREES, MOTIFS_BLOCAGE, DemandeBlocage, message_blocage, message_suppression,
)
from .theme import couleurs

VARIABLES = {
    "avertissement": "$page, $compte et $version (numéro de la modification)",
    "suppression": "$page et $compte",
    "blocage": "$compte et $duree",
    "accueil": "$page et $compte",
}
EXEMPLES = {
    "avertissement": "{{subst:Mon modèle|1=$page}}\nou un texte : Bonjour $compte, …",
    "suppression": "Bonjour, la page « $page » a été supprimée car…",
    "accueil": "Bienvenue $compte ! Merci pour ta modification de « $page ».",
    "blocage": "Bonjour $compte, ton compte est bloqué ($duree) car…",
}


def natifs(genre):
    """Choix fournis par Vigie, avec une remarque : (Personnel, remarque).

    Le wikicode vient des fonctions qui l'écrivent, les variables à la place des valeurs.
    """
    m = SimpleNamespace(page="$page", auteur="$compte", espace=0)
    if genre == "avertissement":
        return [
            (Personnel(genre, v.titre, "", v.wikicode), remarque) for v, remarque in (
                (message_vandalisme("$page", Avertissements()), "Envoyé par « Révoquer et avertir »."),
                (message_vandalisme("$page", Avertissements(1, 1)),
                 "Envoyé par « Révoquer et avertir » à un compte averti depuis moins de sept jours."))
        ] + [
            (Personnel(genre, x.libelle, x.resume, message_motif(m, "$version", x).wikicode),
             "Motif proposé par « Motif », message proposé par « Message ».") for x in MOTIFS
        ]
    if genre == "accueil":
        choix = []
        for temporaire, remarque in ((False, "Pour un compte enregistré."),
                                     (True, "Pour un compte temporaire.")):
            v = message_accueil(SimpleNamespace(temporaire=temporaire, anonyme=False))
            choix.append((Personnel(genre, v.titre, v.resume, v.wikicode), remarque))
        return choix
    if genre == "suppression":
        choix = []
        for c in CRITERES:
            message = message_suppression(m, c, Avertissements())
            if c.code == "G3":
                remarque = "Ou le dernier avertissement, si le compte a déjà été averti."
            else:
                remarque = "Seulement pour un article." if message else ""
            choix.append((Personnel(genre, c.titre, c.resume, message.wikicode if message else ""),
                          remarque))
        return choix
    remarque = "Le message dépend de la durée choisie." if genre == "blocage" else ""
    return [(Personnel(genre, nom, motif), remarque) for nom, motif in MOTIFS_BLOCAGE]


class PageMessages(QWidget):
    """Un onglet par genre : la liste à gauche, le message choisi à droite."""

    def __init__(self, parent, messages, apercevoir=None, genre="avertissement", caches=()):
        super().__init__(parent, objectName="transparent")
        self.corps = QVBoxLayout(self)
        self.corps.setContentsMargins(0, 0, 0, 0)
        self.corps.setSpacing(10)
        self.messages = [replace(m) for m in messages]
        self.caches = set(caches)  # choix de Vigie que l'opérateur ne veut plus voir
        self.genre = genre
        self.actuel = None  # message de l'opérateur en cours de saisie
        self.rangs = []  # (message, remarque, modifiable) par ligne, None pour un intertitre
        self.segments = Segments([(g.titre, g.cle) for g in GENRES], genre, self._changer_genre)
        self.corps.addWidget(self.segments)
        self.usage = etiquette("", "discret", True)
        self.corps.addWidget(self.usage)

        rang = QHBoxLayout()
        rang.setSpacing(18)
        gauche = QVBoxLayout()
        self.liste = QListWidget(objectName="messages")
        self.liste.setFixedWidth(230)
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.liste.setAccessibleName("Messages")
        self.liste.currentRowChanged.connect(self._choisir)
        gauche.addWidget(self.liste, 1)
        self.ajout = Bouton("Ajouter", "plus", genre="secondaire")
        self.ajout.clicked.connect(lambda: self._ajouter())
        gauche.addWidget(self.ajout)
        rang.addLayout(gauche)

        cote = QWidget(objectName="transparent")
        cote.setFixedHeight(360)
        droite = QVBoxLayout(cote)
        droite.setContentsMargins(0, 0, 0, 0)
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
        bas = QHBoxLayout()
        self.apercu = Bouton("Aperçu", "oeil")
        self.apercu.clicked.connect(lambda: apercevoir(self, self._exemple()))
        bas.addWidget(self.apercu)
        bas.addStretch(1)
        bas.addWidget(self.retrait)
        self.cacher = Bouton("Ne plus proposer", "ignorer")
        self.cacher.clicked.connect(self._cacher)
        bas.addWidget(self.cacher)
        self.copie = Bouton("Copier pour modifier", "plus")
        self.copie.clicked.connect(self._copier)
        bas.addWidget(self.copie)
        f.addLayout(bas)
        droite.addWidget(self.fiche, 1)
        rang.addWidget(cote, 1)
        self.corps.addLayout(rang)
        self.erreur = etiquette("", "eleve", True)
        self.corps.addWidget(self.erreur)
        self._changer_genre(genre)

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
        for w in (self.titre_message, self.message, self.variables, self.apercu):
            w.setVisible(bool(g.message))
        self.reste.setVisible(not g.message)
        if g.message:
            self.titre_message.setText(f"Message ({g.message[0].lower()}{g.message[1:]})")
        siens = [(m, "", True) for m in self._du_genre()]
        self.rangs = [*([None, *siens] if siens else []),
                      None, *((m, remarque, False) for m, remarque in natifs(cle))]
        self.liste.blockSignals(True)
        self.liste.clear()
        for i, ligne in enumerate(self.rangs):
            if ligne:
                self.liste.addItem(ligne[0].nom or "Sans nom")
                self.liste.item(i).setToolTip(ligne[0].nom)
                self._marquer(i)
            else:
                titre = QListWidgetItem("Ajoutés par toi" if siens and i == 0 else "Fournis par Vigie")
                titre.setFlags(Qt.ItemFlag.NoItemFlags)
                self.liste.addItem(titre)
        rang = next((i for i, x in enumerate(self.rangs) if x and choisi and (x[0] is choisi or not x[2] and x[0] == choisi)), 1)
        self.liste.setCurrentRow(rang)
        self.liste.blockSignals(False)
        self._choisir(rang)

    def _choisir(self, rang):
        self.actuel = None  # le remplissage ci-dessous n'est pas une saisie
        self.erreur.setText("")
        if not 0 <= rang < len(self.rangs) or not self.rangs[rang]:
            return
        m, remarque, modifiable = self.rangs[rang]
        for champ, texte in ((self.nom, m.nom), (self.motif, m.motif)):
            champ.setReadOnly(not modifiable)
            champ.setText(texte)
            champ.setCursorPosition(0)
        self.motif.setPlaceholderText("" if modifiable else "Aucun")
        self.message.setReadOnly(not modifiable)
        self.message.setPlainText(m.message)
        if modifiable and self.genre in VARIABLES:
            self.message.setPlaceholderText(EXEMPLES[self.genre])
            remarque = (f"Vigie remplace {VARIABLES[self.genre]}, et signe le message s'il ne "
                        "l'est pas.")
        elif not modifiable:
            self.message.setPlaceholderText("Aucun" if self.genre != "blocage" else "\n\n".join(
                f"{d[0]} :\n{message_blocage(DemandeBlocage('', d, m.motif))}"
                for d in (DUREES[3], DUREES[-1])))
        self.variables.setText(remarque)
        self.retrait.setVisible(modifiable)
        self.apercu.setEnabled(bool(m.message))
        self.copie.setVisible(not modifiable)
        self.cacher.setVisible(not modifiable and self._cachable(m))
        self.cacher.changer("Proposer de nouveau" if self._est_cache(m) else "Ne plus proposer",
                            "oeil" if self._est_cache(m) else "ignorer")
        self.actuel = m if modifiable else None

    @staticmethod
    def _cachable(m):
        """Les avertissements pour vandalisme servent toujours à « Et avertir »."""
        return m.genre != "avertissement" or any(m.nom == x.libelle for x in MOTIFS)

    def _est_cache(self, m):
        return cle_native(m.genre, m.nom) in self.caches

    def _marquer(self, rang):
        m, _, modifiable = self.rangs[rang]
        if not modifiable and self._est_cache(m):
            self.liste.item(rang).setText(f"{m.nom} (caché)")
            self.liste.item(rang).setForeground(QColor(couleurs()["discret"]))

    def _cacher(self):
        rang = self.liste.currentRow()
        self.caches ^= {cle_native(self.genre, self.rangs[rang][0].nom)}
        self._changer_genre(self.genre, self.rangs[rang][0])

    def poser_caches(self, caches):
        self.caches = set(caches)
        self._changer_genre(self.genre)

    def _noter(self, *_):
        m = self.actuel
        if not m:
            return
        m.nom, m.motif = self.nom.text().strip(), self.motif.text().strip()
        m.message = self.message.toPlainText().strip()
        self.liste.currentItem().setText(m.nom or "Sans nom")
        self.erreur.setText("")
        self.apercu.setEnabled(bool(m.message))

    def _exemple(self):
        """Message choisi, avec des valeurs d'exemple."""
        m, _, _ = self.rangs[self.liste.currentRow()]
        wikicode = completer(m.message, page="Phare", compte="Exemple", version=1,
                             duree="3 jours")
        return Message(m.nom, wikicode, "")

    def _copier(self):
        self._ajouter(replace(self.rangs[self.liste.currentRow()][0]))

    def _ajouter(self, m=None):
        m = m or Personnel(self.genre)
        self.messages.append(m)
        self._changer_genre(self.genre, m)
        self.nom.setFocus()

    def _retirer(self):
        self.messages = [m for m in self.messages if m is not self.actuel]
        self._changer_genre(self.genre)

    def ajouter_tous(self, messages):
        """Ajoute ceux d'un fichier, sauf ceux déjà présents ; renvoie leur nombre."""
        nouveaux = [m for m in messages if m not in self.messages]
        self.messages += nouveaux
        self._changer_genre(self.genre)
        return len(nouveaux)

    def valider(self):
        """Montre le premier message incomplet, et renvoie faux s'il y en a un."""
        for m in self.messages:
            if m.erreur():
                self.segments.choisir(m.genre)
                self._changer_genre(m.genre, m)
                self.erreur.setText(m.erreur())
                return False
        return True
