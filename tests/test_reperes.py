"""Repères toujours visibles : bandeau du mode Essai et touches épinglées."""

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton
from test_onglets import f, prete  # noqa: F401

from vigie import assistance, raccourcis
from vigie.composants import Bouton
from vigie.reglages import Reglages


def test_bandeau_tant_que_rien_n_est_publie(f):  # noqa: F811
    assert not f.bandeau_essai.isVisible()  # la démonstration ne publie jamais
    f.demo = False
    f._accorder_essai()
    assert f.bandeau_essai.isVisible() and f.segments_essai.isVisible()
    f.bandeau_essai.findChild(Bouton).click()
    assert not f.reglages.essai and not f.bandeau_essai.isVisible()
    assert not f.segments_essai._boutons[True].isChecked()
    f._choisir_essai(True)
    assert f.bandeau_essai.isVisible()
    f.operateur = None  # déconnexion
    f._accorder_essai()
    assert not f.bandeau_essai.isVisible() and not f.segments_essai.isVisible()
    f.demo = True


def epinglees(f):  # noqa: F811
    zone = f.touches_epinglees
    return [zone.itemAt(i).widget() for i in range(zone.count())]


def test_touche_epinglee_depuis_l_aide(f, monkeypatch):  # noqa: F811
    assert raccourcis.COURTS.keys() == raccourcis.EFFETS.keys()
    assert not f.barre_touches.isVisible()

    def cliquer(boite):
        for b in boite.findChildren(QAbstractButton):
            if b.accessibleName().startswith(raccourcis.EFFETS["B"]) or \
                    b.accessibleName().startswith(raccourcis.EFFETS["Espace"]):
                b.click()
        boite.deleteLater()

    monkeypatch.setattr(assistance.Fugace, "exec", cliquer)
    f._aide()
    assert f.barre_touches.isVisible() and Reglages.charger().epinglees == ["Espace", "B"]
    assert [(b.text(), b.touche) for b in epinglees(f)] == [("Suivante", "Espace"), ("Bloquer", "B")]
    f.reglages.raccourcis = {"B": "X"}
    f._regler_touches()
    assert epinglees(f)[1].touche == "X"
    QTest.mouseClick(epinglees(f)[0], Qt.MouseButton.LeftButton)
    prete(f)
    assert f.courante
    f.reglages.raccourcis = {}
    f._regler_touches()
    f._aide()  # un second clic les retire
    assert not f.barre_touches.isVisible() and not Reglages.charger().epinglees


def test_epingles_inconnues_ecartees():
    r = Reglages(epinglees=["R", "inconnue", 4, "Espace"])
    r.verifier()
    assert r.epinglees == ["Espace", "R"]
