"""Commandes partagées par la barre de menus et la barre d'icônes."""

from PySide6.QtCore import QObject
from PySide6.QtGui import QAction

from .composants import Bouton


class Commandes(QObject):
    """Chaque commande n'existe qu'une fois : menus et icônes se grisent ensemble.

    Les touches sont seulement affichées ici ; la fenêtre les relie elle-même.
    """

    def __init__(self, parent):
        super().__init__(parent)
        self._actes = {}

    def ajouter(self, cle, texte, action, touche="", icone=None, a_cocher=False):
        a = QAction(self)
        a.setCheckable(a_cocher)
        a.setProperty("touche", touche)
        a.setProperty("icone", icone)
        a.triggered.connect(lambda *_: action())
        self._actes[cle] = a
        self.nommer(cle, texte)

    def __getitem__(self, cle):
        return self._actes[cle]

    def nommer(self, cle, texte):
        a = self._actes[cle]
        touche = a.property("touche")
        # La tabulation place la touche dans la colonne de droite du menu.
        a.setText(f"{texte}\t{touche}" if touche else texte)
        a.setToolTip(f"{texte} ({touche})" if touche else texte)

    def permettre(self, **etats):
        for cle, possible in etats.items():
            self._actes[cle].setEnabled(bool(possible))

    def bouton(self, cle):
        """Bouton à icône lié à la commande."""
        a = self._actes[cle]
        b = Bouton("", a.property("icone"), description=a.toolTip())

        def suivre():
            b.setEnabled(a.isEnabled())
            b.setToolTip(a.toolTip())
            b.setAccessibleName(a.toolTip())

        a.changed.connect(suivre)
        b.clicked.connect(lambda *_: a.trigger())
        suivre()
        return b
