"""Mots à surveiller : repérés dans le texte ajouté, sans tenir compte des accents.

Une étoile au début ou à la fin d'un mot en remplace la suite : « vend* » trouve « vendeur ».
"""

import re
import unicodedata
from functools import lru_cache

POINTS = (0, 10, 20, 30, 50)
POINTS_ORIGINE = 20
MOTS_MAX = 500
LONGUEUR_MAX = 80
EQUIVALENTS = {"’": "'", "ʼ": "'", "œ": "oe", "Œ": "oe", "æ": "ae", "Æ": "ae"}

_liste, _points = (), POINTS_ORIGINE


def nettoyer(mots):
    """Mots utilisables, sans doublon, dans l'ordre d'origine."""
    gardes = {}
    for mot in mots:
        mot = " ".join(mot.split()) if isinstance(mot, str) else ""
        if mot.strip("* ") and len(mot) <= LONGUEUR_MAX:
            gardes.setdefault(_plier(mot)[0], mot)
    return list(gardes.values())[:MOTS_MAX]


def regler(mots, points):
    global _liste, _points
    _liste, _points = tuple(nettoyer(mots)), points


def liste():
    return _liste


def points():
    return _points


def _plier(texte):
    """Texte en minuscules et sans accent, et la place de chaque lettre dans l'original."""
    if texte.isascii():
        return texte.lower(), range(len(texte) + 1)
    lettres, places = [], []
    for i, lettre in enumerate(texte):
        if not lettre.isascii():
            lettre = EQUIVALENTS.get(lettre) or "".join(
                x for x in unicodedata.normalize("NFD", lettre) if not unicodedata.combining(x))
        lettre = lettre.casefold()
        lettres.append(lettre)
        places += [i] * len(lettre)
    return "".join(lettres), [*places, len(texte)]


def _expression(mot):
    corps = _plier(mot)[0]
    coeur = corps.strip("*").strip()
    motif = r"\s+".join(map(re.escape, coeur.split()))
    # « !!! » se cherche même collé à un mot, alors que « con » ne doit pas trouver « contre ».
    debut = r"\w*" if corps.startswith("*") else ""
    fin = r"\w*" if corps.endswith("*") else ""
    avant = r"(?<!\w)" if debut or coeur[0].isalnum() else ""
    apres = r"(?!\w)" if fin or coeur[-1].isalnum() else ""
    return f"{avant}{debut}{motif}{fin}{apres}"


@lru_cache(maxsize=4)
def _recherche(mots):
    ordre = sorted(mots, key=len, reverse=True)  # « gros mot » passe avant « gros »
    return ordre, re.compile("|".join(f"({_expression(m)})" for m in ordre))


def trouver(texte, mots):
    """Passages (début, fin, mot) de `texte`."""
    if not mots or not texte:
        return []
    ordre, motif = _recherche(tuple(mots))
    plie, places = _plier(texte)
    return [(places[x.start()], places[x.end() - 1] + 1, ordre[x.lastindex - 1])
            for x in motif.finditer(plie)]


def _touches(morceaux, entier, mots):
    """Passages de `mots` qui touchent le texte changé d'une ligne."""
    zones, position = [], 0
    for texte, marque in morceaux:
        if marque or entier:
            zones.append((position, position + len(texte)))
        position += len(texte)
    return [p for p in trouver("".join(t for t, _ in morceaux), mots)
            if any(p[0] < fin and p[1] > debut for debut, fin in zones)]


def ajoutes(ligne, mots):
    """Passages de `mots` dans le texte que cette ligne du diff ajoute."""
    if ligne.genre != "change" or not ligne.apres:
        return []
    return _touches(ligne.apres, ligne.avant is None, mots)


def releves(lignes):
    """Mots surveillés que le diff ajoute ; ceux qu'il ne fait que déplacer n'y sont pas."""
    if not _liste:
        return ()
    comptes = {}
    for ligne in lignes:
        for *_, mot in ajoutes(ligne, _liste):
            comptes[mot] = comptes.get(mot, 0) + 1
    if not comptes:
        return ()
    for ligne in lignes:
        if ligne.genre == "change" and ligne.avant:
            for *_, mot in _touches(ligne.avant, ligne.apres is None, _liste):
                if mot in comptes:
                    comptes[mot] -= 1
    return tuple(m for m in _liste if comptes.get(m, 0) > 0)
