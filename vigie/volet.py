"""Fiches de la modification affichée : score, retour, compte, contributions, versions."""

from PySide6.QtCore import QObject, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QVBoxLayout, QWidget

from .composants import (
    Avatar, Bouton, Flot, Frise, Icone, Jauge, Mesure, Puce, etiquette, vider,
)
from . import genres
from .actions import message_vandalisme
from .droits import Action, choisir_action
from .liste import NIVEAUX, ecart, il_y_a, nombre
from .modele import AUTEUR_MASQUE, lire_date
from .moderation import refus_brouillon
from .panneaux import Fiche
from .theme import couleurs

GROUPES = {
    "sysop": "Administrateur", "rollbacker": "Révocateur", "bureaucrat": "Bureaucrate",
    "autopatrolled": "Autopatrouillé", "bot": "Robot",
    "interface-admin": "Administrateur d'interface",
}
VERSIONS_MONTREES = 6
CONTRIBUTIONS_MONTREES = 8
ICONES_ACTION = {Action.REVOQUER: "retour", Action.ANNULER: "retour", Action.AUCUNE: "ignorer"}


class LigneContribution(QAbstractButton):
    """Une autre modification du compte. Un clic l'ouvre dans un onglet."""

    def __init__(self, m, affichee):
        super().__init__()
        self.m, self.affichee = m, affichee
        self.setFixedHeight(42)
        self.setEnabled(not affichee)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        if not affichee:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(f"{m.page}, {self._etat()}")
        self.setToolTip("\n".join(filter(None, (m.page, m.commentaire))))

    def sizeHint(self):
        return QSize(200, 42)

    def _etat(self):
        if self.affichee:
            return "affichée"
        return "annulée" if self.m.deja_annulee else ""

    def paintEvent(self, _):
        c, p = couleurs(), QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.underMouse() and self.isEnabled():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(c["survol"]))
            p.drawRoundedRect(self.rect(), 7, 7)
        droite = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        gauche = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        haut = QRectF(6, 3, self.width() - 12, 19)
        bas = haut.translated(0, 18)
        delta = ecart(self.m.ecart)
        p.setPen(QColor(c["discret"]))
        p.drawText(haut, droite, delta)
        place = haut.width() - p.fontMetrics().horizontalAdvance(delta) - 8
        p.setPen(QColor(c["texte"]))
        p.drawText(haut, gauche, p.fontMetrics().elidedText(
            self.m.page, Qt.TextElideMode.ElideRight, int(place)))
        p.setPen(QColor(c["eleve"] if self.m.deja_annulee else c["discret"]))
        etat = self._etat()
        p.drawText(bas, droite, etat)
        place = bas.width() - p.fontMetrics().horizontalAdvance(etat) - 8
        p.setPen(QColor(c["discret"]))
        quand = f"il y a {il_y_a(self.m.date)}"
        p.drawText(bas, gauche, p.fontMetrics().elidedText(
            f"{quand} · {self.m.commentaire}" if self.m.commentaire else quand,
            Qt.TextElideMode.ElideRight, int(place)))


