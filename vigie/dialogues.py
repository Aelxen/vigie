"""Boîtes de dialogue, dont la fenêtre d'authentification."""

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLineEdit, QVBoxLayout

from . import coffre
from .actions import motif_libre
from .composants import Bouton, Choix, Icone, cadre, etiquette
from .modele import AUTEUR_MASQUE
from .moderation import (
    DUREE_TEMPORAIRE, DUREES, MOTIFS_BLOCAGE, DemandeBlocage, critere_libre, criteres,
    message_suppression, motif_complet,
)

ROBOTS = "https://fr.wikipedia.org/wiki/Special:BotPasswords"


class Dialogue(QDialog):
    """Base des boîtes de dialogue : titre, contenu, deux boutons."""

    def __init__(self, parent, fenetre, titre):
        super().__init__(parent)
        self.setWindowTitle(fenetre)
        self.setFixedWidth(500)
        self.corps = QVBoxLayout(self)
        self.corps.setContentsMargins(28, 24, 28, 22)
        self.corps.setSpacing(12)
        self.corps.addWidget(etiquette(titre, "entete", True))

    def boutons(self, refuser, accepter):
        rang = QHBoxLayout()
        rang.addStretch(1)
        self.refus = Bouton(refuser)
        self.refus.clicked.connect(self.reject)
        rang.addWidget(self.refus)
        self.accord = Bouton(accepter, genre="plein")
        self.accord.clicked.connect(self.accept)
        rang.addWidget(self.accord)
        self.corps.addSpacing(6)
        self.corps.addLayout(rang)

    def pied(self, essai):
        self.corps.addWidget(etiquette(
            "Mode essai : rien ne sera publié." if essai
            else "Mode réel : l'action part tout de suite sur frwiki.", "discret", True))

    def showEvent(self, evenement):
        self.ajuster()
        super().showEvent(evenement)

    def ajuster(self):
        # Les textes sur plusieurs lignes ne fixent leur hauteur qu'une fois stylés.
        self.corps.invalidate()
        self.setFixedHeight(self.corps.totalHeightForWidth(self.width()))

    def champ(self, invite, valeur=""):
        c = QLineEdit(valeur)
        c.setPlaceholderText(invite)
        c.setAccessibleName(invite)
        c.returnPressed.connect(self.accept)
        self.corps.addWidget(c)
        return c


def confirmer(parent, question):
    boite = Dialogue(parent, "Confirmer", question)
    boite.boutons("Ne rien faire", "Continuer")
    return boite.exec() == QDialog.DialogCode.Accepted


class DialogueMotif(Dialogue):
    """Motif libre, repris dans le résumé et dans le message."""

    def __init__(self, parent):
        super().__init__(parent, "Autre motif", "Pourquoi reviens-tu sur cette modification ?")
        self.motif = None
        self.saisie = self.champ("Par exemple : date contredite par la source citée")
        self.erreur = etiquette("Le texte figurera dans l'historique et dans le message.",
                                "discret", True)
        self.corps.addWidget(self.erreur)
        self.boutons("Ne rien faire", "Publier")

    def accept(self):
        try:
            self.motif = motif_libre(self.saisie.text())
        except ValueError as e:
            self.erreur.setText(str(e) if self.saisie.text().strip() else "Écris un motif.")
            return
        super().accept()


class DialogueCode(Dialogue):
    """Code de vérification demandé par Wikipédia pendant la connexion."""

    def __init__(self, etape, parent):
        courriel = "email" in etape.message
        super().__init__(parent, "Vérification", "Wikipédia demande un code de vérification")
        self.corps.addWidget(etiquette(
            "Il vient d'être envoyé à ton adresse électronique." if courriel
            else "Ouvre ton application de double authentification et recopie le code.",
            "discret", True))
        self._champs = {nom: self.champ(libelle) for nom, libelle in etape.champs}
        self.boutons("Annuler", "Valider")

    def valeurs(self):
        saisies = {nom: c.text().strip() for nom, c in self._champs.items()}
        return {nom: v for nom, v in saisies.items() if v}

    def accept(self):
        if self.valeurs():
            super().accept()


