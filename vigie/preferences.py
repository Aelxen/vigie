"""Fenêtre de configuration : général, apparence, alertes, mots, raccourcis, messages, masqués et sauvegarde."""

from dataclasses import dataclass, replace
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFileDialog, QGridLayout, QHBoxLayout, QLineEdit, QListWidget, QPlainTextEdit, QScrollArea,
    QStackedWidget, QVBoxLayout, QWidget,
)

from . import echange, mots, raccourcis
from .apercu_style import ApercuStyle
from .composants import Bouton, Case, Choix, Puce, Segments, etiquette
from .configuration import PageMessages
from .dialogues import Dialogue, confirmer
from .direct import SOURCES
from .reglages import TAILLES, dossier, lire_seuils
from .seuils import JAMAIS
from .styles import ACCENTS, DIFFS, NOMS_STYLES, ORIGINE, POLICES, TAILLES_DIFF, composer
from .suivis import Suivis, normaliser
from .systeme import touche as nom_fixe
from .theme import couleurs, systeme_sombre

PAGES = [("Général", "general"), ("Apparence", "apparence"), ("Alertes", "alertes"),
         ("Mots", "mots"), ("Raccourcis", "raccourcis"), ("Messages", "messages"),
         ("Masqués", "masques"), ("Sauvegarde", "sauvegarde")]

HAUTEUR = 480  # des pages, toutes de la même taille


@dataclass
class Etat:
    """Tout ce que la fenêtre peut changer."""

    reglages: dict
    messages: list
    suivis: Suivis

    @classmethod
    def lire(cls, reglages, messages, suivis):
        r = {c: getattr(reglages, c) for c in echange.CHAMPS}
        r["raccourcis"] = raccourcis.differences(raccourcis.completer(r["raccourcis"]))
        return cls(r, [replace(m) for m in messages], suivis.copie())

    def seuils(self):
        return lire_seuils(self.reglages)


def _choisir(liste, valeur, texte):
    """Choisit `valeur`, ajoutée si un fichier de réglages l'a fixée entre deux options."""
    rang = liste.findData(valeur)
    if rang < 0:
        liste.addItem(texte, valeur)
        rang = liste.count() - 1
    liste.setCurrentIndex(rang)


class _Page(QWidget):
    """Page de réglages : `champs` relie chaque réglage à son élément."""

    LARGEUR_CHOIX = 360

    def __init__(self):
        super().__init__(objectName="transparent")
        self.corps = QVBoxLayout(self)
        self.corps.setContentsMargins(0, 6, 0, 0)
        self.corps.setSpacing(8)
        self.champs = {}

    def titre(self, texte, explication=""):
        if self.corps.count():
            self.corps.addSpacing(10)
        self.corps.addWidget(etiquette(texte, "fort"))
        if explication:
            self.corps.addWidget(etiquette(explication, "discret", True))

    def liste(self, champ, nom, options):
        rang = QHBoxLayout()
        rang.addWidget(etiquette(nom), 1)
        choix = Choix(options)
        choix.setFixedWidth(self.LARGEUR_CHOIX)
        choix.setAccessibleName(nom)
        rang.addWidget(choix)
        self.corps.addLayout(rang)
        self.champs[champ] = choix
        return choix

    def case(self, champ, nom):
        self.champs[champ] = case = Case(nom)
        self.corps.addWidget(case)
        return case

    def montrer(self, reglages):
        for champ, element in self.champs.items():
            if isinstance(element, Case):
                element.setChecked(reglages[champ])
            else:
                _choisir(element, reglages[champ], str(reglages[champ]))

    def lire(self):
        return {champ: e.isChecked() if isinstance(e, Case) else e.currentData()
                for champ, e in self.champs.items()}

    def erreur(self):
        return ""


