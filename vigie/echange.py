"""Fichier d'échange : réglages, messages et suivis, pour un autre ordinateur ou un collègue.

Il ne contient ni nom de compte, ni mot de passe. Tout ce qu'on y lit est vérifié : il a pu
être écrit par quelqu'un d'autre.
"""

import json
from dataclasses import asdict, fields
from pathlib import Path

from . import VERSION, mots, raccourcis
from .direct import SOURCES
from .filtres import verifier_profils
from .messages import PAR_CLE, Personnel
from .reglages import SEUILS, TAILLES, Reglages, lire_seuils
from .suivis import Suivis, normaliser

FORMAT = 1
TAILLE_MAX = 2_000_000  # octets
# Les seuls réglages échangés, et les seuls que montre la fenêtre de configuration.
CHAMPS = ("theme", "taille", "source", "apercu", "notifications", "libelles", "ouvrir_en_essai",
          "reunir", "fonds", "champ_motif",
          *SEUILS, "mots", "points_mots", "profils", "caches", "raccourcis")
PARTIES = ("reglages", "messages", "suivis")


class FichierInvalide(Exception):
    pass


def origine():
    r = Reglages()
    return {c: getattr(r, c) for c in CHAMPS}


def composer(reglages, messages, suivis, parties):
    contenu = {"reglages": reglages, "messages": [asdict(m) for m in messages],
               "suivis": {g: sorted(getattr(suivis, g)) for g in Suivis.GENRES}}
    return json.dumps({"vigie": VERSION, "format": FORMAT,
                       **{p: contenu[p] for p in PARTIES if p in parties}},
                      ensure_ascii=False, indent=2)


def verifier_reglages(lus):
    """Réglages valides de `lus` ; ceux d'origine remplacent les autres."""
    if not isinstance(lus, dict):
        raise FichierInvalide("Les réglages de ce fichier sont illisibles.")
    r = origine()
    r.update({c: v for c, v in lus.items() if c in r and type(v) is type(r[c])})
    if r["theme"] not in ("systeme", "clair", "sombre"):
        r["theme"] = "systeme"
    if r["taille"] not in TAILLES:
        r["taille"] = 100
    if r["source"] not in SOURCES:
        r["source"] = "api"
    if not lire_seuils(r).valides():
        r.update({c: getattr(Reglages, c) for c in SEUILS})
    r["mots"] = mots.nettoyer(r["mots"])
    if r["points_mots"] not in mots.POINTS:
        r["points_mots"] = mots.POINTS_ORIGINE
    r["profils"] = verifier_profils(r["profils"])
    r["caches"] = sorted({x for x in r["caches"] if isinstance(x, str)})
    r["raccourcis"] = raccourcis.differences(raccourcis.completer(r["raccourcis"]))
    return r


def lire(chemin):
    """Parties trouvées dans le fichier, et nombre de messages écartés."""
    try:
        with Path(chemin).open("rb") as f:
            octets = f.read(TAILLE_MAX + 1)
    except OSError as e:
        raise FichierInvalide(f"Ce fichier ne s'ouvre pas : {e.strerror or e}.") from None
    try:
        donnees = json.loads(octets.decode("utf-8-sig")) if len(octets) <= TAILLE_MAX else None
    except (ValueError, RecursionError):
        donnees = None
    if not isinstance(donnees, dict) or "vigie" not in donnees:
        raise FichierInvalide("Ce fichier ne vient pas de Vigie.")
    if donnees.get("format") != FORMAT:
        raise FichierInvalide("Ce fichier vient d'une version plus récente : mets Vigie à jour.")
    lu, ecartes = {}, 0
    if "reglages" in donnees:
        lu["reglages"] = verifier_reglages(donnees["reglages"])
    if isinstance(donnees.get("messages"), list):
        lu["messages"] = []
        noms = [c.name for c in fields(Personnel)]
        for d in donnees["messages"]:
            valide = (isinstance(d, dict) and all(isinstance(d.get(n), str) for n in noms)
                      and d["genre"] in PAR_CLE)
            m = Personnel(**{n: d[n] for n in noms}) if valide else None
            if m is None or m.erreur():
                ecartes += 1
            else:
                lu["messages"].append(m)
    if isinstance(donnees.get("suivis"), dict):
        lu["suivis"] = Suivis(*(
            {normaliser(n) for n in (donnees["suivis"].get(g) or ())
             if isinstance(n, str) and n.strip()}
            if isinstance(donnees["suivis"].get(g), list) else () for g in Suivis.GENRES))
    if not lu:
        raise FichierInvalide("Ce fichier est vide.")
    return lu, ecartes
