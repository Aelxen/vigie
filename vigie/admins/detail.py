"""Panneau de droite : la demande choisie, et ce qu'il faut savoir de sa cible."""

import re
from html import escape
from urllib.parse import quote

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFrame, QHBoxLayout, QTextBrowser, QVBoxLayout, QWidget

from ..composants import Bouton, Flot, Icone, Puce, bulle, etiquette, vider
from ..liste import il_y_a
from ..theme import couleurs
from .demandes import COMPTE, NOMS_ETATS
from .liste import TONS_ETATS
from .source import en_date

WIKI = "https://fr.wikipedia.org/"


def adresse(titre, ancre="", **parametres):
    """Adresse d'une page de frwiki, ou d'une de ses vues avec `parametres`."""
    page = quote(titre.replace(" ", "_"), safe="/:")
    if parametres:
        suite = "&".join(f"{k}={quote(str(v))}" for k, v in parametres.items())
        return f"{WIKI}w/index.php?title={page}&{suite}"
    return f"{WIKI}wiki/{page}" + (f"#{quote(ancre)}" if ancre else "")


def ouvrir(lien):
    """N'ouvre que des pages web : le texte vient d'une page que chacun peut modifier."""
    url = QUrl(lien)
    if url.scheme() in ("https", "http"):
        QDesktopServices.openUrl(url)


def en_clair(resume):
    """Résumé de modification sans ses liens ni ses renvois de section."""
    resume = re.sub(r"/\*\s*(.*?)\s*\*/", r"\1 :", resume)
    return re.sub(r"\[\[:?(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", resume).strip(" :")