class Authentification(Dialogue):
    """Connexion au compte. S'ouvre avant Vigie, puis à la demande.

    La boîte ne se ferme qu'une fois la session ouverte ou la consultation choisie ;
    une erreur s'affiche sur place. Fermée au lancement, elle quitte Vigie.
    """

    def __init__(self, client, reglages, executeur, parent=None):
        super().__init__(parent, "Vigie : connexion", "Connecte-toi à Wikipédia")
        self.client, self.reglages, self.executeur = client, reglages, executeur
        self.occupee = False
        self.non_gardee = False  # Windows a refusé d'enregistrer la session
        marque = QHBoxLayout()
        marque.setSpacing(8)
        marque.addWidget(Icone("phare", 28))
        marque.addWidget(etiquette("Vigie", "marque"), 1)
        self.corps.insertLayout(0, marque)
        self.corps.insertSpacing(1, 6)

        self.saisie = self.champ("Nom d'utilisateur, ou Compte@robot", reglages.utilisateur)
        self.mot_de_passe = self.champ("Mot de passe")
        self.mot_de_passe.setEchoMode(QLineEdit.EchoMode.Password)
        self.garder = QCheckBox("Rester connecté")
        self.garder.setChecked(True)
        self.corps.addWidget(self.garder)
        self.message = etiquette("", "discret", True)
        self.message.hide()
        self.corps.addWidget(self.message)
        carte, c = cadre("carte", (14, 10, 14, 11), 4)
        c.addWidget(etiquette(
            "Compte normal : ton mot de passe part directement à fr.wikipedia.org. Vigie garde "
            "la session, jamais ce mot de passe.", "petit", True))
        c.addWidget(etiquette(
            "Mot de passe de robot : il limite Vigie aux droits que tu coches.", "petit", True))
        c.addWidget(etiquette(
            "Sans connexion : tu peux consulter, pas agir. Le nom saisi sert de contact dans les "
            "requêtes, comme Wikimedia le demande.", "petit", True))
        self.corps.addWidget(carte)
        page = Bouton("Créer un mot de passe de robot", "article")
        page.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(ROBOTS)))
        self.corps.addWidget(page, 0, Qt.AlignmentFlag.AlignLeft)
        self.boutons("Consulter sans connexion", "Se connecter")
        self.refus.clicked.disconnect()
        self.refus.clicked.connect(self.consulter)
        (self.mot_de_passe if self.nom() else self.saisie).setFocus()

    def nom(self):
        """Nom normalisé comme le fait MediaWiki : espaces simples, initiale capitale."""
        propre = " ".join(self.saisie.text().replace("_", " ").replace("|", " ").split())
        return propre[:1].upper() + propre[1:]

    def secret(self):
        # Un mot de passe habituel peut commencer ou finir par une espace.
        texte = self.mot_de_passe.text()
        return texte.strip() if "@" in self.nom() else texte

    def reprendre(self):
        """Rouvre la session gardée, s'il y en a une."""
        if self.nom() and coffre.lire(self.nom()):
            self.accept()

    def accept(self):
        if self.occupee:
            return
        nom, saisi = self.nom(), self.secret()
        if not nom:
            self._dire("Écris ton nom d'utilisateur.", "eleve")
            self.saisie.setFocus()
            return
        garde = None if saisi else coffre.lire(nom)
        if not saisi and not garde:
            self._dire("Écris ton mot de passe.", "eleve")
            self.mot_de_passe.setFocus()
            return
        self._occuper(True)
        self._dire("Connexion en cours…" if saisi else f"Reprise de ta session, {nom}…")
        if garde and "@" not in nom:
            ouvrir = lambda: self.client.reprendre(nom, garde)  # noqa: E731
        else:
            ouvrir = lambda: self.client.connecter(nom, saisi or garde)  # noqa: E731
        self.executeur.lancer(ouvrir, self._suivre, self._echouer, priorite=4)

    def _suivre(self, etape):
        if etape is None:
            self._reussir()
            return
        boite = DialogueCode(etape, self)
        if boite.exec() == QDialog.DialogCode.Accepted:
            valeurs = boite.valeurs()
            self.executeur.lancer(
                lambda: self.client.completer(valeurs), self._suivre, self._echouer, priorite=4)
        else:
            self._occuper(False)
            self._dire("Connexion annulée : le code n'a pas été saisi.")

    def _reussir(self):
        nom, saisi = self.nom(), self.secret()
        if saisi:
            self._oublier_ancien(nom)
            if self.garder.isChecked():
                # Pour un compte normal, on garde la session, jamais le mot de passe.
                self.non_gardee = not coffre.garder(
                    nom, saisi if "@" in nom else self.client.session())
        if not self.garder.isChecked():
            coffre.oublier(nom)
        self._enregistrer(nom)

    def _echouer(self, erreur):
        if erreur.code == "session":
            coffre.oublier(self.nom())
        self._occuper(False)
        self._dire(f"{erreur}.", "eleve")
        self.mot_de_passe.selectAll()
        self.mot_de_passe.setFocus()

    def consulter(self):
        nom = self.nom()
        self._oublier_ancien(nom)
        if not self.garder.isChecked():
            coffre.oublier(nom)
        self.client.identifier(nom.split("@")[0])
        self._enregistrer(nom)

    def _oublier_ancien(self, nom):
        if self.reglages.utilisateur not in ("", nom):
            coffre.oublier(self.reglages.utilisateur)

    def _enregistrer(self, nom):
        self.reglages.utilisateur = nom
        self.reglages.enregistrer()
        self.occupee = False
        super().accept()

    def reject(self):
        # Ouverte depuis Vigie, elle attend la réponse : la session est en jeu.
        if not (self.occupee and self.parent()):
            super().reject()

    def _occuper(self, occupee):
        self.occupee = occupee
        for w in (self.saisie, self.mot_de_passe, self.garder, self.refus, self.accord):
            w.setEnabled(not occupee)

    def _dire(self, texte, couleur="discret"):
        self.message.setObjectName(couleur)
        self.message.style().polish(self.message)
        self.message.setText(texte)
        self.message.show()
        self.ajuster()


