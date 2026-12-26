"""Fabrique l'installateur du système où il tourne, dans dist/.

Windows : Vigie-<version>-windows.exe, avec Inno Setup.
Linux : vigie_<version>_<architecture>.deb pour Debian, Ubuntu et Mint,
vigie-<version>-1.<architecture>.rpm pour Fedora et openSUSE, Vigie-<architecture>.AppImage
pour les autres distributions. L'architecture est celle de la machine : x86_64 ou ARM.
macOS : Vigie-<version>-macos.dmg, pour les Mac Apple et Intel.
Il faut `pip install -r requirements.txt pyinstaller`, et sous Linux rpmbuild et mksquashfs.

`construire.py --essayer <programme>` vérifie seulement qu'une copie installée s'ouvre.
"""

import hashlib
import os
import platform
import plistlib
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent
DIST = RACINE / "dist"
TRAVAIL = RACINE / "build"
APPLICATION = DIST / "Vigie"
WINDOWS = sys.platform == "win32"
MACOS = sys.platform == "darwin"
APP = DIST / "Vigie.app"
sys.path.insert(0, str(RACINE))

from vigie import VERSION  # noqa: E402
from vigie.bureau import FICHE  # noqa: E402

# Programme placé en tête d'une AppImage : il la monte, puis lance AppRun.
MONTEUR = "https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-"
EMPREINTES_MONTEUR = {
    "x86_64": "2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d",
    "aarch64": "00cbdfcf917cc6c0ff6d3347d59e0ca1f7f45a6df1a428a0d6d8a78664d87444",
}
CONTROLE = """\
Package: vigie
Version: {version}
Section: net
Priority: optional
Architecture: {architecture}
Installed-Size: {taille}
Depends: libc6 (>= {libc}), libgl1, libegl1, libfontconfig1, libdbus-1-3, libxkbcommon-x11-0, libxcb-cursor0, ca-certificates
Maintainer: Aelxen <338240101+Aelxen@users.noreply.github.com>
Homepage: https://github.com/Aelxen/vigie
Description: Surveillance des modifications de Wikipédia en français
 Vigie trie les modifications récentes par risque, montre leur diff, et permet
 de revenir dessus puis d'avertir leur auteur.
"""

# Les bibliothèques de Qt sont dans le paquet : rpm ne doit ni les annoncer ni les modifier.
RECETTE = """\
%global debug_package %{{nil}}
%global __os_install_post %{{nil}}
%global _build_id_links none
%global _binary_payload w10.zstdio
Name: vigie
Version: {version}
Release: 1
Summary: Surveillance des modifications de Wikipédia en français
License: GPL-3.0-or-later
URL: https://github.com/Aelxen/vigie
AutoReqProv: no
Requires: glibc >= {libc}, ca-certificates
Requires: libGL.so.1()(64bit), libEGL.so.1()(64bit), libfontconfig.so.1()(64bit)
Requires: libdbus-1.so.3()(64bit), libxkbcommon-x11.so.0()(64bit), libxcb-cursor.so.0()(64bit)

%description
Vigie trie les modifications récentes par risque, montre leur diff, et permet
de revenir dessus puis d'avertir leur auteur.

%install
cp -a "{racine}/." "%{{buildroot}}/"

%files
/opt/vigie
/usr/bin/vigie
/usr/share/applications/vigie.desktop
/usr/share/pixmaps/vigie.png
"""


def lancer(*commande, **options):
    subprocess.run([str(c) for c in commande], check=True, **options)


def icone_windows():
    """Un .ico peut contenir un PNG tel quel."""
    png = (RACINE / "vigie" / "vigie.png").read_bytes()
    largeur, hauteur = struct.unpack(">II", png[16:24])
    cible = TRAVAIL / "vigie.ico"
    cible.write_bytes(struct.pack("<HHH", 0, 1, 1) + struct.pack(
        "<BBBBHHII", largeur % 256, hauteur % 256, 0, 0, 1, 32, len(png), 22) + png)
    return cible


def icone_macos():
    """Dessine l'icône à chaque taille, avec la marge des autres applications d'un Mac."""
    from PySide6.QtGui import QGuiApplication, QImage, QPainter

    from vigie.fenetre import peindre_icone
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    qt = QGuiApplication([])
    dossier = TRAVAIL / "vigie.iconset"
    dossier.mkdir(exist_ok=True)
    for points in (16, 32, 128, 256, 512):
        for echelle, suffixe in ((1, ""), (2, "@2x")):
            cote = points * echelle
            image = QImage(cote, cote, QImage.Format.Format_ARGB32)
            image.fill(0)
            p = QPainter(image)
            p.scale(cote / 128, cote / 128)
            p.translate(64, 64)
            p.scale(0.86, 0.86)
            p.translate(-64, -64)
            peindre_icone(p)
            p.end()
            image.save(str(dossier / f"icon_{points}x{points}{suffixe}.png"))
    del qt
    cible = TRAVAIL / "vigie.icns"
    lancer("iconutil", "--convert", "icns", "--output", cible, dossier)
    return cible


