"""Icônes au trait, dessinées pour Vigie sur une grille de 24."""

from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QPainter
from PySide6.QtSvg import QSvgRenderer

TRACES = {
    # Un phare : la lanterne, la tour et deux rayons.
    "phare": '<path d="M9.5 10h5l1.5 11H8z M8.5 10h7 M10 10V6.5L12 5l2 1.5V10 M8.8 15h6.4'
             ' M6 7.5L2.5 6 M18 7.5L21.500 6"/>',
    "source": '<path d="M12 12v.01 M8.500 15.500a5 5 0 0 1 0-7 M15.500 8.500a5 5 0 0 1 0 7 M5.600 18.400a9 9 0 0 1 0-12.800 M18.400 5.600a9 9 0 0 1 0 12.800"/>',
    "relue": '<path d="M3 12.500l4.500 4.500L16.500 7.500 M12.500 16.500l.5.500L22 7.500"/>',
    "brouillon": '<path d="M12.500 20H6V4h7.500L18 8.500v2 M13.500 4v4.500H18 M21 16h-7 M16.800 13.200L14 16l2.800 2.800"/>',
    "vider": '<path d="M19.500 4.500L12.500 11.500 M9 9.500l5.500 5.500 M9 9.500C7.500 13 5.500 14.500 3.500 15l5.500 5.500c1-2 2.500-4 5.500-5.500 M7 17.500l2-2.500"/>',
    "corbeille": '<path d="M4.500 7h15 M9.500 7V4.500h5V7 M6.500 7l.8 12.500h9.400L17.500 7 M10.200 10.500v5.500 M13.800 10.500v5.500"/>',
    "console": '<path d="M3.500 5h17v14h-17z M7 9.500l3 2.500-3 2.500 M12 15h4.500"/>',
    "robot": '<path d="M5 9h14v10H5z M12 9V5.500 M12 4.500v.01 M9 13v1.500 M15 13v1.500 M2.500 13v2.500 M21.500 13v2.500"/>',
    "avertir": '<path d="M8 4L4 8l4 4 M4 8h8.500a4.500 4.500 0 0 1 0 9H9 M19.500 10.500v6 M19.500 20v.01"/>',
    "proteger": '<path d="M5.500 10.500h13V20h-13z M8.500 10.500V8a3.500 3.500 0 0 1 7 0v2.500 M12 14v2.500"/>',
    "bloquer": '<circle cx="12" cy="12" r="8.500"/><path d="M6 6l12 12"/>',
    "recharger": '<path d="M19.500 12a7.500 7.500 0 1 1-2.300-5.400L19.500 9 M19.500 4.500V9H15"/>',
    "onglet": '<path d="M4 19V6.500h6.500l1.500 3h8V19z M12 11.500v5 M9.500 14h5"/>',
    "configurer": '<path d="M4 8h9 M17 8h3 M4 16h3 M11 16h9"/><circle cx="15" cy="8" r="2"/><circle cx="9" cy="16" r="2"/>',
    "oeil": '<path d="M3 12c2-3.700 5.200-6 9-6s7 2.300 9 6c-2 3.700-5.200 6-9 6s-7-2.300-9-6z"/><circle cx="12" cy="12" r="2.800"/>',
    "accueil": '<path d="M12 19.500C6.500 15.500 4 12.500 4 9.300A4.200 4.200 0 0 1 12 7.500a4.200 4.200 0 0 1 8 1.800c0 3.200-2.500 6.200-8 10.200z"/>',
    "detacher": '<path d="M13.500 5H19v5.500 M19 5l-7 7 M10 6H5v13h13v-5"/>',
    "rattacher": '<path d="M12.500 6v5.500H18 M12.500 11.500L19 5 M10 6H5v13h13v-5"/>',
    "plus": '<path d="M12 5.500v13 M5.500 12h13"/>',
    "epingle": '<path d="M9 4.500h6 M10 4.500v5.500L7 13.500h10L14 10V4.500 M12 13.500V20"/>',
    "chevron": '<path d="M7 10l5 5 5-5"/>',
    "filtre": '<path d="M4 7h16 M7 12h10 M10 17h4"/>',
    "pause": '<path d="M9 6v12 M15 6v12"/>',
    "lecture": '<path d="M8 5.500l10.500 6.500L8 18.500z"/>',
    "soleil": '<circle cx="12" cy="12" r="4"/><path d="M12 3v2 M12 19v2 M3 12h2 M19 12h2'
              ' M5.600 5.600L7 7 M17 17l1.400 1.400 M18.400 5.600L17 7 M7 17l-1.400 1.400"/>',
    "lune": '<path d="M19.500 14.500A8 8 0 0 1 9.500 4.500a8 8 0 1 0 10 10z"/>',
    "aide": '<circle cx="12" cy="12" r="8.500"/><path d="M9.700 9.500a2.400 2.400 0 1 1 3.500 2.100'
            'c-.8.45-1.200.9-1.200 1.900 M12 16.500v.01"/>',
    "compte": '<circle cx="12" cy="8.500" r="3.500"/><path d="M5 19.500c.8-3.500 3.600-5 7-5s6.200 1.500 7 5"/>',
    "article": '<path d="M6 3.500h8l4 4v13H6z M14 3.500v4h4 M9 12h6 M9 16h6"/>',
    "comparer": '<path d="M4 5h6.500v14H4z M13.500 5H20v14h-6.500z"/>',
    "historique": '<path d="M4.500 12a7.500 7.500 0 1 0 2.300-5.400L4.500 9 M4.500 4.500V9H9 M12 8v4.300l3 1.700"/>',
    "liste": '<path d="M9 6h11 M9 12h11 M9 18h11 M4.500 6v.01 M4.500 12v.01 M4.500 18v.01"/>',
    "discussion": '<path d="M4 5h16v11h-9l-4 3.500V16H4z"/>',
    "ignorer": '<path d="M4 4l16 16 M9.500 5.800A9.500 9.500 0 0 1 21 12a13 13 0 0 1-2.600 3.300'
               ' M6.300 7.500A13 13 0 0 0 3 12c2 3.700 5.200 6 9 6 1.400 0 2.700-.3 3.900-.9'
               ' M10 10.200a2.800 2.800 0 0 0 3.900 3.900"/>',
    "suivante": '<path d="M5 12h14 M13 6l6 6-6 6"/>',
    "precedente": '<path d="M19 12H5 M11 6l-6 6 6 6"/>',
    "retour": '<path d="M9 6L4.500 10.500 9 15 M4.500 10.500H14a5 5 0 0 1 0 10h-3"/>',
    "fermer": '<path d="M6.500 6.500l11 11 M17.500 6.500l-11 11"/>',
    "message": '<path d="M4 6h16v12H4z M4 7l8 6 8-6"/>',
    "temporaire": (
        '<circle cx="9" cy="8" r="3.600"/><path d="M2.500 19.500c.7-3.700 3.200-5.500 6.500-5.500s5.800 1.800 6.500 5.500"/><circle cx="18" cy="7.500" r="4"/><path d="M18 5.500v2l1.300 1"/>'
    ),
    "revoque": (
        '<circle cx="9" cy="8" r="3.600"/><path d="M2.500 19.500c.7-3.700 3.200-5.500 6.500-5.500s5.800 1.800 6.500 5.500"/><path d="M15.500 5l5.500 5.500 M21 5l-5.500 5.500"/>'
    ),
    "nouveau": (
        '<circle cx="9" cy="8" r="3.600"/><path d="M2.500 19.500c.7-3.700 3.200-5.500 6.500-5.500s5.800 1.800 6.500 5.500"/><path d="M18.500 4v7 M15 7.500h7"/>'
    ),
    "confiance": (
        '<circle cx="9" cy="8" r="3.600"/><path d="M2.500 19.500c.7-3.700 3.200-5.500 6.500-5.500s5.800 1.800 6.500 5.500"/><path d="M14.800 8l2.500 2.500 4.700-5"/>'
    ),
    "crayon": (
        '<path d="M4 20l1-4.500L16.500 4 20 7.500 8.500 19z M14 6.500l3.500 3.500"/>'
    ),
    "creation": (
        '<path d="M12 20.500H5.500v-17h8l5 5V11 M13.500 3.500v5h5 M18 14.500v7 M14.500 18h7"/>'
    ),
    "dossier": (
        '<path d="M3.500 5.500h6l2 2.500h9v11h-17z"/>'
    ),
    "restaurer": (
        '<path d="M5 9.500h14 M6.500 9.500l.8 10h9.400l.8-10 M12 17v-5 M9.800 14L12 11.800 14.200 14 M8 6.500l4-2.500 4 2.500"/>'
    ),
    "renommer": (
        '<path d="M3.500 12h13 M12.500 8l4 4-4 4 M20.500 6v12"/>'
    ),
    "fusion": (
        '<path d="M6 4v3.500c0 3 6 3 6 6V20 M18 4v3.500c0 3-6 3-6 6 M9.500 17.500L12 20l2.500-2.500"/>'
    ),
    "purge": (
        '<path d="M4.500 6h15 M4.500 12h6 M4.500 18h6 M14 13l5.500 5.500 M19.500 13L14 18.500"/>'
    ),
    "marteau": (
        '<path d="M13 4.500l6.500 6.500 M15 6.500l-5 5 3 3 5-5 M11.500 13L4.500 20"/>'
    ),
    "deblocage": (
        '<path d="M5.500 10.500h13V20h-13z M8.500 10.500V7.500a3.500 3.500 0 0 1 6.800-1.200 M12 14v2.500"/>'
    ),
    "coche": '<path d="M5 12.500l4.500 4.500L19 7.500"/>',
}


@lru_cache(maxsize=256)
def _rendu(nom, couleur, epaisseur):
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        f'stroke="{couleur}" stroke-width="{epaisseur}" stroke-linecap="round" '
        f'stroke-linejoin="round">{TRACES[nom]}</svg>'
    )
    rendu = QSvgRenderer(QByteArray(svg.encode()))
    rendu.setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)
    return rendu


def dessiner(peintre, nom, zone, couleur, epaisseur=1.7):
    """Dessine l'icône dans `zone` (QRectF), nette à toute densité d'écran."""
    peintre.setRenderHint(QPainter.RenderHint.Antialiasing)
    _rendu(nom, couleur, epaisseur).render(peintre, QRectF(zone))
