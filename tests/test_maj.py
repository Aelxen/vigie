"""Mises à jour, avec de vrais dépôts git sur la machine locale."""

import subprocess

import pytest

from vigie import coffre, maj
from vigie.api import ErreurApi


def git(dossier, *arguments):
    subprocess.run(["git", "-C", dossier, "-c", "user.name=X", "-c", "user.email=x@example.org",
                    "-c", "commit.gpgsign=false", *arguments], check=True, capture_output=True)


def publier(depot, version):
    (depot / "vigie").mkdir(exist_ok=True)
    (depot / "vigie" / "__init__.py").write_text(f'VERSION = "{version}"\n')
    git(depot, "add", "-A")
    git(depot, "commit", "-m", version)


@pytest.fixture
def copie(tmp_path, monkeypatch):
    depot, copie = tmp_path / "depot", tmp_path / "ma copie"
    depot.mkdir()
    git(depot, "init", "-b", "main")
    publier(depot, "1.0")
    subprocess.run(["git", "clone", "-q", depot, copie], check=True)
    monkeypatch.setattr(maj, "RACINE", copie)
    publier(depot, "1.1")
    return copie


def test_installation(copie):
    assert maj.installable()
    maj.installer("1.1")
    assert "1.1" in (copie / "vigie" / "__init__.py").read_text()
    with pytest.raises(ErreurApi, match="1.2"):
        maj.installer("1.2")


def test_changements_locaux_preserves(copie):
    fichier = copie / "vigie" / "__init__.py"
    fichier.write_text('VERSION = "1.0"  # à moi\n')
    with pytest.raises(ErreurApi, match="refusé"):
        maj.installer("1.1")
    assert "à moi" in fichier.read_text()


def test_comparaison_des_versions():
    assert maj.plus_recente("0.10.0", "0.9.3") and not maj.plus_recente("0.7.0", "0.7.0")
    with pytest.raises(ErreurApi):
        maj._lire_version("<html>")


def test_ancienne_session_oubliee(monkeypatch):
    garde = {"Exemple#0": '[["jeton","x"]]'}
    monkeypatch.setattr(coffre, "_agir", lambda nom, cle, *_: (
        garde.get(cle) if nom == "get_password" else garde.pop(cle), True))
    assert coffre.lire("Exemple") is None and not garde
