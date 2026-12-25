"""Volet de droite : score, compte, retour possible et dernières versions."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from .composants import (
    Avatar, Bouton, Flot, Frise, Icone, Jauge, Mesure, Puce, cadre, etiquette, vider,
)
from . import genres
from .actions import message_vandalisme
from .droits import Action, choisir_action
from .liste import NIVEAUX, ecart, il_y_a, nombre
from .modele import AUTEUR_MASQUE, lire_date

GROUPES = {
    "sysop": "Administrateur", "rollbacker": "Révocateur", "bureaucrat": "Bureaucrate",
    "autopatrolled": "Autopatrouillé", "bot": "Robot",
    "interface-admin": "Administrateur d'interface",
}
VERSIONS_MONTREES = 6
ICONES_ACTION = {Action.REVOQUER: "retour", Action.ANNULER: "retour", Action.AUCUNE: "ignorer"}


class Volet(QScrollArea):
    def __init__(self, actions):
        """`actions` : touche -> fonction, pour les boutons du volet."""
        super().__init__()
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        corps = QWidget(objectName="transparent")
        v = QVBoxLayout(corps)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(10)
        self.setWidget(corps)

        risque, d = cadre("carte", espace=10)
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
        v.addWidget(risque)

        compte, d = cadre("carte", espace=10)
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
        v.addWidget(compte)

        self.retour, corps_retour = cadre("carte", espace=10)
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
        for b in (self.revenir, self.avertir, self.motiver, self.supprimer):
            b.clicked.connect(lambda _=False, t=b.touche: actions[t]())
            corps_retour.addWidget(b)
        self.suite = etiquette("", "petit", True)
        corps_retour.addWidget(self.suite)
        # Juste sous le score : c'est la décision à prendre.
        v.insertWidget(1, self.retour)

        self.versions, d = cadre("transparent", (14, 8, 14, 0), 8)
        d.addWidget(etiquette("Dernières versions", "fort"))
        self.frise = Frise()
        d.addWidget(self.frise)
        v.addWidget(self.versions)
        v.addStretch(1)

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
        self.retour.setVisible(bool(serie))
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
        self.supprimer.changer(
            texte="Supprimer la page" if "delete" in droits else "Demander la suppression")
        self.bloquer.setVisible(connecte and bool(operateur) and m.auteur not in (
            operateur.nom, AUTEUR_MASQUE))
        self.bloquer.changer(texte="Bloquer" if "block" in droits else "Signaler")

        self.versions.setVisible(bool(versions))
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
