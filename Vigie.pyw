"""Démarrage de Vigie : installe ses composants si besoin, puis l'ouvre.

Ce fichier n'utilise que la bibliothèque standard, car l'interface n'est pas encore
installée au premier lancement.
"""

import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from pathlib import Path

RACINE = Path(__file__).resolve().parent
VENV = RACINE / ".venv"
JOURNAL = VENV / "demarrage.log"
WINDOWS = sys.platform == "win32"
FREEBSD = sys.platform.startswith("freebsd")  # PySide6 n'y existe qu'en paquet du système
PYTHON = "https://www.python.org/downloads/"
SANS_CONSOLE = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Mêmes teintes que vigie/styles.py.
CLAIR = {"fond": "#ffffff", "piste": "#e6e9ed", "texte": "#15181d", "discret": "#5a6370",
         "primaire": "#15181d", "sur_primaire": "#ffffff", "eleve": "#c4281c"}
SOMBRE = {"fond": "#15181c", "piste": "#292e35", "texte": "#eceef1", "discret": "#99a2ae",
          "primaire": "#f0f2f5", "sur_primaire": "#101317", "eleve": "#ff7a6e"}


class Echec(Exception):
    """Message à montrer ; `lien` désigne la page qui permet d'y remédier."""

    def __init__(self, message, lien=None):
        super().__init__(message)
        self.lien = lien


def version():
    texte = (RACINE / "vigie" / "__init__.py").read_text("utf-8")
    return re.search(r'VERSION = "([^"]+)"', texte)[1]


def executable(nom):
    if FREEBSD:
        return Path(sys.executable)
    return VENV / ("Scripts" if WINDOWS else "bin") / (nom + (".exe" if WINDOWS else ""))


# Ce que des distributions Linux n'installent pas d'office : (indice dans la sortie, message).
VENV_ABSENT = [
    ("ensurepip", "Il manque un paquet de Python. Sous Debian, Ubuntu ou Mint, lance "
                  "« sudo apt install python3-venv » dans un terminal."),
]
QT_INCOMPLET = [
    ("xcb-cursor", "Il manque la bibliothèque xcb-cursor. Sous Debian, Ubuntu ou Mint, lance "
                   "« sudo apt install libxcb-cursor0 » dans un terminal ; sous Fedora, "
                   "« sudo dnf install xcb-util-cursor »."),
]


def paquets_freebsd():
    """Commande qui installe ce dont Vigie a besoin, pour le Python en cours."""
    py = f"py{sys.version_info[0]}{sys.version_info[1]}"
    return f"sudo pkg install {py}-pyside6 {py}-keyring {py}-tkinter"


def expliquer(sortie, causes):
    return next((message for indice, message in causes if indice in sortie), None)


