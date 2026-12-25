"""Panneau « Tes actions » : celles de la session, puis tes retours plus anciens."""

from dataclasses import dataclass
from datetime import datetime

from PySide6.QtCore import Signal

from .composants import Bouton, etiquette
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

    @property
    def etat(self):
        return ("échec" if self.echec else "incomplète" if self.incident
                else "essai" if self.texte.startswith(ESSAI) else "")

    @property
    def quand(self):
        jour = "" if self.heure.date() == datetime.now().date() else f"{self.heure:%d/%m} "
        return f"{jour}{self.heure:%H:%M}"

    @classmethod
    def depuis_retour(cls, m):
        """Annulation ou révocation lue dans les contributions de l'opérateur."""
        return cls(m.page, m.commentaire or "Sans résumé de modification", {"diff": m.revid},
                   heure=m.date.astimezone().replace(tzinfo=None))


class PanneauActes(Fiche):
    choisi = Signal(object)  # Acte à voir sur frwiki
    tout_voir = Signal()

    def __init__(self):
        super().__init__("Tes révocations, avertissements et autres actions s'afficheront ici.", 200)
        self.corps.setSpacing(4)
        self.bilan = etiquette("", "petit", True)
        self.corps.addWidget(self.bilan)
        self.suite = Bouton("Toutes tes contributions")
        self.suite.clicked.connect(self.tout_voir)

    def remplir(self, session, anciens):
        """`session` : actes du plus ancien au plus récent. `anciens` : déjà sur frwiki."""
        self.corps.removeWidget(self.suite)
        while self.corps.count() > 1:
            w = self.corps.takeAt(1).widget()
            w.hide()
            w.deleteLater()
        connus = {a.lien.get("diff") for a in session} - {None}
        actes = session[::-1] + [a for a in anciens if a.lien["diff"] not in connus]
        self.montrer(bool(actes))
        if not actes:
            return
        n = len(session)
        s = "s" if n > 1 else ""
        self.bilan.setText(f"{n} action{s} depuis l'ouverture" if n
                           else "Tes derniers retours, avant l'ouverture")
        tons = {"échec": "eleve", "incomplète": "moyen"}
        for a in actes[:MONTRES]:
            texte = a.texte.removeprefix(ESSAI)
            ligne = Ligne(a.cible, f"{a.quand} · {texte}", etat=a.etat,
                          ton=tons.get(a.etat, "discret"), icone=a.icone)
            ligne.setToolTip(f"{a.cible}\n{a.texte}")
            ligne.clicked.connect(lambda _=False, a=a: self.choisi.emit(a))
            self.corps.addWidget(ligne)
        self.corps.addWidget(self.suite)
