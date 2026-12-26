"""Sous Linux : une AppImage remplacée puis rouverte par la mise à jour de Vigie.

`essayer_appimage.py <AppImage>` publie ce fichier dans un dossier, et le fait installer à la
place d'un ancien. Seule l'adresse du téléchargement est remplacée.
"""

import hashlib
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from vigie import maj  # noqa: E402


def main():
    image = Path(sys.argv[1]).resolve()
    ouvertes = []
    lancer = subprocess.Popen

    def suivre(*commande, **options):
        ouvertes.append(lancer(*commande, start_new_session=True, **options))
        return ouvertes[-1]

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        dossier = Path(dossier)
        publiee = dossier / "v99.0"
        publiee.mkdir()
        shutil.copy(image, publiee / "Vigie-x86_64.AppImage")
        somme = hashlib.sha256(image.read_bytes()).hexdigest()
        (publiee / "SHA256SUMS.txt").write_text(f"{somme}  Vigie-x86_64.AppImage\n", "utf-8")
        ancienne = dossier / "Mes logiciels" / "Vigie.AppImage"
        ancienne.parent.mkdir()
        ancienne.write_text("ancienne version")
        ancienne.chmod(0o755)
        temoin = dossier / "temoin"
        temoin.touch()
        (dossier / "paquet").write_text("appimage")

        os.environ.update(APPIMAGE=str(ancienne), APPDIR=str(dossier), VIGIE_TEMOIN=str(temoin),
                          XDG_CONFIG_HOME=str(dossier / "reglages"), QT_QPA_PLATFORM="offscreen")
        sys.executable, maj.INSTALLEE = str(dossier / "Vigie"), True
        maj.TELECHARGEMENTS = dossier.as_uri() + "/v{version}/"
        maj.subprocess.Popen = suivre
        if not maj.installable():
            raise SystemExit("Vigie ne se croit pas capable de se mettre à jour.")
        maj.installer("99.0")
        if ancienne.read_bytes() != image.read_bytes() or len(list(ancienne.parent.iterdir())) != 1:
            raise SystemExit("L'AppImage n'a pas été remplacée proprement.")
        maj.relancer()
        try:
            limite = time.monotonic() + 60
            while temoin.exists():
                if ouvertes[0].poll() is not None or time.monotonic() > limite:
                    raise SystemExit("L'AppImage mise à jour ne se rouvre pas.")
                time.sleep(0.2)
        finally:
            os.killpg(ouvertes[0].pid, signal.SIGKILL)
    print("AppImage remplacée et rouverte par la mise à jour de Vigie.")


if __name__ == "__main__":
    main()
