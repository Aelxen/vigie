"""Secrets de connexion dans le coffre du système.

C'est le Gestionnaire d'identification sous Windows, le trousseau de clés du bureau
(GNOME, KDE…) sous Linux, le trousseau d'accès sous macOS.

Le mot de passe n'y entre qu'avec l'accord de l'opérateur, et ne va nulle part ailleurs :
ni dans les réglages, ni dans le journal.
"""

import logging
import sys

SERVICE = "Vigie frwiki"
NOM = ("le Gestionnaire d'identification de Windows" if sys.platform == "win32"
       else "le trousseau d'accès du Mac" if sys.platform == "darwin"
       else "le trousseau de clés du système")
TRANCHE = 1000  # Windows limite la taille d'une entrée
TRANCHES_MAX = 20


def _agir(nom, *arguments):
    """Appelle `keyring` ; son absence ou un refus ne doit pas bloquer Vigie."""
    try:
        import keyring
        return getattr(keyring, nom)(SERVICE, *arguments), True
    except Exception as e:
        logging.warning("Coffre indisponible pour %s : %s", nom, type(e).__name__)
        return None, False


def lire(identifiant):
    morceaux = []
    for i in range(TRANCHES_MAX):
        morceau, _ = _agir("get_password", f"{identifiant}#{i}")
        if not morceau:
            break
        morceaux.append(morceau)
    secret = "".join(morceaux)
    if secret.startswith('[["'):  # session gardée par une version antérieure à la 0.7
        oublier(identifiant)
        return None
    return secret or None


def garder(identifiant, secret):
    """Renvoie False si le secret n'a pas pu être enregistré en entier."""
    oublier(identifiant)
    tranches = [secret[i:i + TRANCHE] for i in range(0, len(secret), TRANCHE)]
    if not tranches or len(tranches) > TRANCHES_MAX:
        return False
    for i, tranche in enumerate(tranches):
        if not _agir("set_password", f"{identifiant}#{i}", tranche)[1]:
            oublier(identifiant)
            return False
    return True


def oublier(identifiant):
    for i in range(TRANCHES_MAX):
        if not _agir("get_password", f"{identifiant}#{i}")[0]:
            break
        _agir("delete_password", f"{identifiant}#{i}")
