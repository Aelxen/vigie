"""Mises à jour, avec de vrais dépôts git sur la machine locale."""

import hashlib
import shutil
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


@pytest.fixture
def publication(tmp_path, monkeypatch):
    """Une version publiée, lue par file:// ; rend les installateurs ouverts."""
    dossier = tmp_path / "v2.0"
    dossier.mkdir()
    lignes = []
    for nom in ("Vigie-2.0-windows.exe", "vigie_2.0_amd64.deb", "vigie-2.0-1.x86_64.rpm"):
        (dossier / nom).write_bytes(nom.encode())
        lignes.append(f"{hashlib.sha256(nom.encode()).hexdigest()}  {nom}")
    (dossier / "SHA256SUMS.txt").write_text("\n".join(lignes))
    monkeypatch.setattr(maj, "TELECHARGEMENTS", tmp_path.as_uri() + "/v{version}/")
    monkeypatch.setattr(maj, "INSTALLEE", True)
    monkeypatch.setattr(maj.tempfile, "tempdir", str(tmp_path))
    ouverts = []
    monkeypatch.setattr(maj, "ouvrir_installateur", lambda f, _: ouverts.append(f.read_text()))
    monkeypatch.setattr(maj, "_installer_paquet", lambda f: ouverts.append(f.read_text()))
    return dossier, ouverts


@pytest.mark.parametrize("windows, paquet, nom", [
    (True, "", "Vigie-2.0-windows.exe"), (False, "deb", "vigie_2.0_amd64.deb"),
    (False, "", "vigie_2.0_amd64.deb"), (False, "rpm", "vigie-2.0-1.x86_64.rpm")])
def test_version_installee(publication, monkeypatch, tmp_path, windows, paquet, nom):
    dossier, ouverts = publication
    monkeypatch.setattr(maj.sys, "executable", str(tmp_path / "Vigie"))
    if paquet:
        (tmp_path / "paquet").write_text(paquet)
    monkeypatch.setattr(maj, "WINDOWS", windows)
    maj.installer("2.0")
    maj.installer("2.0")  # le téléchargement précédent ne gêne pas
    assert ouverts == [nom, nom]
    (dossier / nom).write_bytes(b"autre")
    with pytest.raises(ErreurApi, match="abîmé"):
        maj.installer("2.0")
    with pytest.raises(ErreurApi, match="abouti"):
        maj.installer("3.0")
    assert len(ouverts) == 2


def test_installable_selon_la_copie(tmp_path, monkeypatch):
    monkeypatch.setattr(maj, "RACINE", tmp_path)
    assert not maj.installable()
    (tmp_path / "Vigie.pyw").touch()
    assert maj.installable()
    monkeypatch.setattr(maj, "INSTALLEE", True)
    monkeypatch.setattr(maj, "WINDOWS", False)
    monkeypatch.setattr(maj.shutil, "which", lambda _: None)
    assert not maj.installable()
    monkeypatch.setattr(maj, "WINDOWS", True)
    assert maj.installable()


def test_echec_du_paquet_donne_la_commande(tmp_path, monkeypatch):
    commandes, code = [], [126]

    def lancer(commande, **_):
        commandes.append(commande)
        return subprocess.CompletedProcess(commande, code[0], b"", b"refus")

    monkeypatch.setattr(maj.subprocess, "run", lancer)
    fichier = tmp_path / "x.deb"
    with pytest.raises(ErreurApi, match="annulée") as e:
        maj._installer_paquet(fichier)
    assert f"sudo apt-get install {fichier}" in str(e.value)
    code[0] = 100
    with pytest.raises(ErreurApi, match="pas pu") as e:
        maj._installer_paquet(fichier)
    assert f"sudo apt-get install {fichier}" in str(e.value)
    code[0] = 0
    maj._installer_paquet(fichier)
    # apt-get refuse --assumeyes, l'écriture de dnf.
    assert commandes[-1] == ["pkexec", "apt-get", "install", "-y", str(fichier)]


def test_copie_venue_du_zip(tmp_path, monkeypatch):
    neuf = tmp_path / "source" / "vigie-main"
    (neuf / "vigie").mkdir(parents=True)
    (neuf / "vigie" / "__init__.py").write_text('VERSION = "2.0"\n')
    (neuf / "vigie" / "ajout.py").write_text("neuf")
    archive = shutil.make_archive(str(tmp_path / "main"), "zip", neuf.parent)
    copie = tmp_path / "copie"
    (copie / "vigie").mkdir(parents=True)
    (copie / "vigie" / "__init__.py").write_text('VERSION = "1.0"\n')
    (copie / "Vigie.pyw").touch()
    (copie / "note.txt").write_text("à moi")
    monkeypatch.setattr(maj, "RACINE", copie)
    monkeypatch.setattr(maj, "ARCHIVE", (tmp_path / "main.zip").as_uri())
    assert archive.endswith("main.zip") and maj.installable()
    with pytest.raises(ErreurApi, match="3.0"):
        maj.installer("3.0")
    assert "1.0" in (copie / "vigie" / "__init__.py").read_text()
    maj.installer("2.0")
    assert "2.0" in (copie / "vigie" / "__init__.py").read_text()
    assert (copie / "vigie" / "ajout.py").exists() and (copie / "note.txt").exists()
