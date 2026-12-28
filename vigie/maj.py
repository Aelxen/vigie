"""Mises à jour depuis GitHub. Rien n'est installé sans l'accord de l'opérateur."""

import hashlib
import http.client
import logging
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

from . import VERSION, journal
from .api import ErreurApi

DEPOT = "https://github.com/Aelxen/vigie"
FICHIER_VERSION = (
    "https://api.github.com/repos/Aelxen/vigie/contents/vigie/__init__.py?ref=main"
)
JOURNAL = "https://api.github.com/repos/Aelxen/vigie/contents/CHANGELOG.md?ref=main"
PUBLICATIONS = DEPOT + "/releases/latest"
DERNIERE_PUBLICATION = "https://api.github.com/repos/Aelxen/vigie/releases/latest"
TELECHARGEMENTS = DEPOT + "/releases/download/v{version}/"
ARCHIVE = DEPOT + "/archive/refs/heads/main.zip"
WINDOWS = sys.platform == "win32"
MACOS = sys.platform == "darwin"
# À part, car les versions d'avant la 1.19.0 prendraient le paquet ARM de la liste commune.
SOMMES = ("SHA256SUMS-arm64.txt" if sys.platform == "linux" and platform.machine() == "aarch64"
          else "SHA256SUMS.txt")
INSTALLEE = getattr(sys, "frozen", False)  # posée par un installateur, sans dépôt Git
RACINE = Path(__file__).resolve().parent.parent
LANCEUR = "Vigie.pyw"
reportees = set()  # versions remises à plus tard, jusqu'à la fermeture de Vigie
avancement = None  # octets reçus et taille attendue (0 si inconnue) du téléchargement en cours


def _lire_version(texte):
    m = re.search(r'^VERSION = "(\d+(?:\.\d+)*)"', texte, re.MULTILINE)
    if not m:
        raise ErreurApi("Numéro de version introuvable")
    return m[1]


def _lire_publication(texte):
    m = re.search(r'"tag_name":\s*"v(\d+(?:\.\d+)*)"', texte)
    if not m:
        raise ErreurApi("Numéro de version introuvable")
    return m[1]


def _rang(version):
    return tuple(int(n) for n in version.split("."))


def plus_recente(version, que=VERSION):
    return _rang(version) > _rang(que)


def derniere_version():
    """Version publiée sur GitHub. Aucune information sur le compte n'est envoyée."""
    # Un installateur n'est prêt que quelques minutes après le code.
    requete = urllib.request.Request(DERNIERE_PUBLICATION if INSTALLEE else FICHIER_VERSION, headers={
        "User-Agent": f"Vigie/{VERSION}",
        "Accept": "application/vnd.github+json" if INSTALLEE else "application/vnd.github.raw",
    })
    try:
        with (journal.requete("GitHub", "recherche de la dernière version"),
              urllib.request.urlopen(requete, timeout=10) as r):
            texte = r.read(200_000).decode("utf-8", "replace")
        version = _lire_publication(texte) if INSTALLEE else _lire_version(texte)
    except OSError as e:
        logging.warning("Recherche de mise à jour : %s", e)
        raise ErreurApi("GitHub ne répond pas") from e
    if plus_recente(version):
        journal.noter("GitHub", f"la version {version} est disponible", "direct")
    else:
        journal.noter("GitHub", f"Vigie est à jour ({VERSION})")
    return version


def lire_journal():
    """Journal des versions tel qu'il est sur GitHub, avec ses dernières corrections."""
    requete = urllib.request.Request(JOURNAL, headers={
        "User-Agent": f"Vigie/{VERSION}", "Accept": "application/vnd.github.raw"})
    try:
        with (journal.requete("GitHub", "lecture du journal des versions"),
              urllib.request.urlopen(requete, timeout=10) as r):
            return r.read(1_000_000).decode("utf-8")
    except (OSError, http.client.HTTPException, UnicodeDecodeError) as e:
        logging.warning("Journal des versions : %s", e)
        raise ErreurApi("Journal des versions non lu sur GitHub") from e


def _paquet():
    """Sorte de fichier d'où vient cette copie sous Linux : deb, rpm ou appimage."""
    try:
        return Path(sys.executable).with_name("paquet").read_text("utf-8").strip()
    except OSError:  # paquet d'avant la 1.6.0
        return "deb"


