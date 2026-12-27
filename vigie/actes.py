"""Panneau « Mes actions » : celles de la session, puis tes révocations plus anciennes."""

from dataclasses import dataclass, replace
from datetime import datetime

from PySide6.QtCore import Signal

from .actions import Retablissement
from .composants import Bouton, bulle, etiquette
from .panneaux import Fiche
from .volet import Ligne

MONTRES = 40
ESSAI = "Essai, rien n'est publié. "


@dataclass(frozen=True)
class Acte:
    """Une action ; `lien` : paramètres de la page de frwiki à ouvrir."""

    cible: str  # page ou compte
    texte: str
    lien: dict
    icone: str = "retour"
    echec: bool = False
    incident: bool = False
    heure: datetime = None
    retour: Retablissement = None  # de quoi revenir sur cette action
    revenu: bool = False  # l'opérateur est revenu dessus

    @property
    def etat(self):
        return ("rétablie" if self.revenu else "échec" if self.echec else "incomplète" if self.incident
                else "essai" if self.texte.startswith(ESSAI) else "")

    @property
    def quand(self):
        jour = "" if self.heure.date() == datetime.now().date() else f"{self.heure:%d/%m} "
        return f"{jour}{self.heure:%H:%M}"

    @classmethod
    def depuis_retour(cls, m):
        """Annulation ou révocation lue dans les contributions de l'opérateur."""
        return cls(m.page, m.commentaire or "Sans résumé de modification", {"diff": m.revid},
                   heure=m.date.astimezone().replace(tzinfo=None),
                   retour=Retablissement(m.page, m.revid) if m.au_sommet else None)


def marquer(actes, r, /, **etat):
    """Mêmes actes, avec le nouvel état de celui que `r` décrit."""
    return [replace(a, **etat) if a.lien.get("diff") == r.revid else a for a in actes]


def fusionner(session, anciens):
    """Actes du plus récent au plus ancien, sans doublon entre la session et frwiki."""
    connus = {a.lien.get("diff") for a in session} - {None}
    return session[::-1] + [a for a in anciens if a.lien["diff"] not in connus]


class PanneauActes(Fiche):
    choisi = Signal(object)  # Acte à voir sur frwiki
    annulation = Signal(object)  # Acte sur lequel revenir
    tout_voir = Signal()

    def __init__(self):
        super().__init__("Mes révocations, avertissements et autres actions s'afficheront ici.", 200)
        self.corps.setSpacing(4)
        self.bilan = etiquette("", "petit", True)
        self.corps.addWidget(self.bilan)
        self.suite = Bouton("Toutes mes contributions",
                            description="Ouvrir mes contributions dans le navigateur")
        self.suite.clicked.connect(self.tout_voir)

    def remplir(self, session, anciens):
        """`session` : actes du plus ancien au plus récent. `anciens` : déjà sur frwiki."""
        self.corps.removeWidget(self.suite)
        while self.corps.count() > 1:
            w = self.corps.takeAt(1).widget()
            w.hide()
            w.deleteLater()
        actes = fusionner(session, anciens)
        self.montrer(bool(actes))
        if not actes:
            return
        n = len(session)
        s = "s" if n > 1 else ""
        self.bilan.setText(f"{n} action{s} depuis l'ouverture" if n
                           else "Mes révocations avant cette session")
        tons = {"échec": "eleve", "incomplète": "moyen"}
        for a in actes[:MONTRES]:
            texte = a.texte.removeprefix(ESSAI)
            ligne = Ligne(a.cible, f"{a.quand} · {texte}", etat=a.etat,
                          ton=tons.get(a.etat, "discret"), icone=a.icone)
            ligne.setToolTip(bulle(f"{a.cible}\n{a.texte}"))
            ligne.clicked.connect(lambda _=False, a=a: self.choisi.emit(a))
            if a.retour:
                b = Bouton("Annuler", genre="secondaire")
                b.setToolTip("Remettre en place la modification que tu as annulée")
                b.clicked.connect(lambda _=False, a=a: self.annulation.emit(a))
                ligne.poser_bouton(b)
            self.corps.addWidget(ligne)
        self.corps.addWidget(self.suite)
