"""Touches de Vigie : celles d'origine, et celles que l'opérateur a choisies.

Une action est désignée partout par sa touche d'origine, « R » ou « Maj+B ». La touche
qui la déclenche, écrite à la manière de Qt (« Shift+B »), peut être une autre.
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence

from .systeme import MACOS
from .systeme import touche as nom_systeme

GROUPES = (
    ("Parcourir", (
        ("Espace", "Marquer comme vue et passer à la suivante"),
        ("K", "Marquer comme relue, sur frwiki si ton compte le permet"),
        ("⌫", "Revenir à la précédente"),
        ("Ctrl+T", "Ouvrir la suivante de la liste dans un nouvel onglet"),
        ("O", "Garder la modification dans un onglet"),
        ("Ctrl+W", "Fermer l'onglet affiché"),
        ("F5", "Actualiser la liste et la modification affichée"),
        ("P", "Mettre le flux en pause ou le reprendre"),
    )),
    ("Agir", (
        ("R", "Révoquer, ou annuler si la révocation est impossible"),
        ("E", "Faire de même et avertir le compte pour vandalisme"),
        ("M", "Révoquer avec un motif, sans message"),
        ("Maj+M", "Écrire un motif de révocation"),
        ("L", "Choisir un message, sans révoquer"),
        ("N", "Accueillir un nouveau compte"),
        ("S", "Supprimer une nouvelle page, ou demander sa suppression"),
        ("Maj+B", "Renvoyer un article au brouillon de son créateur"),
        ("Maj+P", "Protéger la page, ou demander sa protection"),
        ("B", "Bloquer le compte, ou le signaler aux administrateurs"),
        ("I", "Ignorer ce compte jusqu'à la fermeture"),
        ("Maj+U", "Suivre le compte"),
        ("Maj+A", "Suivre la page"),
        ("Ctrl+Z", "Annuler ta dernière révocation, faite par erreur"),
    )),
    ("Ouvrir et afficher", (
        ("D", "Ouvrir le diff dans le navigateur"),
        ("A", "Ouvrir l'article"),
        ("H", "Ouvrir l'historique"),
        ("U", "Ouvrir les contributions du compte"),
        ("T", "Ouvrir la page de discussion du compte"),
        ("V", "Changer de vue : côte à côte, unifié ou aperçu de la page"),
        ("C", "Afficher ou masquer la console"),
        ("Ctrl+L", "Comptes et pages suivis"),
        ("Ctrl+J", "Voir tes actions"),
        ("Ctrl+,", "Ouvrir la configuration"),
        ("F1", "Afficher l'aide"),
    )),
)
EFFETS = {cle: effet for _, lignes in GROUPES for cle, effet in lignes}
COURTS = {  # nom d'une action épinglée en bas de la fenêtre
    "Espace": "Suivante", "K": "Relue", "⌫": "Précédente", "Ctrl+T": "Nouvel onglet",
    "O": "Garder", "Ctrl+W": "Fermer l'onglet", "F5": "Actualiser", "P": "Pause",
    "R": "Révoquer", "E": "Avertir", "M": "Motif", "Maj+M": "Écrire un motif", "L": "Message",
    "N": "Accueillir", "S": "Supprimer", "Maj+B": "Brouillon", "Maj+P": "Protéger",
    "B": "Bloquer", "I": "Ignorer", "Maj+U": "Suivre le compte", "Maj+A": "Suivre la page",
    "Ctrl+Z": "Annuler", "D": "Diff", "A": "Article", "H": "Historique", "U": "Contributions",
    "T": "Discussion", "V": "Vue", "C": "Console", "Ctrl+L": "Suivis", "Ctrl+J": "Mes actions",
    "Ctrl+,": "Configuration", "F1": "Aide",
}
FIXES = (("↑ ↓", "Parcourir la liste sans marquer"), ("Ctrl+Tab", "Passer à l'onglet suivant"))

# Nom écrit par Qt, nom montré.
_NOMS = {
    "Shift": "Maj", "Space": "Espace", "Backspace": "⌫", "Ins": "Inser", "Home": "Début",
    "End": "Fin", "PgUp": "Page préc.", "PgDown": "Page suiv.", "Pause": "Pause",
}
_QT = {nom: qt for qt, nom in _NOMS.items()}
# Déplacement, validation, copie du texte et onglets : ces touches servent déjà à Qt.
_RESERVEES = {
    "Tab", "Shift+Tab", "Backtab", "Shift+Backtab", "Return", "Enter", "Esc", "Del",
    "Up", "Down", "Left", "Right", "Ctrl+Tab", "Ctrl+Shift+Tab", "Ctrl+Backtab",
    "Ctrl+Shift+Backtab", "Ctrl+C", "Ctrl+A",
    *(("Ctrl+Q", "Ctrl+H", "Ctrl+M") if MACOS else ()),
}
_MODIFICATEURS = {
    Qt.Key.Key_Shift, Qt.Key.Key_Control, Qt.Key.Key_Alt, Qt.Key.Key_AltGr, Qt.Key.Key_Meta,
    Qt.Key.Key_CapsLock, Qt.Key.Key_NumLock, Qt.Key.Key_ScrollLock, Qt.Key.Key_unknown, 0,
}


def _vers_qt(cle):
    return "+".join(_QT.get(p, p) for p in cle.split("+"))


ORIGINE = {cle: _vers_qt(cle) for cle in EFFETS}
_actuelles = dict(ORIGINE)


def refus(sequence):
    """Pourquoi cette touche ne convient pas, ou une chaîne vide."""
    if sequence in _RESERVEES:
        return f"« {ecrire(sequence)} » a déjà un rôle fixe."
    if {"Alt", "Meta"} & set(sequence.split("+")):
        return "Alt et la touche du système servent aux menus et à ton ordinateur."
    return ""


def lire(evenement):
    """Touche pressée, à la manière de Qt ; vide pour Maj ou Ctrl seules."""
    if evenement.key() in _MODIFICATEURS or not evenement.key():
        return ""
    combinaison = evenement.keyCombination()
    # Le pavé numérique donne les mêmes touches que le reste du clavier.
    modificateurs = combinaison.keyboardModifiers() & ~Qt.KeyboardModifier.KeypadModifier
    texte = QKeySequence(modificateurs.value | evenement.key()).toString(
        QKeySequence.SequenceFormat.PortableText)
    return texte if texte.isprintable() else ""  # touche sans nom, comme un accent mort


def ecrire(sequence):
    """Nom montré d'une touche écrite à la manière de Qt."""
    if sequence.endswith("++"):  # la touche « + » elle-même
        return nom_systeme("+".join(_NOMS.get(p, p) for p in sequence[:-2].split("+")) + "++")
    return nom_systeme("+".join(_NOMS.get(p, p) for p in sequence.split("+")))