class PageGeneral(_Page):
    def __init__(self, personnaliser, demo):
        super().__init__()
        self.titre("Liste")
        self.case("reunir", "Réunir les modifications d'un même compte à la suite, en un seul diff")
        attente = Bouton("Page d'attente…", "article", genre="secondaire")
        attente.clicked.connect(personnaliser)
        self.corps.addWidget(attente, 0, Qt.AlignmentFlag.AlignLeft)
        self.titre("Fonctionnement")
        source = self.liste("source", "Source du flux",
                            [(complet, cle) for cle, (_, complet, _) in SOURCES.items()])
        source.setEnabled(not demo)
        self.case("champ_motif", "Garder le champ « Motif personnalisé » sous le diff")
        self.case("ouvrir_en_essai", "Revenir au mode Essai à chaque ouverture")
        self.case("apercu", "Montrer chaque message avant de l'envoyer")
        self.case("notifications", "Prévenir des notifications de Wikipédia")
        self.corps.addStretch(1)


class PageApparence(_Page):
    """Style, couleurs et taille des textes, avec un aperçu à droite."""

    LARGEUR_CHOIX = 236

    def __init__(self, sombre_systeme):
        super().__init__()
        self.sombre_systeme = sombre_systeme  # fonction : le système est-il en sombre ?
        self.corps.setSpacing(6)
        self.titre("Interface")
        self.liste("theme", "Style", NOMS_STYLES)
        self.liste("accent", "Couleur d'accent", [(a[0], cle) for cle, a in ACCENTS.items()])
        taille = self.liste("taille", "Taille", [(f"{t}\u00a0%", t) for t in TAILLES])
        taille.setToolTip("Elle s'applique à la prochaine ouverture")
        self.case("libelles", "Écrire les noms sous les icônes")
        self.titre("Diff")
        self.liste("diff_couleurs", "Couleurs", [(d[0], cle) for cle, d in DIFFS.items()])
        self.liste("diff_taille", "Taille du texte", [(f"{t}\u00a0%", t) for t in TAILLES_DIFF])
        self.liste("diff_police", "Police", [(p[0], cle) for cle, p in POLICES.items()])
        self.titre("Liste")
        self.case("compacte", "Une seule ligne par modification")
        self.case("fonds", "Teinter nouvelles pages et révocations")
        self.corps.addStretch(1)

        # Les réglages passent dans la colonne de gauche.
        gauche = QWidget(objectName="transparent")
        gauche.setLayout(self.corps)
        gauche.setFixedWidth(374)
        rang = QHBoxLayout(self)
        rang.setContentsMargins(0, 6, 0, 0)
        rang.setSpacing(18)
        rang.addWidget(gauche)
        droite = QVBoxLayout()
        droite.setSpacing(8)
        self.apercu = ApercuStyle()
        droite.addWidget(self.apercu, 1)
        droite.addWidget(etiquette("Aperçu. Rien ne change avant « Enregistrer ». La taille de "
                                   "l'interface attend la prochaine ouverture.", "petit", True))
        rang.addLayout(droite, 1)
        for e in self.champs.values():
            (e.toggled if isinstance(e, Case) else e.currentIndexChanged).connect(self._apercevoir)

    def montrer(self, reglages):
        super().montrer(reglages)
        self._apercevoir()

    def _apercevoir(self, *_):
        v = self.lire()
        sombre = v["theme"] == "systeme" and self.sombre_systeme()
        self.apercu.montrer(composer({c: v[c] for c in ORIGINE}, sombre), v["compacte"], v["fonds"])