def _gestionnaire():
    """Programme qui remplace le paquet, et ses arguments."""
    if _paquet() != "rpm":
        return ["apt-get", "install", "-y"]  # apt-get refuse --assumeyes
    if shutil.which("dnf") or not shutil.which("zypper"):
        return ["dnf", "install", "-y"]
    # openSUSE. Le paquet n'est pas signé, mais son empreinte vient d'être vérifiée.
    return ["zypper", "--non-interactive", "install", "--allow-unsigned-rpm"]


def appimage():
    """Fichier AppImage ouvert par l'opérateur ; None pour une autre copie.

    La variable seule ne suffit pas : une autre AppImage a pu ouvrir Vigie.
    """
    fichier = os.environ.get("APPIMAGE")
    if not (INSTALLEE and fichier and not WINDOWS and not MACOS and _paquet() == "appimage"):
        return None
    return Path(fichier).resolve()  # un lien reste en place, seul le fichier change


def _application():
    """Le dossier Vigie.app ouvert, sous macOS."""
    return Path(sys.executable).resolve().parents[2]


def mal_placee():
    """Vrai pour une Vigie.app ouverte là où elle ne pourra jamais être remplacée."""
    return bool(INSTALLEE and MACOS and not installable())


def installable():
    """Faux si Vigie ne peut que renvoyer vers la page des versions."""
    if INSTALLEE:  # sous Linux, pkexec demande le mot de passe d'administrateur
        if WINDOWS:
            return True
        if MACOS:
            # Une application pas encore déplacée s'ouvre depuis une copie en lecture seule.
            app = _application()
            return ("AppTranslocation" not in app.parts and os.access(app, os.W_OK)
                    and os.access(app.parent, os.W_OK))
        if _paquet() == "appimage":
            fichier = appimage()
            return bool(fichier and fichier.is_file() and os.access(fichier.parent, os.W_OK))
        return all(shutil.which(p) for p in ("pkexec", _gestionnaire()[0]))
    return (RACINE / ".git").exists() or (
        (RACINE / LANCEUR).exists() and os.access(RACINE, os.W_OK))


def installer(version):
    """Installe `version`. L'appelant ferme ensuite Vigie, puis `relancer` la rouvre."""
    journal.noter("GitHub", f"installation de la version {version}")
    if INSTALLEE:
        _installer_publication(version)
    elif (RACINE / ".git").exists():
        _tirer(version)
    else:
        _remplacer_copie(version)


