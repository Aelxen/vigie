"""Commandes partagées par la barre de menus et la barre d'icônes."""

from PySide6.QtCore import QObject, Qt
from PySide6.QtGui import QAction, QIcon, QPainter, QPixmap

from .composants import Bouton
from .icones import dessiner
from .raccourcis import nom as nom_touche

# Une couleur par famille ; le rouge reste aux actions les plus lourdes.
TEINTES = {
    "precedente": "info", "suivante": "info",
    "configurer": "violet", "actes": "info", "annuler_dernier": "orange", "suivis": "info", "message": "turquoise",
    "accueillir": "direct", "suivre_compte": "info", "suivre_page": "info",
    "relue": "direct", "onglet": "info", "nouvel_onglet": "info",
    "revoquer": "orange", "avertir": "eleve", "motiver": "violet",
    "discussion": "turquoise", "contributions": "turquoise", "ignorer": "moyen", "masquer": "moyen", "masquer_page": "moyen",
    "nettoyer": "orange", "bloquer": "eleve", "supprimer": "eleve", "brouillon": "orange",
    "proteger": "violet",
    "filtres": "info",
    "diff": "info", "article": "direct", "historique": "violet", "recharger": "direct",
}


def icone_menu(nom, couleur):
    """Icône de menu, dessinée en grand pour rester nette sur tous les écrans."""
    image = QPixmap(48, 48)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    dessiner(p, nom, image.rect(), couleur, 2)
    p.end()
    return QIcon(image)


class Commandes(QObject):
    """Chaque commande n'existe qu'une fois : menus et icônes se grisent ensemble.

    Les touches sont seulement affichées ici ; la fenêtre les relie elle-même.
    """

    def __init__(self, parent):
        super().__init__(parent)
        self._actes = {}

    def ajouter(self, cle, texte, action, touche="", icone=None, a_cocher=False,
                libelle=""):
        a = QAction(self)
        a.setCheckable(a_cocher)
        a.setProperty("touche", touche)
        a.setProperty("icone", icone)
        a.setProperty("libelle", libelle)
        a.triggered.connect(lambda *_: action())
        self._actes[cle] = a
        self.nommer(cle, texte)

    def __getitem__(self, cle):
        return self._actes[cle]

    def nommer(self, cle, texte, libelle=None):
        """`libelle` : nom court, écrit sous l'icône de la barre."""
        a = self._actes[cle]
        if libelle:
            a.setProperty("libelle", libelle)
        a.setProperty("texte", texte)
        touche = a.property("touche") and nom_touche(a.property("touche"))
        # La tabulation place la touche dans la colonne de droite du menu.
        a.setText(f"{texte}\t{touche}" if touche else texte)
        bulle = f"{texte} ({touche})" if touche else texte
        detail = a.property("detail")
        a.setToolTip(f"{bulle}\n{detail}" if detail else bulle)

    def expliquer(self, cle, detail):
        """Ajoute une ligne à l'infobulle, visible même quand la commande est grisée."""
        a = self._actes[cle]
        a.setProperty("detail", detail)
        self.nommer(cle, a.property("texte"))

    def renommer_touches(self):
        for cle, a in self._actes.items():
            self.nommer(cle, a.property("texte"))

    def peindre(self, couleurs):
        """Accorde les icônes des menus au thème."""
        for cle, teinte in TEINTES.items():
            a = self._actes[cle]
            a.setIcon(icone_menu(a.property("icone"), couleurs[teinte]))

    def permettre(self, **etats):
        for cle, possible in etats.items():
            self._actes[cle].setEnabled(bool(possible))

    def bouton(self, cle):
        """Bouton à icône lié à la commande."""
        a = self._actes[cle]
        b = Bouton("", a.property("icone"), description=a.toolTip(),
                   teinte=TEINTES.get(cle))

        def suivre():
            b.setEnabled(a.isEnabled())
            b.setToolTip(a.toolTip())
            b.setAccessibleName(a.toolTip().replace("\n", ". "))
            b.nommer(a.property("libelle"))

        a.changed.connect(suivre)
        b.clicked.connect(lambda *_: a.trigger())
        suivre()
        return b
