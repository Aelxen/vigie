"""Vigie dans le menu des applications, pour l'AppImage que rien n'installe."""

import os
import shutil
from pathlib import Path

FICHE = """\
[Desktop Entry]
Type=Application
Name=Vigie
Comment=Surveillance des modifications de Wikipédia en français
Exec={commande}
Icon={icone}
Terminal=false
Categories=Network;
StartupWMClass=vigie
"""


def _citer(chemin):
    """Une ligne Exec demande ses propres échappements."""
    texte = str(chemin)
    for signe in '\\"`$':
        texte = texte.replace(signe, "\\" + signe)
    return '"' + texte.replace("\\", "\\\\").replace("%", "%%") + '"'


def ajouter_au_menu(programme):
    """Ajoute `programme` au menu de ce compte seul, ou corrige l'entrée s'il a changé de place."""
    donnees = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    icone = donnees / "icons" / "vigie.png"
    fiche = donnees / "applications" / "vigie.desktop"
    for fichier in (icone, fiche):
        fichier.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(__file__).with_name("vigie.png"), icone)
    fiche.write_text(FICHE.format(
        commande=_citer(programme), icone=str(icone).replace("\\", "\\\\")), "utf-8")
    return fiche