class PageAlertes(_Page):
    def __init__(self):
        super().__init__()
        cinq = [(f"À partir de {n}", n) for n in range(5, 100, 5)]
        self.titre("Couleur des scores", "Le calcul du score ne change pas, seulement le moment "
                   "où il devient orange, puis rouge.")
        self.liste("seuil_moyen", "Risque moyen", cinq)
        self.liste("seuil_eleve", "Risque élevé", cinq)
        self.puces = QHBoxLayout()
        self.puces.setSpacing(6)
        self.corps.addLayout(self.puces)
        self.titre("Nettoyage après un blocage")
        self.liste("seuil_nettoyage", "Pages cochées d'avance", [*cinq, ("Aucune", JAMAIS)])
        self.titre("Protection proposée", "Quand plusieurs comptes ont été annulés sur la même "
                   "page. Vigie lit les 30 dernières versions.")
        self.liste("alerte_comptes", "Comptes annulés, au moins", [(str(n), n) for n in range(1, 11)])
        self.liste("alerte_retours", "Retours, au moins", [(str(n), n) for n in range(1, 11)])
        jours = self.liste("alerte_jours", "Pendant", [
            ("Ne jamais proposer", 0), ("24 heures", 1),
            *((f"{n} jours", n) for n in (2, 3, 5, 7, 14, 30))])
        jours.currentIndexChanged.connect(self._accorder)
        for champ in ("seuil_moyen", "seuil_eleve"):
            self.champs[champ].currentIndexChanged.connect(self._accorder)
        self.corps.addStretch(1)
        self._accorder()

    def _accorder(self, *_):
        for champ in ("alerte_comptes", "alerte_retours"):
            self.champs[champ].setEnabled(bool(self.champs["alerte_jours"].currentData()))
        while (e := self.puces.takeAt(0)) is not None:
            if e.widget():
                e.widget().hide()
                e.widget().deleteLater()
        moyen, eleve = (self.champs[c].currentData() for c in ("seuil_moyen", "seuil_eleve"))
        if moyen < eleve:
            for texte, ton in ((f"Faible : 0 à {moyen - 1}", "faible"),
                               (f"Moyen : {moyen} à {eleve - 1}", "moyen"),
                               (f"Élevé : {eleve} à 100", "eleve")):
                puce = Puce(texte, ton)
                puce.reductible = False
                self.puces.addWidget(puce)
        else:
            self.puces.addWidget(etiquette(self.erreur(), "eleve"))
        self.puces.addStretch(1)

    def erreur(self):
        v = self.lire()
        return ("" if v["seuil_moyen"] < v["seuil_eleve"]
                else "Le risque élevé doit commencer plus haut que le risque moyen.")


class PageMots(_Page):
    """Mots surveillés, un par ligne."""

    def __init__(self):
        super().__init__()
        self.titre("Mots à surveiller", "Un mot ou une expression par ligne. Vigie les surligne "
                   "quand une modification les ajoute, et relève son score. Majuscules et accents "
                   "ne comptent pas.")
        self.saisie = QPlainTextEdit(objectName="message")
        self.saisie.setAccessibleName("Mots à surveiller")
        self.saisie.setPlaceholderText("arnaque\ngros mot\nvend*")
        self.saisie.setTabChangesFocus(True)
        self.corps.addWidget(self.saisie, 1)
        self.corps.addWidget(etiquette(
            "Seuls les mots entiers sont trouvés. Une étoile remplace la suite : « vend* » trouve "
            "aussi « vendeur » et « vendre ».", "discret", True))
        self.liste("points_mots", "Points ajoutés au score", [
            (f"+{n}" if n else "Aucun, surligner seulement", n) for n in mots.POINTS])
        self.corps.addWidget(etiquette(
            "Une seule fois par modification, quel que soit le nombre de mots. Pour les trouver, "
            "Vigie lit d'avance les diffs de la liste ; il faut être connecté.", "discret", True))

    def montrer(self, reglages):
        super().montrer(reglages)
        self.saisie.setPlainText("\n".join(reglages["mots"]))

    def lire(self):
        return {**super().lire(), "mots": mots.nettoyer(self.saisie.toPlainText().split("\n"))}


