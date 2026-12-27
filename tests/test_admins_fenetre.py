import os
from html import escape

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from vigie.admins import detail
from vigie.api import ErreurApi
from vigie.admins.demandes import A_TRAITER, PAR_CLE, decouper
from vigie.admins.liste import ModeleListe
from vigie.composants import bulle
from vigie.admins.fenetre import CLOSES, MASQUEES, TOUTES, FenetreAdmins
from vigie.reglages import Reglages
from vigie.admins.source import Contexte

TEXTE = "".join(
    f"== [[P{i}]] ==\n{{{{DRP début|statut={s}|date=}}}}\n[[Utilisateur:U{i}|U]] "
    f"{10 + i} décembre 2026 à 12:00 (CET)\n" for i, s in enumerate(["", "attente", "oui", ""]))


class Client:
    utilisateur, connecte = "Test", True


class Direct:
    """Exécute aussitôt ce que l'exécuteur lancerait en arrière-plan."""

    def lancer(self, fonction, suite, echec=None, priorite=0):
        try:
            resultat = fonction()
        except ErreurApi as e:
            echec(e)
        else:
            suite(resultat)

    def arreter(self):
        pass


@pytest.fixture
def fenetre(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    monkeypatch.setattr("vigie.admins.fenetre.charger",
                        lambda _: (decouper(PAR_CLE["restauration"], TEXTE), []))
    monkeypatch.setattr("vigie.admins.fenetre.contexte",
                        lambda _, d: Contexte(f"<p>motif de {d.titre}</p>", "Ancre"))
    f = FenetreAdmins(Client(), Reglages(theme="clair"))
    f.executeur = Direct()
    f.actualiser()
    yield f
    f.close()


def titres(f):
    return [d.titre for d in f.modele.demandes]


def test_vues_tri_et_recherche(fenetre):
    assert fenetre.etat.text() == "Actualisé à l'instant"
    assert titres(fenetre) == ["P0", "P3"]
    fenetre._changer_tri()
    assert titres(fenetre) == ["P3", "P0"]
    fenetre._choisir_vue(CLOSES)
    assert titres(fenetre) == ["P2"]
    fenetre._choisir_vue(TOUTES)
    assert fenetre.lignes[None].nombre == fenetre.lignes["restauration"].nombre == 4
    fenetre.recherche.setText("u1")
    assert titres(fenetre) == ["P1"]
    fenetre._choisir_genre("purge")
    assert titres(fenetre) == [] and not fenetre.vide.isHidden()


def test_detail_et_actualisation(fenetre, monkeypatch):
    fenetre.liste.setCurrentIndex(fenetre.modele.index(1))
    assert fenetre.detail.titre.text() == "P3"
    assert "motif de P3" in fenetre.detail.texte.toPlainText()
    ouverts = []
    monkeypatch.setattr(detail, "ouvrir", ouverts.append)
    fenetre.detail.ouvrir_demande()
    assert ouverts == [
        "https://fr.wikipedia.org/wiki/Wikip%C3%A9dia:Demande_de_restauration_de_page#Ancre"]
    # La demande est close ailleurs : elle quitte la vue mais reste affichée.
    neuf = TEXTE[::-1].replace("=tutats"[::-1][::-1], "iuo=tutats", 1)[::-1]
    monkeypatch.setattr("vigie.admins.fenetre.charger",
                        lambda _: (decouper(PAR_CLE["restauration"], neuf), []))
    fenetre.actualiser()
    assert fenetre.vue == A_TRAITER and titres(fenetre) == ["P0"]
    assert fenetre.detail.demande.close


def test_panne(fenetre, monkeypatch):
    def panne(*_):
        raise ErreurApi("Connexion impossible à Wikimedia")
    monkeypatch.setattr("vigie.admins.fenetre.charger", panne)
    monkeypatch.setattr("vigie.admins.fenetre.contexte", panne)
    fenetre.actualiser()
    assert "impossible" in fenetre.etat.text() and titres(fenetre) == ["P0", "P3"]
    fenetre.liste.setCurrentIndex(fenetre.modele.index(0))
    assert "impossible" in fenetre.detail.texte.toPlainText()
    assert not fenetre.detail.essayer.isHidden()


def test_seules_les_pages_web_s_ouvrent(monkeypatch):
    ouverts = []
    monkeypatch.setattr(detail.QDesktopServices, "openUrl", ouverts.append)
    for lien in ("file:///C:/x.exe", "javascript:x", "https://fr.wikipedia.org/"):
        detail.ouvrir(lien)
    assert len(ouverts) == 1


def test_changer_de_mode_ferme_la_fenetre(fenetre):
    fenetre.show()
    fenetre.compte.click()
    assert fenetre.reconnecter and not fenetre.isVisible()


def test_un_double_clic_attend_la_section(fenetre, monkeypatch):
    ouverts, retenus = [], []
    monkeypatch.setattr(detail, "ouvrir", ouverts.append)
    monkeypatch.setattr(fenetre.executeur, "lancer", lambda *a, **_: retenus.append(a), raising=False)
    fenetre.liste.setCurrentIndex(fenetre.modele.index(0))
    fenetre.detail.ouvrir_demande()
    assert ouverts == []  # la section n'est pas encore connue
    fonction, suite, echec = retenus.pop()
    suite(fonction())
    assert len(ouverts) == 1 and ouverts[0].endswith("#Ancre")
    # Changer de demande entre-temps annule l'ouverture.
    fenetre.liste.setCurrentIndex(fenetre.modele.index(1))
    fenetre.detail.ouvrir_demande()
    fenetre.liste.setCurrentIndex(fenetre.modele.index(0))
    fonction, suite, echec = retenus.pop()
    suite(fonction())
    assert len(ouverts) == 1
    # En cas de panne, la page s'ouvre quand même.
    fenetre.contextes.clear()
    fenetre._montrer()
    fenetre.detail.ouvrir_demande()
    retenus.pop()[2](ErreurApi("panne"))
    assert len(ouverts) == 2 and "#" not in ouverts[1]


def test_masquer(fenetre):
    fenetre.liste.setCurrentIndex(fenetre.modele.index(0))
    fenetre.detail.bouton_masquer.click()
    assert titres(fenetre) == ["P3"] and fenetre.detail.demande.titre == "P3"
    assert fenetre.lignes[None].nombre == 1
    fenetre._choisir_vue(TOUTES)
    assert "P0" not in titres(fenetre)
    fenetre.actualiser()
    assert len(Reglages.charger().demandes_masquees) == 1  # retenue d'une ouverture à l'autre
    fenetre._choisir_vue(MASQUEES)
    assert titres(fenetre) == ["P0"]
    fenetre.liste.setCurrentIndex(fenetre.modele.index(0))
    assert fenetre.detail.bouton_masquer.text() == "Réafficher"
    fenetre._basculer_masque()
    assert titres(fenetre) == [] and fenetre.detail.demande is None
    fenetre._choisir_vue(A_TRAITER)
    assert titres(fenetre) == ["P0", "P3"]


def test_une_demande_masquee_disparue_est_oubliee(fenetre, monkeypatch):
    fenetre.reglages.demandes_masquees = ["restauration||0|Ancienne"]
    monkeypatch.setattr("vigie.admins.fenetre.charger", lambda _: (list(fenetre.demandes), ["Fusion"]))
    fenetre.actualiser()
    assert fenetre.reglages.demandes_masquees  # une page manque : on ne conclut rien
    monkeypatch.setattr("vigie.admins.fenetre.charger", lambda _: (list(fenetre.demandes), []))
    fenetre.actualiser()
    assert fenetre.reglages.demandes_masquees == []


def test_infobulle_sans_html():
    """Un titre écrit par n'importe qui ne doit pas faire chercher une image à Qt."""
    piege = '&lt; <img src="file://hote.invalid/a.png"'
    d, = decouper(PAR_CLE["suppression"], f"== {piege} ==\nBonjour\n")
    assert d.titre == piege
    modele = ModeleListe()
    modele.remplir([d])
    texte = modele.data(modele.index(0), Qt.ItemDataRole.ToolTipRole)
    assert "<img" not in texte and escape(piege) in texte
    assert bulle("Page\nmotif <b>") == "Page\nmotif <b>"  # déjà lu comme du texte
