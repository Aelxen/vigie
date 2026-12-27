"""Boîtes de dialogue, dont la fenêtre d'authentification."""

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget,
)

from . import VERSION, coffre, journal, maj, oauth, source
from .actions import Message, motif_libre, texte_libre
from .admins import est_admin
from .composants import Bouton, Case, Choix, Icone, Segments, cadre, etiquette
from .droits import Action
from .messages import montre
from .modele import AUTEUR_MASQUE, lire_date
from .moderation import (
    AUCUN, DUREE_TEMPORAIRE, DUREES, DUREES_PROTECTION, MOTIFS_BLOCAGE, MOTIFS_BROUILLON,
    MOTIFS_CREATION, MOTIFS_PROTECTION, NIVEAUX, PAGE_PROTECTION, Critere, DemandeBlocage,
    DemandeProtection, critere_libre, criteres, decrire_protections, message_blocage, message_suppression, motif_complet,
    adresse_brouillon,
)

MODES = [("Surveiller les modifications", "surveillance"), ("Traiter les demandes (admins, bêta)", "admins")]
MONTRES = 4  # échecs détaillés dans une même alerte
ROBOTS = "https://fr.wikipedia.org/wiki/Special:BotPasswords"


_ouvertes = {}  # identité -> boîte, gardée jusqu'à sa destruction par Qt


class Fugace(QDialog):
    """Boîte détruite par Qt une fois fermée, et par lui seul.

    `exec` de PySide retire la boîte à sa fenêtre pour la confier à Python. Le
    ramasse-miettes la détruirait alors à un moment quelconque, parfois pendant que Qt
    parcourt les éléments de la fenêtre : Vigie planterait.
    """

    def exec(self):
        _ouvertes[id(self)] = self
        self.destroyed.connect(lambda _=None, i=id(self): _ouvertes.pop(i, None))
        try:
            return super().exec()
        finally:
            self.deleteLater()  # au prochain tour de boucle : l'appelant peut encore la lire


class Dialogue(Fugace):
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
        rang = self.rang_boutons = QHBoxLayout()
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

    def bouton_apercu(self, action):
        b = Bouton("Voir le message", "oeil")
        b.clicked.connect(action)
        self.corps.addWidget(b, 0, Qt.AlignmentFlag.AlignLeft)
        return b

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


@dataclass
class Echec:
    """Action demandée qui n'a pas abouti."""

    geste: str  # « La révocation », par exemple
    cible: str
    erreur: str
    incertain: bool  # la réponse s'est perdue : l'action a pu être faite
    page: str  # nom du bouton qui ouvre `voir`
    voir: Callable
    revoir: Callable | None = None  # remet la modification à l'écran


class DialogueEchec(Dialogue):
    """Grande alerte : le petit message du bas peut passer inaperçu quand on enchaîne."""

    def __init__(self, parent, echecs, montrer_actes):
        seul = echecs[0] if len(echecs) == 1 else None
        if seul:
            titre = (f"{seul.geste}\u00a0: résultat incertain" if seul.incertain
                     else f"{seul.geste} n'est pas passée" if seul.geste.startswith(("La ", "L'"))
                     else f"{seul.geste} n'est pas passé")
        else:
            titre = (f"{len(echecs)} actions à vérifier" if any(e.incertain for e in echecs)
                     else f"{len(echecs)} actions ne sont pas passées")
        super().__init__(parent, "Échec", titre)
        self.setFixedWidth(560)
        entete = self.corps.takeAt(0).widget()
        entete.setObjectName("alerte")
        rang = QHBoxLayout()
        rang.setSpacing(14)
        rang.addWidget(Icone("avertir", 34, "eleve"), 0, Qt.AlignmentFlag.AlignTop)
        rang.addWidget(entete, 1)
        self.corps.addLayout(rang)
        for e in echecs[:MONTRES]:
            c, d = cadre("carte")
            if not seul:
                d.addWidget(etiquette(e.geste, "discret"))
            d.addWidget(etiquette(e.cible, "fort", True))
            d.addWidget(etiquette(f"{e.erreur}.", None, True))
            self.corps.addWidget(c)
        if len(echecs) > MONTRES:
            self.corps.addWidget(etiquette(
                f"Les {len(echecs) - MONTRES} autres sont dans « Mes actions ».", "discret", True))
        if seul and seul.revoir and not seul.incertain:
            self.corps.addWidget(etiquette("La modification est revenue dans la liste.",
                                           "discret", True))
        revoir = seul and seul.revoir
        self.boutons("Fermer", "Revoir la modification" if revoir else
                     seul.page if seul else "Mes actions")
        self.accepted.connect(revoir or (seul.voir if seul else montrer_actes))
        if revoir:
            b = Bouton(seul.page, genre="secondaire")
            b.clicked.connect(seul.voir)
            self.rang_boutons.insertWidget(0, b)

    def showEvent(self, evenement):
        super().showEvent(evenement)
        self.setFocus()  # Espace et les touches d'action tapées à la suite ne ferment rien


