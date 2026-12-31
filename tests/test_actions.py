"""Connexion et actions face à un faux frwiki, sur la machine locale."""

import json
import threading
import urllib.parse
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pytest

from vigie import api, source
from vigie.actions import (
    MOTIFS, Demande, Retablissement, executer, marquer_relues, message_motif,
    message_vandalisme, motif_libre, motif_resume, retablir,
)
from vigie.modele import MOIS, Avertissements, Modification, Serie

ADMIN = frozenset({"edit", "rollback"})


def signature(jours):
    d = datetime.now(timezone.utc) + timedelta(hours=1) - timedelta(days=jours)
    return f"{d.day} {MOIS[d.month - 1]} {d.year} à {d:%H:%M} (CET)"


class Wiki:
    """État minimal d'un wiki : une page, une discussion, des sessions."""

    def __init__(self):
        self.ecritures, self.discussion, self.session = [], "", None
        self.versions = [self.version(12, 11, "Vandale"), self.version(11, 10, "Vandale"),
                         self.version(10, 9, "Sage")]
        self.code_demande, self.panne = None, None
        self.versions_discussion = []
        self.contenus, self.existantes, self.protections = {}, set(), []
        self.jeton_valide = "bon+\\"
        self.balises, self.balise_refusee = ["LiveRC"], None

    @staticmethod
    def version(revid, parent, auteur):
        return {"revid": revid, "parentid": parent, "user": auteur, "tags": [],
                "timestamp": "2026-12-24T10:00:00Z"}

    def erreur(self, code):
        return {"errors": [{"code": code, "text": f"Erreur {code}."}]}

    def repondre(self, p, session):
        if "assertuser" in p and session != self.session:
            return self.erreur("assertnameduserfailed"), None
        action = p["action"]
        if action == "login":
            if (p["lgname"], p["lgpassword"]) != ("Exemple@vigie", "secret-de-test"):
                return {"login": {"result": "Failed", "reason": {"text": "Identifiants faux."}}}, None
            self.session = "robot" + p["lgtoken"] + str(len(self.ecritures))
            return {"login": {"result": "Success", "lgusername": "Exemple"}}, self.session
        if action == "clientlogin":
            if p.get("logincontinue"):
                if p.get("OATHToken") != self.code_demande:
                    return {"clientlogin": {"status": "FAIL", "messagecode": "oathauth-fail"}}, None
            elif p["password"] != "mot de passe de test":
                return {"clientlogin": {"status": "FAIL", "messagecode": "wrongpassword"}}, None
            elif self.code_demande:
                champs = {"OATHToken": {"type": "string", "label": "Code"},
                          "credential": {"type": "hidden", "label": "Clé"}}
                if self.code_demande == "cle":
                    del champs["OATHToken"]
                return {"clientlogin": {"status": "UI", "messagecode": "oathauth-ui",
                                        "fields": champs}}, None
            self.session = "normale"
            return {"clientlogin": {"status": "PASS", "username": "Exemple"}}, self.session
        if action == "paraminfo":
            return {"paraminfo": {"modules": [{"name": "edit", "parameters": [
                {"name": "tags", "type": self.balises}]}]}}, None
        if p.get("meta") == "tokens":
            return {"query": {"tokens": {p["type"] + "token": self.jeton_valide}}}, None
        if p.get("meta") == "userinfo":
            return {"query": {"userinfo": {"id": 1, "name": "Exemple", "rights": ["edit"]}}}, None
        if p.get("titles", "").startswith("Discussion"):
            if p.get("rvprop") != "content":
                return {"query": {"pages": [{"revisions": self.versions_discussion}]}}, None
            return {"query": {"pages": [{"revisions": [
                {"slots": {"main": {"content": self.discussion}}}]}]}}, None
        if p.get("prop") == "info":
            return {"query": {"pages": [{"missing": p["titles"] not in self.existantes,
                                         "protection": self.protections}]}}, None
        if p.get("rvprop") == "content":
            return {"query": {"pages": [{"revisions": [
                {"slots": {"main": {"content": self.contenus.get(p["titles"], "")}}}]}]}}, None
        if "titles" in p:
            return {"query": {"pages": [{"revisions": self.versions}]}}, None
        if p.get("token") != self.jeton_valide:
            return self.erreur("badtoken"), None
        if self.panne and self.panne in (action, p.get("title")):
            return self.erreur("protectedpage"), None
        if "tags" in p and self.balise_refusee:
            return self.erreur(self.balise_refusee), None
        self.ecritures.append(p)
        if action == "rollback":
            return {"rollback": {"revid": 13}}, None
        if action in ("delete", "block", "protect"):
            return {action: {}}, None
        return {"edit": {"result": "Success", "newrevid": 14}}, None


