"""Réglages conservés d'une session à l'autre."""

import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from .filtres import COMPTES, COMPTES_ORIGINE, CREATIONS, EDITIONS_MAX, verifier_profils
from .mots import POINTS, POINTS_ORIGINE, nettoyer
from .styles import CONTRASTES, ORIGINE, STYLES
from .styles import verifier as verifier_style
from .raccourcis import EFFETS
from .seuils import Seuils
from .systeme import MACOS

MODES = ("surveillance", "admins")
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
    mode: str = "surveillance"  # choisi à la connexion, voir MODES
    theme: str = "systeme"  # style, voir styles.py, comme les six suivants
    theme_clair: str = "clair"  # derniers styles choisis, pour le bouton soleil et lune
    theme_sombre: str = "sombre"
    accent: str = "style"
    diff_couleurs: str = "vigie"
    diff_taille: int = 100
    diff_police: str = "style"
    compacte: bool = False  # une seule ligne par modification dans la liste
    source: str = "api"  # clé de direct.SOURCES
    par_risque: bool = True
    score_min: int = 0
    articles_seuls: bool = True
    creations: str = "avec"  # nouvelles pages : avec, sans ou seules
    comptes: list = field(default_factory=lambda: list(COMPTES_ORIGINE))  # voir filtres.COMPTES
    editions_max: int = 0  # contributions du compte au plus, 0 sans limite
    cote_a_cote: bool = True
    reunir: bool = True  # une ligne et un diff pour les modifications d'un compte à la suite
    champ_motif: bool = False  # champ du motif personnalisé toujours sous le diff
    fonds: bool = True  # fond léger des nouvelles pages et des révocations dans la liste
    console: bool = True  # activité en arrière-plan, en bas de la fenêtre
    disposition: str = ""  # place des panneaux, telle que Qt l'écrit
    fenetre: str = ""  # taille et position de la fenêtre
    fenetre_admins: str = ""  # celle du mode administrateur
    demandes_recentes: bool = False  # les demandes les plus récentes d'abord
    demandes_masquees: list = field(default_factory=list)  # voir Demande.empreinte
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
    mots: list = field(default_factory=list)  # mots surveillés, voir mots.py
    points_mots: int = POINTS_ORIGINE  # ajoutés au score quand le diff en contient
    profils: list = field(default_factory=list)  # filtres enregistrés, voir filtres.py
    caches: list = field(default_factory=list)  # messages de Vigie à ne plus proposer
    epinglees: list = field(default_factory=list)  # touches rappelées en bas de la fenêtre
    raccourcis: dict = field(default_factory=dict)  # touches changées, voir raccourcis.py

    def apparence(self):
        return {c: getattr(self, c) for c in ORIGINE}

    def retenir_style(self):
        """Garde le style choisi pour y revenir par le bouton soleil et lune."""
        if self.theme in STYLES and self.theme not in CONTRASTES:
            cote = "theme_sombre" if STYLES[self.theme]["sombre"] else "theme_clair"
            setattr(self, cote, self.theme)

    def basculer_style(self, sombre):
        """Passe de l'autre côté ; `sombre` : le style affiché l'est."""
        self.retenir_style()
        self.theme = CONTRASTES.get(self.theme) or (self.theme_clair if sombre else self.theme_sombre)

    def seuils(self):
        return lire_seuils(vars(self))

    def verifier(self):
        """Remplace par l'origine ce qui rendrait Vigie inutilisable."""
        if not self.seuils().valides():
            for champ, nom in SEUILS.items():
                setattr(self, champ, getattr(Seuils, nom))
        verifier_style(vars(self))
        for cote, sombre in (("theme_clair", False), ("theme_sombre", True)):
            if STYLES.get(getattr(self, cote), {}).get("sombre") is not sombre:
                setattr(self, cote, "sombre" if sombre else "clair")
        if self.mode not in MODES:
            self.mode = "surveillance"
        if self.taille not in TAILLES:
            self.taille = 100
        if self.score_min not in (0, self.seuil_moyen, self.seuil_eleve):
            self.score_min = 0
        self.caches = sorted({x for x in self.caches if isinstance(x, str)})
        self.demandes_masquees = [x for x in self.demandes_masquees if isinstance(x, str)]
        self.mots = nettoyer(self.mots)
        self.epinglees = [cle for cle in EFFETS if cle in self.epinglees]
        if self.points_mots not in POINTS:
            self.points_mots = POINTS_ORIGINE
        self.profils = verifier_profils(self.profils)
        self.comptes = [cle for cle, _ in COMPTES if cle in self.comptes]
        if self.creations not in (cle for _, cle in CREATIONS):
            self.creations = "avec"
        self.editions_max = max(0, min(self.editions_max, EDITIONS_MAX))

    def _reprendre(self, donnees):
        """Filtres d'avant la 1.18.0."""
        if donnees.get("confiance") is True and "comptes" not in donnees:
            self.comptes.append("confiance")
        if donnees.get("creations_seules") is True and "creations" not in donnees:
            self.creations = "seules"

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
            reglages._reprendre(donnees)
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