class DialogueSerie(Dialogue):
    """Avant d'enlever plus que ce que le diff montre. `seule` : la modification affichée suffit."""

    def __init__(self, parent, m, serie, action, separable):
        verbe = "Révoquer" if action is Action.REVOQUER else "Annuler"
        super().__init__(parent, verbe, f"{serie.compte[:1].upper()}{serie.compte[1:]} "
                         f"{'seront enlevées' if serie.nombre > 1 else 'sera enlevée'}")
        self.seule = False
        self.corps.addWidget(etiquette(
            f"«\u00a0{m.auteur}\u00a0» les a faites à la suite sur «\u00a0{m.page}\u00a0». "
            + ("Le diff ne montre que l'une d'elles." if separable or serie.complete else
               "Le début de la série est trop ancien pour que Vigie l'ait lu : le diff ne montre "
               "pas tout ce qui sera enlevé. Vérifie l'historique en cas de doute."), "discret", True))
        if separable:
            b = Bouton("Annuler seulement celle affichée", "retour", genre="secondaire")
            b.clicked.connect(self._celle_ci)
            self.corps.addWidget(b)
        self.boutons("Ne rien faire", "Tout révoquer" if action is Action.REVOQUER
                     else "Tout annuler")

    def _celle_ci(self):
        self.seule = True
        self.accept()


class DialogueMotif(Dialogue):
    """Motif libre, repris dans le message."""

    def __init__(self, parent):
        super().__init__(parent, "Autre motif", "Que veux-tu signaler à ce compte ?")
        self.motif = None
        self.saisie = self.champ("Par exemple : date contredite par la source citée")
        self.erreur = etiquette("Le texte figurera dans le message.", "discret", True)
        self.corps.addWidget(self.erreur)
        self.boutons("Ne rien faire", "Envoyer")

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


