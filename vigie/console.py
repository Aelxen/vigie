"""Console du bas de la fenêtre : ce que Vigie fait en arrière-plan."""

from html import escape

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QApplication, QPlainTextEdit

from . import journal
from .composants import Bouton, Segments, cadre, etiquette
from .theme import couleurs

FILTRES = {
    "tout": lambda e: True,
    "evenements": lambda e: not e.requete or e.ton in ("moyen", "eleve"),
    "alertes": lambda e: e.ton in ("moyen", "eleve"),
}


class Console:
    """`panneau` et `entete` sont à placer ; rien ne se met à jour s'il est masqué."""

    def __init__(self):
        self.panneau, v = cadre("transparent", (0, 0, 0, 8), 4)
        self.panneau.setMinimumHeight(80)
        self.filtre = "tout"
        self._dernier = None  # dernière entrée lue

        filtres = Segments([("Tout", "tout"), ("Sans les requêtes", "evenements"),
                            ("Alertes", "alertes")], self.filtre, self.filtrer)
        filtres.expliquer({"tout": "Montrer toute l'activité",
                           "evenements": "Cacher les requêtes envoyées à Wikipédia",
                           "alertes": "Ne montrer que les erreurs et les ralentissements"})
        copier = Bouton("Copier", description="Copier la sélection, ou toute la console")
        copier.clicked.connect(self.copier)
        effacer = Bouton("Effacer", description="Vider la console")
        effacer.clicked.connect(self.effacer)
        self.entete = [etiquette("Console", "fort"), filtres, copier, effacer]

        self.texte = QPlainTextEdit(objectName="console")
        self.texte.setReadOnly(True)
        self.texte.setUndoRedoEnabled(False)
        self.texte.setMaximumBlockCount(journal.TAILLE_MAX)
        self.texte.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.texte.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.texte.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.texte.setAccessibleName("Activité en arrière-plan")
        self.texte.document().setDocumentMargin(0)
        self.texte.setViewportMargins(18, 2, 8, 0)
        v.addWidget(self.texte, 1)

        self.minuterie = QTimer(self.panneau)
        self.minuterie.setInterval(250)
        self.minuterie.timeout.connect(self.suivre)
        self.minuterie.start()

    def filtrer(self, filtre):
        self.filtre = filtre
        self.redessiner()

    def redessiner(self):
        self.texte.clear()
        self._dernier = None
        self.suivre()
        barre = self.texte.verticalScrollBar()
        barre.setValue(barre.maximum())

    def suivre(self):
        """Ajoute les nouvelles lignes, et reprend la dernière si elle s'est répétée."""
        if not self.panneau.isVisible():
            return
        d = self._dernier
        entrees = journal.depuis(d.numero if d else 0)
        if d and entrees and entrees[0].numero == d.numero:
            reprise = entrees.pop(0)
            if reprise.fois != d.fois:
                self._dernier = reprise
                if FILTRES[self.filtre](reprise):
                    self._remplacer_derniere(reprise)
        if entrees:
            self._dernier = entrees[-1]
        for e in entrees:
            if FILTRES[self.filtre](e):
                self.texte.appendHtml(self._html(e))  # suit le bas si on y est déjà

    def _remplacer_derniere(self, e):
        curseur = QTextCursor(self.texte.document())
        curseur.movePosition(QTextCursor.MoveOperation.End)
        curseur.select(QTextCursor.SelectionType.BlockUnderCursor)
        vide = curseur.selectedText().startswith("\u2029")  # le saut de ligne est compris
        curseur.removeSelectedText()
        if vide:
            curseur.insertBlock()
        curseur.insertHtml(self._html(e))

    def _html(self, e):
        c = couleurs()

        def teinte(texte, cle):
            return f'<span style="color:{c[cle]}">{escape(texte)}</span>'

        fin = f" {e.duree} ms" if e.duree is not None else ""
        if e.fois > 1:
            fin += f" ×{e.fois}"
        return (teinte(f"{e.heure:%H:%M:%S}", "discret") + "&nbsp;&nbsp;"
                + teinte(e.origine, "info")
                + "&nbsp;" * max(2, 15 - len(e.origine)) + teinte(e.texte, e.ton)
                + teinte(fin, "discret"))

    def copier(self):
        selection = self.texte.textCursor().selectedText().replace("\u2029", "\n")
        QApplication.clipboard().setText(selection or "\n".join(
            e.ligne() for e in journal.depuis() if FILTRES[self.filtre](e)))

    def effacer(self):
        journal.effacer()
        self.redessiner()