class BoutonTouche(Bouton):
    """Montre une touche ; un clic, puis la touche pressée la remplace."""

    choisie = Signal(str)
    refusee = Signal(str)
    ecoute = False  # Qt envoie déjà des évènements pendant la construction

    def __init__(self, effet):
        super().__init__("", genre="secondaire")
        self.effet, self.sequence = effet, ""
        self.setFixedWidth(190)
        self.clicked.connect(self._ecouter)

    def montrer(self, sequence):
        self.sequence, self.ecoute = sequence, False
        self.genre = "secondaire"
        texte = raccourcis.ecrire(sequence) if sequence else "Aucune"
        self.changer(texte)
        self.setAccessibleName(f"{self.effet} : {texte}")

    def _ecouter(self):
        self.ecoute = True
        self.genre = "info"
        self.changer("Presse une touche…")
        self.setFocus()

    def event(self, evenement):
        if self.ecoute:
            if evenement.type() == QEvent.Type.ShortcutOverride:
                evenement.accept()  # la touche vient ici, même si elle sert déjà ailleurs
                return True
            if evenement.type() == QEvent.Type.KeyPress:
                self._prendre(evenement)
                return True
        return super().event(evenement)

    def _prendre(self, evenement):
        evenement.accept()
        if evenement.isAutoRepeat():
            return
        sequence = raccourcis.lire(evenement)
        if not sequence:
            return
        if sequence == "Esc":
            self.montrer(self.sequence)
        elif sequence == "Del":
            self.montrer("")
            self.choisie.emit("")
        elif raccourcis.refus(sequence):
            self.montrer(self.sequence)
            self.refusee.emit(raccourcis.refus(sequence))
        else:
            self.montrer(self.sequence)
            self.choisie.emit(sequence)

    def focusOutEvent(self, evenement):
        if self.ecoute:
            self.montrer(self.sequence)
        super().focusOutEvent(evenement)


class PageRaccourcis(_Page):
    def __init__(self):
        super().__init__()
        self.touches = dict(raccourcis.ORIGINE)
        self.usage = etiquette("", "discret", True)
        self.corps.addWidget(self.usage)
        contenu = QWidget(objectName="transparent")
        grille = QGridLayout(contenu)
        grille.setContentsMargins(0, 0, 12, 0)
        grille.setVerticalSpacing(6)
        grille.setColumnStretch(0, 1)
        self.boutons = {}
        rang = 0
        for titre, lignes in raccourcis.GROUPES:
            if rang:
                grille.setRowMinimumHeight(rang, 12)
                rang += 1
            grille.addWidget(etiquette(titre, "fort"), rang, 0)
            rang += 1
            for cle, effet in lignes:
                self.boutons[cle] = b = BoutonTouche(effet)
                b.choisie.connect(lambda s, cle=cle: self._changer(cle, s))
                b.refusee.connect(self._dire)
                grille.addWidget(etiquette(effet), rang, 0)
                grille.addWidget(b, rang, 1)
                rang += 1
        defilement = QScrollArea()
        defilement.setWidgetResizable(True)
        defilement.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        defilement.setWidget(contenu)
        self.corps.addWidget(defilement, 1)
        self._dire()

    def _dire(self, refus=""):
        self.usage.setText(refus or "Clique sur une touche, puis presse la nouvelle. Suppr n'en "
                           "laisse aucune, Échap renonce. "
                           f"Les flèches et {nom_fixe('Ctrl+Tab')} ne changent pas.")
        self.usage.setObjectName("eleve" if refus else "discret")
        self.usage.style().unpolish(self.usage)
        self.usage.style().polish(self.usage)

    def _changer(self, cle, sequence):
        self._dire()
        prise = next((c for c, s in self.touches.items() if s == sequence and c != cle), None)
        if sequence and prise:
            if not confirmer(self.window(), f"« {raccourcis.ecrire(sequence)} » sert déjà à : "
                             f"{raccourcis.EFFETS[prise]}. Lui retirer cette touche ?"):
                return
            self.touches[prise] = ""
            self.boutons[prise].montrer("")
        self.touches[cle] = sequence
        self.boutons[cle].montrer(sequence)

    def montrer(self, reglages):
        self.touches = raccourcis.completer(reglages["raccourcis"])
        for cle, b in self.boutons.items():
            b.montrer(self.touches[cle])
        self._dire()

    def lire(self):
        return {"raccourcis": raccourcis.differences(self.touches)}