def assembler():
    shutil.rmtree(APPLICATION, ignore_errors=True)
    shutil.rmtree(APP, ignore_errors=True)
    TRAVAIL.mkdir(exist_ok=True)
    lancer(sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
           "--name", "Vigie", "--paths", RACINE, "--specpath", TRAVAIL,
           "--workpath", TRAVAIL, "--distpath", DIST,
           "--add-data", f"{RACINE / 'vigie' / 'vigie.png'}{os.pathsep}vigie",
           "--add-data", f"{RACINE / 'vigie' / 'poire.svg'}{os.pathsep}vigie",
           "--add-data", f"{RACINE / 'CHANGELOG.md'}{os.pathsep}.",
           "--exclude-module", "tkinter", "--collect-submodules", "keyring.backends",
           *(["--icon", icone_windows()] if WINDOWS else []),
           *(["--icon", icone_macos(), "--target-arch", "universal2",
              "--osx-bundle-identifier", "io.github.aelxen.vigie"] if MACOS else []), ICI / "entree.py")
    if MACOS:
        completer_application()
        return
    shutil.copy(RACINE / "LICENSE", APPLICATION / "LICENSE.txt")
    if not (APPLICATION / "_internal" / "CHANGELOG.md").is_file():
        sys.exit("Le journal des versions n'est pas dans l'application")


def completer_application():
    ressources = APP / "Contents" / "Resources"
    if not (ressources / "CHANGELOG.md").is_file():
        sys.exit("Le journal des versions n'est pas dans l'application")
    shutil.copy(RACINE / "LICENSE", ressources / "LICENSE.txt")
    fiche = APP / "Contents" / "Info.plist"
    donnees = plistlib.loads(fiche.read_bytes())
    donnees.update(CFBundleShortVersionString=VERSION, CFBundleVersion=VERSION,
                   CFBundleDevelopmentRegion="fr", CFBundleLocalizations=["fr"],
                   LSMinimumSystemVersion="14.0",  # celui de Qt
                   LSApplicationCategoryType="public.app-category.utilities")
    fiche.write_bytes(plistlib.dumps(donnees))
    # Sans certificat d'Apple, mais un Mac refuse un programme dont la signature est absente
    # ou ne correspond plus à son contenu.
    lancer("codesign", "--force", "--deep", "--sign", "-", APP)
    lancer("codesign", "--verify", "--deep", "--strict", APP)


def programme_assemble():
    if MACOS:
        return APP / "Contents" / "MacOS" / "Vigie"
    return APPLICATION / ("Vigie.exe" if WINDOWS else "Vigie")


def essayer(programme=None):
    """Ouvre la démonstration ; Vigie efface le témoin quand sa fenêtre s'affiche."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as reglages:
        temoin = Path(reglages) / "temoin"
        temoin.touch()
        p = subprocess.Popen(
            [str(programme or programme_assemble()), "--demo"],
            env={**os.environ, "VIGIE_TEMOIN": str(temoin), "APPDATA": reglages,
                 "QT_QPA_PLATFORM": os.environ.get("QT_QPA_PLATFORM", "offscreen")})
        try:
            limite = time.monotonic() + 60
            while temoin.exists():
                if p.poll() is not None or time.monotonic() > limite:
                    raise SystemExit("L'application assemblée ne s'ouvre pas.")
                time.sleep(0.2)
            time.sleep(5)  # le temps d'afficher la fenêtre principale et de lire le flux
            journal = Path(reglages) / "Vigie" / "vigie.log"
            erreurs = journal.read_text("utf-8")
            if p.poll() is not None or "ERROR" in erreurs:
                raise SystemExit(f"L'application assemblée a échoué.\n{erreurs}")
        finally:
            p.kill()
            p.wait()


def installateur_windows():
    iscc = shutil.which("iscc") or Path(os.environ["ProgramFiles(x86)"],
                                        "Inno Setup 6", "ISCC.exe")
    lancer(iscc, f"/DVersion={VERSION}", f"/DIcone={TRAVAIL / 'vigie.ico'}", ICI / "vigie.iss")


def image_disque():
    """Vigie à côté d'un raccourci vers Applications, où la glisser."""
    contenu = TRAVAIL / "dmg"
    shutil.rmtree(contenu, ignore_errors=True)
    contenu.mkdir()
    lancer("ditto", APP, contenu / "Vigie.app")
    (contenu / "Applications").symlink_to("/Applications")
    image = DIST / f"Vigie-{VERSION}-macos.dmg"
    for essai in range(4):  # l'antivirus de macOS occupe parfois le volume
        r = subprocess.run(["hdiutil", "create", "-volname", "Vigie", "-srcfolder", str(contenu),
                            "-format", "ULFO", "-ov", str(image)])
        if not r.returncode:
            return
        time.sleep(5 * (essai + 1))
    sys.exit("L'image disque n'a pas pu être créée")


