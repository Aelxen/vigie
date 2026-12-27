"""Mises à jour, avec de vrais dépôts git sur la machine locale."""

import hashlib
import io
import os
import shutil
import subprocess
import sys
from pathlib import PurePosixPath

import pytest

from vigie import bureau, coffre, maj, systeme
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
    for nom in ("Vigie-2.0-windows.exe", "vigie_2.0_amd64.deb", "vigie-2.0-1.x86_64.rpm",
                "Vigie-x86_64.AppImage", "Vigie-2.0-macos.dmg"):
        (dossier / nom).write_bytes(nom.encode())
        lignes.append(f"{hashlib.sha256(nom.encode()).hexdigest()}  {nom}")
    (dossier / "SHA256SUMS.txt").write_text("\n".join(lignes))
    monkeypatch.setattr(maj, "SOMMES", "SHA256SUMS.txt")
    monkeypatch.setattr(maj, "TELECHARGEMENTS", tmp_path.as_uri() + "/v{version}/")
    monkeypatch.setattr(maj, "INSTALLEE", True)
    monkeypatch.setattr(maj, "MACOS", False)
    monkeypatch.setattr(maj.tempfile, "tempdir", str(tmp_path))
    ouverts = []
    monkeypatch.setattr(maj, "ouvrir_installateur", lambda f, _: ouverts.append(f.read_text()))
    monkeypatch.setattr(maj, "_installer_paquet", lambda f: ouverts.append(f.read_text()))
    return dossier, ouverts


def test_avancement_du_telechargement(tmp_path, monkeypatch):
    class Reponse(io.BytesIO):
        length = 600_000

    vus = []

    def lire(self, n):
        vus.append(maj.avancement)
        return io.BytesIO.read(self, n)

    monkeypatch.setattr(Reponse, "read", lire)
    monkeypatch.setattr(maj.urllib.request, "urlopen", lambda *_, **__: Reponse(b"x" * 600_000))
    maj._telecharger("https://exemple", tmp_path / "f")
    assert vus == [None, (262_144, 600_000), (524_288, 600_000), (600_000, 600_000)]
    assert maj.avancement is None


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


def test_paquet_arm(publication, monkeypatch, tmp_path):
    """Une machine ARM ne lit que la liste de ses propres paquets."""
    dossier, ouverts = publication
    nom = "vigie_2.0_arm64.deb"
    (dossier / nom).write_text(nom)
    (dossier / "SHA256SUMS-arm64.txt").write_text(
        f"{hashlib.sha256(nom.encode()).hexdigest()}  {nom}\n")
    monkeypatch.setattr(maj.sys, "executable", str(tmp_path / "Vigie"))
    monkeypatch.setattr(maj, "WINDOWS", False)
    monkeypatch.setattr(maj, "SOMMES", "SHA256SUMS-arm64.txt")
    maj.installer("2.0")
    assert ouverts == [nom]


def test_installable_selon_la_copie(tmp_path, monkeypatch):
    monkeypatch.setattr(maj, "RACINE", tmp_path)
    assert not maj.installable()
    (tmp_path / "Vigie.pyw").touch()
    assert maj.installable()
    monkeypatch.setattr(maj, "INSTALLEE", True)
    monkeypatch.setattr(maj, "WINDOWS", False)
    monkeypatch.setattr(maj, "MACOS", False)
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


@pytest.mark.parametrize("presents, programme", [
    ({"dnf"}, "dnf"), ({"zypper"}, "zypper"), ({"dnf", "zypper"}, "dnf"), (set(), "dnf")])
def test_gestionnaire_du_rpm(tmp_path, monkeypatch, presents, programme):
    (tmp_path / "paquet").write_text("rpm")
    monkeypatch.setattr(maj.sys, "executable", str(tmp_path / "Vigie"))
    monkeypatch.setattr(maj.shutil, "which", lambda p: p if p in presents else None)
    assert maj._gestionnaire()[0] == programme


def test_paquet_sous_opensuse(tmp_path, monkeypatch):
    commandes, code = [], [0]
    monkeypatch.setattr(maj, "_gestionnaire", lambda: [
        "zypper", "--non-interactive", "install", "--allow-unsigned-rpm"])
    monkeypatch.setattr(maj.subprocess, "run", lambda commande, **_: (
        commandes.append(commande) or subprocess.CompletedProcess(commande, code[0], b"", b"")))
    maj._installer_paquet(tmp_path / "x.rpm")
    assert commandes == [["pkexec", "zypper", "--non-interactive", "install",
                          "--allow-unsigned-rpm", str(tmp_path / "x.rpm")]]
    code[0] = 102  # installé, redémarrage conseillé
    maj._installer_paquet(tmp_path / "x.rpm")
    code[0] = 4
    with pytest.raises(ErreurApi) as e:
        maj._installer_paquet(tmp_path / "x.rpm")
    assert f"sudo zypper install --allow-unsigned-rpm {tmp_path / 'x.rpm'}" in str(e.value)