class PageMasques(_Page):
    """Comptes et pages dont la liste ne montre jamais les modifications."""

    BACS = ("Aide:Bac à sable*", "Wikipédia:Bac à sable*")
    TEXTES = {  # genre -> invite, liste vide, bouton de retrait, genre suivi, question
        "masques": ("Nom du compte", "Aucun compte masqué.", "Réafficher ce compte", "comptes",
                    "Ne plus le suivre et le masquer ?"),
        "pages_masquees": ("Titre de la page", "Aucune page masquée.", "Réafficher cette page",
                           "pages", "Ne plus la suivre et la masquer ?")}

    def __init__(self, suivis):
        super().__init__()
        self.genre = "masques"
        self.titre("Comptes et pages masqués", "Leurs modifications ne s'affichent plus dans la "
                   "liste : comptes de confiance, bacs à sable… Un clic droit sur une ligne en "
                   "ajoute aussi. Ce que tu suis reste toujours visible.")
        self.segments = Segments([("Comptes", "masques"), ("Pages", "pages_masquees")],
                                 self.genre, self.choisir)
        self.corps.addWidget(self.segments)
        rang = QHBoxLayout()
        self.saisie = QLineEdit()
        self.saisie.returnPressed.connect(self._ajouter)
        rang.addWidget(self.saisie, 1)
        ajout = Bouton("Masquer", genre="secondaire")
        ajout.clicked.connect(self._ajouter)
        rang.addWidget(ajout)
        self.corps.addLayout(rang)
        self.aide = etiquette("Une étoile remplace n'importe quel texte : "
                              "« Utilisateur:*/Brouillon* » vise tous les brouillons.",
                              "discret", True)
        self.corps.addWidget(self.aide)
        self.liste = QListWidget(objectName="messages")
        self.corps.addWidget(self.liste, 1)
        self.vide = etiquette("", "discret")
        self.corps.addWidget(self.vide)
        rang = QHBoxLayout()
        self.retrait = Bouton("", "oeil", genre="secondaire")
        self.retrait.clicked.connect(self._retirer)
        rang.addWidget(self.retrait)
        self.bacs = Bouton("Ajouter les bacs à sable", "plus", genre="secondaire")
        self.bacs.clicked.connect(self._ajouter_bacs)
        rang.addWidget(self.bacs)
        rang.addStretch(1)
        self.corps.addLayout(rang)
        self.poser(suivis)

    def choisir(self, genre):
        self.genre = genre
        self.segments.choisir(genre)
        self.poser(self.suivis)

    def poser(self, suivis):
        self.suivis = suivis
        invite, vide, retrait, *_ = self.TEXTES[self.genre]
        noms, pages = sorted(getattr(suivis, self.genre)), self.genre == "pages_masquees"
        self.saisie.setPlaceholderText(invite)
        self.saisie.setAccessibleName(f"{invite} à masquer")
        self.liste.setAccessibleName("Pages masquées" if pages else "Comptes masqués")
        self.liste.clear()
        self.liste.addItems(noms)
        self.liste.setCurrentRow(0)
        self.vide.setText(vide)
        self.vide.setVisible(not noms)
        self.retrait.changer(retrait)
        self.retrait.setEnabled(bool(noms))
        self.aide.setVisible(pages)
        self.bacs.setVisible(pages and not set(self.BACS) <= suivis.pages_masquees)

    def _ajouter(self):
        nom = normaliser(self.saisie.text())
        if not nom.strip("* "):  # une étoile seule cacherait tout
            return
        *_, suivi, question = self.TEXTES[self.genre]
        if nom in getattr(self.suivis, suivi) and not confirmer(
                self.window(), f"Tu suis «\u00a0{nom}\u00a0». {question}"):
            return
        if nom not in getattr(self.suivis, self.genre):
            self._basculer(nom)
        self.saisie.clear()

    def _ajouter_bacs(self):
        self.poser(self.suivis.reunis(Suivis(pages_masquees=self.BACS)))

    def _retirer(self):
        if self.liste.currentItem():
            self._basculer(self.liste.currentItem().text())

    def _basculer(self, nom):
        suivis = self.suivis.copie()  # rien ne change avant « Enregistrer »
        suivis.basculer(self.genre, nom)
        self.poser(suivis)