@pytest.fixture
def wiki(monkeypatch):
    w = Wiki()

    class Recepteur(BaseHTTPRequestHandler):
        def do_GET(self):
            taille = int(self.headers.get("Content-Length", 0))
            brut = self.rfile.read(taille).decode() or urllib.parse.urlsplit(self.path).query
            if self.command == "GET":
                assert "password" not in brut and "token=" not in brut
            p = dict(urllib.parse.parse_qsl(brut, keep_blank_values=True))
            temoin = (self.headers.get("Cookie") or "").partition("s=")[2] or None
            corps, session = w.repondre(p, temoin)
            corps = json.dumps(corps).encode()
            self.send_response(200)
            if session:
                self.send_header("Set-Cookie", f"s={session}; Max-Age=9000; Path=/")
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            self.wfile.write(corps)

        do_POST = do_GET

        def log_message(self, *_):
            pass

    s = HTTPServer(("127.0.0.1", 0), Recepteur)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setattr(api, "API", f"http://127.0.0.1:{s.server_port}/")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    yield w
    s.shutdown()
    s.server_close()


@pytest.fixture
def client(wiki):
    c = api.Client()
    assert c.connecter("Exemple@vigie", "secret-de-test") is None
    return c


def demande(wiki, **k):
    m = Modification(1, 12, 11, "Phare", 0, "Vandale", datetime.now(timezone.utc), "", 1, 2)
    serie = Serie.depuis_historique(list(wiki.versions), 12)
    return Demande(m, serie, k.pop("recus", Avertissements()), **k)


# --- connexion ----------------------------------------------------------------

def test_robot_refuse(wiki):
    with pytest.raises(api.ErreurApi, match="Identifiants faux"):
        api.Client().connecter("Exemple@vigie", "non")


def test_compte_normal_avec_code(wiki):
    wiki.code_demande = "123456"
    c = api.Client()
    etape = c.connecter("Exemple", "mot de passe de test")
    assert etape.champs == (("OATHToken", "Code"),) and not c.connecte
    assert c.completer({"OATHToken": "123456"}) is None
    assert c.connecte and source.compte_connecte(c).nom == "Exemple"


def test_compte_normal_mauvais_mot_de_passe_et_cle(wiki):
    with pytest.raises(api.ErreurApi, match="incorrect"):
        api.Client().connecter("Exemple", "non")
    wiki.code_demande = "cle"
    with pytest.raises(api.ErreurApi, match="mot de passe de robot"):
        api.Client().connecter("Exemple", "mot de passe de test")


def test_session_expiree(wiki):
    c = api.Client()
    c.connecter("Exemple", "mot de passe de test")
    wiki.session = "autre"
    with pytest.raises(api.ErreurApi) as e:
        c.lire(action="query", meta="userinfo")
    assert e.value.code == "session" and not c.connecte


def test_robot_rouvre_une_session_perdue(wiki, client):
    wiki.session = "autre"
    executer(client, demande(wiki), ADMIN, essai=False)
    assert len(wiki.ecritures) == 1


def test_sans_connexion_rien_ne_part(wiki):
    with pytest.raises(api.ErreurApi, match="Connecte-toi"):
        api.Client("Exemple").ecrire("rollback", title="Phare", user="Vandale")
    with pytest.raises(ValueError):
        api.Client("Exemple").ecrire("userrights", user="Vandale")


# --- actions ------------------------------------------------------------------

def test_revocation_simple(wiki, client):
    bilan = executer(client, demande(wiki), ADMIN, essai=False)
    [r] = wiki.ecritures
    assert (r["action"], r["title"], r["user"]) == ("rollback", "Phare", "Vandale")
    assert "summary" not in r and bilan.revid == 13


def test_annulation_de_toute_la_serie_sans_droit(wiki, client):
    executer(client, demande(wiki), {"edit"}, essai=False)
    [r] = wiki.ecritures
    assert (r["action"], r["undo"], r["undoafter"]) == ("edit", "12", "10")
    assert r["summary"].startswith("Annulation de 2 modifications de [[Special:Contributions/Vandale")


