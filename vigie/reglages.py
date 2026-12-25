"""Réglages conservés d'une session à l'autre."""

import json
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path


def dossier():
    base = os.environ.get("APPDATA")
    racine = Path(base) if base else Path.home() / ".config"
    return racine / "Vigie"


@dataclass
class Reglages:
    utilisateur: str = ""  # « Compte » ou « Compte@robot »
    theme: str = "systeme"
    source: str = "api"  # clé de direct.SOURCES
    par_risque: bool = True
    score_min: int = 0
    articles_seuls: bool = True
    creations_seules: bool = False
    confiance: bool = False
    cote_a_cote: bool = True
    essai: bool = True  # les actions sont décrites sans être publiées

    @classmethod
    def charger(cls):
        try:
            donnees = json.loads((dossier() / "reglages.json").read_text("utf-8"))
        except (OSError, ValueError):
            return cls()
        reglages = cls()
        if isinstance(donnees, dict):
            for champ in fields(cls):
                valeur = donnees.get(champ.name)
                if type(valeur) is type(champ.default):
                    setattr(reglages, champ.name, valeur)
        return reglages

    def enregistrer(self):
        dossier().mkdir(parents=True, exist_ok=True)
        cible = dossier() / "reglages.json"
        provisoire = cible.with_suffix(".tmp")
        provisoire.write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2), "utf-8"
        )
        provisoire.replace(cible)