class Demarrage:
    """Étapes du lancement. `dire(étape, détail)` reçoit l'avancement."""

    def __init__(self, dire, arguments=()):
        self.dire, self.arguments = dire, list(arguments)
        self.processus = None
        self.annule = False

    def executer(self):
        if sys.version_info < (3, 10):
            raise Echec("Vigie a besoin de Python 3.10 ou plus récent.", PYTHON)
        if FREEBSD:
            self._verifier_composants()
        elif not self._a_jour():
            self._installer()
        self._ouvrir()

    def annuler(self):
        self.annule = True
        if self.processus and self.processus.poll() is None:
            self.processus.kill()

    def _verifier_composants(self):
        self.dire("Vérification des composants", "")
        VENV.mkdir(exist_ok=True)  # pour le journal
        self._suivre([sys.executable, "-c", "import PySide6.QtWidgets, keyring"],
                     f"Il manque des composants. Dans un terminal, lance "
                     f"« {paquets_freebsd()} », puis rouvre Vigie.")

    def _a_jour(self):
        try:
            return ((VENV / "installe.txt").read_text("utf-8")
                    == (RACINE / "requirements.txt").read_text("utf-8")
                    and self._venv_utilisable())
        except OSError:
            return False

    def _venv_utilisable(self):
        """Faux aussi quand le Python qui a servi à le créer a été désinstallé."""
        try:
            return subprocess.run([str(executable("python")), "-c", ""], timeout=60,
                                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL,
                                  creationflags=SANS_CONSOLE).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False

    def _installer(self):
        if not self._venv_utilisable():
            self.dire("Préparation du dossier de Vigie", "Première ouverture")
            # python.exe sans fenêtre plutôt que pythonw.exe : les programmes qu'il
            # lance à son tour ouvriraient sinon chacun un terminal.
            python = Path(sys.executable)
            if python.name.lower() == "pythonw.exe":
                python = python.with_name("python.exe")
            self._suivre([python, "-m", "venv", "--clear", VENV],
                         "Le dossier de Vigie n'a pas pu être préparé.", VENV_ABSENT)
        self.dire("Installation des composants", "Quelques minutes selon ta connexion")
        self._suivre([executable("python"), "-m", "pip", "install", "--no-input",
                      "--disable-pip-version-check", "--progress-bar", "off",
                      "-r", RACINE / "requirements.txt"],
                     "L'installation n'a pas abouti. Vérifie ta connexion.")
        (VENV / "installe.txt").write_text(
            (RACINE / "requirements.txt").read_text("utf-8"), "utf-8")

    def _suivre(self, commande, message, causes=()):
        lignes = []
        try:
            self.processus = subprocess.Popen(
                [str(c) for c in commande], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                creationflags=SANS_CONSOLE, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            if self.annule:
                self.processus.kill()
            for ligne in self.processus.stdout:
                lignes.append(ligne)
                m = re.match(r"\s*Downloading (\w+)\S* \(([\d.]+) ([kM])B\)", ligne)
                if m:
                    taille = m[2].replace(".", ",")
                    self.dire(None, f"Téléchargement de {m[1].replace('_', '-')} "
                                    f"({taille} {m[3]}o)")
                elif ligne.startswith("Installing collected"):
                    self.dire(None, "Copie des fichiers")
            code = self.processus.wait()
        except OSError as e:
            code, lignes = 1, [str(e)]
        if code:
            sortie = "".join(lignes)
            self._journaliser(sortie)
            raise Echec(expliquer(sortie, causes) or message)

    def _journaliser(self, texte):
        try:
            VENV.mkdir(exist_ok=True)
            JOURNAL.write_text(texte, "utf-8")
        except OSError:
            pass

    def _ouvrir(self):
        if self.annule:
            return
        self.dire("Ouverture", "")
        # Vigie efface ce fichier quand sa première fenêtre est à l'écran.
        descripteur, temoin = tempfile.mkstemp(prefix="vigie-")
        os.close(descripteur)
        temoin = Path(temoin)
        try:
            with open(JOURNAL, "w", encoding="utf-8") as journal:
                self.processus = subprocess.Popen(
                    [str(executable("pythonw" if WINDOWS else "python")), "-m", "vigie",
                     *self.arguments],
                    cwd=str(RACINE), stdin=subprocess.DEVNULL, stdout=journal, stderr=journal,
                    env={**os.environ, "VIGIE_TEMOIN": str(temoin)})
            limite = time.monotonic() + 60
            while temoin.exists() and time.monotonic() < limite:
                if self.processus.poll() is not None:
                    if self.processus.returncode and not self.annule:
                        raise Echec(expliquer(JOURNAL.read_text("utf-8", "replace"), QT_INCOMPLET)
                                    or "Vigie s'est arrêtée avant de s'ouvrir.")
                    return
                time.sleep(0.05)
        except OSError as e:
            self._journaliser(str(e))
            raise Echec("Vigie n'a pas pu s'ouvrir.") from e
        finally:
            temoin.unlink(missing_ok=True)


def theme():
    """Thème choisi dans Vigie, sinon celui de Windows."""
    try:
        base = Path(os.environ.get("APPDATA") or os.environ.get("XDG_CONFIG_HOME")
                    or Path.home() / ("Library/Application Support" if sys.platform == "darwin"
                                     else ".config"))
        choix = json.loads((base / "Vigie" / "reglages.json").read_text("utf-8"))["theme"]
    except (OSError, ValueError, KeyError, TypeError):
        choix = "systeme"
    if choix == "systeme" and WINDOWS:
        import winreg
        try:
            with winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as cle:
                clair = winreg.QueryValueEx(cle, "AppsUseLightTheme")[0]
            choix = "clair" if clair else "sombre"
        except OSError:
            pass
    return SOMBRE if choix in ("sombre", "nuit", "contraste_sombre") else CLAIR


class Fenetre:
    LARGEUR, HAUTEUR = 420, 196

    def __init__(self, tk, arguments):
        from tkinter import font

        self.arguments = arguments
        self.messages = queue.Queue()
        self.demarrage = None
        self.anime = False
        self.position = 0.0
        c = self.c = theme()
        self.racine = r = tk.Tk(className="Vigie")
        r.withdraw()
        e = self.echelle = max(1.0, r.winfo_fpixels("1i") / 96)
        r.title("Vigie")
        r.configure(bg=c["fond"])
        r.resizable(False, False)
        r.protocol("WM_DELETE_WINDOW", self.fermer)
        self.image = tk.PhotoImage(master=r, file=str(RACINE / "vigie" / "vigie.png"))
        self.logo = self.image if e >= 1.5 else self.image.subsample(2)
        r.iconphoto(True, self.image)

        famille = "Segoe UI" if WINDOWS else "Inter"

        def police(taille, gras=False):  # taille négative : en pixels
            return font.Font(root=r, family=famille, size=-round(taille * e),
                             weight="bold" if gras else "normal")

        self.polices = [police(20, True), police(13), police(14, True)]
        marge = round(24 * e)
        cadre = tk.Frame(r, bg=c["fond"])
        cadre.pack(fill="both", expand=True, padx=marge, pady=marge)
        haut = tk.Frame(cadre, bg=c["fond"])
        haut.pack(fill="x")
        tk.Label(haut, image=self.logo, bg=c["fond"], bd=0).pack(side="left")
        tk.Label(haut, text="Vigie", bg=c["fond"], fg=c["texte"],
                 font=self.polices[0]).pack(side="left", padx=(round(12 * e), round(6 * e)))
        tk.Label(haut, text=version(), bg=c["fond"], fg=c["discret"],
                 font=self.polices[1]).pack(side="left")
        self.etape = tk.Label(cadre, bg=c["fond"], fg=c["texte"], font=self.polices[2],
                              anchor="w", justify="left",
                              wraplength=round((self.LARGEUR - 48) * e))
        self.etape.pack(fill="x", pady=(round(16 * e), 0))
        self.detail = tk.Label(cadre, bg=c["fond"], fg=c["discret"], font=self.polices[1],
                               anchor="w", justify="left",
                               wraplength=round((self.LARGEUR - 48) * e))
        self.detail.pack(fill="x", pady=(round(2 * e), round(12 * e)))
        self.piste = tk.Canvas(cadre, height=round(4 * e), bg=c["piste"], bd=0,
                               highlightthickness=0)
        self.barre = self.piste.create_rectangle(0, 0, 0, 0, fill=c["texte"], width=0)
        self.actions = tk.Frame(cadre, bg=c["fond"])
        self.principal = self._bouton(tk, c["primaire"], c["sur_primaire"])
        self.principal.pack(side="right")
        self.fermeture = self._bouton(tk, c["fond"], c["texte"])
        self.fermeture.configure(text="Fermer", command=self.fermer)
        self.fermeture.pack(side="right", padx=(0, round(8 * e)))
        largeur, hauteur = round(self.LARGEUR * e), round(self.HAUTEUR * e)
        r.geometry(f"{largeur}x{hauteur}+{(r.winfo_screenwidth() - largeur) // 2}"
                   f"+{(r.winfo_screenheight() - hauteur) // 2}")
        r.bind("<Escape>", lambda _: self.fermer())
        self._teinter_barre()
        r.deiconify()
        self.commencer()

    def _bouton(self, tk, fond, encre):
        return tk.Button(self.actions, bg=fond, fg=encre, activebackground=fond,
                         activeforeground=encre, relief="flat", bd=0, cursor="hand2",
                         font=self.polices[1], padx=round(14 * self.echelle),
                         pady=round(6 * self.echelle), highlightthickness=1,
                         highlightbackground=self.c["fond"], highlightcolor=self.c["discret"])

    def _teinter_barre(self):
        """Barre de titre sombre sous Windows, avec le thème sombre."""
        if WINDOWS and self.c is SOMBRE:
            import ctypes
            self.racine.update_idletasks()
            fenetre = ctypes.windll.user32.GetParent(self.racine.winfo_id())
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                fenetre, 20, ctypes.byref(ctypes.c_int(1)), 4)

    def commencer(self):
        self.actions.pack_forget()
        self.piste.pack(fill="x")
        self.etape.configure(text="Démarrage", fg=self.c["texte"])
        self.detail.configure(text="")
        self.demarrage = Demarrage(lambda *m: self.messages.put(("dire", m)), self.arguments)
        threading.Thread(target=self._travailler, args=(self.demarrage,), daemon=True).start()
        self.anime = True
        self._animer()
        self._relever()

    def _travailler(self, demarrage):
        try:
            demarrage.executer()
            self.messages.put(("fini", None))
        except Echec as e:
            self.messages.put(("echec", e))
        except Exception as e:  # la fenêtre ne doit pas rester bloquée sans explication
            demarrage._journaliser(repr(e))
            self.messages.put(("echec", Echec("Vigie n'a pas pu démarrer.")))

    def _relever(self):
        while not self.messages.empty():
            quoi, valeur = self.messages.get()
            if quoi == "fini":
                self.racine.destroy()
                return
            if quoi == "echec":
                self._montrer_echec(valeur)
                return
            etape, detail = valeur
            if etape:
                self.etape.configure(text=etape)
            self.detail.configure(text=detail)
        self.racine.after(40, self._relever)

    def _animer(self):
        if not self.anime:
            return
        largeur, hauteur = self.piste.winfo_width(), self.piste.winfo_height()
        self.position = (self.position + 0.012) % 1.3
        debut = (self.position - 0.3) * largeur
        self.piste.coords(self.barre, debut, 0, debut + 0.3 * largeur, hauteur)
        self.racine.after(16, self._animer)

    def _montrer_echec(self, echec):
        self.anime = False
        self.piste.pack_forget()
        self.etape.configure(text=str(echec), fg=self.c["eleve"])
        if echec.lien:
            self.detail.configure(text="Installe-le, puis ouvre Vigie de nouveau.")
            self.principal.configure(text="Télécharger Python",
                                     command=lambda: webbrowser.open(echec.lien))
        else:
            self.detail.configure(text=f"Détails dans {JOURNAL.relative_to(RACINE)}")
            self.principal.configure(text="Réessayer", command=self.commencer)
        self.actions.pack(fill="x")
        self.principal.focus_set()

    def fermer(self):
        """Interrompt l'installation en cours ; elle reprendra au prochain lancement."""
        self.anime = False
        self.demarrage.annuler()
        self.racine.destroy()


def main():
    if WINDOWS:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Vigie.frwiki")
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    try:
        import tkinter
    except ImportError:  # composant facultatif de Python : on démarre sans fenêtre
        try:
            Demarrage(lambda *m: sys.stderr and print(*filter(None, m), sep=" : ",
                                                      file=sys.stderr),
                      sys.argv[1:]).executer()
        except Echec as e:
            if WINDOWS:
                ctypes.windll.user32.MessageBoxW(None, str(e), "Vigie", 0x10)
            else:
                print(e, file=sys.stderr)
                if shutil.which("notify-send"):  # lancée du menu, Vigie n'a pas de terminal
                    subprocess.run(["notify-send", "Vigie", str(e)], check=False)
            return 1
        return 0
    Fenetre(tkinter, sys.argv[1:]).racine.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