class PageSauvegarde(_Page):
    """Écrit ou lit un fichier ; ce qui est lu n'est gardé qu'avec « Enregistrer »."""

    def __init__(self, exporter, importer):
        super().__init__()
        self.titre("Copier ta configuration", "Vers un autre ordinateur, ou pour partager tes "
                   "messages. Le fichier ne contient ni nom de compte, ni mot de passe.")
        self.cases = {}
        for cle, nom in (("reglages", "Réglages, alertes, mots, profils de filtres et raccourcis"),
                         ("messages", "Messages et motifs"),
                         ("suivis", "Comptes et pages suivis ou masqués")):
            self.cases[cle] = case = Case(nom)
            case.setChecked(cle != "suivis")
            case.toggled.connect(self._accorder)
            self.corps.addWidget(case)
        rang = QHBoxLayout()
        self.exporter = Bouton("Exporter…", genre="secondaire")
        self.exporter.clicked.connect(exporter)
        self.importer = Bouton("Importer…", genre="secondaire")
        self.importer.clicked.connect(importer)
        rang.addWidget(self.exporter)
        rang.addWidget(self.importer)
        rang.addStretch(1)
        self.corps.addLayout(rang)
        self.compte_rendu = etiquette("À l'import, tes messages et tes suivis s'ajoutent à ceux "
                                      "que tu as déjà. Les réglages remplacent les tiens.",
                                      "discret", True)
        self.corps.addWidget(self.compte_rendu)
        self.titre("Fichiers de Vigie", "Réglages, messages, suivis et journal d'erreurs.")
        ouvrir = Bouton("Ouvrir le dossier", "dossier", genre="secondaire")
        ouvrir.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(dossier()))))
        self.corps.addWidget(ouvrir, 0, Qt.AlignmentFlag.AlignLeft)
        self.corps.addStretch(1)

    def parties(self):
        return {cle for cle, case in self.cases.items() if case.isChecked()}

    def _accorder(self, *_):
        for b in (self.exporter, self.importer):
            b.setEnabled(bool(self.parties()))


