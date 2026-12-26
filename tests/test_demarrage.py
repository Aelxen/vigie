"""Vigie.pyw : étapes du lancement, sans réseau ni interface."""

import importlib.machinery
import importlib.util
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="faux Python en script shell")


@pytest.fixture
def pyw(tmp_path, monkeypatch):
    chargeur = importlib.machinery.SourceFileLoader("demarrage", str(RACINE / "Vigie.pyw"))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader("demarrage", chargeur))
    chargeur.exec_module(m)
    # Sinon, sous FreeBSD, le faux Python remplacerait celui du système.
    monkeypatch.setattr(m, "FREEBSD", False)
    monkeypatch.setattr(m, "RACINE", tmp_path)
    monkeypatch.setattr(m, "VENV", tmp_path / ".venv")
    monkeypatch.setattr(m, "JOURNAL", tmp_path / ".venv" / "demarrage.log")
    (tmp_path / "requirements.txt").write_text("exemple>=1\n")
    return m


def faux_python(m, pip="exit 0", vigie='rm "$VIGIE_TEMOIN"'):
    """Remplace le Python du .venv par un script qui note ses appels."""
    p = m.executable("python")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f'''#!/bin/sh
echo "$2" >> "{m.RACINE}/appels"
case "$2" in
  pip) {pip};;
  vigie) {vigie};;
esac
''')
    p.chmod(p.stat().st_mode | stat.S_IXUSR)


def appels(m):
    return [a for a in (m.RACINE / "appels").read_text().split("\n") if a]


def test_installe_une_seule_fois(pyw):
    faux_python(pyw, pip='echo "Downloading pyside6_essentials-6.8-x.whl (76.9 MB)"')
    vus = []
    pyw.Demarrage(lambda *m: vus.append(m)).executer()
    assert appels(pyw) == ["pip", "vigie"]
    assert (None, "Téléchargement de pyside6-essentials (76,9 Mo)") in vus
    pyw.Demarrage(lambda *m: None).executer()
    assert appels(pyw) == ["pip", "vigie", "vigie"]
    (pyw.RACINE / "requirements.txt").write_text("exemple>=2\n")
    pyw.Demarrage(lambda *m: None).executer()
    assert appels(pyw)[-2:] == ["pip", "vigie"]


def test_echec_de_l_installation(pyw):
    faux_python(pyw, pip="echo pas de réseau; exit 1")
    with pytest.raises(pyw.Echec, match="connexion"):
        pyw.Demarrage(lambda *m: None).executer()
    assert "pas de réseau" in pyw.JOURNAL.read_text() and appels(pyw) == ["pip"]
    assert not (pyw.VENV / "installe.txt").exists()


def test_arret_avant_l_ouverture(pyw):
    faux_python(pyw, vigie="echo erreur >&2; exit 1")
    with pytest.raises(pyw.Echec, match="arrêtée"):
        pyw.Demarrage(lambda *m: None).executer()
    assert "erreur" in pyw.JOURNAL.read_text()


def test_python_trop_ancien(pyw, monkeypatch):
    monkeypatch.setattr(sys, "version_info", (3, 9))
    with pytest.raises(pyw.Echec) as e:
        pyw.Demarrage(lambda *m: None).executer()
    assert e.value.lien


def test_temoin_efface_par_vigie(tmp_path, monkeypatch):
    from vigie.__main__ import annoncer_ouverture
    temoin = tmp_path / "temoin"
    temoin.touch()
    monkeypatch.setenv("VIGIE_TEMOIN", str(temoin))
    annoncer_ouverture()
    annoncer_ouverture()
    assert not temoin.exists() and "VIGIE_TEMOIN" not in os.environ


def test_paquets_linux_manquants(pyw):
    # Messages réels de Python sous Debian et de Qt.
    faux_python(pyw, vigie='echo "xcb-cursor0 or libxcb-cursor0 is needed"; exit 134')
    with pytest.raises(pyw.Echec, match="libxcb-cursor0"):
        pyw.Demarrage(lambda *m: None).executer()
    assert "python3-venv" in pyw.expliquer("because ensurepip is not\navailable", pyw.VENV_ABSENT)
    assert pyw.expliquer("autre chose", pyw.VENV_ABSENT) is None


def test_ajout_au_menu(tmp_path):
    dossier = tmp_path / "100% à moi $HOME"
    dossier.mkdir()
    lanceur = dossier / "vigie.sh"
    lanceur.write_bytes((RACINE / "vigie.sh").read_bytes())
    subprocess.run(["sh", str(lanceur), "--menu"], check=True, stdout=subprocess.DEVNULL,
                   env={**os.environ, "XDG_DATA_HOME": str(tmp_path)})
    fiche = (tmp_path / "applications" / "vigie.desktop").read_text("utf-8")
    assert f'Exec="{tmp_path}/100%% à moi \\\\$HOME/vigie.sh"' in fiche
    assert f"Icon={dossier}/vigie/vigie.png" in fiche


def test_freebsd_sans_pip(pyw, monkeypatch):
    """PySide6 y vient des paquets du système : rien n'est installé par Vigie."""
    faux_python(pyw)
    python = str(pyw.executable("python"))
    monkeypatch.setattr(pyw, "FREEBSD", True)
    monkeypatch.setattr(sys, "executable", python)
    pyw.Demarrage(lambda *m: None).executer()
    assert appels(pyw) == ["import PySide6.QtWidgets, keyring", "vigie"]
    Path(python).write_text("#!/bin/sh\nexit 1\n")
    with pytest.raises(pyw.Echec, match=r"sudo pkg install py3\d+-pyside6 py3\d+-keyring"):
        pyw.Demarrage(lambda *m: None).executer()
