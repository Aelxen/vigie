"""Sources en temps réel : elles poussent chaque modification dès sa publication.

Aucune ne donne les balises ni les scores, que l'API complète ensuite. Une
coupure ne perd rien non plus : la fenêtre relit l'API après chaque connexion.
"""

import json
import logging
import random
import re
import socket
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

from PySide6.QtCore import QObject, Signal

from . import journal
from .api import user_agent
from .modele import Modification

EVENTSTREAMS = "https://stream.wikimedia.org/v2/stream/mediawiki.recentchange"
XMLRCS = ("huggle-rc.wmflabs.org", 8822)
IRC = ("irc.wikimedia.org", 6667)
DELAI = 20  # secondes avant de juger un serveur muet
ATTENTES = (2, 5, 15, 30, 60)  # entre deux essais de connexion

ESPACES = {
    "Discussion": 1, "Utilisateur": 2, "Utilisatrice": 2, "Discussion utilisateur": 3,
    "Discussion utilisatrice": 3, "Wikipédia": 4, "Discussion Wikipédia": 5, "Fichier": 6,
    "Discussion fichier": 7, "MediaWiki": 8, "Discussion MediaWiki": 9, "Modèle": 10,
    "Discussion modèle": 11, "Aide": 12, "Discussion aide": 13, "Catégorie": 14,
    "Discussion catégorie": 15, "Portail": 100, "Discussion Portail": 101, "Projet": 102,
    "Discussion Projet": 103, "Référence": 104, "Discussion Référence": 105, "Module": 828,
    "Discussion module": 829, "Sujet": 2600,
}
LIGNE_IRC = re.compile(
    r"\x0314\[\[\x0307(?P<page>.+?)\x0314\]\]\x034 (?P<drapeaux>[!NMB]*)\x0310 "
    r"\x0302\S+?\?(?P<requete>\S+?)\x03 \x035\*\x03 \x0303(?P<auteur>.+?)\x03 \x035\*\x03 "
    r"\x02?\((?P<ecart>[+-]?\d+)\)\x02? \x0310(?P<commentaire>[^\x03]*)"
)


class Coupure(Exception):
    """Connexion perdue ou refusée."""


def _modification(revid, parent, page, auteur, date, commentaire, avant, apres, espace=None,
                  creation=False, mineure=False, robot=False, rcid=0):
    if espace is None:
        espace = ESPACES.get(page.split(":", 1)[0], 0) if ":" in page else 0
    return Modification(
        rcid=rcid, revid=revid, parent=parent, page=page, espace=espace, auteur=auteur, date=date,
        commentaire=commentaire, taille_avant=avant, taille_apres=apres, creation=creation,
        mineure=mineure, robot=robot, temporaire=auteur.startswith("~2"),
    )


def lire_evenement(texte):
    """Modification de frwiki décrite par un évènement d'EventStreams, sinon None."""
    e = json.loads(texte)
    if (e.get("wiki") != "frwiki" or e.get("type") not in ("edit", "new")
            or e.get("meta", {}).get("domain") == "canary" or "user" not in e):
        return None
    tailles, versions = e.get("length", {}), e["revision"]
    return _modification(
        versions["new"], versions.get("old") or 0, e["title"], e["user"],
        datetime.fromtimestamp(e["timestamp"], timezone.utc), e.get("comment", ""),
        tailles.get("old") or 0, tailles.get("new") or 0, e["namespace"], e["type"] == "new",
        bool(e.get("minor")), bool(e.get("bot")), e.get("id") or 0,
    )


def lire_xmlrcs(element):
    """Modification décrite par une balise <edit> de XmlRcs, sinon None."""
    a = element.attrib
    if a.get("server_name") != "fr.wikipedia.org" or a.get("type") not in ("edit", "new"):
        return None
    return _modification(
        int(a["revid"]), int(a.get("oldid") or 0), a["title"], a["user"],
        datetime.fromtimestamp(int(a["timestamp"]), timezone.utc), a.get("summary", ""),
        int(a.get("length_old") or 0), int(a.get("length_new") or 0),
        creation=a["type"] == "new", mineure=a.get("minor", "").lower() == "true",
        robot=a.get("bot", "").lower() == "true",
    )


def lire_irc(texte):
    """Modification décrite par une ligne du salon #fr.wikipedia, sinon None."""
    m = LIGNE_IRC.match(texte)
    if not m:  # journal, ou ligne coupée par la limite de longueur d'IRC
        return None
    requete = dict(p.partition("=")[::2] for p in m["requete"].split("&"))
    creation = "N" in m["drapeaux"]
    revid = requete.get("oldid" if creation else "diff", "")
    if not revid.isdigit():
        return None
    ecart = int(m["ecart"])
    # IRC ne donne que l'écart : la relecture par l'API rétablit les vraies tailles.
    return _modification(
        int(revid), 0 if creation else int(requete.get("oldid") or 0), m["page"], m["auteur"],
        datetime.now(timezone.utc), m["commentaire"], max(0, -ecart), max(0, ecart),
        creation=creation, mineure="M" in m["drapeaux"], robot="B" in m["drapeaux"],
    )


