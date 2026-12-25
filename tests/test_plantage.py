"""Plantages provoqués : rapport en texte, sans copie de la mémoire ni secret."""

import os
import subprocess
import sys
import urllib.parse
from pathlib import Path

import pytest
from test_onglets import f  # noqa: F401

from vigie import VERSION, plantage

RACINE = Path(__file__).resolve().parent.parent
TRACE = """Windows fatal exception: access violation

Current thread 0x00007f12 (most recent call first):
  File "C:\\Users\\Prénom Nom\\vigie\\vigie\\fenetre.py", line 12 in closeEvent
  File "/home/personne/vigie/vigie/__main__.py", line 99 in main
  File "<string>", line 1 in <module>
mot de passe : hunter2

Extension modules: a.b (total: 1)
"""


def test_seules_les_lignes_attendues_passent():
    r = plantage.composer(TRACE, "1.2.3")
    assert r.startswith("Vigie 1.2.3") and "access violation" in r
    assert "vigie/fenetre.py, ligne 12, closeEvent" in r
    for intrus in ("hunter2", "Prénom", "personne", "Users", "Extension"):
        assert intrus not in r
    adresse = plantage.adresse_ticket(r)
    champs = urllib.parse.parse_qs(urllib.parse.urlsplit(adresse).query)
    assert champs["rapport"] == [r.strip()] and len(plantage.composer(TRACE * 500)) <= 6000


def test_rapport_rendu_une_seule_fois(tmp_path):
    (tmp_path / "plantage-1.2.3-7.txt").write_text(TRACE, "utf-8")
    (tmp_path / "plantage-1.2.3-8.txt").touch()  # une autre Vigie est ouverte
    assert "Vigie 1.2.3" in plantage.reprendre(tmp_path)
    assert plantage.reprendre(tmp_path) == ""
    assert (tmp_path / "plantage-1.2.3-8.txt").exists()
    (tmp_path / "plantage-1.2.3-9.txt").write_text(
        "Windows fatal exception: code 0x8001010d\n\nCurrent thread 0x1 (most recent call first):\n")
    assert plantage.reprendre(tmp_path) == ""


PROGRAMME = """
import faulthandler, sys
from PySide6.QtCore import QTimer
import vigie.__main__ as principal
from vigie.fenetre import Fenetre
demarrer = Fenetre.demarrer
def casser():
    faulthandler._read_null()
def suite(fenetre):
    demarrer(fenetre)
    secret = "hunter2"
    QTimer.singleShot(200, casser if PLANTER else fenetre.close)
Fenetre.demarrer = suite
Fenetre.signaler_plantage = lambda fenetre, rapport: print(ascii(rapport))
sys.argv[1:] = ["--demo"]
principal.main()
"""


def lancer(dossier, planter):
    return subprocess.run(
        [sys.executable, "-c", PROGRAMME.replace("PLANTER", str(planter))], cwd=RACINE,
        capture_output=True, text=True, timeout=60,
        env={**os.environ, "APPDATA": str(dossier), "QT_QPA_PLATFORM": "offscreen",
             "PYTHONUTF8": "1"})


def test_vrai_plantage_raconte_au_lancement_suivant(tmp_path):
    assert lancer(tmp_path, True).returncode != 0
    trace, = (tmp_path / "Vigie").glob("plantage-*.txt")
    assert "casser" in trace.read_text("utf-8") and "hunter2" not in trace.read_text("utf-8")
    r = lancer(tmp_path, False)
    assert r.returncode == 0 and f"Vigie {VERSION}" in r.stdout and "casser" in r.stdout
    assert not list((tmp_path / "Vigie").glob("plantage-*"))  # sortie normale


@pytest.mark.skipif(sys.platform != "linux", reason="réglage propre à Linux")
def test_memoire_jamais_donnee_au_systeme():
    r = subprocess.run([sys.executable, "-c", "import resource\nfrom vigie.plantage import proteger\n"
                        "proteger()\nprint(resource.getrlimit(resource.RLIMIT_CORE)[0])"],
                       cwd=RACINE, capture_output=True, text=True, timeout=30)
    assert r.stdout.strip() in ("0", "1")


def test_rapport_montre_avant_le_ticket(f, monkeypatch):  # noqa: F811
    from vigie import assistance, outils

    ouverts, vus = [], []
    monkeypatch.setattr(assistance.QDesktopServices, "openUrl", lambda u: ouverts.append(u))

    def montrer(d):
        vus.append(d.rapport)
        assert not ouverts
        d.copie.click()
        d.accord.click()

    monkeypatch.setattr(outils.DialogueProbleme, "exec", montrer)
    f.signaler_plantage("Vigie 1 & <é>")
    f.annonce.bouton.click()
    assert vus == ["Vigie 1 & <é>"]
    assert urllib.parse.parse_qs(ouverts[0].query(ouverts[0].ComponentFormattingOption.FullyEncoded)
                                 )["rapport"] == vus
