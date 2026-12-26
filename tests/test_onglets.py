import time

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from vigie import fenetre as module
from vigie import gestes, lecture
from vigie.actions import Bilan
from vigie.api import ErreurApi
from vigie.demo import ClientDemo
from vigie.reglages import Reglages
from vigie.systeme import MACOS


def attendre(condition, delai=8):
    fin = time.monotonic() + delai
    while not condition():
        assert time.monotonic() < fin, "délai dépassé"
        QTest.qWait(20)


@pytest.fixture
def f(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    monkeypatch.setenv("APPDATA", str(tmp_path))
    fenetre = module.Fenetre(ClientDemo(), Reglages(), demo=True)
    fenetre.show()
    fenetre.demarrer()
    attendre(lambda: len(fenetre.modele.lignes) == 5 and not fenetre.a_noter
             and not fenetre._scores_encours and fenetre.operateur)
    yield fenetre
    fenetre.close()


def pages(f):
    return [m.page for m in f.modele.lignes]


def prete(f):
    attendre(lambda: f.dossier_affiche)
    QTest.qWait(int(gestes.DELAI_LECTURE * 1000) + 50)


def test_garder_sort_de_la_liste_et_le_flux_continue(f):
    assert f.barre_onglets.isVisible() and f.barre_onglets.count() == 1
    f._suivante()
    a, b = f.modele.lignes[:2]
    QTest.keyClick(f, Qt.Key.Key_O)
    assert f.onglets == [a] and f.courante is b and a not in f.modele.lignes
    assert f.barre_onglets.isVisible() and f.barre_onglets.currentIndex() == 0
    f.barre_onglets.setCurrentIndex(1)
    assert f.courante is a and f.titre.text() == a.page
    assert f.bouton_suivante.text() == "Fermer"
    f.barre_onglets.setCurrentIndex(0)
    assert f.courante is b and f.bouton_suivante.text() == "Suivante"
    assert f.modele.lignes[f.vue.currentIndex().row()] is b


def test_clic_du_milieu_ne_change_pas_l_affichage(f):
    f._suivante()
    affichee, autre = f.courante, f.modele.lignes[2]
    point = f.vue.visualRect(f.modele.index(2)).center()
    QTest.mouseClick(f.vue.viewport(), Qt.MouseButton.MiddleButton, pos=point)
    assert f.onglets == [autre] and f.courante is affichee


def test_choisir_une_ligne_revient_au_flux(f):
    f._suivante()
    f._garder_onglet(f.courante)
    f.barre_onglets.setCurrentIndex(1)
    f.vue.setCurrentIndex(f.modele.index(1))
    assert f.onglet is None and f.barre_onglets.currentIndex() == 0
    assert f.courante is f.modele.lignes[1] and len(f.onglets) == 1


def test_une_action_porte_sur_l_onglet_affiche(f, monkeypatch):
    demandes = []

    def executer(client, demande, droits, essai):
        demandes.append(demande.modification.page)
        return Bilan("fait")

    monkeypatch.setattr(gestes, "executer", executer)
    f._suivante()
    a = f.courante
    f._garder_onglet(a)
    b = f.courante
    f.barre_onglets.setCurrentIndex(1)
    QTest.keyClick(f, Qt.Key.Key_R)  # diff pas encore lu : rien ne part
    assert not demandes and f.onglet is a
    prete(f)
    QTest.keyClick(f, Qt.Key.Key_R)
    attendre(lambda: demandes)
    assert demandes == [a.page]
    assert not f.onglets and f.courante is b and b.page in pages(f)


def test_echec_remet_dans_la_liste(f, monkeypatch):
    def echouer(*_):
        raise ErreurApi("refusé")

    monkeypatch.setattr(gestes, "executer", echouer)
    f._suivante()
    a = f.courante
    f._garder_onglet(a)
    f.barre_onglets.setCurrentIndex(1)
    prete(f)
    f._agir()
    attendre(lambda: a.page in pages(f))
    assert not f.onglets and not f.file.de_cote


def test_fermer_passe_au_suivant_puis_precedente_retablit(f):
    f._suivante()
    a, b, c = f.modele.lignes[:3]
    f._garder_onglet(b)
    f._garder_onglet(c)
    f.barre_onglets.setCurrentIndex(1)
    QTest.keyClick(f, Qt.Key.Key_W, Qt.KeyboardModifier.ControlModifier)
    assert f.onglet is c
    QTest.keyClick(f, Qt.Key.Key_Space)
    assert f.onglet is None and f.courante is a and f.barre_onglets.count() == 1
    QTest.keyClick(f, Qt.Key.Key_Backspace)
    assert f.courante is c and c in f.modele.lignes


def test_croix_et_ctrl_tab(f):
    f._suivante()
    a, b, c = f.modele.lignes[:3]
    f._garder_onglet(b)
    f._garder_onglet(c)
    modificateur = Qt.KeyboardModifier
    # Qt appelle Meta la touche Contrôle d'un Mac.
    QTest.keyClick(f, Qt.Key.Key_Tab,
                   modificateur.MetaModifier if MACOS else modificateur.ControlModifier)
    assert f.onglet is b
    barre = f.barre_onglets
    barre.tabButton(2, barre.ButtonPosition.RightSide).click()
    assert f.onglets == [b] and f.onglet is b
    f._ignorer()
    assert not f.onglets and b.auteur in f.file.ignores and f.courante is a


def test_onglet_suivi_par_la_relecture(f):
    f._suivante()
    a = f.courante
    f._garder_onglet(a)
    f.barre_onglets.setCurrentIndex(1)
    attendre(lambda: f.dossier_affiche)
    assert not f.avis.text()
    f._recevoir_relecture(([{"revid": a.revid, "tags": ["mw-reverted"]}], []))
    assert "déjà annulée" in f.avis.text()


def test_nombre_limite(f, monkeypatch):
    monkeypatch.setattr(lecture, "ONGLETS_MAX", 1)
    a, b = f.modele.lignes[:2]
    f._garder_onglet(a)
    f._garder_onglet(b)
    assert f.onglets == [a] and b in f.modele.lignes


def test_plus_ouvre_la_suivante(f):
    f._suivante()
    a, b, c = f.modele.lignes[:3]
    f.bouton_plus.click()
    assert f.onglets == [b] and f.courante is b and f.barre_onglets.currentIndex() == 1
    QTest.keyClick(f, Qt.Key.Key_T, Qt.KeyboardModifier.ControlModifier)
    assert f.onglets == [b, c] and f.courante is c
    f.barre_onglets.setCurrentIndex(0)
    assert f.courante is a and a in f.modele.lignes


def test_plus_sans_rien_d_affiche_puis_liste_epuisee(f, monkeypatch):
    f._montrer(None)
    premiere, *reste = f.modele.lignes
    f.bouton_plus.click()
    assert f.courante is premiere
    for _ in reste:
        f.bouton_plus.click()
    assert len(f.onglets) == 5 and not f.modele.lignes
    f.bouton_plus.click()
    assert len(f.onglets) == 5 and "Rien d'autre" in f.annonce.texte.text()


def test_plus_au_nombre_limite(f, monkeypatch):
    monkeypatch.setattr(lecture, "ONGLETS_MAX", 1)
    f._suivante()
    f.bouton_plus.click()
    affichee = f.courante
    f.bouton_plus.click()
    assert len(f.onglets) == 1 and f.courante is affichee