class Direct(QObject):
    """Écoute une source dans son propre fil et se reconnecte seule."""

    recue = Signal(object)  # Modification
    connecte = Signal(bool)

    def __init__(self, contact="", parent=None):
        super().__init__(parent)
        self.contact = contact
        self._fin = threading.Event()

    def demarrer(self):
        threading.Thread(target=self._boucle, daemon=True, name=type(self).__name__).start()

    def arreter(self):
        """Rend la main aussitôt ; le fil se termine à sa prochaine lecture."""
        self.blockSignals(True)
        self._fin.set()

    def _boucle(self):
        echecs = 0
        while not self._fin.is_set():
            debut = time.monotonic()
            try:
                journal.noter(type(self).__name__, "connexion au serveur")
                self._ecouter()
            except (OSError, Coupure) as e:
                raison = "délai dépassé" if isinstance(e, TimeoutError) else e
                logging.warning("%s : %s", type(self).__name__, raison)
            except Exception:
                logging.exception("%s : erreur inattendue", type(self).__name__)
            if self._fin.is_set():
                return
            echecs = 0 if time.monotonic() - debut > 60 else echecs + 1
            # EventStreams ferme de lui-même au bout de 15 minutes : pas une panne.
            if echecs:
                self.connecte.emit(False)
            attente = ATTENTES[min(echecs, len(ATTENTES) - 1)]
            journal.noter(type(self).__name__, f"nouvel essai dans {attente} s", "moyen")
            self._fin.wait(attente)

    def _annoncer_connexion(self):
        journal.noter(type(self).__name__, "connexion établie", "direct")
        self.connecte.emit(True)

    def _ecouter(self):
        raise NotImplementedError

    def _traiter(self, lire, brut):
        try:
            m = lire(brut)
        except (KeyError, TypeError, ValueError) as e:
            logging.warning("%s : ligne illisible (%s)", type(self).__name__, e)
            return
        if m and not self._fin.is_set():
            self.recue.emit(m)


class EventStreams(Direct):
    def _ecouter(self):
        requete = urllib.request.Request(EVENTSTREAMS, headers={
            "User-Agent": user_agent(self.contact), "Accept": "text/event-stream",
        })
        with urllib.request.urlopen(requete, timeout=DELAI) as reponse:
            self._annoncer_connexion()
            for ligne in reponse:
                if self._fin.is_set():
                    return
                # Tous les wikis arrivent ici : on ne décode que les lignes utiles.
                if ligne.startswith(b"data:") and b'"frwiki"' in ligne:
                    self._traiter(lire_evenement, ligne[5:])


class _Prise(Direct):
    """Protocole par lignes sur une connexion TCP."""

    adresse = None
    silence = 8  # secondes sans rien recevoir avant de demander un signe de vie
    ping = b"ping\n"

    def _saluer(self):
        raise NotImplementedError

    def _ligne(self, ligne):
        raise NotImplementedError

    def _envoyer(self, texte):
        self._prise.sendall(texte.encode() + b"\n")

    def _ecouter(self):
        with socket.create_connection(self.adresse, timeout=DELAI) as self._prise:
            self._prise.settimeout(1)
            self._saluer()
            reste, dernier, demande = b"", time.monotonic(), False
            while not self._fin.is_set():
                muet = time.monotonic() - dernier
                if muet > self.silence + DELAI:
                    raise Coupure("aucune réponse du serveur")
                if muet > self.silence and not demande:
                    self._prise.sendall(self.ping)
                    demande = True
                try:
                    morceau = self._prise.recv(65536)
                except TimeoutError:
                    continue
                if not morceau:
                    raise Coupure("connexion fermée par le serveur")
                dernier, demande = time.monotonic(), False
                *lignes, reste = (reste + morceau).split(b"\n")
                for ligne in lignes:
                    self._ligne(ligne.decode("utf-8", "replace").strip("\r"))


class XmlRcs(_Prise):
    adresse = XMLRCS

    def _saluer(self):
        self._envoyer("S fr.wikipedia.org")

    def _ligne(self, ligne):
        if not ligne.startswith("<") or "<!" in ligne:
            return
        try:
            element = ET.fromstring(ligne)
        except ET.ParseError as e:
            logging.warning("XmlRcs : ligne illisible (%s)", e)
            return
        if element.tag == "ping":
            self._envoyer("pong")
        elif element.tag in ("fatal", "error"):
            raise Coupure(element.text or element.tag)
        elif element.tag == "ok":
            self._annoncer_connexion()
        elif element.tag == "edit":
            self._traiter(lire_xmlrcs, element)


class Irc(_Prise):
    adresse = IRC
    silence = 30
    ping = b"PING :vigie\r\n"

    def _saluer(self):
        # Pseudonyme au hasard : le nom du compte n'a pas à circuler ici.
        self._envoyer(f"NICK vigie{random.randrange(10**6):06}")
        self._envoyer("USER vigie 0 * :Vigie")

    def _ligne(self, ligne):
        origine, _, suite = ligne.partition(" ") if ligne.startswith(":") else ("", "", ligne)
        commande, _, arguments = suite.partition(" ")
        if commande == "PING":
            self._envoyer(f"PONG {arguments}")
        elif commande == "001":
            self._envoyer("JOIN #fr.wikipedia")
        elif commande == "366":  # fin de la liste des présents : le salon est rejoint
            self._annoncer_connexion()
        elif commande == "ERROR" or commande in ("403", "433", "465"):
            raise Coupure(arguments)
        elif commande == "PRIVMSG":
            self._traiter(lire_irc, arguments.partition(" :")[2])


# clé des réglages -> (nom court, nom complet, classe)
SOURCES = {
    "api": ("API", "API de Wikipédia, toutes les 4 secondes", None),
    "eventstreams": ("EventStreams", "EventStreams, temps réel de Wikimedia", EventStreams),
    "xmlrcs": ("XmlRcs", "XmlRcs, serveur de Huggle", XmlRcs),
    "irc": ("IRC", "IRC, salon #fr.wikipedia", Irc),
}
