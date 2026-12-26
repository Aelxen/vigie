"""Configuration : réglages, seuils, raccourcis, export et import."""

import json
import os

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog
from test_onglets import attendre, f, prete  # noqa: F401

from vigie import echange, mots, raccourcis, seuils
from vigie.__main__ import regler_taille
from vigie.fenetre import Fenetre
from vigie.messages import Personnel
from vigie.outils import DialogueFiltres
from vigie.preferences import Configuration, Etat
from vigie.reglages import Reglages
from vigie.risque import Risque
from vigie.suivis import Suivis
from vigie.systeme import MACOS
from vigie.systeme import touche as nom_systeme


@pytest.fixture(autouse=True)
def origine():
    yield
    raccourcis.regler({})
    seuils.regler(seuils.Seuils())
    mots.regler([], mots.POINTS_ORIGINE)


def boite(f, page="general"):  # noqa: F811
    d = Configuration(f, Etat.lire(f.reglages, f.messages, f.file.suivis), page=page)
    d.show()
    return d


def configurer(f, monkeypatch, changer):  # noqa: F811
    def saisir(d):
        changer(d)
        d.accept()
        return d.result()

    monkeypatch.setattr(Configuration, "exec", saisir)
    f.commandes["configurer"].trigger()


def choisir(d, page, champ, valeur):
    liste = d.reglables[page].champs[champ]
    assert liste.findData(valeur) >= 0
    liste.setCurrentIndex(liste.findData(valeur))


def presser(d, cle, touche, modificateur=Qt.KeyboardModifier.NoModifier):
    b = d.reglables["raccourcis"].boutons[cle]
    b.click()
    QTest.keyClick(b, touche, modificateur)


def test_ouverte_puis_fermee_ne_change_rien(f):  # noqa: F811
    d = boite(f)
    assert d.lire() == d.depart
    for page in d.pages:
        d.ouvrir(page)
        assert d.pile.currentWidget() is d.pages[page]
        assert d.origine.isVisible() == (page in ("general", "apparence", "alertes", "mots", "raccourcis"))
    d.reject()  # sans question
    assert not d.isVisible()


def test_reglages_mis_en_service_et_gardes(f, monkeypatch):  # noqa: F811
    f._regler("score_min", 60)

    def changer(d):
        choisir(d, "apparence", "theme", "sombre")
        choisir(d, "apparence", "taille", 110)
        choisir(d, "alertes", "seuil_moyen", 20)
        choisir(d, "alertes", "seuil_eleve", 40)
        d.reglables["apparence"].champs["libelles"].setChecked(False)

    configurer(f, monkeypatch, changer)
    assert f.c["sombre"] and "prochaine ouverture" in f.annonce.texte.text()
    assert [Risque(s, (), ()).niveau for s in (19, 20, 40)] == ["faible", "moyen", "eleve"]
    lus = Reglages.charger()
    assert (lus.taille, lus.seuil_eleve, lus.libelles) == (110, 40, False)
    assert lus.score_min == 40  # le filtre suit le seuil qu'il désignait
    d = DialogueFiltres(f, f.reglages, f._regler)
    assert [d.score.itemData(i) for i in range(d.score.count())] == [0, 20, 40]


def test_seuils_incoherents_refuses(f):  # noqa: F811
    d = boite(f)
    choisir(d, "alertes", "seuil_moyen", 70)
    d.accept()
    assert d.isVisible() and d.page == "alertes"
    d.origine.click()
    assert d.lire() == d.depart


def test_alerte_de_protection_reglable(f, monkeypatch):  # noqa: F811
    f._suivante()
    prete(f)
    ancien = f.dossier_affiche
    configurer(f, monkeypatch, lambda d: choisir(d, "alertes", "alerte_jours", 0))
    assert seuils.actuels().jours == 0
    attendre(lambda: f.dossier_affiche and f.dossier_affiche is not ancien)


def test_touche_changee_partout(f, monkeypatch):  # noqa: F811
    configurer(f, monkeypatch, lambda d: presser(d, "B", Qt.Key.Key_X))
    assert f.reglages.raccourcis == {"B": "X"} == Reglages.charger().raccourcis
    assert f.icones["bloquer"].toolTip().endswith("(X)") and f.volet.bloquer.touche == "X"
    appels = []
    monkeypatch.setattr(f, "_bloquer", appels.append)
    f._suivante()
    prete(f)
    QTest.keyClick(f.vue, Qt.Key.Key_B)
    assert not appels
    QTest.keyClick(f.vue, Qt.Key.Key_X)
    assert appels == [f.courante]
    f.volet.bloquer.click()
    assert len(appels) == 2


def test_touche_deja_prise(f, monkeypatch):  # noqa: F811
    reponses = [False, True]
    monkeypatch.setattr("vigie.preferences.confirmer", lambda *a: reponses.pop(0))
    d = boite(f, "raccourcis")
    page = d.reglables["raccourcis"]
    presser(d, "B", Qt.Key.Key_R)
    assert page.touches["B"] == "B" and page.touches["R"] == "R"
    presser(d, "B", Qt.Key.Key_R)
    assert page.touches["B"] == "R" and page.touches["R"] == ""
    assert page.boutons["R"].text() == "Aucune"
    d.accept()
    assert d.etat.reglages["raccourcis"] == {"B": "R", "R": ""}


