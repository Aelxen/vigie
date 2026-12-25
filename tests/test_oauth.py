"""Connexion par le navigateur, face à un faux Wikimedia sur la machine locale."""

import base64
import hashlib
import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from PySide6.QtGui import QDesktopServices
from test_fenetre import app, attendre, connexion, f  # noqa: F401

from vigie import api, journal, oauth, source

JETON = "jeton-de-test"


class Wikimedia:
    """Autorisation, échange du code et API, avec les contrôles du vrai serveur."""

    def __init__(self):
        self.defi, self.valide, self.duree, self.recus = None, True, 14400, []

    def autoriser(self, adresse, accord=True):
        """Joue le navigateur : vérifie la demande, puis suit le retour."""
        base, _, requete = adresse.partition("?")
        p = dict(urllib.parse.parse_qsl(requete))
        assert base == oauth.AUTORISER and p["client_id"] == "vigie-test"
        assert p["response_type"] == "code" and p["code_challenge_method"] == "S256"
        self.defi = p["code_challenge"]
        reponse = {"code": "code-secret"} if accord else {"error": "access_denied"}
        return p["redirect_uri"] + "?" + urllib.parse.urlencode({**reponse, "state": p["state"]})

    def echanger(self, p):
        empreinte = hashlib.sha256(p["code_verifier"].encode()).digest()
        assert base64.urlsafe_b64encode(empreinte).rstrip(b"=").decode() == self.defi
        assert p["code"] == "code-secret" and p["redirect_uri"] == oauth.RETOUR
        return {"token_type": "Bearer", "expires_in": self.duree, "access_token": JETON}

    def repondre(self, porteur, p):
        if porteur and (porteur != f"Bearer {JETON}" or not self.valide):
            return {"errors": [{"code": "mwoauth-invalid-authorization", "text": "Refusé"}]}
        if p.get("meta") == "tokens":
            return {"query": {"tokens": {p["type"] + "token": "x+\\"}}}
        if p.get("action") == "edit":
            return {"edit": {"result": "Success"}}
        moi = {"id": 7, "name": "Exemple"} if porteur else {"id": 0, "name": "::1", "anon": True}
        return {"query": {"userinfo": {**moi, "rights": ["edit"], "groups": ["*"]}}}


@pytest.fixture
def wikimedia(monkeypatch):
    w = Wikimedia()

    class Recepteur(BaseHTTPRequestHandler):
        def do_GET(self):
            brut = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
            chemin, _, requete = self.path.partition("?")
            p = dict(urllib.parse.parse_qsl(brut or requete))
            porteur = self.headers.get("Authorization")
            w.recus.append((chemin, porteur))
            corps = json.dumps(w.echanger(p) if chemin == "/jeton"
                               else {"output": {"probabilities": {"true": 0.5}}}
                               if chemin == "/score" else w.repondre(porteur, p)).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            self.wfile.write(corps)

        do_POST = do_GET

        def log_message(self, *_):
            pass

    s = HTTPServer(("127.0.0.1", 0), Recepteur)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{s.server_port}"
    monkeypatch.setattr(api, "API", base + "/api")
    monkeypatch.setattr(api, "LIFTWING", base + "/score")
    monkeypatch.setattr(oauth, "ECHANGER", base + "/jeton")
    monkeypatch.setattr(oauth, "APPLICATION", "vigie-test")
    monkeypatch.setattr(oauth, "VALIDEE", True)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    yield w
    s.shutdown()
    s.server_close()


def naviguer(adresse):
    def suivre():
        try:
            urllib.request.urlopen(adresse, timeout=5).close()
        except urllib.error.HTTPError as e:
            e.close()
    fil = threading.Thread(target=suivre, daemon=True)
    fil.start()
    return fil


def ouvrir_session(w):
    c, demande = api.Client(), oauth.Demande()
    naviguer(w.autoriser(demande.adresse))
    c.connecter_navigateur(demande)
    return c


