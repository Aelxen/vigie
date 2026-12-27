"""Fenêtre de nettoyage : ce qu'un compte laisse en place, page par page."""

from html import escape

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QScrollArea, QTextBrowser, QVBoxLayout, QWidget

from . import mots, source
from .composants import Bouton, Case, bulle, etiquette
from .dialogues import Dialogue
from .diff import en_html
from .liste import il_y_a
from .risque import evaluer
from .seuils import JAMAIS, actuels
from .volet import Ligne

LARGEUR, HAUTEUR = 980, 400


class _Page(QWidget):
    """Une page : une case, ou un bouton pour une création, puis de quoi voir le diff."""

    def __init__(self, m, creation):
        super().__init__(objectName="transparent")
        self.m = m
        risque = evaluer(m)
        note = m.ores is not None or m.revocation is not None
        h = QHBoxLayout(self)
        h.setContentsMargins(4, 0, 0, 0)
        h.setSpacing(4)
        self.case = None
        if not creation:
            self.case = Case("")
            self.case.setAccessibleName(f"Annuler sur {m.page}")
            # Un score faible peut cacher une bonne modification : à l'opérateur de choisir.
            self.case.setChecked(risque.score >= actuels().nettoyage)
            h.addWidget(self.case)
        quand = f"il y a {il_y_a(m.date)}"
        self.ligne = Ligne(m.page, f"{quand} · {m.commentaire}" if m.commentaire else quand,
                           etat=f"{risque.score} sur 100" if note else "sans score",
                           ton=risque.niveau if note else "discret")
        self.ligne.setToolTip(bulle(m.page))
        h.addWidget(self.ligne, 1)


class DialogueNettoyage(Dialogue):
    examiner = Signal(object)  # Modification d'une création, à ouvrir dans un onglet

    def __init__(self, parent, nom, restes, client, executeur, couleurs, revocation, essai,
                 apres_blocage):
        super().__init__(parent, "Nettoyage", f"Ce que «\u00a0{nom}\u00a0» laisse en place")
        self.client, self.executeur, self.c = client, executeur, couleurs
        self.verbe = "Révoquer" if revocation else "Annuler"
        self.affichee = None
        self._ferme = False
        self.finished.connect(lambda _: setattr(self, "_ferme", True))
        ecran = parent.screen().availableGeometry()
        self.setFixedWidth(min(LARGEUR, ecran.width() - 40))

        texte = ("Le compte est bloqué. " if apres_blocage and not essai else "") + (
            "Coche les pages à nettoyer." + (
                f" Celles dont le score atteint {actuels().nettoyage} le sont déjà."
                if actuels().nettoyage < JAMAIS else "")
            if restes.modifications else "Il ne reste que des pages qu'il a créées.")
        if restes.partiel:
            texte += (f" Seules ses {source.RESTES_LUS} modifications et créations les plus "
                      "récentes sont lues.")
        self.corps.addWidget(etiquette(texte, "discret", True))

        zone = QHBoxLayout()
        zone.setSpacing(14)
        contenu = QWidget(objectName="transparent")
        colonne = QVBoxLayout(contenu)
        colonne.setContentsMargins(0, 0, 8, 0)
        colonne.setSpacing(4)
        self.pages = [_Page(m, False) for m in restes.modifications]
        self.creations = [_Page(m, True) for m in restes.creations]
        for page in self.pages:
            page.case.toggled.connect(self._compter)
            colonne.addWidget(page)
        if self.creations:
            colonne.addSpacing(6 if self.pages else 0)
            colonne.addWidget(etiquette("Pages qu'il a créées", "fort"))
            colonne.addWidget(etiquette(
                "Elles se suppriment, sans révocation possible. « Examiner » en ouvre une dans "
                "un onglet.", "petit", True))
        for page in self.creations:
            b = Bouton("Examiner", genre="secondaire")
            b.clicked.connect(lambda _=False, p=page, b=b: self._examiner(p.m, b))
            page.ligne.poser_bouton(b)
            colonne.addWidget(page)
        for page in (*self.pages, *self.creations):
            page.ligne.clicked.connect(lambda _=False, p=page: self._voir(p))
        colonne.addStretch(1)
        liste = QScrollArea()
        liste.setWidgetResizable(True)
        liste.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        liste.setWidget(contenu)
        self.texte = QTextBrowser(objectName="apercu")
        self.texte.setProperty("diff", True)
        self.texte.setOpenLinks(False)
        self.texte.setAccessibleName("Différence entre les versions")
        for w, part in ((liste, 9), (self.texte, 10)):
            w.setFixedHeight(min(HAUTEUR, ecran.height() - 330))
            zone.addWidget(w, part)
        self.corps.addLayout(zone)

        self.pied(essai)
        self.boutons("Ne rien faire" if self.pages else "Fermer", "")
        self.accord.setVisible(bool(self.pages))
        self._compter()
        self._voir((*self.pages, *self.creations)[0])
        self.texte.setFocus()  # Espace, tapé par habitude, ne coche ni ne valide rien

    def choix(self):
        return [p.m for p in self.pages if p.case.isChecked()]

    def _compter(self, *_):
        n = len(self.choix())
        self.accord.changer(f"{self.verbe} {n} page{'s' if n > 1 else ''}" if n else self.verbe)
        self.accord.setEnabled(n > 0)

    def _examiner(self, m, bouton):
        bouton.changer("Ouverte")
        bouton.setEnabled(False)
        self.examiner.emit(m)

    def _voir(self, page):
        self.affichee = page
        for p in (*self.pages, *self.creations):
            p.ligne.choisie = p is page
            p.ligne.update()
        self._ecrire("Chargement du diff…")
        self.executeur.lancer(lambda: source.dossier(self.client, page.m),
                              lambda d: self._recevoir(page, d),
                              lambda e: self._recevoir(page, None, e), priorite=3)

    def _recevoir(self, page, dossier, erreur=None):
        if self._ferme or self.affichee is not page:
            return
        if erreur:
            self._ecrire(f"{erreur}.")
            return
        serie = dossier.serie
        avis = ""
        if page.case and serie and serie.base == 0:
            avis = "Il a créé cette page : aucune version à rétablir."
            page.case.setChecked(False)
            page.case.setEnabled(False)
        elif page.case and (not serie or not serie.au_sommet or serie.derniere != page.m.revid):
            avis = "La page a changé depuis : elle ne sera pas touchée."
            page.case.setChecked(False)
            page.case.setEnabled(False)
        elif serie and serie.nombre > 1:
            avis = f"{serie.nombre} modifications à la suite, annulées ensemble." if page.case else ""
        tete = f'<p style="color:{self.c["moyen"]}">{escape(avis)}</p>' if avis else ""
        self.texte.setHtml(tete + en_html(
            dossier.lignes, self.c, False, mots.releves(dossier.lignes)))

    def _ecrire(self, texte):
        self.texte.setHtml(f'<p style="color:{self.c["discret"]}">{escape(texte)}</p>')
