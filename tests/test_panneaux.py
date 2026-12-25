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


def test_menu_remontre_un_panneau_masque(f):  # noqa: F811
    p = f.atelier.panneaux["versions"]
    p.close()
    menu = QMenu()
    f._remplir_panneaux(menu)
    a = next(a for a in menu.actions() if a.text() == "Versions")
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


def test_panneaux_cote_a_cote_sans_chevauchement(f):  # noqa: F811
    p = f.atelier.panneaux
    f.resize(1050, 700)
    f.atelier.addDockWidget(Zone.BottomDockWidgetArea, p["contributions"])
    f.atelier.splitDockWidget(p["console"], p["contributions"], Qt.Orientation.Horizontal)
    attendre(lambda: p["console"].geometry().right() < p["contributions"].x())
    assert p["contributions"].geometry().right() < p["score"].x()


def test_fenetre_elargie_si_les_panneaux_le_demandent(f, monkeypatch):  # noqa: F811
    class Ecran:
        def availableGeometry(self):
            return QRect(0, 0, 1920, 1080)

    monkeypatch.setattr(f, "screen", Ecran)
    p = f.atelier.panneaux
    f.resize(1050, 700)
    for nom in ("contributions", "versions"):
        f.atelier.addDockWidget(Zone.BottomDockWidgetArea, p[nom])
        f.atelier.splitDockWidget(p["console"], p[nom], Qt.Orientation.Horizontal)
    attendre(lambda: f.width() >= f.minimumWidth() > 1050)


def test_barre_de_la_console_se_replie(f):  # noqa: F811
    _, filtres, copier, effacer = f.console.entete
    f.resize(1400, 860)
    attendre(lambda: effacer.isVisible())
    f.resize(1050, 700)
    attendre(lambda: not effacer.isVisible())
    f.resize(1400, 860)
    attendre(lambda: filtres.isVisible() and copier.isVisible() and effacer.isVisible())
