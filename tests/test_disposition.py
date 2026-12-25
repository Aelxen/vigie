"""Aide, en-tête de la fenêtre et colonne de droite."""

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QScrollArea
from test_onglets import attendre, f  # noqa: F401
from test_outils import compte

from vigie import fenetre as module


def test_aide_tient_a_l_ecran(f, monkeypatch):  # noqa: F811
    vues = []

    def montrer(boite):
        zone = boite.findChild(QScrollArea)
        vues.append((boite.height(), zone.widget().sizeHint(), zone.minimumWidth()))
        boite.deleteLater()

    monkeypatch.setattr(module.Fugace, "exec", montrer)
    f._aide()
    [(hauteur, contenu, largeur)] = vues
    assert hauteur <= 640 and hauteur < f.screen().availableGeometry().height()
    assert contenu.height() > hauteur and largeur >= contenu.width()


def test_double_clic_sur_l_en_tete(f, monkeypatch):  # noqa: F811
    bascules = []
    monkeypatch.setattr(f._poignee, "basculer", lambda: bascules.append(1))
    menus = f.barre_menus
    # Sur un petit écran, les menus remplissent la barre : on lui donne de la place.
    menus.resize(menus.sizeHint().width() + 300, menus.height())
    vide = QPoint(menus.width() - 4, menus.height() // 2)
    assert menus.actionAt(vide) is None
    QTest.mouseDClick(menus, Qt.MouseButton.LeftButton, pos=vide)
    assert len(bascules) == 1
    QTest.mouseDClick(menus.parentWidget(), Qt.MouseButton.LeftButton, pos=QPoint(2, 10))
    assert len(bascules) == 2
    QTest.mouseDClick(menus.parentWidget(), Qt.MouseButton.RightButton, pos=QPoint(2, 10))
    assert len(bascules) == 2


def test_basculer(f):  # noqa: F811
    f._poignee.basculer()
    attendre(f.isMaximized)
    f._poignee.basculer()
    attendre(lambda: not f.isMaximized())


def rang(f, bouton):  # noqa: F811
    return f.volet.grille.getItemPosition(f.volet.grille.indexOf(bouton))[:2]


def test_actions_rangees_sans_trou(f):  # noqa: F811
    compte(f, "~2026-90001-12")
    v = f.volet
    assert [rang(f, b) for b in v.actions] == [(0, 0), (0, 1), (1, 0), (1, 1), (2, 0), (2, 1)]
    assert v.constat.isHidden()  # le bouton « Révoquer » dit déjà tout
    f.dossier_affiche.serie.au_sommet = False
    f.dossier_affiche.serie.annulee = True
    f._afficher_fiche()
    assert v.revenir.isHidden() and not v.constat.isHidden()
    assert rang(f, v.message) == (0, 0) and rang(f, v.bloquer) == (0, 1)


def test_modification_trop_ancienne(f):  # noqa: F811
    compte(f, "~2026-90001-12")
    f.dossier_affiche = module.source.Dossier([], None, [], f.dossier_affiche.avertissements)
    f._afficher_fiche()
    assert "trop ancienne" in f.volet.action.text() and not f.volet.bloquer.isHidden()


@pytest.mark.parametrize("nom, empile", [("score", False), ("compte", True), ("versions", True)])
def test_nom_affiche_une_seule_fois(f, nom, empile):  # noqa: F811
    p = f.atelier.panneaux[nom]
    attendre(lambda: p.nom_affiche.isHidden() is empile)


def test_nom_revenu_quand_le_panneau_est_seul(f):  # noqa: F811
    p = f.atelier.panneaux
    attendre(lambda: p["compte"].nom_affiche.isHidden())
    p["versions"].close()
    p["contributions"].close()
    attendre(lambda: not p["compte"].nom_affiche.isHidden())


def test_aucun_bouton_ne_devient_une_fenetre(f):  # noqa: F811
    assert all(b.parentWidget() for b in f.volet.actions)
    compte(f, "~2026-90001-12")
    assert f.isActiveWindow()