class CarteVersion(QFrame):
    """Dit si GitHub propose une version plus récente, et l'installe si on l'accepte."""

    change = Signal()  # la hauteur a pu changer

    def __init__(self, executeur, redemarrer, occuper=lambda _: None):
        super().__init__(objectName="carte")
        self.executeur, self.redemarrer, self.occuper = executeur, redemarrer, occuper
        self.derniere = None
        self._telecharge = False  # l'installateur a commencé d'arriver
        self.suivi = QTimer(self, interval=200)
        self.suivi.timeout.connect(self._suivre)
        d = QVBoxLayout(self)
        d.setContentsMargins(14, 9, 10, 9)
        d.setSpacing(8)
        self.texte = etiquette("Recherche d'une mise à jour…", "discret", True)
        d.addWidget(self.texte)
        self.choix = QWidget(objectName="transparent")
        rang = QHBoxLayout(self.choix)
        rang.setContentsMargins(0, 0, 0, 0)
        self.refus = Bouton("Plus tard")
        self.refus.clicked.connect(self._reporter)
        self.accord = Bouton("", genre="secondaire")
        self.accord.clicked.connect(self._accepter)
        self.manuel = Bouton("Télécharger à la main")
        self.manuel.clicked.connect(self._ouvrir_page)
        self.manuel.hide()  # seulement si l'installation échoue
        rang.addWidget(self.accord)
        rang.addWidget(self.manuel)
        rang.addWidget(self.refus)
        rang.addStretch(1)
        self.choix.hide()
        d.addWidget(self.choix)
        executeur.lancer(maj.derniere_version, self._recevoir, self._echouer)

    def _dire(self, texte, nom="discret", choix=False):
        self.texte.setObjectName(nom)
        self.texte.style().polish(self.texte)
        self.texte.setText(texte)
        self.choix.setVisible(choix)
        self.change.emit()

    def _recevoir(self, version):
        self.derniere = version
        if not maj.plus_recente(version):
            self._dire(f"Vigie est à jour (version {VERSION}).")
            return
        self.accord.changer(texte="Mettre à jour" if maj.installable() else "Télécharger")
        self._dire(f"La version {version} est disponible. Tu utilises la {VERSION}.", "fort", True)

    def _echouer(self, erreur):
        self._dire(f"Mise à jour non vérifiée : {erreur}.")

    def _reporter(self):
        maj.reportees.add(self.derniere)
        self._dire(f"La version {self.derniere} attendra le prochain lancement.")

    def _ouvrir_page(self):
        QDesktopServices.openUrl(QUrl(maj.PUBLICATIONS))

    def _accepter(self):
        if not maj.installable():
            self._ouvrir_page()
            return
        version = self.derniere
        self.occuper(True)
        self._telecharge = False
        self._dire(f"Téléchargement de la version {version}… Vigie se rouvrira ensuite.")
        self.suivi.start()
        self.executeur.lancer(lambda: maj.installer(version), lambda _: self.redemarrer(),
                              self._installation_ratee, priorite=4)

    def _suivre(self):
        """Montre où en est le téléchargement, puis ce qui vient après lui."""
        if en_cours := maj.avancement:
            recus, taille = (n / 1_000_000 for n in en_cours)
            if max(recus, taille) < 1:  # la liste des sommes, reçue avant l'installateur
                return
            self._telecharge = True
            quantite = f"{recus:.0f}\u00a0Mo sur {taille:.0f}" if taille else f"{recus:.0f}\u00a0Mo reçus"
            texte = f"Téléchargement de la version {self.derniere}\u00a0: {quantite}"
        elif self._telecharge:
            texte = f"Installation de la version {self.derniere}… Vigie se rouvrira ensuite."
        else:
            return
        if texte != self.texte.text():
            self._dire(texte)

    def _installation_ratee(self, erreur):
        self.suivi.stop()
        self.occuper(False)
        self.manuel.show()
        self.texte.setTextInteractionFlags(  # pour copier la commande proposée
            Qt.TextInteractionFlag.TextSelectableByMouse)
        texte = str(erreur)  # un point final serait copié avec la commande
        self._dire(texte if " : sudo " in texte else f"{texte}.", "eleve", True)


class DialogueVersion(Dialogue):
    """Version installée et mise à jour, depuis la fenêtre principale."""

    def __init__(self, parent, executeur, redemarrer):
        super().__init__(parent, "Version", f"Vigie {VERSION}")

        def repartir():
            self.accept()
            redemarrer()

        self.version = CarteVersion(executeur, repartir, self._occuper)
        self.version.change.connect(self.ajuster)
        self.corps.addWidget(self.version)
        page = Bouton("Voir le code sur GitHub", "article")
        page.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(maj.DEPOT)))
        self.corps.addWidget(page, 0, Qt.AlignmentFlag.AlignLeft)
        self.boutons("", "Fermer")
        self.refus.hide()
        self.occupee = False

    def _occuper(self, occupee):
        self.occupee = occupee
        self.accord.setEnabled(not occupee)

    def reject(self):
        if not self.occupee:
            super().reject()


