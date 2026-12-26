"""Comptes et pages suivis ou masqués : gardés d'une session à l'autre."""

import json
import logging
import re
from functools import lru_cache

from .reglages import dossier


def normaliser(nom):
    """Écrit un nom comme MediaWiki : sans tiret bas, majuscule au début."""
    nom = " ".join(nom.replace("_", " ").split())
    return nom[:1].upper() + nom[1:]


@lru_cache(maxsize=512)
def _motif(titre):
    return re.compile(".*".join(map(re.escape, titre.split("*"))))


def convient(titre, page):
    """`titre` peut contenir des étoiles, chacune valant n'importe quel texte."""
    return bool(_motif(titre).fullmatch(page)) if "*" in titre else titre == page


class Suivis:
    GENRES = ("comptes", "pages", "masques", "pages_masquees")
    CONTRAIRES = {"comptes": "masques", "masques": "comptes",
                  "pages": "pages_masquees", "pages_masquees": "pages"}

    def __init__(self, comptes=(), pages=(), masques=(), pages_masquees=()):
        self.comptes, self.pages = set(comptes), set(pages)
        self.masques = set(masques) - self.comptes  # suivre l'emporte sur masquer
        self.pages_masquees = set(pages_masquees) - self.pages

    def __eq__(self, autre):
        return isinstance(autre, Suivis) and all(
            getattr(self, g) == getattr(autre, g) for g in self.GENRES)

    def copie(self):
        return self.reunis(Suivis())

    def reunis(self, autres):
        return Suivis(*(getattr(self, g) | getattr(autres, g) for g in self.GENRES))

    def suit(self, m):
        return m.auteur in self.comptes or m.page in self.pages

    def masque(self, m):
        return (m.auteur in self.masques or self.page_masquee(m.page)) and not self.suit(m)

    def page_masquee(self, page):
        return any(convient(titre, page) for titre in self.pages_masquees)

    def basculer(self, genre, nom):
        """Suit ou masque `nom`, ou cesse de le faire ; renvoie le nouvel état."""
        noms = getattr(self, genre)
        noms ^= {nom}
        if nom in noms:  # suivi ou masqué, jamais les deux
            getattr(self, self.CONTRAIRES[genre]).discard(nom)
        return nom in noms

    def enregistrer(self):
        dossier().mkdir(parents=True, exist_ok=True)
        chemin = dossier() / "suivis.json"
        provisoire = chemin.with_suffix(".tmp")
        provisoire.write_text(json.dumps(
            {g: sorted(getattr(self, g)) for g in self.GENRES}, ensure_ascii=False, indent=2),
            "utf-8")
        provisoire.replace(chemin)

    @classmethod
    def charger(cls):
        try:
            donnees = json.loads((dossier() / "suivis.json").read_text("utf-8"))
            # Les comptes masqués manquent avant la 1.18.0, les pages masquées avant la 1.19.0.
            return cls(*([str(n) for n in donnees.get(g, ())] for g in cls.GENRES))
        except FileNotFoundError:
            pass
        except (OSError, ValueError, AttributeError, TypeError) as e:
            logging.warning("Suivis illisibles : %s", e)
        return cls()
