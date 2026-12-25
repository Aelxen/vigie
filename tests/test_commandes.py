import time

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenuBar

from vigie.demo import ClientDemo
from vigie.fenetre import Fenetre
from vigie.reglages import Reglages


def attendre(condition, delai=8):
    fin = time.monotonic() + delai
    while not condition():
        assert time.monotonic() < fin, "délai dépassé"
        QTest.qWait(20)


@pytest.fixture
def f(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    monkeypatch.setenv("APPDATA", str(tmp_path))
    fenetre = Fenetre(ClientDemo(), Reglages(articles_seuls=False), demo=True)
    fenetre.show()
    fenetre.demarrer()
    attendre(lambda: len(fenetre.modele.lignes) == 8 and not fenetre.a_noter
             and not fenetre._scores_encours and fenetre.operateur)
    yield fenetre
    fenetre.close()


def ouvrir(f, page):
    f._montrer(next(m for m in f.modele.lignes if m.page == page))
    attendre(lambda: f.dossier_affiche)


def actives(f):
    return {cle for cle, b in f.icones.items() if b.isEnabled()}


def test_icones_grisees_selon_la_situation(f):
    assert actives(f) == {"suivante", "recharger"}
    navigation = {"suivante", "onglet", "diff", "article", "historique", "recharger", "contributions",
                  "discussion", "ignorer", "bloquer"}
    ouvrir(f, "Rivière Aubrette")
    assert actives(f) == navigation | {"revoquer", "avertir", "motiver"}
    assert f.menu_motifs.menuAction().isEnabled()
    ouvrir(f, "Utilisateur:Exemple-Nouveau/Brouillon")  # création : rien à rétablir
    assert actives(f) == navigation | {"supprimer"}
    assert not f.menu_motifs.menuAction().isEnabled()
    f.client.connecte = False
    f._actualiser_commandes()
    assert actives(f) == navigation - {"bloquer"}


def test_noms_selon_les_droits(f):
    ouvrir(f, "Rivière Aubrette")
    assert f.icones["revoquer"].toolTip() == "Révoquer (R)"
    f.operateur.droits = {"edit"}
    f.operateur.groupes = frozenset()
    f._actualiser_commandes()
    assert f.icones["revoquer"].toolTip() == "Annuler (R)"
    assert f.icones["bloquer"].toolTip() == "Signaler (B)"
    assert f.icones["supprimer"].toolTip() == "Demander la suppression (S)"


def test_une_icone_agit(f):
    f.icones["suivante"].click()
    assert f.courante
    premiere = f.courante
    f.icones["suivante"].click()
    assert f.courante is not premiere and f.icones["precedente"].isEnabled()
    f.icones["precedente"].click()
    assert f.courante is premiere


def test_menus_complets_et_a_jour(f):
    barre = f.findChild(QMenuBar)
    menus = {a.text().replace("&", ""): a.menu() for a in barre.actions()}
    assert list(menus) == ["Vigie", "File", "Modification", "Page", "Contributeur",
                           "Affichage", "Aide"]
    menus["Affichage"].aboutToShow.emit()
    assert f.commandes["console"].isChecked()
    f.commandes["console"].trigger()
    menus["Affichage"].aboutToShow.emit()
    assert not f.commandes["console"].isChecked() and not f.console.panneau.isVisible()
    f.commandes["pause"].trigger()
    assert f.pause
    ouvrir(f, "Rivière Aubrette")
    for _ in range(2):  # reconstruit, pas accumulé
        f.menu_motifs.aboutToShow.emit()
    assert len(f.menu_motifs.actions()) == 6
    filtres = next(a.menu() for a in menus["File"].actions() if a.text() == "Filtres")
    filtres.aboutToShow.emit()
    next(a for a in filtres.actions() if a.text() == "Nouvelles pages").trigger()
    assert f.reglages.creations_seules and len(f.modele.lignes) == 1


def test_motif_depuis_l_icone(f):
    ouvrir(f, "Rivière Aubrette")
    vus = []

    def lire():
        menu = QApplication.activePopupWidget()
        vus.append([a.text() for a in menu.actions()])
        menu.close()

    QTimer.singleShot(100, lire)
    f.icones["motiver"].click()
    assert "Ajout sans source" in vus[0][1]
