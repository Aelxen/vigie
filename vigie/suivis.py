"""Comptes et pages suivis, comptes masqués : gardés d'une session à l'autre."""

import json
import logging

from .reglages import dossier


def normaliser(nom):
    """Écrit un nom comme MediaWiki : sans tiret bas, majuscule au début."""
    nom = " ".join(nom.replace("_", " ").split())
    return nom[:1].upper() + nom[1:]


class Suivis:
    GENRES = ("comptes", "pages", "masques")

    def __init__(self, comptes=(), pages=(), masques=()):
        self.comptes, self.pages = set(comptes), set(pages)
        self.masques = set(masques) - self.comptes  # suivre l'emporte sur masquer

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
        return m.auteur in self.masques and not self.suit(m)

    def basculer(self, genre, nom):
        """Suit ou masque `nom`, ou cesse de le faire ; renvoie le nouvel état."""
        noms = getattr(self, genre)
        noms ^= {nom}
        if nom in noms and genre != "pages":  # suivi ou masqué, jamais les deux
            (self.masques if genre == "comptes" else self.comptes).discard(nom)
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
            # Les comptes masqués manquent dans les fichiers d'avant la 1.18.0.
            return cls(*([str(n) for n in donnees.get(g, ())] for g in cls.GENRES))
        except FileNotFoundError:
            pass
        except (OSError, ValueError, AttributeError, TypeError) as e:
            logging.warning("Suivis illisibles : %s", e)
        return cls()