class Authentification(Dialogue):
    """Connexion au compte. S'ouvre à chaque lancement, puis à la demande.

    Le nom et le mot de passe gardés sont préremplis, mais rien ne part sans validation.

    La boîte ne se ferme qu'une fois la session ouverte ou la consultation choisie ;
    une erreur s'affiche sur place. Fermée au lancement, elle quitte Vigie.
    """

    def __init__(self, client, reglages, executeur, parent=None):
        super().__init__(parent, "Vigie : connexion", "Connecte-toi à Wikipédia")
        self.client, self.reglages, self.executeur = client, reglages, executeur
        self.occupee = False
        self.non_gardee = False  # le coffre a refusé d'enregistrer le mot de passe
        marque = QHBoxLayout()
        marque.setSpacing(8)
        marque.addWidget(Icone("phare", 28))
        marque.addWidget(etiquette("Vigie", "marque"))
        marque.addWidget(etiquette(VERSION, "discret"), 1)
        self.corps.insertLayout(0, marque)
        if parent is None:
            self.version = CarteVersion(executeur, self._redemarrer, self._occuper)
            self.version.change.connect(self.ajuster)
            self.corps.insertWidget(1, self.version)
        self.corps.insertSpacing(1, 4)

        self.mode = "surveillance" if parent else reglages.mode
        self.segments_mode = Segments(MODES, self.mode, self._choisir_mode)
        self.segments_mode.setVisible(parent is None)
        self.corps.addWidget(self.segments_mode)
        self.explication = etiquette("", "petit", True)
        self.explication.setVisible(parent is None)
        self.corps.addWidget(self.explication)
        self.corps.addSpacing(4)

        self.demande = None  # autorisation attendue du navigateur
        self.navigateur = Bouton("Se connecter avec le navigateur", "compte",
                                 genre="plein" if oauth.VALIDEE else "secondaire")
        self.navigateur.clicked.connect(self._autoriser)
        self.navigateur.setEnabled(oauth.VALIDEE)
        self.corps.addWidget(self.navigateur)
        self.corps.addWidget(etiquette(
            "La page de Wikimedia te demande ton accord. Vigie ne voit pas ton mot de passe, "
            "et les clés de sécurité fonctionnent." if oauth.VALIDEE else
            "OAuth est en cours de validation par Wikimedia. En attendant, connecte-toi avec "
            "ton mot de passe.", "petit", True))
        self.corps.addSpacing(4)
        if oauth.VALIDEE:
            self.corps.addWidget(etiquette("Ou avec un mot de passe", "discret"))
        self.saisie = self.champ("Nom d'utilisateur, ou Compte@robot", reglages.utilisateur)
        self.mot_de_passe = self.champ("Mot de passe")
        self.mot_de_passe.setEchoMode(QLineEdit.EchoMode.Password)
        self.prerempli = coffre.lire(self.nom()) or "" if self.nom() else ""
        self.mot_de_passe.setText(self.prerempli)
        self.saisie.textEdited.connect(self._changer_nom)
        self.garder = Case("Se souvenir de mon nom et de mon mot de passe")
        self.garder.setChecked(reglages.memoriser)
        self.corps.addWidget(self.garder)
        self.message = etiquette("", "discret", True)
        self.message.hide()
        self.corps.addWidget(self.message)
        carte, c = cadre("carte", (14, 10, 14, 11), 4)
        c.addWidget(etiquette(
            "Ton mot de passe part directement à fr.wikipedia.org. Si Vigie s'en souvient, il "
            f"reste dans {coffre.NOM}.", "petit", True))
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
        self.refus.clicked.connect(self._refuser)
        self._choisir_mode(self.mode)
        if oauth.VALIDEE:
            self.accord.genre = "secondaire"  # un seul bouton principal
        if oauth.VALIDEE and not self.prerempli:
            self.navigateur.setFocus()
        else:
            (self.mot_de_passe if self.nom() else self.saisie).setFocus()

    def _choisir_mode(self, mode):
        self.mode = mode
        admins = mode == "admins"
        self.explication.setText(
            "Pages à supprimer ou à protéger, comptes à bloquer : les demandes "
            "faites aux administrateurs, dans une liste. "
            "Ton statut d'administrateur est vérifié à la connexion." if admins else
            "Les modifications récentes, avec leur diff et leur risque.")
        self.refus.setEnabled(not admins)
        self.refus.setToolTip("Ce mode exige une connexion" if admins else "")
        self.ajuster()

    def _controler(self, suite):
        """Appelle `suite` si le compte connecté a accès au mode choisi."""
        if self.mode != "admins":
            suite()
            return
        self._dire("Vérification du statut d'administrateur…")

        def recevoir(compte):
            if est_admin(compte):
                suite()
                return
            nom = self.client.utilisateur
            self.client.identifier("")  # ferme la session ouverte pour rien
            self._echouer(f"«\u00a0{nom}\u00a0» n'est pas administrateur sur frwiki. Connecte-toi "
                          "avec un autre compte, ou choisis la surveillance")

        self.executeur.lancer(lambda: source.compte_connecte(self.client),
                              recevoir, self._echouer, priorite=4)

    def nom(self):
        """Nom normalisé comme le fait MediaWiki : espaces simples, initiale capitale."""
        propre = " ".join(self.saisie.text().replace("_", " ").replace("|", " ").split())
        return propre[:1].upper() + propre[1:]

    def secret(self):
        # Un mot de passe habituel peut commencer ou finir par une espace.
        texte = self.mot_de_passe.text()
        return texte.strip() if "@" in self.nom() else texte

    def _changer_nom(self):
        """Le mot de passe prérempli ne doit pas partir avec le nom d'un autre compte."""
        if self.prerempli and self.mot_de_passe.text() == self.prerempli:
            self.mot_de_passe.clear()
        self.prerempli = ""

    def accept(self):
        if self.occupee:
            return
        nom, secret = self.nom(), self.secret()
        if not nom:
            self._dire("Écris ton nom d'utilisateur.", "eleve")
            self.saisie.setFocus()
            return
        if not secret:
            self._dire("Écris ton mot de passe.", "eleve")
            self.mot_de_passe.setFocus()
            return
        self._occuper(True)
        self._dire("Connexion en cours…")
        self.executeur.lancer(lambda: self.client.connecter(nom, secret),
                              self._suivre, self._echouer, priorite=4)

    def _autoriser(self):
        """Ouvre la page d'autorisation, puis attend la réponse sans bloquer la boîte."""
        if self.occupee:
            return
        try:
            self.demande = demande = oauth.Demande()
        except oauth.Refus as e:
            self._dire(f"{e}.", "eleve")
            return
        self._occuper(True)
        self.refus.changer(texte="Annuler")
        self.refus.setEnabled(True)
        self.refus.setFocus()
        self._dire("Donne ton accord dans la page qui s'ouvre, puis reviens ici.")
        if not QDesktopServices.openUrl(QUrl.fromEncoded(demande.adresse.encode())):
            demande.annuler()
        self.executeur.lancer(lambda: self.client.connecter_navigateur(demande),
                              lambda _: self._controler(self._reussir_navigateur),
                              self._echouer, priorite=4)

    def _reussir_navigateur(self):
        self.demande = None
        nom, garde = self.client.utilisateur, self.reglages.utilisateur
        # Un mot de passe déjà gardé pour ce compte reste proposé la prochaine fois.
        self._enregistrer(garde if garde.split("@")[0] == nom else nom)

    def _refuser(self):
        if self.demande:
            self.refus.setEnabled(False)
            self.demande.annuler()
        else:
            self.consulter()

    def _suivre(self, etape):
        if etape is None:
            self._controler(self._reussir)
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
        nom = self.nom()
        if self.garder.isChecked():
            self.non_gardee = not coffre.garder(nom, self.secret())
        self._enregistrer(nom)

    def _echouer(self, erreur):
        self._occuper(False)
        journal.noter("Compte", erreur, "eleve")
        self._dire(f"{erreur}.", "eleve")
        if self.demande:
            self.demande = None
            self.refus.changer(texte="Consulter sans connexion")
            return
        self.mot_de_passe.selectAll()
        self.mot_de_passe.setFocus()

    def consulter(self):
        nom = self.nom()
        self.client.identifier(nom.split("@")[0])
        self._enregistrer(nom)

    def _enregistrer(self, nom):
        """Retient le compte utilisé, et oublie ce que l'opérateur ne veut plus garder."""
        r = self.reglages
        if r.utilisateur not in ("", nom):
            coffre.oublier(r.utilisateur)
        r.memoriser = self.garder.isChecked()
        if not r.memoriser and nom:
            coffre.oublier(nom)
        r.utilisateur = nom
        if self.parent() is None:
            r.mode = self.mode
        r.enregistrer()
        self.occupee = False
        self.mot_de_passe.clear()  # la fenêtre principale garde un lien vers cette boîte
        self.prerempli = ""
        super().accept()

    def _redemarrer(self):
        maj.relancer()
        self.occupee = False
        self.reject()

    def reject(self):
        # Ouverte depuis Vigie, elle attend la réponse : la session est en jeu.
        if not (self.occupee and self.parent()):
            if self.demande:
                self.demande.annuler()
            super().reject()

    def _occuper(self, occupee):
        self.occupee = occupee
        self.navigateur.setEnabled(oauth.VALIDEE and not occupee)
        for w in (self.saisie, self.mot_de_passe, self.garder, self.refus,
                  self.accord, self.segments_mode):
            w.setEnabled(not occupee)
        if self.mode == "admins":
            self.refus.setEnabled(False)

    def _dire(self, texte, couleur="discret"):
        self.message.setObjectName(couleur)
        self.message.style().polish(self.message)
        self.message.setText(texte)
        self.message.show()
        self.ajuster()


