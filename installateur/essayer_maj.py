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


if __name__ == "__main__":
    main()
