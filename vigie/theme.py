"""Couleurs actives et feuille de style. Les couleurs elles-mêmes sont dans styles.py."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from .styles import CLAIR, SOMBRE, STYLES, composer  # noqa: F401
from .systeme import MACOS

_actives = CLAIR


def couleurs():
    """Couleurs du thème affiché ; les composants les lisent en se dessinant."""
    return _actives


def _choisir_systeme(voulu):
    """Demande à Qt un thème, sans prévenir la fenêtre ; dit s'il est sombre."""
    styles = QApplication.styleHints()
    styles.blockSignals(True)
    styles.setColorScheme(voulu)
    styles.blockSignals(False)
    return styles.colorScheme() == Qt.ColorScheme.Dark


def systeme_sombre():
    """Le système est-il en sombre, quel que soit le style affiché ?"""
    actuel = Qt.ColorScheme.Dark if _actives["sombre"] else Qt.ColorScheme.Light
    sombre = _choisir_systeme(Qt.ColorScheme.Unknown)
    _choisir_systeme(actuel)
    return sombre


def accorder(theme, **choix):
    """Active le style choisi, barre de titre comprise sous Windows ; renvoie ses couleurs.

    `choix` : les autres clés de `styles.ORIGINE`."""
    global _actives
    if theme == "systeme":
        sombre = _choisir_systeme(Qt.ColorScheme.Unknown)
    else:
        sombre = STYLES[theme]["sombre"]
        _choisir_systeme(Qt.ColorScheme.Dark if sombre else Qt.ColorScheme.Light)
    _actives = composer({"theme": theme, **choix}, sombre)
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
    contour = "" if c["contour"] else '[detache="true"]'
    seul = f"border: 1px solid {c['trait']};" if c["contour"] else ""
    return f"""
    * {{ font-family: {texte}; font-size: 10pt;
        color: {c['texte']}; }}
    QMainWindow {{ background: {c['fond']}; }}
    QDialog {{ background: {c['panneau']}; }}
    QFrame#panneau {{ background: {c['panneau']}; border-radius: 12px; {seul} }}
    QMainWindow#atelier {{ background: transparent; }}
    QMainWindow::separator {{ background: transparent; width: 8px; height: 8px; }}
    QMainWindow::separator:hover {{ background: {c['trait']}; border-radius: 3px; }}
    QFrame#titre_panneau {{ background: {c['panneau']}; border-top-left-radius: 12px;
        border-top-right-radius: 12px; }}
    QFrame#corps_panneau {{ background: {c['panneau']}; border-bottom-left-radius: 12px;
        border-bottom-right-radius: 12px; }}
    QFrame#titre_panneau{contour} {{ border: 1px solid {c['trait']}; border-bottom: none; }}
    QFrame#corps_panneau{contour} {{ border: 1px solid {c['trait']}; border-top: none; }}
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
    QLabel#alerte {{ font-size: 17pt; font-weight: 600; color: {c['eleve']}; }}
    QLabel#fort {{ font-weight: 600; }}
    QLabel#niveau {{ font-size: 12pt; font-weight: 600; }}
    QLabel#discret {{ color: {c['discret']}; }}
    QLabel#eleve {{ color: {c['eleve']}; font-weight: 600; }}
    QLabel#petit {{ color: {c['discret']}; font-size: 9pt; }}
    QListView, QTextBrowser, QScrollArea, QWidget#transparent {{ background: transparent;
        border: none; outline: none; }}
    QTextBrowser {{ font-size: 10.5pt; }}
    QTextBrowser[diff="true"] {{ font-size: {10.5 * c['diff_taille'] / 100:.2f}pt; }}
    QPlainTextEdit#console {{ background: transparent; border: none;
        font-family: {fixe}; font-size: 9pt; }}
    QTabBar {{ background: transparent; border: none; }}
    QTabBar::tab {{ background: transparent; color: {c['discret']}; padding: 6px 8px 6px 10px;
        margin-right: 4px; border-radius: 8px; max-width: 190px; font-weight: 600; }}
    QTabBar::tab:hover {{ background: {c['survol']}; }}
    QTabBar::tab:selected {{ background: {c['choisi']}; color: {c['texte']}; }}
    QMenuBar {{ background: transparent; border: none; }}
    QMenuBar::item {{ background: transparent; padding: 7px 10px; border-radius: 7px; }}
    QMenuBar::item:selected, QMenuBar::item:pressed {{ background: {c['haut']}; }}
    QMenu {{ background: {c['panneau']}; border: 1px solid {c['trait']}; border-radius: 10px;
        padding: 6px; }}
    QMenu::item {{ padding: 7px 26px 7px 8px; border-radius: 6px; }}
    QMenu::item:selected {{ background: {c['choisi']}; }}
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
    QListWidget#messages::item:selected {{ background: {c['choisi']}; color: {c['texte']}; }}
    QLineEdit:focus {{ border: 1px solid {c['focus']}; }}
    QComboBox {{ background: {c['carte']}; border: 1px solid {c['trait']};
        border-radius: 8px; padding: 8px 11px; font-size: 11pt; }}
    QComboBox:focus {{ border: 1px solid {c['focus']}; }}
    QComboBox::drop-down {{ border: none; width: 30px; }}
    QComboBox::down-arrow {{ image: none; }}
    QComboBox QAbstractItemView {{ background: {c['panneau']}; border: 1px solid {c['trait']};
        outline: none; padding: 4px; selection-background-color: {c['choisi']};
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