class DialogueSuppression(Dialogue):
    """Motif de suppression. `directe` : le compte peut supprimer lui-même."""

    def __init__(self, parent, m, versions, avertissements, directe, essai, personnels=(),
                 apercevoir=None):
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
        self.choix = Choix([(c.titre, c) for c in criteres(m.espace)
                            if montre("suppression", c.titre)]
                           + [(p.nom, Critere("", p.nom, p.motif, personnel=p.message))
                              for p in personnels]
                           + [("Autre motif…", "autre")], "Choisis un motif")
        self.corps.addWidget(self.choix)
        self.libre = self.champ("Écris le motif")
        self.libre.hide()
        self.prevenir = Case()
        self.corps.addWidget(self.prevenir)
        self.apercu = self.bouton_apercu(lambda: apercevoir(self, message_suppression(
            self.m, self.critere(), self.avertissements)))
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
        self.apercu.setEnabled(bool(message))
        self.prevenir.setText(f"Prévenir «\u00a0{self.m.auteur}\u00a0»" if message or not critere
                              else "Pas de message prévu pour ce motif")
        self.ajuster()

    def accept(self):
        if self.critere():
            super().accept()


class DialogueRetablissement(Dialogue):
    """Confirme le retour sur une révocation faite par erreur."""

    def __init__(self, parent, acte, essai):
        r = acte.retour
        super().__init__(parent, "Annuler ta révocation", f"Annuler ta révocation ({acte.quand}) ?")
        self.corps.addWidget(etiquette(
            f"La modification que tu as annulée sur «\u00a0{r.page}\u00a0» est remise en place, "
            "si personne n'a modifié la page depuis.", None, True))
        self.retrait = Case(f"Retirer aussi mon message à «\u00a0{r.compte}\u00a0»")
        self.retrait.setChecked(True)
        self.retrait.setVisible(bool(r.message))
        self.corps.addWidget(self.retrait)
        if not r.message:
            self.corps.addWidget(etiquette(
                "Si tu as laissé un message au compte, il reste sur sa page de discussion.",
                "discret", True))
        self.pied(essai)
        self.boutons("Ne rien faire", "Remettre en place")


