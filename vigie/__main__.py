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
from .admins.fenetre import FenetreAdmins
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
    if not (MACOS and maj.INSTALLEE):  # l'application a déjà la sienne, plus nette
        app.setWindowIcon(icone_application())
    QTimer.singleShot(0, annoncer_ouverture)  # dès que la première fenêtre s'affiche
    plantage.surveiller(dossier())
    premiere = True
    while True:
        fenetre = ouvrir(app, reglages, arguments.demo, premiere)
        code = app.exec() if fenetre else 0
        if not fenetre or not fenetre.reconnecter:
            quitter(code)
        fenetre.client.identifier("")  # oublie la session et le mot de passe
        _fermees.append(fenetre)
        premiere = False


_fermees = []  # détruire une fenêtre attendrait ses dernières requêtes


def ouvrir(app, reglages, demo, premiere):
    """Connexion, puis fenêtre du mode choisi ; None si la connexion est refusée."""
    client = ClientDemo() if demo else Client(reglages.utilisateur.split("@")[0])
    boite = None
    if not demo:
        # Fermer la fenêtre d'authentification ne doit pas mettre fin au programme.
        app.setQuitOnLastWindowClosed(False)
        boite = authentifier(client, reglages)
        if boite is None:
            return None
    admins = boite is not None and boite.mode == "admins"
    fenetre = FenetreAdmins(client, reglages) if admins else Fenetre(client, reglages, demo=demo)
    fenetre.show()
    app.setQuitOnLastWindowClosed(True)
    fenetre.demarrer()
    if not admins:
        signaler(fenetre, boite, demo, premiere)
    return fenetre


def signaler(fenetre, boite, demo, premiere):
    """Ce que la fenêtre de surveillance doit dire à son ouverture."""
    if boite and boite.non_gardee:
        fenetre.signaler_non_gardee()
    if not premiere:
        return
    if maj.mal_placee():
        fenetre.signaler_emplacement()
    rapport = plantage.reprendre(dossier())
    if rapport:
        fenetre.signaler_plantage(rapport)
    if not demo:
        QTimer.singleShot(500, fenetre.annoncer_nouveautes)


if __name__ == "__main__":
    sys.exit(main())
