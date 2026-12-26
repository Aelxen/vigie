import argparse
import logging
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QDialog

from . import VERSION, journal, maj, plantage
from .api import API, Client
from .demo import ClientDemo
from .dialogues import Authentification
from .fenetre import Fenetre, icone_application
from .reglages import Reglages, dossier
from .systeme import MACOS
from .taches import Executeur
from .theme import accorder, feuille


def authentifier(client, reglages):
    """Montre la fenêtre d'authentification ; None si elle est fermée sans choix."""
    executeur = Executeur()
    boite = Authentification(client, reglages, executeur)
    boite.setStyleSheet(feuille(accorder(**reglages.apparence())))
    accepte = boite.exec() == QDialog.DialogCode.Accepted
    executeur.arreter()  # la boîte le garde : le détruire attendrait ses requêtes
    return boite if accepte else None


def annoncer_ouverture():
    """Dit à Vigie.pyw de fermer sa fenêtre de démarrage."""
    temoin = os.environ.pop("VIGIE_TEMOIN", None)
    if temoin:
        Path(temoin).unlink(missing_ok=True)


def diagnostiquer():
    """Zéro si les deux sites sont joignables ; un refus du serveur est déjà une réponse."""
    print(f"Vigie {VERSION}")
    echecs = 0
    for nom, adresse in (("Wikipédia", API), ("GitHub", maj.DEPOT)):
        requete = urllib.request.Request(adresse, headers={"User-Agent": f"Vigie/{VERSION}"})
        try:
            urllib.request.urlopen(requete, timeout=15).close()
        except urllib.error.HTTPError as e:
            print(f"{nom} : joignable (HTTP {e.code})")
        except OSError as e:
            echecs += 1
            print(f"{nom} : injoignable ({e})")
        else:
            print(f"{nom} : joignable")
    return int(echecs > 0)


def quitter(code):
    """Met fin au programme sans attendre les lectures en cours.

    Fenetre.closeEvent a déjà attendu les publications et enregistré les réglages. Une
    sortie ordinaire figerait Vigie jusqu'à 30 secondes, puis arrêterait Python sous des
    fils encore actifs, ce qui peut planter.
    """
    plantage.oublier()
    logging.shutdown()
    for flux in (sys.stdout, sys.stderr):
        if flux:  # absents d'une application Windows sans console
            flux.flush()
    os._exit(code)


def regler_taille(taille):
    """Agrandit ou réduit toute l'interface ; Qt ne lit ce facteur qu'à son démarrage."""
    if taille != 100:
        os.environ["QT_SCALE_FACTOR"] = str(taille / 100)
        os.environ["VIGIE_TAILLE"] = "1"
    elif os.environ.pop("VIGIE_TAILLE", None):  # héritée de la Vigie qui vient de se relancer
        os.environ.pop("QT_SCALE_FACTOR", None)


def main():
    options = argparse.ArgumentParser(prog="vigie", description="Surveillance de frwiki")
    options.add_argument("--demo", action="store_true", help="données inventées, sans connexion")
    options.add_argument("--diagnostic", action="store_true",
                         help="dit si Wikipédia et GitHub répondent, sans ouvrir de fenêtre")
    arguments = options.parse_args()
    if arguments.diagnostic:
        return diagnostiquer()

    plantage.proteger()
    dossier().mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=dossier() / "vigie.log", filemode="w", level=logging.WARNING, encoding="utf-8",
        format="%(asctime)s %(levelname)s %(message)s",
    )
    journal.brancher()
    sys.excepthook = lambda *e: logging.error("Erreur non gérée", exc_info=e)

    if sys.platform == "win32":  # sinon la barre des tâches montre l'icône de Python
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Vigie.frwiki")

    if sys.platform == "linux":
        # Utile seulement là où Qt dessine la barre de titre : l'autre modèle ignore le double-clic.
        os.environ.setdefault("QT_WAYLAND_DECORATION", "adwaita")

    if MACOS:
        # Un point y vaut un pixel, contre 1,33 ailleurs : l'interface serait trop petite.
        os.environ.setdefault("QT_FONT_DPI", "96")

    reglages = Reglages.charger()
    regler_taille(reglages.taille)
    app = QApplication(["vigie"])
    app.setStyle("Fusion")
    app.setApplicationName("Vigie")
    app.setDesktopFileName("vigie")  # sous Linux, relie la fenêtre à son icône du menu
    client = ClientDemo() if arguments.demo else Client(reglages.utilisateur.split("@")[0])
    if not (MACOS and maj.INSTALLEE):  # l'application a déjà la sienne, plus nette
        app.setWindowIcon(icone_application())
    # Fermer la fenêtre d'authentification ne doit pas mettre fin au programme.
    app.setQuitOnLastWindowClosed(False)
    QTimer.singleShot(0, annoncer_ouverture)  # dès que la première fenêtre s'affiche
    plantage.surveiller(dossier())
    boite = None
    if not arguments.demo:
        boite = authentifier(client, reglages)
        if boite is None:
            quitter(0)
    fenetre = Fenetre(client, reglages, demo=arguments.demo)
    fenetre.show()
    app.setQuitOnLastWindowClosed(True)
    fenetre.demarrer()
    if boite and boite.non_gardee:
        fenetre.signaler_non_gardee()
    if maj.mal_placee():
        fenetre.signaler_emplacement()
    rapport = plantage.reprendre(dossier())
    if rapport:
        fenetre.signaler_plantage(rapport)
    if not arguments.demo:
        QTimer.singleShot(500, fenetre.annoncer_nouveautes)
    quitter(app.exec())


if __name__ == "__main__":
    sys.exit(main())
