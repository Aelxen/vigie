"""Mises à jour depuis GitHub. Rien n'est installé sans l'accord de l'opérateur."""

import logging
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

from . import VERSION, journal
from .api import ErreurApi

DEPOT = "https://github.com/Aelxen/vigie"
FICHIER_VERSION = (
    "https://api.github.com/repos/Aelxen/vigie/contents/vigie/__init__.py?ref=main"
)
PUBLICATIONS = DEPOT + "/releases/latest"
DERNIERE_PUBLICATION = "https://api.github.com/repos/Aelxen/vigie/releases/latest"
INSTALLEE = getattr(sys, "frozen", False)  # posée par un installateur, sans dépôt Git
RACINE = Path(__file__).resolve().parent.parent
LANCEUR = "Vigie.pyw"
reportees = set()  # versions remises à plus tard, jusqu'à la fermeture de Vigie


def _lire_version(texte):
    m = re.search(r'^VERSION = "(\d+(?:\.\d+)*)"', texte, re.MULTILINE)
    if not m:
        raise ErreurApi("Numéro de version introuvable")
    return m[1]


def _lire_publication(texte):
    m = re.search(r'"tag_name":\s*"v(\d+(?:\.\d+)*)"', texte)
    if not m:
        raise ErreurApi("Numéro de version introuvable")
    return m[1]


def _rang(version):
    return tuple(int(n) for n in version.split("."))


def plus_recente(version, que=VERSION):
    return _rang(version) > _rang(que)


def derniere_version():
    """Version publiée sur GitHub. Aucune information sur le compte n'est envoyée."""
    # Un installateur n'est prêt que quelques minutes après le code.
    requete = urllib.request.Request(DERNIERE_PUBLICATION if INSTALLEE else FICHIER_VERSION, headers={
        "User-Agent": f"Vigie/{VERSION}",
        "Accept": "application/vnd.github+json" if INSTALLEE else "application/vnd.github.raw",
    })
    try:
        with (journal.requete("GitHub", "recherche de la dernière version"),
              urllib.request.urlopen(requete, timeout=10) as r):
            texte = r.read(200_000).decode("utf-8", "replace")
        version = _lire_publication(texte) if INSTALLEE else _lire_version(texte)
    except OSError as e:
        logging.warning("Recherche de mise à jour : %s", e)
        raise ErreurApi("GitHub ne répond pas") from e
    if plus_recente(version):
        journal.noter("GitHub", f"la version {version} est disponible", "direct")
    else:
        journal.noter("GitHub", f"Vigie est à jour ({VERSION})")
    return version


def installable():
    """Seule une copie faite avec `git clone` peut se mettre à jour elle-même."""
    return not INSTALLEE and (RACINE / ".git").exists()


def installer(version):
    """Amène la copie à `version`, sans toucher aux changements locaux."""
    journal.noter("GitHub", f"installation de la version {version}")
    try:
        r = subprocess.run(
            ["git", "-C", str(RACINE), "pull", "--ff-only", "--quiet"],
            capture_output=True, timeout=120, stdin=subprocess.DEVNULL,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except FileNotFoundError as e:
        raise ErreurApi("Git est introuvable sur cet ordinateur") from e
    except subprocess.TimeoutExpired as e:
        raise ErreurApi("Le téléchargement n'a pas abouti") from e
    if r.returncode:
        logging.warning("git pull : %s", r.stderr.decode("utf-8", "replace"))
        raise ErreurApi("Git a refusé la mise à jour, tes fichiers n'ont pas changé. "
                        "Détails dans vigie.log")
    if plus_recente(version, _lire_version((RACINE / "vigie" / "__init__.py").read_text("utf-8"))):
        raise ErreurApi(f"Git n'a pas apporté la version {version}")


def relancer():
    """Ouvre la nouvelle version ; l'appelant ferme celle-ci."""
    try:  # le démarrage installe aussi les nouveaux composants
        subprocess.Popen([sys.executable, str(RACINE / LANCEUR)], cwd=RACINE)
    except OSError as e:  # la mise à jour est faite : il suffira de rouvrir Vigie
        logging.warning("Relance impossible : %s", e)
