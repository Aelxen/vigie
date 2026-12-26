"""Sous Linux, en administrateur : Vigie enlevée, puis remise par sa propre mise à jour.

`essayer_paquet.py <paquet>` fait suivre l'installation déjà faite du même paquet. Le vrai
apt-get, dnf ou zypper travaille ; seule la demande de mot de passe de pkexec est remplacée.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from vigie import maj  # noqa: E402

APPLICATION = Path("/opt/vigie/Vigie")


def main():
    paquet = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as dossier:
        pkexec = Path(dossier, "pkexec")
        pkexec.write_text('#!/bin/sh\nexec "$@"\n')
        pkexec.chmod(0o755)
        os.environ["PATH"] = f"{dossier}:{os.environ['PATH']}"
        # Le marqueur du paquet dit à Vigie quel programme utiliser : il doit lui survivre.
        copie = Path(dossier, "Vigie")
        shutil.copy(APPLICATION.with_name("paquet"), dossier)
        sys.executable, maj.INSTALLEE = str(copie), True
        if not maj.installable():
            raise SystemExit("Vigie ne se croit pas capable de se mettre à jour.")
        retirer = (["rpm", "-e", "vigie"] if paquet.suffix == ".rpm"
                   else ["dpkg", "--remove", "vigie"])
        subprocess.run(retirer, check=True)
        if APPLICATION.exists():
            raise SystemExit("L'ancien paquet n'a pas été retiré.")
        for _ in range(2):  # deux de suite, comme d'une version à l'autre
            maj._installer_paquet(paquet)
    if not APPLICATION.exists():
        raise SystemExit("Le paquet n'a pas été installé.")
    print("Paquet installé par la mise à jour de Vigie.")


if __name__ == "__main__":
    main()
