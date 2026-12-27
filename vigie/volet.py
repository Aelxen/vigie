"""Fiches de la modification affichée : score, retour, compte, contributions, versions."""

from PySide6.QtCore import QObject, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QAbstractButton, QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from .composants import (
    Avatar, Bouton, Flot, Frise, Icone, Jauge, Mesure, Puce, bulle, etiquette, vider,
)
from . import genres
from .icones import dessiner
from .actions import message_vandalisme
from .droits import Action, choisir_action
from .liste import NIVEAUX, ecart, il_y_a, nombre
from .modele import AUTEUR_MASQUE, lire_date
from .moderation import refus_brouillon
from .panneaux import Fiche
from .source import JOURS_FILTRES
from .theme import couleurs

GROUPES = {
    "sysop": "Administrateur", "rollbacker": "Révocateur", "bureaucrat": "Bureaucrate",
    "autopatrolled": "Autopatrouillé", "bot": "Robot",
    "interface-admin": "Administrateur d'interface",
}
VERSIONS_MONTREES = 6
CONTRIBUTIONS_MONTREES = 8
FILTRES_MONTRES = 3
TONS_FILTRE = {"bloquée": "eleve", "avertie": "moyen"}
ICONES_ACTION = {Action.REVOQUER: "retour", Action.ANNULER: "retour", Action.AUCUNE: "ignorer"}


class Ligne(QAbstractButton):
    """Deux rangs de texte, chacun avec une mention à droite. Un clic ouvre le détail."""

    def __init__(self, titre, detail, chiffre="", etat="", ton="discret", ouvrable=True,
                 icone=None):
        super().__init__()
        self.titre, self.detail = titre, detail
        self.chiffre, self.etat, self.ton = chiffre, etat, ton
        self.icone = icone
        self.bouton = None
        self.choisie = False
        self.setFixedHeight(42)
        self.setEnabled(ouvrable)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        if ouvrable:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(f"{titre}, {etat}")

    def poser_bouton(self, bouton):
        """Bouton à droite de la ligne, qui garde son propre clic."""
        self.bouton = bouton
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 4, 0)
        h.addWidget(bouton, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

    def sizeHint(self):
        return QSize(200, 42)

    def paintEvent(self, _):
        c, p = couleurs(), QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.choisie or self.underMouse() and self.isEnabled():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(c["survol"]))
            p.drawRoundedRect(self.rect(), 7, 7)
        droite = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        gauche = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        retrait = 26 if self.icone else 0
        if self.icone:
            dessiner(p, self.icone, QRectF(6, 5, 16, 16), c["discret"], 1.9)
        reserve = self.bouton.width() + 6 if self.bouton else 0
        haut = QRectF(6 + retrait, 3, self.width() - 12 - retrait - reserve, 19)
        bas = haut.translated(0, 18)
        p.setPen(QColor(c["discret"]))
        p.drawText(haut, droite, self.chiffre)
        place = haut.width() - p.fontMetrics().horizontalAdvance(self.chiffre) - 8
        p.setPen(QColor(c["texte"]))
        p.drawText(haut, gauche, p.fontMetrics().elidedText(
            self.titre, Qt.TextElideMode.ElideRight, int(place)))
        p.setPen(QColor(c[self.ton]))
        p.drawText(bas, droite, self.etat)
        place = bas.width() - p.fontMetrics().horizontalAdvance(self.etat) - 8
        p.setPen(QColor(c["discret"]))
        p.drawText(bas, gauche, p.fontMetrics().elidedText(
            self.detail, Qt.TextElideMode.ElideRight, int(place)))


class LigneContribution(Ligne):
    """Une autre modification du compte. Un clic l'ouvre dans un onglet."""

    def __init__(self, m, affichee):
        quand = f"il y a {il_y_a(m.date)}"
        super().__init__(
            m.page, f"{quand} · {m.commentaire}" if m.commentaire else quand, ecart(m.ecart),
            "affichée" if affichee else "annulée" if m.deja_annulee else "",
            "eleve" if m.deja_annulee else "discret", not affichee)
        self.setToolTip(bulle("\n".join(filter(None, (m.page, m.commentaire)))))


class LigneFiltre(Ligne):
    """Un filtre anti-abus déclenché. Un clic ouvre l'entrée du journal sur frwiki."""

    def __init__(self, d):
        super().__init__(d.filtre, f"il y a {il_y_a(d.date)} · {d.page}", etat=d.etat,
                         ton=TONS_FILTRE.get(d.etat, "discret"))
        self.setToolTip(bulle(f"{d.filtre}\n{d.page}"))


