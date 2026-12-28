"""Journal des versions dans l'application."""

import pytest
from test_onglets import f  # noqa: F401

from vigie import VERSION, nouveautes
from vigie import assistance

JOURNAL = "# Journal\n\nTexte.\n\n## 1.10.0\n\n- **Dix**\n\n## 1.9.1\n\n- Neuf un\n\n## 1.9.0\n- Neuf\n"


@pytest.fixture
def journal(tmp_path, monkeypatch):
    fichier = tmp_path / "CHANGELOG.md"
    fichier.write_text(JOURNAL, "utf-8")
    monkeypatch.setattr(nouveautes, "FICHIER", fichier)
    monkeypatch.setattr(nouveautes, "VERSION", "1.10.0")
    monkeypatch.setattr(nouveautes, "plus_recente", lambda v, que="1.10.0": (
        tuple(map(int, v.split("."))) > tuple(map(int, que.split(".")))))
    return fichier


def test_le_vrai_journal_decrit_cette_version():
    assert dict(nouveautes.versions())[VERSION]  # une version en préparation peut la précéder


def test_versions_installees_depuis(journal):
    assert nouveautes.versions()[0] == ("1.10.0", "- **Dix**")
    assert [n for n, _ in nouveautes.depuis("1.9.0")] == ["1.10.0", "1.9.1"]
    assert [n for n, _ in nouveautes.depuis("")] == ["1.10.0"]
    assert nouveautes.depuis("1.10.0") == [] == nouveautes.depuis("2.0.0")
    journal.unlink()
    assert nouveautes.versions() == []


@pytest.fixture
def montrees(monkeypatch):
    vues = []
    monkeypatch.setattr(assistance.DialogueNouveautes, "exec",
                        lambda d: (vues.append(d.texte.toPlainText()), d.deleteLater()))
    return vues


@pytest.mark.parametrize("vue, disposition, attendu", [
    ("1.0.0", "", True), ("", "x", True), ("abc", "", True),  # réglage abîmé
    ("", "", False), (VERSION, "x", False), ("99.0", "x", False)])
def test_montrees_une_fois_apres_une_mise_a_jour(f, montrees, vue, disposition, attendu):  # noqa: F811
    f.reglages.version_vue, f.reglages.disposition = vue, disposition
    f.annoncer_nouveautes()
    f.annoncer_nouveautes()
    assert len(montrees) == attendu and f.reglages.version_vue == VERSION


def test_menu(f, montrees):  # noqa: F811
    f.commandes["nouveautes"].trigger()
    assert "1.0.0" in montrees[0] and VERSION in montrees[0]


def test_journal_de_github(f, monkeypatch, montrees):  # noqa: F811
    lu = f"## 99.0\n\n- Prévue\n\n## {VERSION}\n\n- Corrigée ![x](file:///x.png)\n"
    monkeypatch.setattr(nouveautes.maj, "lire_journal", lambda: lu)

    class Direct:
        def lancer(self, fonction, suite, *_, **__):
            suite(fonction())

    d = nouveautes.DialogueNouveautes(f, nouveautes.sorties, executeur=Direct())
    texte = d.texte.toPlainText()
    assert "Corrigée" in texte and "Prévue" not in texte
    assert d.texte.loadResource(2, None) is None
    d._actualiser([])  # journal illisible : rien ne change
    assert d.texte.toPlainText() == texte