class Configuration(Dialogue):
    """Rien n'est changé avant « Enregistrer » ; `etat` est alors à mettre en service."""

    def __init__(self, parent, etat, apercevoir=None, page="general", demo=False):
        super().__init__(parent, "Configuration", "Configuration")
        self.setFixedWidth(780)
        self.etat = self.depart = etat
        self.profils = etat.reglages["profils"]  # ils se changent dans la fenêtre des filtres
        self.masques = PageMasques(etat.suivis)
        personnaliser = getattr(parent, "_personnaliser_accueil", lambda: None)
        self.messages = PageMessages(self, etat.messages, apercevoir, caches=etat.reglages["caches"])
        self.sauvegarde = PageSauvegarde(self._exporter, self._importer)
        suit_systeme = etat.reglages["theme"] == "systeme"

        def sombre_systeme():
            return couleurs()["sombre"] if suit_systeme else systeme_sombre()

        self.reglables = {"general": PageGeneral(lambda: personnaliser(), demo),
                          "apparence": PageApparence(sombre_systeme),
                          "alertes": PageAlertes(), "mots": PageMots(), "raccourcis": PageRaccourcis()}
        self.pages = {**self.reglables, "messages": self.messages,
                      "masques": self.masques, "sauvegarde": self.sauvegarde}
        self.segments = Segments(PAGES, page, self.ouvrir)
        self.corps.addWidget(self.segments)
        self.pile = QStackedWidget(objectName="transparent")
        for p in self.pages.values():
            self.pile.addWidget(p)
        self.pile.setMinimumHeight(HAUTEUR)
        zone = QScrollArea()  # ne défile que sur un petit écran, ou en grande taille
        zone.setWidgetResizable(True)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        zone.setWidget(self.pile)
        zone.setFixedHeight(max(200, min(HAUTEUR, self.screen().availableGeometry().height() - 230)))
        self.corps.addWidget(zone)
        self._montrer(etat.reglages)
        self.boutons("Annuler", "Enregistrer")
        self.origine = Bouton("Réglages d'origine", "recharger",
                              description="Remettre cette page comme à la première ouverture")
        self.origine.clicked.connect(self._remettre)
        self.corps.itemAt(self.corps.count() - 1).layout().insertWidget(0, self.origine)
        self.ouvrir(page)
        self.pile.setFocus()  # sinon le premier onglet paraît sélectionné

    def ouvrir(self, page):
        self.page = page
        self.segments.choisir(page)
        self.pile.setCurrentWidget(self.pages[page])
        # Gardé en place, sinon la rangée du bas changerait de hauteur.
        self.origine.setVisible(page in self.reglables)

    def _montrer(self, reglages):
        for p in self.reglables.values():
            p.montrer(reglages)

    def _remettre(self):
        self.reglables[self.page].montrer(echange.origine())

    def lire(self):
        reglages = {c: v for p in self.reglables.values() for c, v in p.lire().items()}
        reglages["caches"] = sorted(self.messages.caches)
        reglages["profils"] = self.profils
        return Etat(reglages, [replace(m) for m in self.messages.messages], self.masques.suivis)

    def _valider(self):
        for cle, p in self.reglables.items():
            if p.erreur():
                self.ouvrir(cle)
                return False
        if not self.messages.valider():
            self.ouvrir("messages")
            return False
        return True

    def accept(self):
        if self._valider():
            self.etat = self.lire()
            super().accept()

    def reject(self):
        if self.lire() == self.depart or confirmer(
                self, "Fermer sans enregistrer tes changements ?"):
            super().reject()

    # --- sauvegarde -----------------------------------------------------------

    def _exporter(self):
        if not self._valider():
            return
        chemin, _ = QFileDialog.getSaveFileName(
            self, "Exporter", str(Path.home() / "Vigie.json"), "Configuration de Vigie (*.json)")
        if chemin:
            self.exporter_vers(chemin)

    def exporter_vers(self, chemin):
        e = self.lire()
        try:
            Path(chemin).write_text(echange.composer(
                e.reglages, e.messages, e.suivis, self.sauvegarde.parties()), "utf-8")
        except OSError as erreur:
            texte = f"L'export a échoué : {erreur.strerror or erreur}."
        else:
            texte = f"« {Path(chemin).name} » est prêt."
        self.sauvegarde.compte_rendu.setText(texte)

    def _importer(self):
        chemin, _ = QFileDialog.getOpenFileName(
            self, "Importer", str(Path.home()), "Configuration de Vigie (*.json)")
        if chemin:
            self.importer_de(chemin)

    def importer_de(self, chemin):
        voulues = self.sauvegarde.parties()
        try:
            lu, ecartes = echange.lire(chemin)
        except echange.FichierInvalide as e:
            self.sauvegarde.compte_rendu.setText(str(e))
            return
        faits = []
        if "reglages" in lu and "reglages" in voulues:
            r = lu["reglages"]  # un fichier sans mot ni profil n'efface pas les tiens
            r["mots"] = r["mots"] or self.reglables["mots"].lire()["mots"]
            self.profils = r["profils"] or self.profils
            self._montrer(r)
            self.messages.poser_caches(lu["reglages"]["caches"])
            faits.append("les réglages")
        if "messages" in lu and "messages" in voulues:
            n = self.messages.ajouter_tous(lu["messages"])
            faits.append(f"{n} message{'s' if n > 1 else ''}")
        else:
            ecartes = 0
        if "suivis" in lu and "suivis" in voulues:
            avant = self.masques.suivis
            self.masques.poser(avant.reunis(lu["suivis"]))
            n = sum(len(getattr(self.masques.suivis, g) - getattr(avant, g)) for g in Suivis.GENRES)
            faits.append(f"{n} compte{'s' if n > 1 else ''} ou page{'s' if n > 1 else ''}")
        texte = (f"Lu : {', '.join(faits)}. Vérifie les autres pages, puis enregistre." if faits
                 else "Ce fichier ne contient rien de ce que tu as coché.")
        if ecartes:
            texte += f" Messages incomplets laissés de côté : {ecartes}."
        self.sauvegarde.compte_rendu.setText(texte)
