import time

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenuBar

from vigie.demo import ClientDemo
from vigie.fenetre import Fenetre
from vigie.reglages import Reglages
from vigie.systeme import touche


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
    navigation = {"suivante", "relue", "onglet", "diff", "article", "historique", "recharger", "contributions",
                  "discussion", "bloquer", "proteger"}
    ouvrir(f, "Rivière Aubrette")
    assert actives(f) == navigation | {"revoquer", "avertir", "motiver"}
    assert f.menu_motifs.menuAction().isEnabled()
    ouvrir(f, "Utilisateur:Exemple-Nouveau/Brouillon")  # création : rien à rétablir
    assert actives(f) == navigation | {"supprimer"}
    assert not f.menu_motifs.menuAction().isEnabled()
    f.client.connecte = False
    f._actualiser_commandes()
    assert actives(f) == navigation - {"bloquer", "proteger"}


def test_noms_selon_les_droits(f):
    ouvrir(f, "Rivière Aubrette")
    assert f.icones["revoquer"].toolTip() == "Révoquer (R)"
    f.operateur.droits = {"edit"}
    f.operateur.groupes = frozenset()
    f._actualiser_commandes()
    assert f.icones["revoquer"].toolTip() == "Annuler (R)"
    assert f.icones["bloquer"].toolTip() == "Signaler (B)"
    assert f.icones["supprimer"].toolTip() == "Demander la suppression (S)"
    assert f.icones["proteger"].toolTip() == touche("Demander la protection (Maj+P)")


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
    assert barre.isVisible()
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
    assert len(f.menu_motifs.actions()) == 8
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


def test_marquer_comme_relue(f):
    ouvrir(f, "Rivière Aubrette")
    m = f.courante
    f._diff_visible_depuis -= 1
    f.icones["relue"].click()
    attendre(lambda: f.annonce.isVisible())
    assert "Essai" in f.annonce.texte.text() and "relue" in f.annonce.texte.text()
    assert m.relue and m.revid not in f.file.modifications and f.courante is not m
    f._precedente()
    assert f.courante is m
    assert "Relue" in [f.puces.itemAt(i).widget().texte for i in range(f.puces.count())]


def test_marquer_comme_lue_sans_le_droit(f):
    f.operateur.droits = {"edit"}
    ouvrir(f, "Rivière Aubrette")
    assert f.icones["relue"].toolTip() == "Marquer comme lue (K)"
    m = f.courante
    f.icones["relue"].click()
    assert m.relue and "dans Vigie" in f.annonce.texte.text() and not f._actions_encours


def test_noms_sous_les_icones(f):
    f.resize(2600, 860)
    attendre(lambda: all(b.empile for b in f.icones.values()))
    assert f.icones["bloquer"].libelle == "Bloquer"
    f.commandes["libelles"].trigger()
    assert not any(b.empile for b in f.icones.values()) and not Reglages.charger().libelles
    f.commandes["libelles"].trigger()
    f.resize(1050, 700)
    attendre(lambda: not f.icones["recharger"].empile)
    f._ajuster_libelles()
    dernier = f.bouton_console.geometry()
    assert dernier.right() <= f.barre_outils.width()


def test_noms_selon_le_compte_sans_modification(f):
    f.file.modifications.clear()
    f._quitter_puis(0)
    assert f.courante is None
    noms = {"bloquer": "Bloquer (B)", "supprimer": "Supprimer la page (S)", "revoquer": "Révoquer (R)"}
    assert {c: f.commandes[c].toolTip() for c in noms} == noms
    f.operateur.droits = {"edit"}
    f._actualiser_commandes()
    assert f.commandes["bloquer"].toolTip() == "Signaler (B)"
    assert f.commandes["supprimer"].toolTip() == "Demander la suppression (S)"
    assert f.icones["supprimer"].libelle == "Demander"
    assert f.commandes["revoquer"].toolTip() == "Annuler (R)"
    assert not any(f.commandes[c].isEnabled() for c in noms)
    f.operateur = None  # compte pas encore connu
    f._actualiser_commandes()
    assert f.commandes["bloquer"].toolTip() == "Bloquer (B)"


def test_appimage_ajoutee_au_menu(tmp_path, monkeypatch, f):
    def titres(fenetre):
        barre = fenetre._barre_menus()  # détruite avec ses menus si rien ne la garde
        return [a.text() for a in barre.actions()[0].menu().actions()]

    assert "Ajouter au menu des applications" not in titres(f)
    monkeypatch.setattr("vigie.maj.appimage", lambda: tmp_path / "Vigie.AppImage")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert "Ajouter au menu des applications" in titres(f)
    f._ajouter_au_menu()
    assert (tmp_path / "applications" / "vigie.desktop").is_file()
    assert "menu des applications" in f.annonce.texte.text()