def test_connexion_et_publication(wikimedia):
    journal.effacer()
    c = ouvrir_session(wikimedia)
    assert c.connecte and c.par_navigateur and c.utilisateur == "Exemple"
    assert source.compte_connecte(c).nom == "Exemple"
    c.ecrire("edit", title="Phare", text="x")
    c.score_revocation(12)
    # Le jeton ne va qu'à frwiki.
    assert {r for r in wikimedia.recus if r[1]} == {("/api", f"Bearer {JETON}")}
    assert ("/score", None) in wikimedia.recus and ("/jeton", None) in wikimedia.recus
    notes = " ".join(str(e) for e in journal._entrees)
    assert "OAuth" in notes
    assert not any(s in notes for s in (JETON, "code-secret", c.__dict__["_porteur"]))


def test_refus_annulation_et_port_occupe(wikimedia):
    demande = oauth.Demande()
    with pytest.raises(oauth.Refus, match="déjà en attente"):
        oauth.Demande()
    naviguer(wikimedia.autoriser(demande.adresse, accord=False))
    with pytest.raises(api.ErreurApi, match="refusée"):
        api.Client().connecter_navigateur(demande)
    demande = oauth.Demande()  # l'adresse est libérée
    demande.annuler()
    with pytest.raises(api.ErreurApi, match="annulée"):
        api.Client().connecter_navigateur(demande)
    assert not wikimedia.recus


def test_un_appel_etranger_est_ignore(wikimedia):
    c, demande = api.Client(), oauth.Demande()
    fil = threading.Thread(target=c.connecter_navigateur, args=(demande,), daemon=True)
    fil.start()
    for faux in ("/retour?code=vol&state=faux", "/retour?code=vol", "/favicon.ico"):
        naviguer(oauth.RETOUR.replace("/retour", faux)).join(5)
    assert fil.is_alive() and not wikimedia.recus
    naviguer(wikimedia.autoriser(demande.adresse))
    fil.join(5)
    assert c.connecte


def test_expiration(wikimedia):
    c = ouvrir_session(wikimedia)
    wikimedia.valide = False
    with pytest.raises(api.ErreurApi) as e:
        c.lire(action="query", meta="userinfo")
    assert e.value.code == "session" and c.expiree and not c.connecte
    assert c.lire(action="query", meta="userinfo")["query"]["userinfo"]["anon"]
    wikimedia.valide, wikimedia.duree = True, 60  # la marge d'une minute est déjà passée
    c = ouvrir_session(wikimedia)
    c.verifier_echeance()
    assert c.expiree and not c.connecte


# --- fenêtres -----------------------------------------------------------------

def test_bouton_grise_avant_la_validation(connexion, monkeypatch):  # noqa: F811
    monkeypatch.setattr(oauth, "VALIDEE", False)
    d = connexion[0]()
    assert d.navigateur.isVisible() and not d.navigateur.isEnabled()
    d._occuper(True)
    d._occuper(False)  # après un mot de passe refusé
    assert d.accord.isEnabled() and not d.navigateur.isEnabled()


def test_boite_annuler_puis_reussir(connexion, wikimedia, monkeypatch, tmp_path):  # noqa: F811
    ouvertes = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda u: ouvertes.append(
        bytes(u.toEncoded()).decode()) or True)
    ouvrir, coffre = connexion
    coffre["Exemple@vigie"] = "secret"
    d = ouvrir("Exemple@vigie")
    d.client = api.Client()
    d.navigateur.click()
    assert d.refus.text() == "Annuler" and d.refus.isEnabled() and not d.accord.isEnabled()
    d.refus.click()
    attendre(lambda: d.accord.isEnabled())
    assert d.isVisible() and "annulée" in d.message.text()
    assert d.refus.text() == "Consulter sans connexion"
    d.navigateur.click()
    naviguer(wikimedia.autoriser(ouvertes[-1]))
    attendre(lambda: not d.isVisible())
    assert d.client.connecte and d.client.utilisateur == "Exemple"
    assert coffre == {"Exemple@vigie": "secret"}  # toujours proposé la prochaine fois
    assert JETON not in (tmp_path / "Vigie" / "reglages.json").read_text()


def test_fenetre_previent_a_l_expiration(f, monkeypatch):  # noqa: F811
    f.client.expiree, f.client.connecte = True, False
    attendre(lambda: "expiré" in f.annonce.texte.text())
    assert not f.client.expiree
