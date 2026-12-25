import argparse
import logging
import sys

from PySide6.QtWidgets import QApplication, QDialog

from .api import Client
from .demo import ClientDemo
from .dialogues import Authentification
from .fenetre import Fenetre, icone_application
from .reglages import Reglages, dossier
from .taches import Executeur
from .theme import accorder, feuille


def authentifier(client, reglages):
    """Montre la fenêtre d'authentification ; None si elle est fermée sans choix."""
    executeur = Executeur()
    boite = Authentification(client, reglages, executeur)
    boite.setStyleSheet(feuille(accorder(reglages.theme)))
    boite.reprendre()
    accepte = boite.exec() == QDialog.DialogCode.Accepted
    executeur.arreter()
    return boite if accepte else None


def main():
    options = argparse.ArgumentParser(prog="vigie", description="Surveillance de frwiki")
    options.add_argument("--demo", action="store_true", help="données inventées, sans connexion")
    arguments = options.parse_args()

    dossier().mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=dossier() / "vigie.log", filemode="w", level=logging.WARNING, encoding="utf-8",
        format="%(asctime)s %(levelname)s %(message)s",
    )
    sys.excepthook = lambda *e: logging.error("Erreur non gérée", exc_info=e)

    if sys.platform == "win32":  # sinon la barre des tâches montre l'icône de Python
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Vigie.frwiki")

    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setApplicationName("Vigie")
    reglages = Reglages.charger()
    client = ClientDemo() if arguments.demo else Client(reglages.utilisateur.split("@")[0])
    app.setWindowIcon(icone_application())
    # Fermer la fenêtre d'authentification ne doit pas mettre fin au programme.
    app.setQuitOnLastWindowClosed(False)
    boite = None
    if not arguments.demo:
        boite = authentifier(client, reglages)
        if boite is None:
            return 0
    fenetre = Fenetre(client, reglages, demo=arguments.demo)
    fenetre.show()
    app.setQuitOnLastWindowClosed(True)
    fenetre.demarrer()
    if boite and boite.non_gardee:
        fenetre.signaler_non_gardee()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
