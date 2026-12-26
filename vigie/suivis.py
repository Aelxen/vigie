"""Comptes et pages que l'opérateur suit, gardés d'une session à l'autre."""

import json
import logging

from .reglages import dossier


def normaliser(nom):
    """Écrit un nom comme MediaWiki : sans tiret bas, majuscule au début."""
    nom = " ".join(nom.replace("_", " ").split())
    return nom[:1].upper() + nom[1:]


class Suivis:
    GENRES = ("comptes", "pages")

    def __init__(self, comptes=(), pages=()):
        self.comptes, self.pages = set(comptes), set(pages)

    def __eq__(self, autre):
        return isinstance(autre, Suivis) and (
            (self.comptes, self.pages) == (autre.comptes, autre.pages))

    def suit(self, m):
        return m.auteur in self.comptes or m.page in self.pages

    def basculer(self, genre, nom):
        """Suit `nom`, ou cesse de le suivre ; renvoie le nouvel état."""
        noms = getattr(self, genre)
        noms ^= {nom}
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
            return cls(*([str(n) for n in donnees[g]] for g in cls.GENRES))
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError) as e:
            logging.warning("Suivis illisibles : %s", e)
        return cls()
