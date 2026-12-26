"""Réglages conservés d'une session à l'autre."""

import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from .seuils import Seuils
from .systeme import MACOS

TAILLES = (90, 100, 110, 125)
SEUILS = {  # réglage -> champ de Seuils
    "seuil_moyen": "moyen", "seuil_eleve": "eleve", "seuil_nettoyage": "nettoyage",
    "alerte_comptes": "comptes", "alerte_retours": "retours", "alerte_jours": "jours",
}


def dossier():
    base = os.environ.get("APPDATA") or os.environ.get("XDG_CONFIG_HOME")
    usuel = "Library/Application Support" if MACOS else ".config"
    racine = Path(base) if base else Path.home() / usuel
    return racine / "Vigie"


def lire_seuils(valeurs):
    return Seuils(**{nom: valeurs[champ] for champ, nom in SEUILS.items()})


@dataclass
class Reglages:
    utilisateur: str = ""  # « Compte » ou « Compte@robot »
    memoriser: bool = True  # garder le nom, et le mot de passe dans le coffre
    theme: str = "systeme"
    source: str = "api"  # clé de direct.SOURCES
    par_risque: bool = True
    score_min: int = 0
    articles_seuls: bool = True
    creations_seules: bool = False
    confiance: bool = False
    cote_a_cote: bool = True
    console: bool = True  # activité en arrière-plan, en bas de la fenêtre
    disposition: str = ""  # place des panneaux, telle que Qt l'écrit
    fenetre: str = ""  # taille et position de la fenêtre
    libelles: bool = True  # noms sous les icônes de la barre
    accueil: bool = True  # image et phrase quand rien n'est ouvert
    accueil_image: str = ""  # fichier gardé à côté des réglages, vide pour la poire
    accueil_texte: str = "Les poires vaincront"
    apercu: bool = False  # montrer chaque message avant de l'envoyer
    notifications: bool = True  # prévenir des notifications et des messages reçus
    notification_vue: int = 0  # numéro de la dernière notification déjà annoncée
    version_vue: str = ""  # dernière version dont les nouveautés ont été montrées
    essai: bool = True  # les actions sont décrites sans être publiées
    ouvrir_en_essai: bool = False  # revenir au mode Essai à chaque ouverture
    taille: int = 100  # taille de l'interface, en pourcentage
    seuil_moyen: int = Seuils.moyen
    seuil_eleve: int = Seuils.eleve
    seuil_nettoyage: int = Seuils.nettoyage
    alerte_comptes: int = Seuils.comptes
    alerte_retours: int = Seuils.retours
    alerte_jours: int = Seuils.jours
    raccourcis: dict = field(default_factory=dict)  # touches changées, voir raccourcis.py

    def seuils(self):
        return lire_seuils(vars(self))

    def verifier(self):
        """Remplace par l'origine ce qui rendrait Vigie inutilisable."""
        if not self.seuils().valides():
            for champ, nom in SEUILS.items():
                setattr(self, champ, getattr(Seuils, nom))
        if self.taille not in TAILLES:
            self.taille = 100
        if self.score_min not in (0, self.seuil_moyen, self.seuil_eleve):
            self.score_min = 0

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
                if type(valeur) is type(getattr(reglages, champ.name)):
                    setattr(reglages, champ.name, valeur)
        reglages.verifier()
        return reglages

    def enregistrer(self):
        donnees = asdict(self)
        if not self.memoriser:
            donnees["utilisateur"] = ""
        dossier().mkdir(parents=True, exist_ok=True)
        cible = dossier() / "reglages.json"
        provisoire = cible.with_suffix(".tmp")
        provisoire.write_text(
            json.dumps(donnees, ensure_ascii=False, indent=2), "utf-8"
        )
        provisoire.replace(cible)