def test_touches_refusees_ou_retirees(f):  # noqa: F811
    d = boite(f, "raccourcis")
    page = d.reglables["raccourcis"]
    presser(d, "B", Qt.Key.Key_Tab)
    assert "rôle fixe" in page.usage.text()
    presser(d, "B", Qt.Key.Key_X, Qt.KeyboardModifier.AltModifier)
    assert page.touches == raccourcis.ORIGINE
    presser(d, "B", Qt.Key.Key_Escape)
    assert d.isVisible() and page.touches == raccourcis.ORIGINE
    presser(d, "I", Qt.Key.Key_Delete)
    assert page.lire() == {"raccourcis": {"I": ""}}
    presser(d, "I", Qt.Key.Key_K, Qt.KeyboardModifier.ShiftModifier)
    assert page.touches["I"] == "Shift+K"
    assert page.boutons["I"].text() == nom_systeme("Maj+K")
    d.origine.click()
    assert page.lire() == {"raccourcis": {}}


def test_choix_invalides_ecartes():
    t = raccourcis.completer({"B": "R", "E": "R", "I": "Tab", "Z": "Q", "P": 3, "C": ""})
    assert (t["B"], t["R"], t["E"], t["I"], t["P"], t["C"]) == ("R", "", "E", "I", "P", "")
    assert set(t) == set(raccourcis.ORIGINE)
    assert raccourcis.differences(raccourcis.completer({})) == {}
    if not MACOS:
        assert raccourcis.ecrire("Ctrl+Shift+Space") == "Ctrl+Maj+Espace"
        assert raccourcis.ecrire("Ctrl++") == "Ctrl++"


def test_action_sans_touche(f, monkeypatch):  # noqa: F811
    configurer(f, monkeypatch, lambda d: presser(d, "R", Qt.Key.Key_Delete))
    assert f.icones["revoquer"].toolTip() in ("Révoquer", "Annuler")
    assert f.volet.revenir.touche == ""


def test_exporter_puis_importer(f, tmp_path):  # noqa: F811
    mien = Personnel("avertissement", "Le mien", "", "Bonjour")
    f.messages = [mien]
    f.file.suivis = Suivis(["A"], ["B"])
    f.reglages.utilisateur = "Compte secret"
    d = boite(f)
    choisir(d, "alertes", "seuil_eleve", 80)
    fichier = tmp_path / "Vigie.json"
    d.exporter_vers(fichier)
    texte = fichier.read_text("utf-8")
    assert "secret" not in texte and set(json.loads(texte)) == {
        "vigie", "format", "reglages", "messages"}  # les suivis ne partent que si on les coche
    d.sauvegarde.cases["suivis"].setChecked(True)
    d.exporter_vers(fichier)

    f.messages, f.file.suivis = [], Suivis(["C"])
    d = boite(f)
    d.sauvegarde.cases["suivis"].setChecked(True)
    d.importer_de(fichier)
    assert f.reglages.seuil_eleve == 60  # rien avant « Enregistrer »
    d.importer_de(fichier)  # deux fois : aucun doublon
    d.accept()
    assert d.result() == QDialog.DialogCode.Accepted
    assert d.etat.messages == [mien] and d.etat.reglages["seuil_eleve"] == 80
    assert d.etat.suivis == Suivis(["A", "C"], ["B"])


@pytest.mark.parametrize("contenu", [
    "", "[]", "{}", "[" * 100_000, '{"vigie": "9", "format": 2}', '{"vigie": "1", "format": 1}',
    '{"vigie": "1", "format": 1, "reglages": []}'])
def test_fichier_etranger_refuse(tmp_path, contenu):
    (tmp_path / "x.json").write_text(contenu)
    with pytest.raises(echange.FichierInvalide):
        echange.lire(tmp_path / "x.json")


def test_valeurs_invalides_ecartees(tmp_path):
    (tmp_path / "x.json").write_text(json.dumps({
        "vigie": "1", "format": 1,
        "reglages": {"theme": "rose", "taille": 900, "seuil_moyen": 90, "apercu": 1,
                     "essai": False, "utilisateur": "X", "source": "y", "raccourcis": {"B": "Tab"}},
        "messages": [{"genre": "blocage"}, 3, {"genre": "x", "nom": "", "motif": "", "message": ""},
                     {"genre": "blocage", "nom": "N", "motif": "M", "message": ""}],
        "suivis": {"comptes": ["a_b", 3], "pages": "xy"}}))
    lu, ecartes = echange.lire(tmp_path / "x.json")
    assert lu["reglages"] == echange.origine()
    assert [m.nom for m in lu["messages"]] == ["N"] and ecartes == 3
    assert lu["suivis"] == Suivis(["A b"])


def test_reglages_invalides_au_demarrage(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    (tmp_path / "Vigie").mkdir()
    (tmp_path / "Vigie" / "reglages.json").write_text(json.dumps(
        {"seuil_moyen": 90, "taille": 7, "score_min": 90, "raccourcis": [], "theme": "clair"}))
    r = Reglages.charger()
    assert (r.seuil_moyen, r.taille, r.score_min, r.raccourcis, r.theme) == (35, 100, 0, {}, "clair")


def test_ouvrir_en_essai(f):  # noqa: F811
    for voulu in (True, False):
        g = Fenetre(f.client, Reglages(essai=False, ouvrir_en_essai=voulu), demo=True)
        assert g.reglages.essai is voulu
        g.close()


def test_taille_de_l_interface(monkeypatch):
    monkeypatch.setenv("QT_SCALE_FACTOR", "3")
    monkeypatch.delenv("VIGIE_TAILLE", raising=False)
    regler_taille(100)
    assert os.environ["QT_SCALE_FACTOR"] == "3"  # choisi hors de Vigie
    monkeypatch.setenv("VIGIE_TAILLE", "")
    regler_taille(125)
    assert os.environ["QT_SCALE_FACTOR"] == "1.25"
    regler_taille(100)  # après une relance, qui hérite de l'environnement
    assert "QT_SCALE_FACTOR" not in os.environ
