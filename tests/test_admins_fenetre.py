import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from vigie.admins import detail
from vigie.api import ErreurApi
from vigie.admins.demandes import A_TRAITER, PAR_CLE, decouper
from vigie.admins.fenetre import CLOSES, TOUTES, FenetreAdmins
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
    assert fenetre.changer_mode and not fenetre.isVisible()