class DialogueSuppression(Dialogue):
    """Motif de suppression. `directe` : le compte peut supprimer lui-même."""

    def __init__(self, parent, m, versions, avertissements, directe, essai):
        verbe = "Supprimer" if directe else "Demander la suppression de"
        super().__init__(parent, "Suppression", f"{verbe} «\u00a0{m.page}\u00a0»")
        self.m, self.avertissements = m, avertissements
        autres = {v.get("user", AUTEUR_MASQUE) for v in versions} - {m.auteur}
        if autres:
            s = "s" if len(autres) > 1 else ""
            self.corps.addWidget(etiquette(
                f"{len(autres)} autre{s} compte{s} {'ont' if s else 'a'} aussi modifié cette page.",
                "eleve", True))
        if not directe:
            self.corps.addWidget(etiquette(
                "Vigie pose le bandeau {{Suppression Immédiate}} et inscrit la page sur "
                "Wikipédia:Demande de suppression immédiate.", "discret", True))
        self.choix = Choix([(c.raison, c) for c in criteres(m.espace)] + [("Autre motif…", "autre")],
                           "Choisis un motif")
        self.corps.addWidget(self.choix)
        self.libre = self.champ("Écris le motif")
        self.libre.hide()
        self.prevenir = QCheckBox()
        self.corps.addWidget(self.prevenir)
        self.pied(essai)
        self.boutons("Ne rien faire", "Supprimer" if directe else "Demander")
        self.choix.currentIndexChanged.connect(self._changer)
        self.libre.textChanged.connect(self._changer)
        self._changer()

    def critere(self):
        """Critère choisi, ou None s'il en manque un."""
        choisi = self.choix.currentData()
        if choisi != "autre":
            return choisi
        try:
            return critere_libre(self.libre.text())
        except ValueError:
            return None

    def _changer(self, *_):
        critere = self.critere()
        self.libre.setVisible(self.choix.currentData() == "autre")
        self.accord.setEnabled(critere is not None)
        message = critere and message_suppression(self.m, critere, self.avertissements)
        self.prevenir.setEnabled(bool(message))
        self.prevenir.setChecked(bool(message))
        self.prevenir.setText(f"Prévenir {self.m.auteur}" if message or not critere
                              else "Pas de message prévu pour ce motif")
        self.ajuster()

    def accept(self):
        if self.critere():
            super().accept()