class DialogueBrouillon(Dialogue):
    """Motif du renvoi d'un article dans l'espace de son créateur."""

    def __init__(self, parent, m, versions, nom, sans_trace, essai):
        super().__init__(parent, "Brouillon", f"Renvoyer «\u00a0{m.page}\u00a0» au brouillon")
        date = lire_date(versions[-1]["timestamp"])
        self.corps.addWidget(etiquette(
            f"Article créé par «\u00a0{nom}\u00a0» le {date:%d/%m/%Y}. Il devient "
            f"«\u00a0{adresse_brouillon(nom, m.page)}\u00a0».", None, True))
        autres = {v.get("user", AUTEUR_MASQUE) for v in versions} - {nom}
        if autres:
            s = "s" if len(autres) > 1 else ""
            self.corps.addWidget(etiquette(
                f"{len(autres)} autre{s} compte{s} {'ont' if s else 'a'} aussi modifié cette page.",
                "eleve", True))
        self.choix = Choix([*MOTIFS_BROUILLON, ("Autre motif…", "autre")], "Choisis un motif")
        self.corps.addWidget(self.choix)
        self.precision = self.champ("Précision, facultative")
        self.redirection = Case("Demander la suppression de la redirection")
        self.redirection.setChecked(True)
        self.redirection.setVisible(not sans_trace)
        self.corps.addWidget(self.redirection)
        self.corps.addWidget(etiquette(
            ("Aucune redirection n'est laissée. " if sans_trace else "")
            + "Vigie n'envoie pas de message : OrlodrimBot prévient d'habitude le créateur en "
            "quelques minutes.", "discret", True))
        self.pied(essai)
        self.boutons("Ne rien faire", "Renvoyer")
        self.choix.currentIndexChanged.connect(self._changer)
        self.precision.textChanged.connect(self._changer)
        self._changer()

    def motif(self):
        """Résumé du renommage, ou None s'il manque ou ne convient pas."""
        choisi, precision = self.choix.currentData(), self.precision.text()
        try:
            if choisi == "autre":
                return texte_libre(precision)
            return choisi and motif_complet(choisi, precision)
        except ValueError:
            return None

    def _changer(self, *_):
        libre = self.choix.currentData() == "autre"
        self.precision.setPlaceholderText("Écris le motif" if libre else "Précision, facultative")
        self.accord.setEnabled(bool(self.motif()))
        self.ajuster()

    def accept(self):
        if self.motif():
            super().accept()


