"""Plantages : aucune copie de la mémoire, et un rapport en texte à la place.

La mémoire de Vigie contient le mot de passe et la session du compte. Un rapport du
système (.crash sous Ubuntu, .dmp sous Windows) l'emporterait avec lui, alors que ces
fichiers finissent souvent joints à un ticket public. Ceux de macOS ne la copient pas.
"""

import faulthandler
import logging
import os
import platform
import re
import sys
import time
import urllib.parse

from PySide6.QtCore import qVersion
from PySide6.QtGui import QGuiApplication

from . import VERSION
from .maj import DEPOT, INSTALLEE

TAILLE_MAX = 6000  # caractères du rapport : au-delà, un lien est refusé par GitHub
VIEUX = 7 * 86400
_fichier = None  # ouvert jusqu'à la sortie, pour faulthandler

# Seules ces lignes passent dans le rapport ; elles ne citent jamais de valeur.
_LIGNES = [re.compile(x) for x in (
    r"Fatal Python error: [\w :.-]{1,80}$",
    r"Windows fatal exception: [\w :.-]{1,80}$",
    r"(Current thread|Thread) 0x[0-9a-f]+( \[[\w .-]{1,40}\])? \(most recent call first\):$",
    r"  (Garbage-collecting|<no Python frame>|\.\.\.)$",
)]
_APPEL = re.compile(r'  File "([^"]*)", line (\d+) in ([\w.<>]+)$')


def proteger():
    """Empêche le système de copier la mémoire de Vigie si elle plante."""
    try:
        if sys.platform == "win32":
            import ctypes
            noyau = ctypes.windll.kernel32
            # Pas de rapport d'erreurs Windows ; s'il part quand même, ce sera sans le tas.
            noyau.SetErrorMode(noyau.GetErrorMode() | 0x0001 | 0x0002)
            noyau.WerSetFlags(0x0001)
        else:
            import resource
            _, plafond = resource.getrlimit(resource.RLIMIT_CORE)
            # Avec 0, Linux donnerait encore la mémoire à Apport ; 1 lui dit de ne pas le faire.
            voulue = 0 if sys.platform.startswith("freebsd") else 1
            limite = voulue if plafond == resource.RLIM_INFINITY else min(voulue, plafond)
            resource.setrlimit(resource.RLIMIT_CORE, (limite, plafond))
    except (AttributeError, ImportError, OSError, ValueError) as e:
        logging.warning("Copie de la mémoire non désactivée : %s", e)


def surveiller(dossier):
    """Fait écrire à Python l'endroit d'un plantage, dans un fichier vide d'ici là."""
    global _fichier
    try:
        _fichier = open(dossier / f"plantage-{VERSION}-{os.getpid()}.txt", "w",
                        encoding="utf-8")
        faulthandler.enable(_fichier)
    except OSError as e:
        logging.warning("Rapport de plantage impossible : %s", e)


def oublier():
    """Sortie normale : rien à raconter au prochain lancement."""
    global _fichier
    if _fichier:
        faulthandler.disable()
        _fichier.close()
        try:
            os.unlink(_fichier.name)
        except OSError:
            pass
        _fichier = None


def reprendre(dossier):
    """Rapport du dernier plantage, ou "" ; il n'est rendu qu'une fois."""
    trouve = ""
    for fichier in sorted(dossier.glob("plantage-*-*.txt"), key=lambda f: f.stat().st_mtime):
        try:
            trace = fichier.read_text("utf-8", "replace")
            # Vide : Vigie est peut-être ouverte deux fois, ou a été arrêtée de force.
            if trace.strip() or time.time() - fichier.stat().st_mtime > VIEUX:
                fichier.unlink()
        except OSError:
            continue
        # Windows signale ainsi des incidents entre programmes, sans que Vigie s'arrête.
        reste = re.sub(r"Windows fatal exception: code 0x8001", "", trace)
        if "atal" in reste:
            trouve = composer(trace, fichier.name.split("-")[1])
    return trouve


def nettoyer(trace):
    """Ne garde que les lignes attendues, et des chemins ramenés à leur fin."""
    lignes = []
    for ligne in trace.splitlines():
        appel = _APPEL.match(ligne)
        if appel:
            morceaux = re.split(r"[\\/]", appel[1])
            court = "/".join(morceaux[-2:]) if morceaux[-2:-1] == ["vigie"] else morceaux[-1]
            lignes.append(f"  {court}, ligne {appel[2]}, {appel[3]}")
        elif not ligne.strip() or any(x.match(ligne) for x in _LIGNES):
            lignes.append(ligne)
    return "\n".join(lignes).strip()


def composer(trace="", version=VERSION):
    """Rapport à joindre à un ticket, sans compte, ni chemin personnel, ni valeur."""
    systeme = platform.system()
    if systeme == "Linux":
        try:
            systeme = platform.freedesktop_os_release().get("PRETTY_NAME", systeme)
        except OSError:
            pass
        bureau = [os.environ.get(x, "") for x in ("XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE")]
        systeme = " · ".join(x for x in (systeme, *bureau) if x)
    elif systeme == "Darwin":
        systeme = f"macOS {platform.mac_ver()[0]}"
    else:
        systeme = f"{systeme} {platform.release()} ({platform.version()})"
    lignes = [
        f"Vigie {version} ({'installée' if INSTALLEE else 'lancée depuis son code'})",
        f"Système : {systeme}, {platform.machine()}",
        f"Python {platform.python_version()}, Qt {qVersion()} ({QGuiApplication.platformName()})",
    ]
    propre = nettoyer(trace)
    if propre:
        lignes += ["", propre]
    return "\n".join(lignes)[:TAILLE_MAX]


def adresse_ticket(rapport):
    """Nouveau ticket prérempli ; rien n'est publié avant que l'utilisateur ne l'envoie."""
    return f"{DEPOT}/issues/new?" + urllib.parse.urlencode(
        {"template": "probleme.yml", "rapport": rapport})