class Detail(QFrame):
    reessayer = Signal()
    masquer = Signal()

    def __init__(self):
        super().__init__(objectName="panneau")
        self.demande = self.contexte = None
        self.erreur = ""
        self.a_ouvrir = None  # clé de la demande à ouvrir dès que sa section est connue
        d = QVBoxLayout(self)
        d.setContentsMargins(24, 20, 16, 12)
        d.setSpacing(10)

        self.vide = QWidget(objectName="transparent")
        v = QVBoxLayout(self.vide)
        v.addStretch(1)
        v.addWidget(Icone("marteau", 44, "discret"), 0, Qt.AlignmentFlag.AlignCenter)
        self.invite = etiquette("Choisis une demande dans la liste.", "discret", True)
        self.invite.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(self.invite)
        v.addStretch(1)
        d.addWidget(self.vide, 1)

        self.plein = QWidget(objectName="transparent")
        p = QVBoxLayout(self.plein)
        p.setContentsMargins(0, 0, 0, 0)
        p.setSpacing(10)
        self.puces = QHBoxLayout()
        self.puces.setSpacing(6)
        p.addLayout(self.puces)
        self.titre = etiquette("", "titre", True)
        self.titre.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        p.addWidget(self.titre)
        self.origine = etiquette("", "discret", True)
        p.addWidget(self.origine)
        boutons = QWidget(objectName="transparent")
        rang = Flot(8)
        boutons.setLayout(rang)
        self.voir_demande = Bouton("Voir la demande", "detacher", "Entrée", "plein")
        self.voir_demande.clicked.connect(self.ouvrir_demande)
        self.voir_cible = Bouton("Ouvrir la page", "article", genre="secondaire")
        self.voir_cible.clicked.connect(lambda: ouvrir(self._adresse_cible()))
        self.voir_historique = Bouton("Historique", "historique", genre="secondaire")
        self.voir_historique.clicked.connect(lambda: ouvrir(self._adresse_historique()))
        self.bouton_masquer = Bouton("Masquer", "ignorer", genre="secondaire")
        self.bouton_masquer.clicked.connect(self.masquer)
        for b in (self.voir_demande, self.voir_cible, self.voir_historique, self.bouton_masquer):
            rang.addWidget(b)
        p.addWidget(boutons)
        self.faits = QVBoxLayout()
        self.faits.setSpacing(6)
        p.addLayout(self.faits)
        self.texte = QTextBrowser()
        self.texte.setOpenLinks(False)
        self.texte.anchorClicked.connect(lambda u: ouvrir(u.toString()))
        p.addWidget(self.texte, 1)
        self.essayer = Bouton("Réessayer", "recharger", genre="secondaire")
        self.essayer.clicked.connect(self.reessayer)
        p.addWidget(self.essayer, 0, Qt.AlignmentFlag.AlignLeft)
        d.addWidget(self.plein, 1)
        self.montrer(None)

    def montrer(self, demande, contexte=None, erreur="", masquee=False):
        meme = demande and self.demande and demande.cle == self.demande.cle
        self.demande, self.contexte, self.erreur = demande, contexte, erreur
        self.vide.setVisible(demande is None)
        self.plein.setVisible(demande is not None)
        self.essayer.setVisible(bool(erreur))
        if demande is None or demande.cle != self.a_ouvrir:
            self.a_ouvrir = None
        if demande is None:
            return
        self.bouton_masquer.changer("Réafficher" if masquee else "Masquer",
                                    "oeil" if masquee else "ignorer")
        self.bouton_masquer.setToolTip(
            "Remettre cette demande dans les listes (M)" if masquee else
            "Ne plus voir cette demande dans Vigie (M). Elle reste sur Wikipédia, "
            "et l'onglet « Masquées » la garde.")
        compte = demande.genre.cible == COMPTE
        vider(self.puces)
        self.puces.addWidget(Puce(demande.genre.nom, "neutre", demande.genre.icone))
        self.puces.addWidget(Puce(NOMS_ETATS[demande.etat], TONS_ETATS[demande.etat]))
        self.puces.addStretch(1)
        self.titre.setText(demande.titre)
        self.origine.setText(self._origine(demande))
        self.voir_cible.changer("Ouvrir le compte" if compte else "Ouvrir la page",
                                "compte" if compte else "article")
        self.voir_historique.changer("Contributions" if compte else "Historique")
        for b in (self.voir_cible, self.voir_historique):
            b.setVisible(bool(demande.cible))
        vider(self.faits)
        for texte, ton in demande.faits:
            puce = Puce(texte, ton)
            puce.setToolTip(bulle(texte))
            self.faits.addWidget(puce, 0, Qt.AlignmentFlag.AlignLeft)
        position = self.texte.verticalScrollBar().value() if meme else 0
        self._ecrire()
        self.texte.verticalScrollBar().setValue(position)
        if self.a_ouvrir and (contexte or erreur):
            self.ouvrir_demande()

    def repeindre(self):
        """Après un changement de thème : les couleurs du texte sont écrites dans son HTML."""
        if self.demande:
            self._ecrire()

    @staticmethod
    def _origine(d):
        if not d.date:
            return f"Demandé par {d.auteur}" if d.auteur else "Demande sans signature"
        if d.date_reponse:
            return (f"Demandé par {d.auteur}, sans date · première réponse le {en_date(d.date)} "
                    f"(il y a {il_y_a(d.date)})")
        par = f"Demandé par {d.auteur}, " if d.auteur else "Demandé "
        reponses = (f" · {d.reponses} réponse{'s' if d.reponses > 1 else ''}"
                    if d.reponses else "")
        return f"{par}le {en_date(d.date)} (il y a {il_y_a(d.date)}){reponses}"

    def _ecrire(self):
        c, d, k = couleurs(), self.demande, self.contexte
        self.texte.document().setDefaultStyleSheet(
            f"a {{ color: {c['info']}; text-decoration: none; }}"
            f"h3 {{ font-size: 11.5pt; font-weight: 600; margin-top: 18px; margin-bottom: 4px; }}"
            f".discret {{ color: {c['discret']}; }} td {{ padding: 3px 12px 3px 0; }}")
        if self.erreur:
            corps = f"<p>{escape(self.erreur)}.</p>"
        elif k is None:
            corps = "<p class='discret'>Lecture de la demande…</p>"
        else:
            corps = k.html or "<p class='discret'>Aucun motif n'accompagne cette demande.</p>"
            compte = d.genre.cible == COMPTE
            if k.modifications:
                corps += ("<h3>Dernières contributions</h3>" if compte
                          else "<h3>Dernières modifications de la page</h3>")
                corps += self._table([
                    (date, qui, resume, f"{WIKI}w/index.php?diff={version}")
                    for date, qui, resume, version in k.modifications])
            if k.journal:
                corps += "<h3>Journal</h3>" + self._table([
                    (date, f"{action} par {qui}", motif, "") for date, action, qui, motif in k.journal])
        self.texte.setHtml(corps)

    @staticmethod
    def _table(lignes):
        rangs = []
        for date, qui, resume, lien in lignes:
            quand = en_date(date)
            if lien:
                quand = f'<a href="{escape(lien)}">{quand}</a>'
            rangs.append(f"<tr><td style='white-space: nowrap'>{quand}</td><td>{escape(qui)}</td>"
                         f"<td class='discret'>{escape(en_clair(resume))}</td></tr>")
        return f"<table cellspacing='0'>{''.join(rangs)}</table>"

    def ouvrir_demande(self):
        d = self.demande
        if d is None:
            return
        if self.contexte is None and not self.erreur:
            self.a_ouvrir = d.cle  # un double-clic devance la lecture qui donne la section
            return
        self.a_ouvrir = None
        ancre = self.contexte.ancre if self.contexte else ""
        if d.genre.cle == "deblocage":
            ouvrir(adresse(f"Discussion utilisateur:{d.cible}", ancre))
        elif d.sur_place:
            ouvrir(self._adresse_cible())
        else:
            ouvrir(adresse(d.genre.page, ancre))

    def _adresse_cible(self):
        d = self.demande
        if d.genre.cle == "deblocage":
            return adresse(f"Discussion utilisateur:{d.cible}")
        # Sans cela, une redirection à supprimer mènerait à sa cible.
        return adresse(d.page_cible, redirect="no") if d.genre.cible != COMPTE \
            else adresse(d.page_cible)

    def _adresse_historique(self):
        d = self.demande
        if d.genre.cible == COMPTE:
            return adresse(f"Spécial:Contributions/{d.cible}")
        return adresse(d.cible, action="history")