class Volet(QObject):
    """Chaque fiche va dans son panneau ; elles se remplissent ensemble."""

    contribution = Signal(object)  # Modification choisie dans les contributions

    def __init__(self, actions):
        """`actions` : touche -> fonction, pour les boutons."""
        super().__init__()
        self.fiches = {nom: Fiche(invite, largeur) for nom, invite, largeur in (
            ("score", "Le score s'affichera ici.", 240),
            ("retour", "Le retour possible s'affichera ici.", 240),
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
        d.addLayout(self.statuts)
        boutons = QHBoxLayout()
        boutons.setSpacing(4)
        contributions = Bouton("Contributions", touche="U")
        contributions.clicked.connect(lambda: actions["U"]())
        discussion = Bouton("Discussion", touche="T")
        discussion.clicked.connect(lambda: actions["T"]())
        boutons.addWidget(contributions, 1)
        boutons.addWidget(discussion, 1)
        d.addLayout(boutons)
        self.bloquer = Bouton("", touche="B", genre="secondaire")
        self.bloquer.clicked.connect(lambda: actions["B"]())
        d.addWidget(self.bloquer)
        self.seuls = QWidget(objectName="transparent")
        rang = QHBoxLayout(self.seuls)
        rang.setContentsMargins(0, 0, 0, 0)
        rang.setSpacing(4)
        self.message = Bouton("Avertir seulement", touche="L")
        self.message.setToolTip("Laisser un message sans toucher à la page")
        self.message.clicked.connect(lambda: actions["L"]())
        self.accueillir = Bouton("Accueillir", touche="N")
        self.accueillir.clicked.connect(lambda: actions["N"]())
        rang.addWidget(self.message, 1)
        rang.addWidget(self.accueillir, 1)
        d.addWidget(self.seuls)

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
        self.icone_action = Icone("retour", 22)
        d.addWidget(self.icone_action, 0, Qt.AlignmentFlag.AlignTop)
        textes = QVBoxLayout()
        textes.setSpacing(2)
        self.action = etiquette("", "fort", True)
        self.motif = etiquette("", "petit", True)
        textes.addWidget(self.action)
        textes.addWidget(self.motif)
        d.addLayout(textes, 1)
        corps_retour.addLayout(d)
        self.connexion = Bouton("Se connecter", "compte", genre="plein")
        self.connexion.clicked.connect(lambda: actions["connexion"]())
        corps_retour.addWidget(self.connexion)
        self.revenir = Bouton("", touche="R", genre="secondaire")
        self.avertir = Bouton("", touche="E", genre="secondaire")
        self.motiver = Bouton("Avec un motif", touche="M", genre="secondaire")
        self.supprimer = Bouton("", "corbeille", touche="S", genre="secondaire", teinte="eleve")
        self.brouillon = Bouton("Renvoyer au brouillon", "brouillon", touche="Maj+B",
                                genre="secondaire", teinte="orange")
        for b in (self.revenir, self.avertir, self.motiver, self.brouillon, self.supprimer):
            b.clicked.connect(lambda _=False, t=b.touche: actions[t]())
            corps_retour.addWidget(b)
        self.suite = etiquette("", "petit", True)
        corps_retour.addWidget(self.suite)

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

    def montrer(self, m, risque, auteurs, dossier, operateur, connecte):
        """`auteurs` : nom -> Auteur, pour les comptes déjà lus."""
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
        genre = genres.contributeur(m, auteur)
        self.statuts.addWidget(Puce(genre.libelle, genre.ton, genre.icone))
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
        self.fiches["score"].montrer(True)
        self.fiches["compte"].montrer(True)
        self.fiches["retour"].montrer(bool(serie), (
            "Modification trop ancienne : passe par l'historique." if dossier
            else "Historique en attente."))
        possible = False
        if serie:
            if operateur:
                decision = choisir_action(operateur.droits, serie)
                possible = connecte and decision.action is not Action.AUCUNE
                verbe = "Révoquer" if decision.action is Action.REVOQUER else "Annuler"
                self.revenir.changer(texte=verbe)
                self.avertir.changer(texte=f"{verbe} et avertir")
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
            self.icone_action.update()
        self.connexion.setVisible(not connecte)
        for b in (self.revenir, self.avertir, self.motiver, self.suite):
            b.setVisible(possible)
        if possible:
            message = message_vandalisme(m.page, recus)
            self.suite.setText(
                f"Message prévu avec E : «\u00a0{message.titre}\u00a0»" if message else
                "Ce compte a déjà reçu un dernier avertissement : E ne laisse pas de message."
            )

        droits = operateur.droits if operateur else ()
        creee = connecte and bool(operateur) and bool(serie) and serie.base == 0
        self.supprimer.setVisible(creee)
        self.brouillon.setVisible(connecte and "move" in droits
                                  and refus_brouillon(m, versions) is None)
        self.supprimer.changer(
            texte="Supprimer la page" if "delete" in droits else "Demander la suppression")
        self.bloquer.setVisible(connecte and bool(operateur) and m.auteur not in (
            operateur.nom, AUTEUR_MASQUE))
        self.seuls.setVisible(self.bloquer.isVisibleTo(self.bloquer.parentWidget()))
        self.accueillir.setVisible(genre in (genres.TEMPORAIRE, genres.NOUVEAU))
        self.bloquer.changer(texte="Bloquer" if "block" in droits else "Signaler")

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
