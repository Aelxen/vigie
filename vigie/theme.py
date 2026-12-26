"""Couleurs et feuille de style des deux thèmes.

L'interface reste neutre : la couleur est réservée au risque, au diff et à
l'état du flux.
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from .systeme import MACOS

CLAIR = {
    "sombre": False,
    "fond": "#eceef1", "panneau": "#ffffff", "carte": "#f5f6f8", "haut": "#e6e9ed",
    "survol": "#f0f2f4", "trait": "#e0e3e8", "texte": "#15181d", "discret": "#5a6370",
    "primaire": "#15181d", "sur_primaire": "#ffffff", "focus": "#2f66d6",
    "eleve": "#c4281c", "eleve_fond": "#fce9e6", "moyen": "#8f5600", "moyen_fond": "#fbefd9",
    "faible": "#3f6b54", "faible_fond": "#e6f1ea",
    "info": "#1f5fbf", "info_fond": "#e4eefb", "direct": "#1f9254",
    "violet": "#7a45c8", "turquoise": "#0b7f8a", "orange": "#c75a00",
    "retrait": "#fdf1ec", "retrait_vif": "#f8c9b8", "retrait_encre": "#8a2a0d",
    "bulle": "#15181d", "bulle_trait": "#15181d", "sur_bulle": "#ffffff",
    "bulle_survol": "#343a42",
    "violet_fond": "#efe8fa", "turquoise_fond": "#e0f3f4",
    "vert": "#4d7a12", "vert_fond": "#edf5df", "brun": "#7a5636", "brun_fond": "#f4ece4",
    "ligne_info": "#eef5fd", "ligne_violet": "#f5f0fc",  # fonds de la liste
    "octets_plus": "#006400", "octets_moins": "#8b0000",  # comme sur Wikipédia
    "ajout": "#ebf5fd", "ajout_vif": "#b4daf6", "ajout_encre": "#0b4672",
}
SOMBRE = {
    "sombre": True,
    "fond": "#0c0e11", "panneau": "#15181c", "carte": "#1c2025", "haut": "#292e35",
    "survol": "#1a1e22", "trait": "#282d34", "texte": "#eceef1", "discret": "#99a2ae",
    "primaire": "#f0f2f5", "sur_primaire": "#101317", "focus": "#7ba6ff",
    "eleve": "#ff7a6e", "eleve_fond": "#3d1f1d", "moyen": "#f0b252", "moyen_fond": "#37290f",
    "faible": "#86b89b", "faible_fond": "#1b2d24",
    "info": "#82b4ff", "info_fond": "#17294a", "direct": "#4fce88",
    "violet": "#b99aff", "turquoise": "#4fd0d9", "orange": "#ff9d4d",
    "retrait": "#2b1c18", "retrait_vif": "#71341f", "retrait_encre": "#ffcdb8",
    "bulle": "#262b32", "bulle_trait": "#454d58", "sur_bulle": "#eceef1",
    "bulle_survol": "#39404a",
    "violet_fond": "#2b2145", "turquoise_fond": "#123236",
    "vert": "#a5cf62", "vert_fond": "#26310f", "brun": "#d0a884", "brun_fond": "#33271c",
    "ligne_info": "#132033", "ligne_violet": "#201a30",
    "octets_plus": "#6fc58f", "octets_moins": "#f0948b",
    "ajout": "#142534", "ajout_vif": "#1d5480", "ajout_encre": "#c4e4fc",
}

_actives = CLAIR


def couleurs():
    """Couleurs du thème affiché ; les composants les lisent en se dessinant."""
    return _actives


def accorder(theme):
    """Active le thème choisi, barre de titre comprise sous Windows ; renvoie ses couleurs."""
    global _actives
    styles = QApplication.styleHints()
    voulu = {"clair": Qt.ColorScheme.Light, "sombre": Qt.ColorScheme.Dark}.get(
        theme, Qt.ColorScheme.Unknown
    )
    styles.blockSignals(True)
    styles.setColorScheme(voulu)
    styles.blockSignals(False)
    sombre = voulu == Qt.ColorScheme.Dark or (
        voulu == Qt.ColorScheme.Unknown and styles.colorScheme() == Qt.ColorScheme.Dark
    )
    _actives = SOMBRE if sombre else CLAIR
    QApplication.setPalette(_palette(_actives))
    return _actives


def _palette(c):
    """Pour ce que la feuille de style ne dessine pas, comme les filets de Qt."""
    p = QPalette()
    for role, cle in (
        ("Window", "panneau"), ("WindowText", "texte"), ("Base", "carte"), ("Text", "texte"),
        ("AlternateBase", "panneau"), ("Button", "haut"), ("ButtonText", "texte"),
        ("ToolTipBase", "bulle"), ("ToolTipText", "sur_bulle"), ("PlaceholderText", "discret"),
        ("Highlight", "focus"), ("HighlightedText", "panneau"),
        ("Light", "trait"), ("Midlight", "trait"), ("Mid", "trait"), ("Dark", "trait"),
    ):
        p.setColor(getattr(QPalette.ColorRole, role), QColor(c[cle]))
    return p


def feuille(c):
    # Qt perd du temps à chercher les polices absentes : celles d'un Mac sont à part.
    texte, fixe = ('".AppleSystemUIFont"', '"Menlo"') if MACOS else (
        '"Segoe UI Variable Text", "Segoe UI", "Inter"',
        '"Cascadia Mono", "Consolas", "DejaVu Sans Mono", monospace')
    return f"""
    * {{ font-family: {texte}; font-size: 10pt;
        color: {c['texte']}; }}
    QMainWindow {{ background: {c['fond']}; }}
    QDialog {{ background: {c['panneau']}; }}
    QFrame#panneau {{ background: {c['panneau']}; border-radius: 12px; }}
    QMainWindow#atelier {{ background: transparent; }}
    QMainWindow::separator {{ background: transparent; width: 8px; height: 8px; }}
    QMainWindow::separator:hover {{ background: {c['trait']}; border-radius: 3px; }}
    QFrame#titre_panneau {{ background: {c['panneau']}; border-top-left-radius: 12px;
        border-top-right-radius: 12px; }}
    QFrame#corps_panneau {{ background: {c['panneau']}; border-bottom-left-radius: 12px;
        border-bottom-right-radius: 12px; }}
    QFrame#titre_panneau[detache="true"] {{ border: 1px solid {c['trait']}; border-bottom: none; }}
    QFrame#corps_panneau[detache="true"] {{ border: 1px solid {c['trait']}; border-top: none; }}
    QRubberBand {{ background: {c['haut']}; border: 1px solid {c['focus']}; }}
    QFrame#carte {{ background: {c['carte']}; border-radius: 10px; }}
    QFrame#segments {{ background: {c['carte']}; border-radius: 9px; }}
    QFrame#avis {{ background: {c['moyen_fond']}; border-radius: 9px; }}
    QFrame#avis QLabel {{ color: {c['moyen']}; font-weight: 600; }}
    QFrame#annonce {{ background: {c['bulle']}; border: 1px solid {c['bulle_trait']};
        border-radius: 12px; }}
    QFrame#annonce QLabel {{ color: {c['sur_bulle']}; }}
    QFrame#filet {{ background: {c['trait']}; border: none; }}
    QSplitter::handle {{ background: transparent; image: none; }}
    QLabel {{ background: transparent; }}
    QLabel#marque {{ font-size: 13pt; font-weight: 700; }}
    QLabel#titre {{ font-family: "Georgia", "Liberation Serif", serif; font-size: 21pt; }}
    QLabel#entete {{ font-size: 12pt; font-weight: 600; }}
    QLabel#fort {{ font-weight: 600; }}
    QLabel#niveau {{ font-size: 12pt; font-weight: 600; }}
    QLabel#discret {{ color: {c['discret']}; }}
    QLabel#eleve {{ color: {c['eleve']}; font-weight: 600; }}
    QLabel#petit {{ color: {c['discret']}; font-size: 9pt; }}
    QListView, QTextBrowser, QScrollArea, QWidget#transparent {{ background: transparent;
        border: none; outline: none; }}
    QTextBrowser {{ font-size: 10.5pt; }}
    QPlainTextEdit#console {{ background: transparent; border: none;
        font-family: {fixe}; font-size: 9pt; }}
    QTabBar {{ background: transparent; border: none; }}
    QTabBar::tab {{ background: transparent; color: {c['discret']}; padding: 6px 8px 6px 10px;
        margin-right: 4px; border-radius: 8px; max-width: 190px; font-weight: 600; }}
    QTabBar::tab:hover {{ background: {c['survol']}; }}
    QTabBar::tab:selected {{ background: {c['haut']}; color: {c['texte']}; }}
    QMenuBar {{ background: transparent; border: none; }}
    QMenuBar::item {{ background: transparent; padding: 7px 10px; border-radius: 7px; }}
    QMenuBar::item:selected, QMenuBar::item:pressed {{ background: {c['haut']}; }}
    QMenu {{ background: {c['panneau']}; border: 1px solid {c['trait']}; border-radius: 10px;
        padding: 6px; }}
    QMenu::item {{ padding: 7px 26px 7px 8px; border-radius: 6px; }}
    QMenu::item:selected {{ background: {c['haut']}; }}
    QMenu::item:disabled {{ color: {c['discret']}; }}
    QMenu#choix::item:disabled {{ padding: 8px 12px 3px 8px; font-size: 9pt; }}
    QMenu::separator {{ height: 1px; background: {c['trait']}; margin: 6px 8px; }}
    QMenu::indicator {{ width: 0; }}
    QMenu::icon {{ padding-left: 8px; }}
    QLineEdit {{ background: {c['carte']}; border: 1px solid {c['trait']};
        border-radius: 8px; padding: 9px 11px; font-size: 11pt; }}
    QTextBrowser#apercu {{ background: {c['carte']}; border: 1px solid {c['trait']};
        border-radius: 8px; padding: 8px; }}
    QPlainTextEdit#message {{ background: {c['carte']}; border: 1px solid {c['trait']};
        border-radius: 8px; padding: 6px 8px; font-size: 10.5pt; }}
    QPlainTextEdit#message:focus {{ border: 1px solid {c['focus']}; }}
    QLineEdit:read-only, QPlainTextEdit#message:read-only {{ background: transparent; }}
    QListWidget#messages {{ background: {c['carte']}; border-radius: 10px; padding: 6px; }}
    QListWidget#messages::item {{ padding: 8px; border-radius: 6px; }}
    QListWidget#messages::item:disabled {{ color: {c['discret']}; }}
    QListWidget#messages::item:selected {{ background: {c['haut']}; color: {c['texte']}; }}
    QLineEdit:focus {{ border: 1px solid {c['focus']}; }}
    QComboBox {{ background: {c['carte']}; border: 1px solid {c['trait']};
        border-radius: 8px; padding: 8px 11px; font-size: 11pt; }}
    QComboBox:focus {{ border: 1px solid {c['focus']}; }}
    QComboBox::drop-down {{ border: none; width: 30px; }}
    QComboBox::down-arrow {{ image: none; }}
    QComboBox QAbstractItemView {{ background: {c['panneau']}; border: 1px solid {c['trait']};
        outline: none; padding: 4px; selection-background-color: {c['haut']};
        selection-color: {c['texte']}; }}
    QComboBox QAbstractItemView::item {{ min-height: 28px; padding: 2px 6px; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {c['haut']}; border-radius: 3px;
        min-height: 36px; }}
    QScrollBar::handle:vertical:hover {{ background: {c['discret']}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
    QToolTip {{ background: {c['bulle']}; color: {c['sur_bulle']};
        border: 1px solid {c['bulle_trait']}; padding: 5px 8px; }}
    """