class DialogueBlocage(Dialogue):
    """Durée et motif d'un blocage. Rien n'est présélectionné pour un compte enregistré."""

    def __init__(self, parent, m, essai):
        super().__init__(parent, "Blocage", f"Bloquer {m.auteur}")
        temporaire = m.temporaire
        self.duree = Choix([(d[0], d) for d in DUREES], "Choisis une durée",
                           next(d for d in DUREES if d[1] == DUREE_TEMPORAIRE) if temporaire
                           else None)
        self.motif = Choix(MOTIFS_BLOCAGE, "Choisis un motif",
                           MOTIFS_BLOCAGE[0][1] if temporaire else None)
        self.corps.addWidget(self.duree)
        self.corps.addWidget(self.motif)
        self.precision = self.champ("Précision, facultative")
        self.discussion = QCheckBox("Le laisser écrire sur sa page de discussion")
        self.discussion.setChecked(True)
        self.courriel = QCheckBox("Le laisser envoyer des courriels")
        self.courriel.setChecked(True)
        self.prevenir = QCheckBox("Laisser un message sur sa page de discussion")
        self.prevenir.setChecked(True)
        for case in (self.discussion, self.courriel, self.prevenir):
            self.corps.addWidget(case)
        self.pied(essai)
        self.boutons("Ne rien faire", "Bloquer")
        self.nom = m.auteur
        for signal in (self.duree.currentIndexChanged, self.motif.currentIndexChanged,
                       self.precision.textChanged):
            signal.connect(self._changer)
        # {{Bloqué}} invite à répondre sur place : inutile si la page est fermée au compte.
        self.discussion.toggled.connect(self.prevenir.setChecked)
        self.discussion.toggled.connect(self.prevenir.setEnabled)
        self._changer()

    def demande(self):
        """DemandeBlocage choisie, ou None si elle est incomplète."""
        duree, motif = self.duree.currentData(), self.motif.currentData()
        if not duree or not motif:
            return None
        try:
            motif = motif_complet(motif, self.precision.text())
        except ValueError:
            return None
        return DemandeBlocage(self.nom, duree, motif, self.discussion.isChecked(),
                              self.courriel.isChecked(), self.prevenir.isChecked())

    def _changer(self, *_):
        self.accord.setEnabled(self.demande() is not None)

    def accept(self):
        if self.demande():
            super().accept()


class DialogueSignalement(Dialogue):
    """Demande de blocage aux administrateurs, préremplie."""

    def __init__(self, parent, m, essai):
        super().__init__(parent, "Signalement", f"Signaler {m.auteur}")
        self.corps.addWidget(etiquette(
            f"La demande ira sur Wikipédia:Vandalisme en cours, avec la modification de "
            f"«\u00a0{m.page}\u00a0» en exemple.", "discret", True))
        self.choix = Choix(MOTIFS_BLOCAGE, valeur=MOTIFS_BLOCAGE[0][1])
        self.corps.addWidget(self.choix)
        self.precision = self.champ("Précision, facultative")
        self.pied(essai)
        self.boutons("Ne rien faire", "Signaler")
        self.precision.textChanged.connect(lambda: self.accord.setEnabled(bool(self.motif())))

    def motif(self):
        try:
            return motif_complet(self.choix.currentData(), self.precision.text())
        except ValueError:
            return None

    def accept(self):
        if self.motif():
            super().accept()