class DialogueProtection(Dialogue):
    """Niveau, durée et motif d'une protection. Rien n'est présélectionné sauf le niveau."""

    def __init__(self, parent, page, creation, vues, essai):
        super().__init__(parent, "Protection", f"Protéger la création de «\u00a0{page}\u00a0»"
                         if creation else f"Protéger «\u00a0{page}\u00a0»")
        self.page, self.creation, self.vues = page, creation, vues
        if vues:
            self.corps.addWidget(etiquette(
                f"Déjà en place : {decrire_protections(vues)}. Ton choix la remplacera.",
                "moyen", True))
        niveaux = NIVEAUX + ([("Retirer la protection", AUCUN)] if vues else [])
        self.niveau = Choix(niveaux, valeur=NIVEAUX[1 if creation else 0][1])
        self.niveau.setAccessibleName("Niveau")
        self.duree = Choix([(d[0], d) for d in DUREES_PROTECTION], "Choisis une durée")
        self.motif = Choix([*(MOTIFS_CREATION if creation else MOTIFS_PROTECTION),
                            ("Autre motif…", "autre")], "Choisis un motif")
        for w in (self.niveau, self.duree, self.motif):
            self.corps.addWidget(w)
        self.precision = self.champ("Précision, facultative")
        self.corps.addWidget(etiquette(
            "Le niveau vaut pour la création." if creation
            else "Le niveau vaut pour la modification et le renommage. Un robot ajoute d'habitude "
            "le cadenas dans l'article.", "discret", True))
        self.pied(essai)
        self.boutons("Ne rien faire", "Protéger")
        for signal in (self.niveau.currentIndexChanged, self.duree.currentIndexChanged,
                       self.motif.currentIndexChanged, self.precision.textChanged):
            signal.connect(self._changer)
        self._changer()

    def demande(self):
        """DemandeProtection choisie, ou None si elle est incomplète."""
        retirer = self.niveau.currentData() == AUCUN
        duree = self.duree.currentData()
        choisi = "autre" if retirer else self.motif.currentData()
        if not choisi or not (duree or retirer):
            return None
        try:
            motif = (texte_libre(self.precision.text()) if choisi == "autre"
                     else motif_complet(choisi, self.precision.text()))
        except ValueError:
            return None
        return DemandeProtection(self.page, self.creation, self.niveau.currentData(),
                                 duree or DUREES_PROTECTION[-1], motif, self.vues)

    def _changer(self, *_):
        retirer = self.niveau.currentData() == AUCUN
        self.duree.setEnabled(not retirer)
        self.motif.setEnabled(not retirer)
        self.precision.setPlaceholderText(
            "Écris le motif" if retirer or self.motif.currentData() == "autre"
            else "Précision, facultative")
        self.accord.changer(texte="Retirer" if retirer else "Protéger")
        self.accord.setEnabled(self.demande() is not None)

    def accept(self):
        if self.demande():
            super().accept()