def _tirer(version):
    """Amène le dépôt Git à `version`, sans toucher aux changements locaux."""
    try:
        r = subprocess.run(
            ["git", "-C", str(RACINE), "pull", "--ff-only", "--quiet"],
            capture_output=True, timeout=120, stdin=subprocess.DEVNULL,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except FileNotFoundError as e:
        raise ErreurApi("Git est introuvable sur cet ordinateur") from e
    except subprocess.TimeoutExpired as e:
        raise ErreurApi("Le téléchargement n'a pas abouti") from e
    if r.returncode:
        logging.warning("git pull : %s", r.stderr.decode("utf-8", "replace"))
        raise ErreurApi("Git a refusé la mise à jour, tes fichiers n'ont pas changé. "
                        "Détails dans vigie.log")
    if plus_recente(version, _lire_version((RACINE / "vigie" / "__init__.py").read_text("utf-8"))):
        raise ErreurApi(f"Git n'a pas apporté la version {version}")


def _telecharger(adresse, cible):
    """Copie `adresse` dans `cible` et rend son empreinte SHA-256."""
    global avancement
    empreinte = hashlib.sha256()
    requete = urllib.request.Request(adresse, headers={"User-Agent": f"Vigie/{VERSION}"})
    try:
        with (journal.requete("GitHub", f"téléchargement de {cible.name}"),
              urllib.request.urlopen(requete, timeout=30) as r, open(cible, "wb") as f):
            recus, taille = 0, getattr(r, "length", None) or 0
            while bloc := r.read(1 << 18):
                f.write(bloc)
                empreinte.update(bloc)
                recus += len(bloc)
                avancement = recus, taille
    except (OSError, http.client.HTTPException) as e:
        logging.warning("Téléchargement de %s : %s", adresse, e)
        raise ErreurApi("Le téléchargement n'a pas abouti") from e
    finally:
        avancement = None
    return empreinte.hexdigest()


def _installer_publication(version):
    """Télécharge l'installateur du système, le vérifie et l'ouvre."""
    # L'installateur Windows sert encore après la fermeture de Vigie : le prochain l'efface.
    for ancien in Path(tempfile.gettempdir()).glob("vigie-installateur-*"):
        shutil.rmtree(ancien, ignore_errors=True)
    travail = Path(tempfile.mkdtemp(prefix="vigie-installateur-"))  # à ce compte seul
    base = TELECHARGEMENTS.format(version=version)
    sommes = travail / SOMMES
    _telecharger(base + sommes.name, sommes)
    paquet = "exe" if WINDOWS else "dmg" if MACOS else _paquet()
    suffixe = ".AppImage" if paquet == "appimage" else f".{paquet}"
    attendue = nom = None
    for ligne in sommes.read_text("utf-8").splitlines():
        somme, _, fichier = ligne.partition(" ")
        fichier = fichier.strip().lstrip("*")
        if re.fullmatch(r"[\w.-]+", fichier) and fichier.endswith(suffixe):
            attendue, nom = somme.lower(), fichier
    if not nom:
        raise ErreurApi(f"La version {version} n'a pas d'installateur pour ce système")
    if _telecharger(base + nom, travail / nom) != attendue:
        (travail / nom).unlink()
        raise ErreurApi("Le fichier reçu est abîmé, rien n'a été installé")
    if WINDOWS:
        ouvrir_installateur(travail / nom, os.getpid())
    elif paquet in ("appimage", "dmg"):
        remplacer = _remplacer_appimage if paquet == "appimage" else _remplacer_application
        remplacer(travail / nom)
        shutil.rmtree(travail, ignore_errors=True)
    else:
        _installer_paquet(travail / nom)
        shutil.rmtree(travail, ignore_errors=True)


def ouvrir_installateur(fichier, processus):
    """L'installateur attend la fin de `processus`, remplace Vigie, puis la rouvre."""
    import ctypes
    noyau = ctypes.windll.kernel32
    # Sans cela, l'installateur chercherait ses bibliothèques dans le dossier à remplacer.
    noyau.SetDllDirectoryW(None)
    try:
        subprocess.Popen([str(fichier), "/SILENT", "/NORESTART", "/FORCECLOSEAPPLICATIONS",
                          f"/ATTENDRE={processus}"],
                         cwd=fichier.parent, env=_environnement())
    except OSError as e:
        logging.warning("Installateur : %s", e)
        raise ErreurApi("Windows a refusé d'ouvrir l'installateur") from e
    finally:
        if INSTALLEE:
            noyau.SetDllDirectoryW(sys._MEIPASS)


def _remplacer_appimage(fichier):
    """Met `fichier` à la place de l'AppImage ouverte, qui garde son nom et son dossier."""
    cible = appimage()
    provisoire = cible.with_name(f".{cible.name}.nouveau")
    try:
        # Copié à côté puis renommé : une copie interrompue laisse l'ancienne version intacte.
        shutil.copyfile(fichier, provisoire)
        provisoire.chmod(cible.stat().st_mode | 0o100)
        os.replace(provisoire, cible)
    except OSError as e:
        logging.warning("Remplacement de l'AppImage : %s", e)
        try:
            provisoire.unlink(missing_ok=True)
        except OSError:
            pass
        raise ErreurApi(f"Le fichier {cible} n'a pas pu être remplacé") from e


def _remplacer_application(image):
    """Copie la Vigie.app de l'image disque à la place de celle qui est ouverte."""
    app = _application()
    nouvelle, ancienne = app.with_name(".Vigie nouvelle.app"), app.with_name(".Vigie ancienne.app")
    montage = image.with_name("image")
    montage.mkdir()

    def lancer(*commande):
        subprocess.run([str(c) for c in commande], check=True, capture_output=True, timeout=300,
                       stdin=subprocess.DEVNULL, env=_environnement())

    try:
        for reste in (nouvelle, ancienne):  # d'une mise à jour interrompue
            shutil.rmtree(reste, ignore_errors=True)
        lancer("hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", montage, image)
        try:
            lancer("ditto", montage / "Vigie.app", nouvelle)
        finally:
            lancer("hdiutil", "detach", "-force", montage)
        os.rename(app, ancienne)
        try:
            os.rename(nouvelle, app)
        except OSError:
            os.rename(ancienne, app)
            raise
    except (OSError, subprocess.SubprocessError) as e:
        logging.warning("Remplacement de Vigie.app : %s %s", e, getattr(e, "stderr", None) or "")
        shutil.rmtree(nouvelle, ignore_errors=True)
        raise ErreurApi("Vigie n'a pas pu être remplacée. Autorise-la dans Réglages Système > "
                        "Confidentialité et sécurité > Gestion des apps, puis réessaie") from e
    shutil.rmtree(ancienne, ignore_errors=True)


def _installer_paquet(fichier):
    programme, *arguments = _gestionnaire()
    # Le fichier reste en place après un échec : la commande marche telle quelle.
    options = " ".join(a for a in arguments if a not in ("-y", "--non-interactive"))
    a_la_main = f"À la main, dans un terminal : sudo {programme} {options} {fichier}"
    try:
        r = subprocess.run(["pkexec", programme, *arguments, str(fichier)],
                           capture_output=True, timeout=900, stdin=subprocess.DEVNULL,
                           env=_environnement())
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ErreurApi(f"Le paquet n'a pas pu être installé. {a_la_main}") from e
    if r.returncode in (126, 127):  # mot de passe refusé, ou demande fermée
        raise ErreurApi("Installation annulée : le mot de passe d'administrateur est "
                        f"nécessaire. {a_la_main}")
    # zypper rend 100 à 106 après une installation réussie, par exemple s'il faut redémarrer.
    if r.returncode and not (programme == "zypper" and 100 <= r.returncode <= 106):
        logging.warning("%s : %s", programme, r.stderr.decode("utf-8", "replace"))
        raise ErreurApi(f"Le paquet n'a pas pu être installé, détails dans vigie.log. {a_la_main}")


def _environnement():
    """Celui d'un programme indépendant, sans les réglages de l'application assemblée."""
    e = {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}
    if INSTALLEE and not WINDOWS:
        origine = e.pop("LD_LIBRARY_PATH_ORIG", None)
        e.pop("LD_LIBRARY_PATH", None)
        if origine:
            e["LD_LIBRARY_PATH"] = origine
        # Une AppImage pose ces variables pour elle-même.
        ouverte = [e.pop(nom, "") for nom in ("APPDIR", "APPIMAGE", "ARGV0", "OWD")]
        if Path(ouverte[0]).name.startswith("appimage_extracted_"):
            e["APPIMAGE_EXTRACT_AND_RUN"] = "1"  # ce système ne sait pas la monter
    return e


def _remplacer_copie(version):
    """Remplace les fichiers d'une copie venue du zip de GitHub."""
    with tempfile.TemporaryDirectory(prefix="vigie-", ignore_cleanup_errors=True) as dossier:
        archive = Path(dossier) / "vigie.zip"
        _telecharger(ARCHIVE, archive)
        try:
            shutil.unpack_archive(archive, Path(dossier) / "contenu")
            nouvelle, = (Path(dossier) / "contenu").iterdir()
            numero = Path("vigie", "__init__.py")
            if plus_recente(version, _lire_version((nouvelle / numero).read_text("utf-8"))):
                raise ErreurApi(f"GitHub n'a pas encore la version {version}")
            fin = (nouvelle / numero).read_bytes()
            (nouvelle / numero).unlink()
            # copyfile garde le droit d'exécution de vigie.sh.
            shutil.copytree(nouvelle, RACINE, copy_function=shutil.copyfile, dirs_exist_ok=True)
            # Le numéro change en dernier : une copie interrompue sera proposée de nouveau.
            (RACINE / numero).write_bytes(fin)
        except (OSError, ValueError, shutil.Error) as e:
            logging.warning("Remplacement de la copie : %s", e)
            raise ErreurApi("Les fichiers de Vigie n'ont pas pu être remplacés") from e


def relancer():
    """Ouvre la nouvelle version ; l'appelant ferme celle-ci."""
    if INSTALLEE and WINDOWS:
        return  # l'installateur s'en charge
    if not INSTALLEE:  # Vigie.pyw installe aussi les nouveaux composants
        commande = [sys.executable, str(RACINE / LANCEUR)]
    elif MACOS:
        commande = ["open", "-n", str(_application())]
    else:
        commande = [str(appimage() or sys.executable)]
    try:
        subprocess.Popen(commande, cwd=Path.home() if INSTALLEE else RACINE, env=_environnement())
    except OSError as e:  # la mise à jour est faite : il suffira de rouvrir Vigie
        logging.warning("Relance impossible : %s", e)