def test_essai_ne_publie_rien(wiki, client):
    bilan = executer(client, demande(wiki, vandalisme=True), ADMIN, essai=True)
    assert not wiki.ecritures and "Avertissement vandalisme" in bilan.texte


def test_page_changee_entre_temps(wiki, client):
    d = demande(wiki, vandalisme=True)
    wiki.versions.insert(0, wiki.version(15, 12, "Autre"))
    with pytest.raises(api.ErreurApi, match="a changé"):
        executer(client, d, ADMIN, essai=False)
    assert not wiki.ecritures


def test_retour_puis_avertissement(wiki, client):
    executer(client, demande(wiki, vandalisme=True), ADMIN, essai=False)
    message = wiki.ecritures[1]
    assert message["title"] == "Discussion utilisateur:Vandale"
    assert message["appendtext"] == "\n\n{{subst:Avertissement vandalisme|1=Phare}} ~~~~"


def test_retour_motive_sans_message(wiki, client):
    executer(client, demande(wiki, motif=MOTIFS[0]), ADMIN, essai=False)
    (retour,) = wiki.ecritures
    assert retour["summary"].endswith(": ajout [[WP:REF|non sourcé]]")


def test_motif_et_avertissement(wiki, client):
    executer(client, demande(wiki, motif=motif_resume(" vu |  ailleurs "), vandalisme=True), ADMIN,
             essai=False)
    retour, message = wiki.ecritures
    assert retour["summary"].endswith(": vu | ailleurs")
    assert "Avertissement vandalisme" in message["appendtext"]


def test_message_de_maladresse():
    assert message_motif(SimpleNamespace(page="Phare", auteur="Vandale"), 12, MOTIFS[0]).wikicode == "{{subst:Maladresse|1=Phare|2=12|sources=oui}} ~~~~"


def test_echec_du_retour_pas_de_message(wiki, client):
    wiki.panne = "rollback"
    with pytest.raises(api.ErreurApi, match="protectedpage"):
        executer(client, demande(wiki, vandalisme=True), ADMIN, essai=False)
    assert not wiki.ecritures


def test_echec_du_message_dit_que_le_retour_est_fait(wiki, client):
    wiki.panne = "edit"
    bilan = executer(client, demande(wiki, vandalisme=True), ADMIN, essai=False)
    assert bilan.incident and bilan.revid == 13 and "n'est pas parti" in bilan.texte


def test_pas_de_double_message(wiki, client):
    d = demande(wiki, vandalisme=True)
    wiki.discussion = f"== X ==\nBonjour<!-- avertissement-niveau-1 --> Autre {signature(0)}"
    bilan = executer(client, d, ADMIN, essai=False)
    assert len(wiki.ecritures) == 1 and "vient d'en recevoir" in bilan.texte


def test_jeton_perime_renouvele(wiki, client):
    executer(client, demande(wiki), ADMIN, essai=False)
    wiki.jeton_valide = "neuf+\\"
    executer(client, demande(wiki), ADMIN, essai=False)
    assert len(wiki.ecritures) == 2


def test_apres_un_dernier_avertissement(wiki, client):
    recus = Avertissements(2, 3)
    bilan = executer(client, demande(wiki, vandalisme=True, recus=recus), ADMIN, essai=False)
    assert bilan.a_bloquer and len(wiki.ecritures) == 1


# --- messages -----------------------------------------------------------------

def test_lecture_des_avertissements():
    texte = (
        f"== Vieux ==\n<!-- avertissement-niveau-3 --> X {signature(30)}\n\n"
        f"== Sans date ==\n<!-- avertissement-niveau-3 -->\n\n"
        f"== Récent ==\n<!-- avertissement-niveau-1 --> '''[[Utilisateur:X|X]]''' {signature(2)}\n\n"
        f"== Autre ==\nBonjour {signature(0)}"
    )
    recus = Avertissements.lire(texte)
    assert recus == Avertissements(1, 1)
    assert message_vandalisme("P", recus).titre == "Dernier avertissement"


def test_motif_libre_ne_casse_pas_le_modele():
    assert motif_libre(" date = fausse ").parametre == "autre=date = fausse"
    for mauvais in ("", "a|b", "{{x}}", "~~~~", "<!-- x"):
        with pytest.raises(ValueError):
            motif_libre(mauvais)


