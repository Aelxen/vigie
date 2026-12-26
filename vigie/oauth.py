"""Connexion par le navigateur, avec OAuth 2.0.

Vigie ouvre la page d'autorisation de Wikimedia et attend la réponse sur une adresse de
cet ordinateur. Elle ne voit jamais le mot de passe. Le jeton reçu reste en mémoire : il
n'est écrit nulle part et disparaît avec Vigie.

Une application de bureau ne peut pas cacher de secret. Vigie est donc déclarée « non
confidentielle » et prouve chaque demande avec PKCE.
"""

import base64
import hashlib
import secrets
import socketserver
import sys
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

# Identifiant public de Vigie, donné par Special:OAuthConsumerRegistration sur Meta-Wiki.
APPLICATION = "c5f5558e8a8bd11384abc9865fb578e0"
# Avant l'accord des administrateurs OAuth, Wikimedia refuse tout autre compte que celui
# qui a enregistré Vigie : le bouton reste grisé.
VALIDEE = False
AUTORISER = "https://meta.wikimedia.org/w/rest.php/oauth2/authorize"
ECHANGER = "https://meta.wikimedia.org/w/rest.php/oauth2/access_token"
PORT = 47815  # l'adresse de retour doit être exactement celle qui est déclarée
RETOUR = f"http://127.0.0.1:{PORT}/retour"
PATIENCE = 600  # secondes, le temps de se connecter dans le navigateur

PAGE = """<!doctype html><html lang="fr"><meta charset="utf-8"><title>Vigie</title>
<style>:root{{color-scheme:light dark}}body{{font:17px system-ui,sans-serif;display:grid;
place-content:center;min-height:90vh;margin:0 24px;text-align:center}}</style>
<h1>{titre}</h1><p>{texte}</p></html>"""


class Refus(Exception):
    """L'autorisation n'a pas abouti, avec un message affichable."""


class _Serveur(HTTPServer):
    # Sous Windows, cette option laisserait un autre programme écouter au même endroit.
    allow_reuse_address = sys.platform != "win32"
    timeout = 0.3

    def server_bind(self):
        """HTTPServer cherche ici le nom de l'ordinateur, ce qui prend 35 secondes sur un Mac."""
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


class _Reception(BaseHTTPRequestHandler):
    timeout = 5

    def do_GET(self):
        adresse = urllib.parse.urlsplit(self.path)
        p = dict(urllib.parse.parse_qsl(adresse.query))
        # Toute page ouverte dans le navigateur peut appeler cette adresse : sans le
        # témoin de la demande, l'appel est ignoré.
        if adresse.path != "/retour" or not secrets.compare_digest(
                p.get("state", "").encode(), self.server.temoin.encode()):
            self.send_error(404)
            return
        self.server.recu = p
        accord = bool(p.get("code"))
        corps = PAGE.format(
            titre="C'est fait" if accord else "Connexion annulée",
            texte="Tu peux fermer cet onglet et revenir à Vigie." if accord
            else "Rien n'a été autorisé. Tu peux fermer cet onglet.").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corps)

    def log_message(self, *_):
        """L'adresse demandée contient le code : elle ne va dans aucun journal."""


class Demande:
    """Une demande d'autorisation. `adresse` est à ouvrir dans le navigateur."""

    def __init__(self):
        self._preuve = secrets.token_urlsafe(64)
        self._annulee = threading.Event()
        try:
            self._serveur = _Serveur(("127.0.0.1", PORT), _Reception)
        except OSError as e:
            raise Refus("Une autre connexion est déjà en attente sur cet ordinateur") from e
        self._serveur.temoin = secrets.token_urlsafe(32)
        self._serveur.recu = None
        empreinte = hashlib.sha256(self._preuve.encode()).digest()
        self.adresse = AUTORISER + "?" + urllib.parse.urlencode({
            "response_type": "code", "client_id": APPLICATION, "redirect_uri": RETOUR,
            "state": self._serveur.temoin, "code_challenge_method": "S256",
            "code_challenge": base64.urlsafe_b64encode(empreinte).rstrip(b"=").decode(),
        })

    def annuler(self):
        self._annulee.set()

    def attendre(self):
        """Attend la réponse du navigateur et renvoie la requête qui donne le jeton."""
        limite = time.monotonic() + PATIENCE
        try:
            while self._serveur.recu is None:
                if self._annulee.is_set():
                    raise Refus("Connexion annulée")
                if time.monotonic() > limite:
                    raise Refus("Aucune réponse du navigateur, réessaie")
                self._serveur.handle_request()
        finally:
            self._serveur.server_close()
        code = self._serveur.recu.get("code")
        if not code:
            raise Refus("L'autorisation a été refusée dans le navigateur")
        return urllib.request.Request(ECHANGER, data=urllib.parse.urlencode({
            "grant_type": "authorization_code", "client_id": APPLICATION, "code": code,
            "redirect_uri": RETOUR, "code_verifier": self._preuve,
        }).encode())
