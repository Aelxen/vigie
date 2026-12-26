import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtWidgets import QMenu

from vigie.demo import ClientDemo
from vigie.fenetre import Fenetre
from vigie.reglages import Reglages

from test_fenetre import app, attendre, f  # noqa: F401

Zone = Qt.DockWidgetArea


def places(fenetre):
    return {nom: (p.isHidden(), p.isFloating(), fenetre.atelier.dockWidgetArea(p))
            for nom, p in fenetre.atelier.panneaux.items()}


def test_disposition_gardee_puis_remise_a_l_origine(f):  # noqa: F811
    f.atelier.origine()
    p, depart = f.atelier.panneaux, places(f)
    f.atelier.addDockWidget(Zone.LeftDockWidgetArea, p["score"])
    p["compte"].setFloating(True)
    p["versions"].close()
    voulu = places(f)
    assert voulu != depart
    f.close()
    g = Fenetre(ClientDemo(), Reglages.charger(), demo=True)
    g.show()
    assert places(g) == voulu
    g.atelier.origine()
    assert places(g) == depart
    g.close()


def test_disposition_abimee_ignoree(app, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setenv("APPDATA", str(tmp_path))
    g = Fenetre(ClientDemo(), Reglages(disposition="n\u00b0importe quoi", fenetre="zz"), demo=True)
    g.show()
    assert places(g)["score"] == (False, False, Zone.RightDockWidgetArea)
    g.close()


def test_agir_ferme_au_depart(app, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setenv("APPDATA", str(tmp_path))
    g = Fenetre(ClientDemo(), Reglages(), demo=True)
    g.show()
    assert places(g)["retour"][0] and not places(g)["compte"][0]
    g.close()


def test_menu_remontre_un_panneau_masque(f):  # noqa: F811
    p = f.atelier.panneaux["versions"]
    p.close()
    menu = QMenu()
    f._remplir_panneaux(menu)
    a = next(a for a in menu.actions() if a.text() == "Historique")
    assert not a.isChecked()
    a.trigger()
    assert not p.isHidden()


def test_croix_de_la_console_suivie_par_le_bouton(f):  # noqa: F811
    f.atelier.panneaux["console"].close()
    assert not f.bouton_console.isChecked()
    f._basculer_console()
    assert f.bouton_console.isChecked()


def test_menu_des_motifs_sans_le_panneau_agir(f):  # noqa: F811
    class Menu:
        def exec(self, point):
            self.point = point

    f._montrer(next(m for m in f.modele.lignes if "90001" in m.auteur))
    attendre(lambda: f.volet.motiver.isVisible())
    menu = Menu()
    f._derouler(menu, f.volet.motiver)
    assert menu.point.y() > f.volet.motiver.mapToGlobal(f.volet.motiver.rect().center()).y()
    f.atelier.panneaux["retour"].close()
    f._derouler(menu, f.volet.motiver)
    assert f.texte.rect().contains(f.texte.mapFromGlobal(menu.point))


@pytest.fixture
def grand_ecran(f, monkeypatch):  # noqa: F811
    """La largeur utile ne dépend ni de l'écran ni des polices de la machine."""
    class Ecran:
        def availableGeometry(self):
            return QRect(0, 0, 4000, 2000)

    monkeypatch.setattr(f, "screen", Ecran)
    return f


def test_panneaux_cote_a_cote_sans_chevauchement(grand_ecran):
    f = grand_ecran  # noqa: F811
    p = f.atelier.panneaux
    f.resize(1050, 700)
    for nom in ("versions", "contributions"):
        f.atelier.addDockWidget(Zone.BottomDockWidgetArea, p[nom])
        f.atelier.splitDockWidget(p["console"], p[nom], Qt.Orientation.Horizontal)
    attendre(lambda: f.width() >= f.minimumWidth() > 1050)
    rang = [p[nom] for nom in ("liste", "console", "contributions", "versions", "score")]
    attendre(lambda: all(a.geometry().right() < b.x() for a, b in zip(rang, rang[1:])))


def test_barre_de_la_console_se_replie(grand_ecran):
    f = grand_ecran  # noqa: F811
    effacer = f.console.entete[-1]
    f.resize(2600, 860)
    attendre(lambda: all(w.isVisible() for w in f.console.entete))
    f.resize(1050, 700)
    attendre(lambda: not effacer.isVisible())
    f.resize(2600, 860)
    attendre(lambda: all(w.isVisible() for w in f.console.entete))
