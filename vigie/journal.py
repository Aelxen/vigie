"""Activité en arrière-plan, gardée en mémoire pour la console.

Les requêtes y sont décrites en clair, sans jamais recopier leurs paramètres : un mot
de passe, un code ou un jeton ne peut donc pas s'y retrouver.
"""

import logging
import threading
import time
from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import datetime

TAILLE_MAX = 1000


@dataclass
class Entree:
    numero: int
    heure: datetime
    origine: str
    texte: str
    ton: str = "texte"  # couleur du thème : texte, discret, direct, moyen ou eleve
    requete: bool = False
    duree: int | None = None  # millisecondes
    fois: int = 1

    def ligne(self):
        return (f"{self.heure:%H:%M:%S}  {self.origine} : {self.texte}"
                + (f" ({self.duree} ms)" if self.duree is not None else "")
                + (f" ×{self.fois}" if self.fois > 1 else ""))


_entrees = deque(maxlen=TAILLE_MAX)
_verrou = threading.Lock()
_dernier = 0


def noter(origine, texte, ton="texte", requete=False, duree=None):
    """Ajoute une ligne, depuis n'importe quel fil. Une répétition incrémente la dernière."""
    global _dernier
    texte = " ".join(str(texte).split())
    with _verrou:
        maintenant = datetime.now()
        d = _entrees[-1] if _entrees else None
        if d and (d.origine, d.texte, d.ton) == (origine, texte, ton):
            d.heure, d.duree, d.fois = maintenant, duree, d.fois + 1
            return
        _dernier += 1
        _entrees.append(Entree(_dernier, maintenant, origine, texte, ton, requete, duree))


def depuis(numero=0):
    """Copie des entrées à partir de `numero` compris."""
    with _verrou:
        return [replace(e) for e in _entrees if e.numero >= numero]


def effacer():
    with _verrou:
        _entrees.clear()


@contextmanager
def requete(origine, texte):
    """Note l'issue et la durée d'une requête."""
    debut = time.monotonic()

    def finir(texte, ton):
        noter(origine, texte, ton, True, round(1000 * (time.monotonic() - debut)))

    try:
        yield
    except Exception as e:
        finir(f"{texte} : {e or type(e).__name__}", getattr(e, "ton", "eleve"))
        raise
    finir(texte, "discret")


def _nombre(liste, singulier, pluriel):
    n = liste.count("|") + 1
    return f"{n} {pluriel if n > 1 else singulier}"


def decrire(p):
    """Phrase courte pour une requête à l'API, tirée des seuls champs sans secret."""
    action, titre = p.get("action"), p.get("title") or p.get("titles")
    if action == "paraminfo":
        return "recherche de la balise « Vigie »"
    if action == "query":
        if p.get("rctag"):
            return "lecture des comptes annulés depuis 24 h"
        if p.get("list") == "recentchanges":
            return ("lecture des nouvelles pages" if p.get("rctype") == "new"
                    else "lecture des modifications récentes")
        if p.get("list") == "usercontribs":
            return f"contributions de « {p.get('ucuser')} »"
        if p.get("generator") == "categorymembers":
            return f"pages de « {p.get('gcmtitle')} »"
        if str(p.get("list")).startswith("logevents"):
            return f"historique et journal de « {p.get('letitle')} »"
        if p.get("prop") == "info":
            return "état de " + _nombre(p.get("titles", ""), "page", "pages")
        if p.get("list") == "abuselog":
            return f"filtres déclenchés par « {p.get('afluser')} »"
        if p.get("list") == "users":
            return "lecture de " + _nombre(p.get("ususers", ""), "compte", "comptes")
        if p.get("meta") == "tokens":
            return "demande d'un jeton"
        if p.get("meta") == "notifications":
            return "lecture de tes notifications"
        if p.get("uiprop") == "hasmsg":
            return "message sur ta page de discussion ?"
        if p.get("meta") == "userinfo":
            return "lecture de tes droits"
        if p.get("prop", "").startswith("revisions"):
            quoi = "contenu" if p.get("rvprop") == "content" else "historique"
            if titre and "|" in titre:
                return f"{quoi} de {_nombre(titre, 'page', 'pages')}"
            if titre:
                return f"{quoi} de « {titre} »"
            if quoi == "contenu":
                return f"contenu de la version {p.get('revids')}"
            return "balises et scores de " + _nombre(str(p.get("revids")), "version", "versions")
    if action == "parse":
        return "mise en forme d'un texte"
    if action == "compare":
        return f"diff entre {p.get('fromrev')} et {p.get('torev')}"
    if action in ("login", "clientlogin"):
        return "connexion au compte"
    cible = titre or p.get("user") or ""
    nom = {"edit": "publication sur", "rollback": "révocation sur", "delete": "suppression de",
           "block": "blocage de", "protect": "protection de"}.get(action)
    return f"{nom} « {cible} »" if nom else f"requête « {action} »"


class _Relais(logging.Handler):
    """Montre aussi dans la console ce qui part dans vigie.log."""

    def emit(self, message):
        noter("Journal", message.getMessage(),
              "eleve" if message.levelno >= logging.ERROR else "moyen")


def brancher():
    logging.getLogger().addHandler(_Relais(logging.WARNING))
