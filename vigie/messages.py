"""Messages et motifs ajoutés par l'opérateur, en plus de ceux de frwiki."""

import json
import logging
import re
from dataclasses import asdict, dataclass

from .reglages import dossier

FICHIER = "messages.json"


@dataclass(frozen=True)
class Genre:
    cle: str
    titre: str
    usage: str
    motif: str  # ce que devient le motif
    motif_requis: bool = True
    message: str = ""  # ce que devient le message, vide s'il n'y en a pas
    message_requis: bool = False


GENRES = [
    Genre("avertissement", "Avertissement",
          "Proposé avec « Message ». Si tu écris aussi un motif, il s'ajoute au menu « Motif », "
          "qui révoque sans rien envoyer.",
          "Résumé de la révocation, facultatif", False,
          "Déposé sur la page de discussion du compte", True),
    Genre("suppression", "Suppression",
          "Proposé avec « Supprimer », parmi les motifs de suppression.",
          "Inscrit au journal, ou dans la demande aux administrateurs", True,
          "Envoyé au créateur de la page, facultatif"),
    Genre("blocage", "Blocage",
          "Proposé avec « Bloquer », si ton compte peut bloquer.",
          "Inscrit au journal des blocages", True,
          "Déposé à la place de {{Bloqué}}, facultatif"),
    Genre("accueil", "Accueil",
          "Proposé avec « Accueillir », pour un compte sans page de discussion.",
          "Résumé de modification, facultatif", False,
          "Premier message sur la page de discussion du compte", True),
    Genre("signalement", "Signalement",
          "Proposé avec « Signaler », si ton compte ne peut pas bloquer.",
          "Écrit sur Wikipédia:Vandalisme en cours, après « Type de dégâts »"),
]
PAR_CLE = {g.cle: g for g in GENRES}


@dataclass
class Personnel:
    genre: str
    nom: str = ""
    motif: str = ""
    message: str = ""

    def erreur(self):
        """Ce qui empêche de s'en servir, ou une chaîne vide."""
        genre = PAR_CLE[self.genre]
        if not self.nom.strip():
            return "Donne un nom à ce message."
        if genre.motif_requis and not self.motif.strip():
            return "Écris le motif."
        if genre.message_requis and not self.message.strip():
            return "Écris le message."
        # Le motif peut finir dans un modèle : seules les barres des liens y sont sans danger.
        hors_liens = re.sub(r"\[\[[^\[\]{}]*\]\]", "", self.motif)
        if re.search(r"[{}|\n]|~~~|<!--", hors_liens):
            return "Le motif accepte des liens, mais ni modèle, ni barre verticale, ni signature."
        for ouvrant, fermant in (("{{", "}}"), ("[[", "]]"), ("<!--", "-->")):
            if self.message.count(ouvrant) != self.message.count(fermant):
                return f"Le message n'a pas autant de {ouvrant} que de {fermant}."
        return ""


# Choix fournis par Vigie que l'opérateur ne veut plus voir proposés, voir `cle_native`.
_caches = frozenset()


def regler_caches(cles):
    global _caches
    _caches = frozenset(cles)


def cle_native(genre, nom):
    return f"{genre}:{nom}"


def montre(genre, nom):
    return cle_native(genre, nom) not in _caches


def completer(wikicode, **valeurs):
    """Remplace $page, $compte, $version et $duree, et signe si rien ne l'est."""
    texte = re.sub(r"\$(page|compte|version|duree)\b",
                   lambda m: str(valeurs.get(m[1], m[0])), wikicode.strip())
    return texte if "~~~~" in texte else f"{texte} ~~~~"


def charger():
    chemin = dossier() / FICHIER
    try:
        donnees = json.loads(chemin.read_text("utf-8"))
        messages = [Personnel(**{c: str(d[c]) for c in ("genre", "nom", "motif", "message")})
                    for d in donnees]
    except FileNotFoundError:
        return []
    except (OSError, ValueError, KeyError, TypeError) as e:
        logging.error("Messages illisibles : %s", e)
        try:  # mis à l'abri : le prochain enregistrement l'écraserait
            chemin.replace(chemin.with_suffix(".illisible.json"))
        except OSError:
            pass
        return []
    return [m for m in messages if m.genre in PAR_CLE and not m.erreur()]


def enregistrer(messages):
    dossier().mkdir(parents=True, exist_ok=True)
    chemin = dossier() / FICHIER
    provisoire = chemin.with_suffix(".tmp")
    provisoire.write_text(
        json.dumps([asdict(m) for m in messages], ensure_ascii=False, indent=2), "utf-8")
    provisoire.replace(chemin)