def completer(choisies):
    """Touche de chaque action, d'après les choix gardés dont on écarte ce qui est invalide.

    Un choix l'emporte sur une touche d'origine : l'action qui la portait n'en a plus.
    """
    touches, prises = {}, set()
    for cle, sequence in choisies.items():
        if cle not in ORIGINE or not isinstance(sequence, str):
            continue
        if sequence:
            sequence = QKeySequence(sequence).toString(QKeySequence.SequenceFormat.PortableText)
            if not sequence or ", " in sequence or sequence in prises or refus(sequence):
                continue
            prises.add(sequence)
        touches[cle] = sequence
    for cle, sequence in ORIGINE.items():
        if cle not in touches:
            touches[cle] = "" if sequence in prises else sequence
    return {cle: touches[cle] for cle in ORIGINE}


def differences(touches):
    """Ce qu'il faut garder : les seules touches qui ne sont pas celles d'origine."""
    return {cle: s for cle, s in touches.items() if s != ORIGINE[cle]}


def regler(choisies):
    global _actuelles
    _actuelles = completer(choisies)


def actuelles():
    return dict(_actuelles)


def nom(cle):
    """Nom de la touche qui déclenche l'action, vide si elle n'en a plus."""
    return ecrire(_actuelles[cle]) if cle in _actuelles else nom_systeme(cle)


def avec(texte, cle):
    """« texte (touche) », ou le texte seul si l'action n'a plus de touche."""
    return f"{texte} ({nom(cle)})" if nom(cle) else texte