def test_marquer_toute_la_serie_comme_relue(wiki, client):
    m = Modification(1, 12, 11, "Phare", 0, "Vandale", datetime.now(timezone.utc), "", 1, 2)
    revids = m.versions_lues(wiki.versions, Serie.depuis_historique(wiki.versions, 12))
    assert revids == [12, 11]  # pas la version du compte précédent
    assert "Essai" in marquer_relues(client, "Phare", revids, essai=True).texte
    assert not wiki.ecritures
    bilan = marquer_relues(client, "Phare", revids, essai=False)
    assert [(e["action"], e["revid"]) for e in wiki.ecritures] == [("patrol", "12"), ("patrol", "11")]
    assert "2 modifications" in bilan.texte and not bilan.incident
    wiki.panne = "patrol"
    with pytest.raises(api.ErreurApi):
        marquer_relues(client, "Phare", revids, essai=False)


# --- revenir sur une révocation -------------------------------------------------

def apres_retour(wiki):
    wiki.versions.insert(0, wiki.version(13, 12, "Exemple"))


def test_retablir(client, wiki):
    apres_retour(wiki)
    bilan = retablir(client, Retablissement("Page", 13), "Exemple", False)
    [e] = wiki.ecritures
    assert (e["title"], e["undo"], e["undoafter"], e["nocreate"]) == ("Page", "13", "12", "1")
    assert "Special:Diff/13" in e["summary"] and bilan.revid == 14 and not bilan.incident


@pytest.mark.parametrize("suivante", ["Autre", "Exemple"])
def test_retablir_refuse_si_la_page_a_change(client, wiki, suivante):
    apres_retour(wiki)
    wiki.versions.insert(0, wiki.version(14, 13, suivante))
    with pytest.raises(api.ErreurApi, match="a changé") as e:
        retablir(client, Retablissement("Page", 13), "Exemple", False)
    assert e.value.code == "perime" and not wiki.ecritures


def test_retablir_en_essai(client, wiki):
    apres_retour(wiki)
    bilan = retablir(client, Retablissement("Page", 13, "Vandale", 21), "Exemple", True)
    assert not wiki.ecritures and bilan.texte.startswith("Essai") and "retiré" in bilan.texte


@pytest.mark.parametrize("parent, attendu", [
    (20, {"undo": "21", "undoafter": "20"}), (0, {"text": "", "baserevid": "21"})])
def test_retablir_retire_aussi_le_message(client, wiki, parent, attendu):
    apres_retour(wiki)
    wiki.versions_discussion = [wiki.version(21, parent, "Exemple")]
    bilan = retablir(client, Retablissement("Page", 13, "Vandale", 21), "Exemple", False)
    _, e = wiki.ecritures
    assert e["title"] == "Discussion utilisateur:Vandale" and attendu.items() <= e.items()
    assert "appendtext" not in e and bilan.revid == 14 and not bilan.incident


def test_message_garde_si_la_discussion_a_continue(client, wiki):
    apres_retour(wiki)
    wiki.versions_discussion = [wiki.version(22, 21, "Vandale"), wiki.version(21, 0, "Exemple")]
    bilan = retablir(client, Retablissement("Page", 13, "Vandale", 21), "Exemple", False)
    assert len(wiki.ecritures) == 1 and bilan.incident and "n'a pas été retiré" in bilan.texte


def test_balise_posee_quand_elle_existe(wiki, client):
    executer(client, demande(wiki, vandalisme=True), ADMIN, essai=False)
    assert wiki.ecritures and all("tags" not in e for e in wiki.ecritures)
    client._balise, wiki.balises, wiki.ecritures = None, ["LiveRC", "Vigie"], []
    executer(client, demande(wiki, vandalisme=True), ADMIN, essai=False)
    assert [e["tags"] for e in wiki.ecritures] == ["Vigie", "Vigie"]


@pytest.mark.parametrize("code", ["badtags", "tags-apply-no-permission"])
def test_balise_refusee_n_empeche_pas_d_agir(wiki, client, code):
    wiki.balises, wiki.balise_refusee = ["Vigie"], code
    executer(client, demande(wiki), ADMIN, essai=False)
    assert len(wiki.ecritures) == 1 and "tags" not in wiki.ecritures[0]


def test_balise_introuvable_n_empeche_pas_d_agir(wiki, client, monkeypatch):
    monkeypatch.setattr(wiki, "balises", None)
    executer(client, demande(wiki), ADMIN, essai=False)
    assert len(wiki.ecritures) == 1 and "tags" not in wiki.ecritures[0]