class Volet(QObject):
    """Chaque fiche va dans son panneau ; elles se remplissent ensemble."""

    contribution = Signal(object)  # Modification choisie dans les contributions
    filtre = Signal(object)  # Declenchement choisi, ou None pour tout le journal du compte

    def __init__(self, actions):
        """`actions` : touche -> fonction, pour les boutons."""
        super().__init__()
        self.fiches = {nom: Fiche(invite, largeur) for nom, invite, largeur in (
            ("score", "Le score s'affichera ici.", 240),
            ("retour", "Les actions possibles s'afficheront ici.", 270),
            ("compte", "Le compte s'affichera ici.", 318),
            ("contributions", "Contributions du compte en attente.", 250),
            ("versions", "Dernières versions en attente.", 240))}
        d = self.fiches["score"].corps
        haut = QHBoxLayout()
        haut.setSpacing(14)
        self.jauge = Jauge()
        haut.addWidget(self.jauge)
        textes = QVBoxLayout()
        textes.setSpacing(2)
        self.niveau = etiquette("", "niveau")
        self.portee = etiquette("À vérifier sur le diff", "petit", True)
        textes.addStretch(1)
        textes.addWidget(self.niveau)
        textes.addWidget(self.portee)
        textes.addStretch(1)
        haut.addLayout(textes, 1)
        d.addLayout(haut)
        self.ores = Mesure("Dommageable (ORES)", "Modèle entraîné pour frwiki")
        self.revocation = Mesure("À révoquer (Lift Wing)", "Modèle commun à toutes les langues")
        d.addWidget(self.ores)
        d.addWidget(self.revocation)
        self.correctifs = Flot()
        d.addLayout(self.correctifs)

        d = self.fiches["compte"].corps
        haut = QHBoxLayout()
        haut.setSpacing(12)
        self.avatar = Avatar()
        haut.addWidget(self.avatar)
        textes = QVBoxLayout()
        textes.setSpacing(1)
        self.nom = etiquette("", "fort", True)
        self.passe = etiquette("", "petit", True)
        textes.addWidget(self.nom)
        textes.addWidget(self.passe)
        haut.addLayout(textes, 1)
        d.addLayout(haut)
        self.statuts = Flot()
        self._declenches = self._puce_filtres = None
        d.addLayout(self.statuts)
        boutons = QHBoxLayout()
        boutons.setSpacing(4)
        contributions = Bouton("Contributions", touche="U")
        contributions.setToolTip("Ouvrir ses contributions dans le navigateur")
        contributions.clicked.connect(lambda: actions["U"]())
        discussion = Bouton("Discussion", touche="T")
        discussion.setToolTip("Ouvrir sa page de discussion dans le navigateur")
        discussion.clicked.connect(lambda: actions["T"]())
        boutons.addWidget(contributions, 1)
        boutons.addWidget(discussion, 1)
        d.addLayout(boutons)
        self.filtres = QWidget(objectName="transparent")
        rang = QVBoxLayout(self.filtres)
        rang.setContentsMargins(0, 4, 0, 0)
        rang.setSpacing(4)
        self.bilan_filtres = etiquette("", "petit", True)
        rang.addWidget(self.bilan_filtres)
        self.lignes_filtres = QVBoxLayout()
        self.lignes_filtres.setSpacing(0)
        rang.addLayout(self.lignes_filtres)
        self.tous_les_filtres = Bouton("Voir tous les filtres")
        self.tous_les_filtres.setToolTip("Ouvrir le journal des filtres du compte dans le navigateur")
        self.tous_les_filtres.clicked.connect(lambda: self.filtre.emit(None))
        rang.addWidget(self.tous_les_filtres)
        self.filtres.hide()
        d.addWidget(self.filtres)

        d = self.fiches["contributions"].corps
        d.setSpacing(4)
        self.bilan_contributions = etiquette("", "petit", True)
        d.addWidget(self.bilan_contributions)
        self.lignes_contributions = QVBoxLayout()
        self.lignes_contributions.setSpacing(0)
        d.addLayout(self.lignes_contributions)

        corps_retour = self.fiches["retour"].corps
        d = QHBoxLayout()
        d.setSpacing(12)
        self.constat = QWidget(objectName="transparent")
        self.constat.setLayout(d)
        d.setContentsMargins(0, 0, 0, 4)
        self.icone_action = Icone("retour", 22)
        d.addWidget(self.icone_action, 0, Qt.AlignmentFlag.AlignTop)
        textes = QVBoxLayout()
        textes.setSpacing(2)
        self.action = etiquette("", "fort", True)
        self.motif = etiquette("", "petit", True)
        textes.addWidget(self.action)
        textes.addWidget(self.motif)
        d.addLayout(textes, 1)
        corps_retour.addWidget(self.constat)
        self.connexion = Bouton("Se connecter", "compte", genre="plein")
        self.connexion.setToolTip("Ouvrir la fenêtre d'authentification")
        self.connexion.clicked.connect(lambda: actions["connexion"]())
        corps_retour.addWidget(self.connexion)
        self.revenir = Bouton("", touche="R", genre="secondaire")
        self.avertir = Bouton("Et avertir", touche="E", genre="secondaire")
        self.motiver = Bouton("Motif", touche="M", genre="secondaire")
        self.message = Bouton("Message", touche="L", genre="secondaire")
        self.bloquer = Bouton("", touche="B", genre="secondaire")
        self.accueillir = Bouton("Accueillir", touche="N", genre="secondaire")
        self.brouillon = Bouton("Renvoyer au brouillon", "brouillon", touche="Maj+B",
                                genre="secondaire", teinte="orange")
        self.supprimer = Bouton("", "corbeille", touche="S", genre="secondaire", teinte="eleve")
        self.accueillir.setToolTip("Souhaiter la bienvenue sur sa page de discussion")
        self.brouillon.setToolTip("Déplacer l'article dans l'espace utilisateur de son créateur")
        self.motiver.setToolTip("Révoquer avec un motif tout prêt, sans laisser de message")
        self.message.setToolTip("Choisir un message à laisser au compte, sans toucher à la page")
        self.actions = (self.revenir, self.avertir, self.motiver, self.message, self.bloquer,
                        self.accueillir)
        self.grille = QGridLayout()
        self.grille.setSpacing(6)
        self.grille.setColumnStretch(0, 1)
        self.grille.setColumnStretch(1, 1)
        corps_retour.addLayout(self.grille)
        for i, b in enumerate(self.actions):  # dès maintenant : sans parent, ce seraient des fenêtres
            self.grille.addWidget(b, i // 2, i % 2)
        for b in (*self.actions, self.brouillon, self.supprimer):
            b.clicked.connect(lambda _=False, t=b.cle_touche: actions[t]())
        for b in (self.brouillon, self.supprimer):  # noms longs, sur toute la largeur
            corps_retour.addWidget(b)
        self.suite = etiquette("", "petit", True)
        corps_retour.addWidget(self.suite)
        self.instable = QWidget(objectName="transparent")
        rang = QVBoxLayout(self.instable)
        rang.setContentsMargins(0, 6, 0, 0)
        rang.setSpacing(6)
        haut = QHBoxLayout()
        haut.setSpacing(12)
        haut.addWidget(Icone("proteger", 22), 0, Qt.AlignmentFlag.AlignTop)
        textes = QVBoxLayout()
        textes.setSpacing(2)
        textes.addWidget(etiquette("Page souvent annulée", "fort", True))
        self.motif_protection = etiquette("", "petit", True)
        textes.addWidget(self.motif_protection)
        haut.addLayout(textes, 1)
        rang.addLayout(haut)
        self.proteger = Bouton("", touche="Maj+P", genre="secondaire")
        self.proteger.clicked.connect(lambda: actions["Maj+P"]())
        rang.addWidget(self.proteger)
        corps_retour.addWidget(self.instable)

        self.frise = Frise()
        self.fiches["versions"].corps.addWidget(self.frise)

    def vider(self):
        """Aucune modification n'est choisie."""
        for fiche in self.fiches.values():
            fiche.montrer(False)

    def montrer_contributions(self, m, liste):
        """`liste` : dernières modifications du compte, ou None si elles ne sont pas lues."""
        self.fiches["contributions"].montrer(liste is not None)
        vider(self.lignes_contributions)
        if liste is None:
            return
        annulees = sum(x.deja_annulee for x in liste)
        s = "s" if len(liste) > 1 else ""
        self.bilan_contributions.setText(
            f"{len(liste)} dernière{s} modification{s}, dont {annulees} "
            f"annulée{'s' if annulees > 1 else ''}" if annulees
            else f"{len(liste)} dernière{s} modification{s}, aucune annulée")
        for x in liste[:CONTRIBUTIONS_MONTREES]:
            ligne = LigneContribution(x, x.revid == m.revid)
            ligne.clicked.connect(lambda _=False, x=x: self.contribution.emit(x))
            self.lignes_contributions.addWidget(ligne)

    def _ranger_actions(self):
        """Deux par rang, sans trou à la place de celles qui sont impossibles."""
        visibles = [b for b in self.actions if not b.isHidden()]
        for b in self.actions:
            self.grille.removeWidget(b)
        for i, b in enumerate(visibles):
            self.grille.addWidget(b, i // 2, i % 2)

    def _poser_puce_filtres(self):
        """Rappel en haut de la fiche, dont le détail est plus bas.

        Jamais en rouge : beaucoup de filtres visent des maladresses de bonne foi."""
        if self._puce_filtres:
            self.statuts.removeWidget(self._puce_filtres)
            self._puce_filtres.hide()
            self._puce_filtres.deleteLater()
            self._puce_filtres = None
        if self._declenches:
            n = len(self._declenches)
            s = "s" if n > 1 else ""
            self._puce_filtres = Puce(f"{n} filtre{s} déclenché{s}", "moyen")
            self.statuts.addWidget(self._puce_filtres)

    def montrer_filtres(self, liste):
        """`liste` : filtres déclenchés par le compte, ou None s'ils ne sont pas lus."""
        vider(self.lignes_filtres)
        self._declenches = liste
        self._poser_puce_filtres()
        self.filtres.setVisible(bool(liste))
        if not liste:
            return
        bloquees = sum(d.bloquee for d in liste)
        s = "s" if len(liste) > 1 else ""
        texte = f"{len(liste)} filtre{s} anti-abus déclenché{s} en {JOURS_FILTRES} jours"
        if bloquees:
            texte += f", dont {bloquees} tentative{'s' if bloquees > 1 else ''} bloquée"
            texte += "s" if bloquees > 1 else ""
        self.bilan_filtres.setText(texte)
        for d in liste[:FILTRES_MONTRES]:
            ligne = LigneFiltre(d)
            ligne.clicked.connect(lambda _=False, d=d: self.filtre.emit(d))
            self.lignes_filtres.addWidget(ligne)
        self.tous_les_filtres.setVisible(len(liste) > FILTRES_MONTRES)

    def montrer(self, m, risque, auteurs, dossier, operateur, connecte, instabilite=None,
                annulees=0, lecture_seule=False):
        """`auteurs` : nom -> Auteur, pour les comptes déjà lus."""
        agir = connecte and not lecture_seule
        auteur = auteurs.get(m.auteur)
        self.jauge.regler(risque.score, risque.niveau)
        self.niveau.setText(NIVEAUX[risque.niveau].capitalize())
        self.ores.regler(m.ores)
        self.revocation.regler(m.revocation, "en attente" if m.parent else "non noté")
        vider(self.correctifs)
        for libelle, points in risque.correctifs:
            self.correctifs.addWidget(
                Puce(f"{ecart(points)}  {libelle}", "eleve" if points > 0 else "faible")
            )

        self.avatar.regler("" if m.temporaire else m.auteur)
        self.nom.setText(m.auteur)
        vider(self.statuts)
        self._puce_filtres = None
        genre = genres.contributeur(m, auteur)
        self.statuts.addWidget(Puce(genre.libelle, genre.ton, genre.icone))
        if annulees:
            recent = genres.revoque(annulees)
            self.statuts.addWidget(Puce(recent.libelle, recent.ton, recent.icone))
        passe = []
        if auteur:
            if auteur.editions is not None:
                s = "s" if auteur.editions > 1 else ""
                passe.append(f"{nombre(auteur.editions)} modification{s}")
            if auteur.inscription:
                verbe = "créé" if m.temporaire else "inscrit"
                passe.append(f"{verbe} il y a {il_y_a(auteur.inscription)}")
            if auteur.bloque:
                partiel = auteur.blocage_partiel
                self.statuts.addWidget(Puce("Bloqué partiellement" if partiel else "Bloqué", "eleve"))
            for g in sorted(auteur.groupes):
                if g in GROUPES and GROUPES[g] != genre.libelle:
                    self.statuts.addWidget(Puce(GROUPES[g]))
        self.passe.setText(", ".join(passe) or "Informations en attente")

        versions = dossier.versions if dossier else None
        serie = dossier.serie if dossier else None
        recus = dossier.avertissements if dossier else None
        if recus and recus.nombre:
            texte = ("Dernier avertissement reçu" if recus.niveau >= 3
                     else f"{recus.nombre} message{'s' if recus.nombre > 1 else ''} en 7 jours")
            self.statuts.addWidget(Puce(texte, "eleve" if recus.niveau >= 3 else "moyen"))
        self._poser_puce_filtres()
        self.fiches["score"].montrer(True)
        self.fiches["compte"].montrer(True)
        self.fiches["retour"].montrer(bool(dossier), "Historique en attente.")
        possible = False
        # Rien à expliquer quand le bouton « Révoquer » suffit.
        utile = True
        if serie:
            if operateur:
                decision = choisir_action(operateur.droits, serie)
                possible = agir and decision.action is not Action.AUCUNE
                verbe = "Révoquer" if decision.action is Action.REVOQUER else "Annuler"
                utile = decision.action is not Action.REVOQUER or not agir
                self.revenir.changer(texte=verbe)
                self.revenir.setToolTip(f"{verbe} les modifications du compte, sans message")
                self.avertir.setToolTip(f"{verbe} et avertir le compte pour vandalisme")
                self.action.setText({
                    Action.REVOQUER: "Révocation possible", Action.ANNULER: "Annulation possible",
                    Action.AUCUNE: "Aucun retour possible",
                }[decision.action])
                self.motif.setText(decision.motif)
                self.icone_action.nom = ICONES_ACTION[decision.action]
            else:
                self.action.setText("Retour possible")
                self.motif.setText("Indique ton compte pour savoir si tu peux révoquer.")
                self.icone_action.nom = "compte"
        elif dossier:
            self.action.setText("Modification trop ancienne")
            self.motif.setText("Pour l'annuler, passe par l'historique.")
            self.icone_action.nom = "ignorer"
        if dossier and lecture_seule:
            self.action.setText("Lecture seule")
            self.motif.setText("Il faut le statut d'autopatrouillé pour agir avec Vigie.")
            self.icone_action.nom = "oeil"
        self.icone_action.update()
        self.constat.setVisible(utile)
        self.connexion.setVisible(not connecte)
        for b in (self.revenir, self.avertir, self.motiver, self.suite):
            b.setVisible(possible)
        if possible:
            message = message_vandalisme(m.page, recus)
            self.suite.setText(
                f"Message prévu avec « Avertir » : «\u00a0{message.titre}\u00a0»" if message else
                "Ce compte a déjà reçu un dernier avertissement : « Avertir » ne laisse pas de message."
            )

        droits = operateur.droits if operateur else ()
        self.instable.setVisible(agir and bool(operateur) and bool(instabilite))
        if instabilite:
            self.motif_protection.setText(f"{instabilite}. Lis l'historique avant de choisir.")
            self.proteger.changer(
                texte="Protéger la page" if "protect" in droits else "Demander la protection")
            self.proteger.setToolTip("Choisir la protection et sa durée" if "protect" in droits
                                     else "Demander la protection aux administrateurs")
        creee = agir and bool(operateur) and bool(serie) and serie.base == 0
        self.supprimer.setVisible(creee)
        self.brouillon.setVisible(creee and "move" in droits
                                  and refus_brouillon(m, versions) is None)
        self.supprimer.changer(
            texte="Supprimer la page" if "delete" in droits else "Demander la suppression")
        self.supprimer.setToolTip("Choisir le motif, puis supprimer" if "delete" in droits
                                  else "Demander la suppression aux administrateurs")
        autre = agir and bool(operateur) and m.auteur not in (operateur.nom, AUTEUR_MASQUE)
        self.bloquer.setVisible(autre)
        self.message.setVisible(autre)
        self.accueillir.setVisible(autre and genre in (genres.TEMPORAIRE, genres.NOUVEAU))
        self.bloquer.changer(texte="Bloquer" if "block" in droits else "Signaler")
        self.bloquer.setToolTip("Bloquer ce compte" if "block" in droits
                                else "Signaler ce compte aux administrateurs")
        self._ranger_actions()

        self.fiches["versions"].montrer(bool(versions))
        if versions:
            lignes = []
            for i, v in enumerate(versions[:VERSIONS_MONTREES]):
                avant = versions[i + 1].get("size") if i + 1 < len(versions) else None
                if v.get("parentid") == 0:
                    avant = 0
                delta = "" if avant is None or "size" not in v else ecart(v["size"] - avant)
                quand = f"il y a {il_y_a(lire_date(v['timestamp']))}"
                nom = v.get("user", AUTEUR_MASQUE)
                statut = genres.statut(bool(v.get("temp")) or nom.startswith("~2"), bool(v.get("anon")), auteurs.get(nom))
                lignes.append((
                    nom, None if statut is genres.ENREGISTRE else statut, quand,
                    v.get("comment", ""), delta, v["revid"] == m.revid,
                ))
            self.frise.regler(lignes)
