"""Sous Windows : installe Vigie, puis la met à jour pendant qu'elle est ouverte."""

import os
import subprocess
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from vigie import VERSION, maj  # noqa: E402

INSTALLATEUR = RACINE / "dist" / f"Vigie-{VERSION}-windows.exe"
DOSSIER = Path(os.environ["LOCALAPPDATA"], "Programs", "Vigie")


def ouvertes():
    sortie = subprocess.check_output(
        ["tasklist", "/FI", "IMAGENAME eq Vigie.exe", "/FO", "CSV", "/NH"], text=True,
        errors="replace")
    return {int(ligne.split('","')[1]) for ligne in sortie.splitlines()
            if ligne.startswith('"Vigie.exe"')}


def attendre(condition, message, delai=120):
    limite = time.monotonic() + delai
    while not (resultat := condition()):
        if time.monotonic() > limite:
            print(f"::error::{message}")
            raise SystemExit(1)
        time.sleep(0.5)
    return resultat


def main():
    subprocess.run([INSTALLATEUR, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
                   check=True, timeout=300)
    ancienne = attendre(ouvertes, "Vigie ne s'ouvre pas après son installation.")
    reste = DOSSIER / "_internal" / "ancien-composant.txt"
    reste.touch()
    maj.ouvrir_installateur(INSTALLATEUR, min(ancienne))
    time.sleep(6)
    if not reste.exists() or ouvertes() != ancienne:
        print("::error::L'installateur n'a pas attendu la fermeture de Vigie.")
        raise SystemExit(1)
    for processus in ancienne:
        subprocess.run(["taskkill", "/F", "/PID", str(processus)], check=True)
    nouvelle = attendre(lambda: ouvertes() - ancienne, "Vigie ne se rouvre pas après sa mise à jour.")
    if reste.exists():
        print("::error::L'ancienne version n'a pas été remplacée.")
        raise SystemExit(1)
    time.sleep(5)
    if not nouvelle & ouvertes():
        print("::error::La version mise à jour se referme aussitôt.")
        raise SystemExit(1)
    for processus in ouvertes():
        subprocess.run(["taskkill", "/F", "/PID", str(processus)], check=False)
    print("Installation, attente, remplacement et réouverture : réussis.")
    dossier_interdit()


def installer(*options):
    subprocess.run([INSTALLATEUR, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", *options],
                   check=True, timeout=300)
    attendre(ouvertes, "Vigie ne s'ouvre pas.")
    for processus in ouvertes():
        subprocess.run(["taskkill", "/F", "/PID", str(processus)], check=False)
    attendre(lambda: not ouvertes(), "Vigie ne se ferme pas.")


def dossier_interdit():
    """La version installée est dans un dossier que ce compte ne peut plus modifier."""
    subprocess.run([DOSSIER / "unins000.exe", "/VERYSILENT", "/SUPPRESSMSGBOXES"], check=True)
    attendre(lambda: not (DOSSIER / "Vigie.exe").exists(), "Vigie n'est pas désinstallée.")
    interdit = Path("C:/", "Interdit", "Vigie")
    installer(f"/DIR={interdit}")
    if not (interdit / "Vigie.exe").is_file() or (DOSSIER / "Vigie.exe").exists():
        print("::error::Le dossier choisi n'a pas été respecté.")
        raise SystemExit(1)
    subprocess.run(["icacls", str(interdit), "/deny", "*S-1-1-0:(OI)(CI)(WD,AD,DC,DE)"],
                   check=True)
    installer()  # reprend le dossier de la version installée
    if not (DOSSIER / "Vigie.exe").is_file():
        print("::error::La mise à jour reste dans un dossier interdit.")
        raise SystemExit(1)
    installer()  # la suivante trouve le nouveau dossier
    print("Dossier interdit : Vigie s'installe dans celui du compte.")


if __name__ == "__main__":
    main()