@pytest.fixture
def image(tmp_path, monkeypatch):
    """Une AppImage ouverte depuis un dossier de l'opérateur."""
    (tmp_path / "paquet").write_text("appimage")
    monkeypatch.setattr(maj.sys, "executable", str(tmp_path / "Vigie"))
    monkeypatch.setattr(maj, "WINDOWS", False)
    monkeypatch.setattr(maj, "MACOS", False)
    monkeypatch.setattr(maj, "INSTALLEE", True)
    fichier = tmp_path / "logiciels" / "Vigie.AppImage"
    fichier.parent.mkdir()
    fichier.write_text("ancienne")
    monkeypatch.setenv("APPIMAGE", str(fichier))
    return fichier


def test_appimage_remplacee_sur_place(publication, image, monkeypatch):
    dossier, ouverts = publication
    assert maj.installable()
    maj.installer("2.0")
    assert image.read_text() == "Vigie-x86_64.AppImage" and not ouverts
    assert list(image.parent.iterdir()) == [image]
    if sys.platform != "win32":
        assert os.access(image, os.X_OK)

    def refuser(*_):
        raise PermissionError

    monkeypatch.setattr(maj.os, "replace", refuser)
    with pytest.raises(ErreurApi, match="remplacé"):
        maj.installer("2.0")
    assert list(image.parent.iterdir()) == [image]
    image.unlink()  # déplacée pendant que Vigie est ouverte
    assert not maj.installable()


def test_appimage_rouverte(image, tmp_path, monkeypatch):
    lances = []
    monkeypatch.setattr(maj.subprocess, "Popen", lambda c, **o: lances.append((c, o["env"])))
    monkeypatch.setenv("APPDIR", str(tmp_path / "appimage_extracted_1"))
    maj.relancer()
    commande, environnement = lances[0]
    assert commande == [str(image.resolve())]
    assert not {"APPIMAGE", "APPDIR"} & set(environnement)
    assert environnement["APPIMAGE_EXTRACT_AND_RUN"] == "1"
    # Vigie installée par un paquet, ouverte par une autre AppImage.
    (tmp_path / "paquet").write_text("deb")
    assert maj.appimage() is None


def test_menu_des_applications(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    fiche = bureau.ajouter_au_menu(PurePosixPath("/home/x/Mes 100% $outils/Vigie.AppImage"))
    lignes = fiche.read_text("utf-8").splitlines()
    assert r'Exec="/home/x/Mes 100%% \\$outils/Vigie.AppImage"' in lignes
    assert (tmp_path / "icons" / "vigie.png").is_file()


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


@pytest.fixture
def application(tmp_path, monkeypatch):
    """Une Vigie.app ouverte ; hdiutil et ditto sont remplacés par de simples copies."""
    app = tmp_path / "Applications" / "Vigie.app"
    programme = app / "Contents" / "MacOS" / "Vigie"
    programme.parent.mkdir(parents=True)
    programme.write_text("ancienne")
    monkeypatch.setattr(maj.sys, "executable", str(programme))
    for nom, valeur in (("WINDOWS", False), ("MACOS", True), ("INSTALLEE", True)):
        monkeypatch.setattr(maj, nom, valeur)
    commandes = []

    def lancer(commande, **_):
        commandes.append(commande[:2])
        if commande[0] == "ditto":
            nouvelle = os.path.join(commande[2], "Contents", "MacOS")
            os.makedirs(nouvelle)
            with open(os.path.join(nouvelle, "Vigie"), "w") as f:
                f.write("nouvelle")

    monkeypatch.setattr(maj.subprocess, "run", lancer)
    return app, commandes


def test_application_mac_remplacee(publication, application, monkeypatch):
    app, commandes = application
    monkeypatch.setattr(maj, "MACOS", True)  # publication l'a retiré
    assert maj.installable() and not maj.mal_placee()
    maj.installer("2.0")
    assert (app / "Contents" / "MacOS" / "Vigie").read_text() == "nouvelle"
    assert list(app.parent.iterdir()) == [app]
    assert commandes == [["hdiutil", "attach"], ["ditto", commandes[1][1]], ["hdiutil", "detach"]]


def test_application_mac_gardee_apres_un_refus(publication, application, monkeypatch):
    app, _ = application
    renommer = os.rename

    def refuser(source, cible):
        if "nouvelle" in str(source):
            raise PermissionError
        renommer(source, cible)

    monkeypatch.setattr(maj.os, "rename", refuser)
    with pytest.raises(ErreurApi, match="Gestion des apps"):
        maj.installer("2.0")
    assert (app / "Contents" / "MacOS" / "Vigie").read_text() == "ancienne"
    assert list(app.parent.iterdir()) == [app]


def test_application_mac_pas_deplacee(tmp_path, monkeypatch, application):
    programme = tmp_path / "AppTranslocation" / "1" / "Vigie.app" / "Contents" / "MacOS" / "Vigie"
    programme.parent.mkdir(parents=True)
    monkeypatch.setattr(maj.sys, "executable", str(programme))
    assert maj.mal_placee()
    monkeypatch.setattr(maj, "MACOS", False)
    assert not maj.mal_placee()


def test_touches_du_mac(monkeypatch):
    assert systeme.touche("Ctrl+T") == "Ctrl+T" or systeme.MACOS
    monkeypatch.setattr(systeme, "MACOS", True)
    assert [systeme.touche(t) for t in ("Ctrl+T", "Ctrl+Tab", "Maj+U, Maj+A", "R")] == [
        "⌘T", "⌃Tab", "⇧U, ⇧A", "R"]
