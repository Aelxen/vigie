import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from vigie import journal
from vigie.api import ErreurApi, LimiteAtteinte
from vigie.demo import ClientDemo
from vigie.fenetre import Fenetre
from vigie.reglages import Reglages


@pytest.fixture(autouse=True)
def vide():
    journal.effacer()


@pytest.fixture
def f(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setenv("APPDATA", str(tmp_path))
    fenetre = Fenetre(ClientDemo(), Reglages(), demo=True)
    fenetre.show()
    app.processEvents()
    journal.effacer()
    fenetre.console.redessiner()
    yield fenetre
    fenetre.close()


def test_repetition_regroupee():
    journal.noter("A", "x")
    journal.noter("A", "x")
    journal.noter("A", "y")
    assert [(e.texte, e.fois) for e in journal.depuis()] == [("x", 2), ("y", 1)]


def test_issue_des_requetes():
    with journal.requete("W", "lecture"):
        pass
    for erreur in (ErreurApi("refusé"), LimiteAtteinte("ralentir", 5)):
        with pytest.raises(ErreurApi), journal.requete("W", "lecture"):
            raise erreur
    assert [(e.texte, e.ton) for e in journal.depuis()] == [
        ("lecture", "discret"), ("lecture : refusé", "eleve"), ("lecture : ralentir", "moyen")]
    assert all(e.requete and e.duree is not None for e in journal.depuis())


def test_descriptions_sans_secret():
    secrets = dict(password="SECRET", lgpassword="SECRET", lgtoken="SECRET", token="SECRET",
                   logintoken="SECRET", OATHToken="SECRET", text="SECRET")
    for action in ("login", "clientlogin", "edit", "rollback", "delete", "block", "inconnue"):
        texte = journal.decrire({"action": action, "title": "Page", **secrets})
        assert texte and "SECRET" not in texte
    assert journal.decrire({"action": "query", "list": "users", "ususers": "A|B"}) \
        == "lecture de 2 comptes"


def test_console_suit_filtre_et_copie(f):
    c = f.console
    journal.noter("Flux", "<b>Page</b> & co")
    with journal.requete("Wikipédia", "lecture"):
        pass
    c.suivre()
    with journal.requete("Wikipédia", "lecture"):
        pass
    c.suivre()
    lignes = c.texte.toPlainText().split("\n")
    assert len(lignes) == 2 and "<b>Page</b> & co" in lignes[0] and lignes[1].endswith("×2")
    journal.noter("Journal", "panne", "eleve")
    c.filtrer("evenements")
    assert "lecture" not in c.texte.toPlainText() and "panne" in c.texte.toPlainText()
    c.filtrer("alertes")
    assert c.texte.toPlainText().count("\n") == 0
    c.copier()
    assert "panne" in QApplication.clipboard().text()
    c.effacer()
    assert not c.texte.toPlainText()


def test_une_seule_ligne_repetee(f):
    journal.noter("A", "x")
    f.console.suivre()
    journal.noter("A", "x")
    f.console.suivre()
    assert f.console.texte.toPlainText().endswith("×2")
    assert "\n" not in f.console.texte.toPlainText()


def test_touche_c_masque_et_retient(f):
    f.console.texte.setFocus()  # les raccourcis marchent aussi depuis la console
    QTest.keyClick(f.console.texte, Qt.Key.Key_C)
    assert not f.console.panneau.isVisible() and not Reglages.charger().console
    journal.noter("A", "pendant l'absence")
    QTest.keyClick(f, Qt.Key.Key_C)
    assert f.console.panneau.isVisible() and "absence" in f.console.texte.toPlainText()
