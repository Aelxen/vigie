"""Fermeture du vrai programme, avec des lectures qui n'en finissent pas."""

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
PROGRAMME = """
import sys, time
TEMOIN = sys.argv[1]
from pathlib import Path
from PySide6.QtCore import QTimer
import vigie.__main__ as principal
from vigie.fenetre import Fenetre

demarrer = Fenetre.demarrer

def publier():
    time.sleep(1)
    Path(TEMOIN).write_text("fait")

def fini(fenetre):
    fenetre._actions_encours -= 1

def fermer(fenetre):
    for _ in range(5):
        fenetre.executeur.lancer(lambda: time.sleep(40), print)
    if PUBLIER:
        fenetre._publier(publier, lambda _: fini(fenetre), lambda _: fini(fenetre))
    QTimer.singleShot(300, fenetre.close)

def demarrer_puis_fermer(fenetre):
    demarrer(fenetre)
    QTimer.singleShot(500, lambda: fermer(fenetre))

Fenetre.demarrer = demarrer_puis_fermer
sys.argv[1:] = ["--demo"]
principal.main()
"""


@pytest.mark.parametrize("publication", [False, True])
def test_fermeture_immediate(tmp_path, publication):
    temoin = tmp_path / "publication"
    debut = time.monotonic()
    r = subprocess.run(
        [sys.executable, "-c", PROGRAMME.replace("PUBLIER", str(publication)), str(temoin)],
        cwd=RACINE, capture_output=True, text=True, timeout=60,
        env={**os.environ, "APPDATA": str(tmp_path), "QT_QPA_PLATFORM": "offscreen",
             "PYTHONUTF8": "1"})
    assert r.returncode == 0, r.stderr
    assert time.monotonic() - debut < 25  # les lectures en demandent 40
    assert temoin.exists() == publication
    assert "Error" not in r.stderr


RECONNEXION = """
import sys
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDialog
import vigie.__main__ as principal
from vigie import maj
from vigie.demo import ClientDemo
from vigie.dialogues import Authentification
from vigie.fenetre import Fenetre

maj.derniere_version = lambda: "0.0.1"
oublis = []

class Faux(ClientDemo):
    def __init__(self, *_):
        super().__init__()

    def identifier(self, nom):
        oublis.append(nom)

def montrer(boite):
    premiere = not hasattr(principal, "vue")
    principal.vue = True
    print("connexion", boite.parent() is None, not boite.segments_mode.isHidden(), oublis,
          flush=True)
    return QDialog.DialogCode.Accepted if premiere else QDialog.DialogCode.Rejected

demarrer = Fenetre.demarrer

def demarrer_puis_deconnecter(fenetre):
    demarrer(fenetre)
    QTimer.singleShot(700, fenetre._revenir_connexion)

principal.Client, Authentification.exec = Faux, montrer
Fenetre.demarrer = demarrer_puis_deconnecter
sys.argv[1:] = []
principal.main()
"""


def test_la_deconnexion_rouvre_l_ecran_de_connexion(tmp_path):
    r = subprocess.run(
        [sys.executable, "-c", RECONNEXION], cwd=RACINE, capture_output=True, text=True,
        timeout=60, env={**os.environ, "APPDATA": str(tmp_path), "QT_QPA_PLATFORM": "offscreen",
                         "PYTHONUTF8": "1"})
    assert r.returncode == 0 and "Error" not in r.stderr, r.stderr
    # Le choix du mode y est de nouveau, et la session précédente est oubliée.
    assert r.stdout.splitlines() == ["connexion True True []", "connexion True True ['']"]