def arborescence(paquet):
    """Fichiers communs aux paquets Linux ; Vigie lit `paquet` pour se mettre à jour."""
    racine = TRAVAIL / paquet
    shutil.rmtree(racine, ignore_errors=True)
    shutil.copytree(APPLICATION, racine / "opt" / "vigie", symlinks=True)
    (racine / "opt/vigie/paquet").write_text(paquet, "utf-8")
    menu = racine / "usr/share/applications"
    menu.mkdir(parents=True)
    (menu / "vigie.desktop").write_text(
        FICHE.format(commande="/usr/bin/vigie", icone="vigie"), "utf-8")
    icones = racine / "usr/share/pixmaps"
    icones.mkdir(parents=True)
    shutil.copy(RACINE / "vigie" / "vigie.png", icones / "vigie.png")
    (racine / "usr/bin").mkdir(parents=True)
    (racine / "usr/bin/vigie").symlink_to("/opt/vigie/Vigie")
    return racine


def paquet_debian():
    architecture = subprocess.check_output(["dpkg", "--print-architecture"], text=True).strip()
    racine = arborescence("deb")
    taille = sum(f.stat().st_size for f in racine.rglob("*") if f.is_file()) // 1024
    (racine / "DEBIAN").mkdir()
    (racine / "DEBIAN/control").write_text(CONTROLE.format(
        version=VERSION, architecture=architecture, taille=taille,
        libc=os.confstr("CS_GNU_LIBC_VERSION").split()[1]), "utf-8")
    lancer("dpkg-deb", "--root-owner-group", "--build", racine,
           DIST / f"vigie_{VERSION}_{architecture}.deb")


def paquet_rpm():
    recette = TRAVAIL / "vigie.spec.rpm"
    recette.write_text(RECETTE.format(
        version=VERSION, racine=arborescence("rpm"),
        libc=os.confstr("CS_GNU_LIBC_VERSION").split()[1]), "utf-8")
    lancer("rpmbuild", "-bb", "--quiet", "--define", f"_topdir {TRAVAIL / 'rpmbuild'}",
           "--define", f"_rpmdir {DIST}", "--define",
           "_rpmfilename %{NAME}-%{VERSION}-%{RELEASE}.%{ARCH}.rpm", recette)


def image_autonome():
    """Une AppImage : un seul fichier, à rendre exécutable et à ouvrir."""
    machine = platform.machine()
    with urllib.request.urlopen(MONTEUR + machine, timeout=60) as r:
        monteur = r.read()
    if hashlib.sha256(monteur).hexdigest() != EMPREINTES_MONTEUR[machine]:
        sys.exit("Le monteur d'AppImage reçu n'est pas celui attendu")
    racine = TRAVAIL / "appimage"
    shutil.rmtree(racine, ignore_errors=True)
    shutil.copytree(APPLICATION, racine, symlinks=True)
    (racine / "paquet").write_text("appimage", "utf-8")
    (racine / "AppRun").symlink_to("Vigie")
    (racine / "vigie.desktop").write_text(
        FICHE.format(commande="Vigie", icone="vigie") + f"X-AppImage-Version={VERSION}\n", "utf-8")
    shutil.copy(RACINE / "vigie" / "vigie.png", racine / "vigie.png")
    (racine / ".DirIcon").symlink_to("vigie.png")
    contenu = TRAVAIL / "vigie.squashfs"
    lancer("mksquashfs", racine, contenu, "-noappend", "-root-owned", "-quiet", "-no-progress",
           "-comp", "zstd", "-Xcompression-level", "19")
    # Sans numéro : Vigie remplace ce fichier sur place, son nom doit rester juste.
    image = DIST / f"Vigie-{machine}.AppImage"
    image.write_bytes(monteur + contenu.read_bytes())
    image.chmod(0o755)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--essayer"]:
        essayer(sys.argv[2])
        sys.exit()
    assembler()
    essayer()
    if WINDOWS:
        installateur_windows()
    elif MACOS:
        image_disque()
    else:
        paquet_debian()
        paquet_rpm()
        image_autonome()
