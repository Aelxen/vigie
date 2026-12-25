"""Le client face à un vrai serveur HTTP, sur la machine locale."""

import gzip
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from vigie import api, journal

LIFTWING_REEL = {  # réponse relevée le 24 décembre 2026
    "model_name": "revertrisk-language-agnostic", "model_version": "3", "wiki_db": "frwiki",
    "revision_id": 242665093,
    "output": {"prediction": False,
               "probabilities": {"true": 0.176703542470932, "false": 0.823296457529068}},
}


@pytest.fixture
def serveur(monkeypatch):
    recu, reponse = [], {"code": 200, "corps": {}, "entetes": {}}

    class Recepteur(BaseHTTPRequestHandler):
        def do_GET(self):
            taille = int(self.headers.get("Content-Length", 0))
            recu.append((self.command, self.path, dict(self.headers), self.rfile.read(taille)))
            corps = gzip.compress(json.dumps(reponse["corps"]).encode())
            self.send_response(reponse["code"])
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(corps)))
            for k, v in reponse["entetes"].items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(corps)

        do_POST = do_GET

        def log_message(self, *_):
            pass

    s = HTTPServer(("127.0.0.1", 0), Recepteur)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{s.server_port}/"
    monkeypatch.setattr(api, "API", url)
    monkeypatch.setattr(api, "LIFTWING", url)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    yield recu, reponse
    s.shutdown()
    s.server_close()


def test_score_lift_wing(serveur):
    recu, reponse = serveur
    reponse["corps"] = LIFTWING_REEL
    assert api.Client("Exemple").score_revocation(242665093) == pytest.approx(0.1767, abs=1e-4)
    methode, _, entetes, corps = recu[0]
    assert methode == "POST" and json.loads(corps) == {"rev_id": 242665093, "lang": "fr"}
    assert "Utilisateur:Exemple" in entetes["User-Agent"]


def test_429_respecte_retry_after(serveur):
    recu, reponse = serveur
    reponse.update(code=429, entetes={"Retry-After": "42"})
    client = api.Client("Exemple")
    for _ in range(2):
        with pytest.raises(api.LimiteAtteinte, match="42 s"):
            client.lire(action="query")
    assert len(recu) == 1  # le second appel n'est pas parti


def test_erreur_de_l_api_affichable(serveur):
    _, reponse = serveur
    reponse["corps"] = {"errors": [{"code": "nosuchrevid", "text": "Version introuvable."}]}
    with pytest.raises(api.ErreurApi, match="introuvable"):
        api.Client().lire(action="compare")


def test_version_que_lift_wing_ne_note_pas(serveur):
    _, reponse = serveur
    reponse.update(code=422, corps={"detail": "Reason: ['parent_revision_missing']"})
    journal.effacer()
    with pytest.raises(api.ScoreIndisponible):
        api.Client().score_revocation(1)
    assert journal.depuis()[-1].ton == "discret"