class DialogueDemandeProtection(Dialogue):
    """Demande de protection aux administrateurs."""

    def __init__(self, parent, page, essai, constat=""):
        super().__init__(parent, "Protection", f"Demander la protection de «\u00a0{page}\u00a0»")
        self.corps.addWidget(etiquette(f"La demande ira sur {PAGE_PROTECTION}.", "discret", True))
        self.choix = Choix([*MOTIFS_PROTECTION[:4], ("Autre motif…", "autre")], "Choisis un motif")
        self.corps.addWidget(self.choix)
        self.precision = self.champ("Précision, facultative")
        self.pied(essai)
        self.boutons("Ne rien faire", "Demander")
        self.precision.setText(constat)
        self.choix.currentIndexChanged.connect(self._changer)
        self.precision.textChanged.connect(self._changer)
        self._changer()

    def motif(self):
        choisi, precision = self.choix.currentData(), self.precision.text()
        try:
            if choisi == "autre":
                return texte_libre(precision)
            return choisi and motif_complet(choisi, precision)
        except ValueError:
            return None

    def _changer(self, *_):
        self.precision.setPlaceholderText(
            "Écris le motif" if self.choix.currentData() == "autre" else "Précision, facultative")
        self.accord.setEnabled(bool(self.motif()))

    def accept(self):
        if self.motif():
            super().accept()


def motifs_blocage(personnels, genre="blocage"):
    """Choix (nom, (motif, message)) : ceux de frwiki, puis ceux de l'opérateur."""
    choix = ([(nom, (motif, "")) for nom, motif in MOTIFS_BLOCAGE if montre(genre, nom)]
             + [(p.nom, (p.motif, p.message)) for p in personnels])
    return choix or [(nom, (motif, "")) for nom, motif in MOTIFS_BLOCAGE]  # il en faut un


class DialogueBlocage(Dialogue):
    """Durée et motif d'un blocage. Rien n'est présélectionné pour un compte enregistré."""

    def __init__(self, parent, m, essai, personnels=(), apercevoir=None):
        super().__init__(parent, "Blocage", f"Bloquer le compte «\u00a0{m.auteur}\u00a0»")
        temporaire = m.temporaire
        self.duree = Choix([(d[0], d) for d in DUREES], "Choisis une durée",
                           next(d for d in DUREES if d[1] == DUREE_TEMPORAIRE) if temporaire
                           else None)
        self.motif = Choix(motifs_blocage(personnels), "Choisis un motif",
                           (MOTIFS_BLOCAGE[0][1], "") if temporaire else None)
        self.corps.addWidget(self.duree)
        self.corps.addWidget(self.motif)
        self.precision = self.champ("Précision, facultative")
        self.discussion = Case("Le laisser écrire sur sa page de discussion")
        self.discussion.setChecked(True)
        self.courriel = Case("Le laisser envoyer des courriels")
        self.courriel.setChecked(True)
        self.prevenir = Case("Laisser un message sur sa page de discussion")
        self.prevenir.setChecked(True)
        for case in (self.discussion, self.courriel, self.prevenir):
            self.corps.addWidget(case)
        self.apercu = self.bouton_apercu(lambda: apercevoir(self, Message(
            "Blocage", message_blocage(self.demande()), "Notification de blocage")))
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
        duree, choisi = self.duree.currentData(), self.motif.currentData()
        if not duree or not choisi:
            return None
        motif, message = choisi
        try:
            motif = motif_complet(motif, self.precision.text())
        except ValueError:
            return None
        return DemandeBlocage(self.nom, duree, motif, self.discussion.isChecked(),
                              self.courriel.isChecked(), self.prevenir.isChecked(), message)

    def _changer(self, *_):
        self.accord.setEnabled(self.demande() is not None)
        self.apercu.setEnabled(self.demande() is not None)

    def accept(self):
        if self.demande():
            super().accept()


class DialogueSignalement(Dialogue):
    """Demande de blocage aux administrateurs, préremplie."""

    def __init__(self, parent, m, essai, personnels=()):
        super().__init__(parent, "Signalement", f"Signaler le compte «\u00a0{m.auteur}\u00a0»")
        self.corps.addWidget(etiquette(
            f"La demande ira sur Wikipédia:Vandalisme en cours, avec la modification de "
            f"«\u00a0{m.page}\u00a0» en exemple.", "discret", True))
        self.choix = Choix(motifs_blocage(personnels, "signalement"))
        self.corps.addWidget(self.choix)
        self.precision = self.champ("Précision, facultative")
        self.pied(essai)
        self.boutons("Ne rien faire", "Signaler")
        self.precision.textChanged.connect(lambda: self.accord.setEnabled(bool(self.motif())))

    def motif(self):
        try:
            return motif_complet(self.choix.currentData()[0], self.precision.text())
        except ValueError:
            return None

    def accept(self):
        if self.motif():
            super().accept()
