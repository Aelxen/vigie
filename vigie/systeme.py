"""Ce qui change d'un système à l'autre dans l'interface."""

import sys

MACOS = sys.platform == "darwin"


def touche(texte):
    """Nom d'une touche, ou phrase qui en cite, tel que l'écrit le système.

    Qt remplace lui-même Ctrl par Commande sous macOS, sauf ici pour Ctrl+Tab : Commande+Tab
    y change d'application.
    """
    if not MACOS:
        return texte
    return (texte.replace("Ctrl+Tab", "⌃Tab").replace("Ctrl+", "⌘").replace("Maj+", "⇧"))
