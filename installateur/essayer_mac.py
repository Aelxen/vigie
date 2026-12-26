"""Sous macOS : une Vigie.app remplacée puis rouverte par sa propre mise à jour.

`essayer_mac.py <image.dmg>` part d'une copie installée depuis cette image, et la remplace par
elle-même. Seule l'adresse du téléchargement est changée.
"""

import hashlib
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from vigie import maj  # noqa: E402


def ouvertes(programme):
    r = subprocess.run(["pgrep", "-f", str(programme)], capture_output=True, text=True)
    return r.stdout.split()


def main():
    image = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        dossier = Path(dossier).resolve()
        publiee = dossier / "v99.0"
        publiee.mkdir()
        shutil.copy(image, publiee)
        somme = hashlib.sha256(image.read_bytes()).hexdigest()
        (publiee / "SHA256SUMS.txt").write_text(f"{somme}  {image.name}\n", "utf-8")

        app = dossier / "Mes applications" / "Vigie.app"
        programme = app / "Contents" / "MacOS" / "Vigie"
        programme.parent.mkdir(parents=True)
        programme.write_text("ancienne version")
        sys.executable, maj.INSTALLEE = str(programme), True
        maj.TELECHARGEMENTS = dossier.as_uri() + "/v{version}/"
        if not maj.installable():
            raise SystemExit("Vigie ne se croit pas capable de se mettre à jour.")
        maj.installer("99.0")
        subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)], check=True)
        if list(app.parent.iterdir()) != [app]:
            raise SystemExit("Il reste des fichiers de la mise à jour.")
        maj.relancer()
        limite = time.monotonic() + 60
        while not ouvertes(programme):
            if time.monotonic() > limite:
                raise SystemExit("Vigie ne se rouvre pas après sa mise à jour.")
            time.sleep(0.5)
        time.sleep(8)
        processus = ouvertes(programme)
        if not processus:
            raise SystemExit("La version mise à jour se referme aussitôt.")
        subprocess.run(["screencapture", "-x", str(RACINE / "connexion.png")], check=False)
        subprocess.run(["kill", "-9", *processus], check=False)
    print("Vigie.app remplacée et rouverte par sa mise à jour.")


if __name__ == "__main__":
    main()
