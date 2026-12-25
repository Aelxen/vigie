"""Les sources en temps réel, face à de faux serveurs sur la machine locale."""

import json
import socket
import threading
import time
from datetime import datetime, timezone

import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from vigie import direct
from vigie.attente import FileAttente
from vigie.demo import ClientDemo
from vigie.fenetre import Fenetre
from vigie.modele import Modification
from vigie.reglages import Reglages


@pytest.fixture(scope="session")
def app():
    yield QApplication.instance() or QApplication([])


def attendre(condition, delai=8):
    fin = time.monotonic() + delai
    while not condition():
        assert time.monotonic() < fin, "délai dépassé"
        QTest.qWait(20)


def evenement(**autres):
    return {"wiki": "frwiki", "type": "edit", "id": 9, "namespace": 0, "title": "Phare",
            "user": "~2026-1-2", "bot": False, "minor": True, "comment": "é",
            "length": {"old": 10, "new": 4}, "revision": {"old": 41, "new": 42},
            "timestamp": 1766624000, "meta": {"domain": "fr.wikipedia.org"}, **autres}


XML = ('<edit wiki="frwiki" server_name="fr.wikipedia.org" revid="42" oldid="41" type="edit" '
       'title="Modèle:L&apos;eau" user="Exemple" bot="False" minor="True" summary="a &amp; b" '
       'length_old="10" length_new="4" timestamp="1766624000"></edit>')
IRC = ("\x0314[[\x0307Modèle:Phare\x0314]]\x034 !M\x0310 \x0302https://fr.wikipedia.org/w/"
       "index.php?diff=42&oldid=41&rcid=9\x03 \x035*\x03 \x0303~2026-1-2\x03 \x035*\x03 "
       "(-6) \x0310/* Vue */ é\x03")
IRC_CREATION = ("\x0314[[\x0307Phare\x0314]]\x034 !N\x0310 \x0302https://fr.wikipedia.org/w/"
                "index.php?oldid=43&rcid=10\x03 \x035*\x03 \x0303Exemple\x03 \x035*\x03 "
                "\x02(+900)\x02 \x0310Nouvelle page")


def test_evenement():
    m = direct.lire_evenement(json.dumps(evenement()))
    assert (m.revid, m.parent, m.ecart, m.temporaire, m.mineure) == (42, 41, -6, True, True)
    assert m.date.tzinfo
    creation = evenement(type="new", length={"new": 7}, revision={"new": 50})
    m = direct.lire_evenement(json.dumps(creation))
    assert m.creation and m.parent == 0 and m.ecart == 7
    for ecarte in ({"wiki": "dewiki"}, {"type": "log"}, {"type": "categorize"},
                   {"meta": {"domain": "canary"}}):
        assert direct.lire_evenement(json.dumps(evenement(**ecarte))) is None


def test_ligne_irc():
    m = direct.lire_irc(IRC)
    assert (m.revid, m.parent, m.ecart, m.espace, m.auteur) == (42, 41, -6, 10, "~2026-1-2")
    assert m.commentaire == "/* Vue */ é" and m.mineure and not m.creation
    m = direct.lire_irc(IRC_CREATION)
    assert m.creation and m.revid == 43 and m.parent == 0 and m.ecart == 900
    assert direct.lire_irc(IRC[:60]) is None
    assert direct.lire_irc(IRC.replace("diff=42&oldid=41&rcid=9", "title=Special:Log")) is None


@pytest.fixture
def serveur():
    """Sert une fonction `repondre(prise, lecture)` par connexion."""
    ecoute = socket.create_server(("127.0.0.1", 0))
    visites = []

    def lancer(repondre):
        def servir():
            while True:
                try:
                    prise, _ = ecoute.accept()
                except OSError:
                    return
                visites.append(time.monotonic())
                with prise, prise.makefile("rb") as lecture:
                    try:
                        repondre(prise, lecture, len(visites))
                    except OSError:
                        pass
        threading.Thread(target=servir, daemon=True).start()
        return ecoute.getsockname()

    yield lancer
    ecoute.close()


def ecouter(app, source):
    recues, etats = [], []
    source.recue.connect(recues.append)
    source.connecte.connect(etats.append)
    source.demarrer()
    return recues, etats


def test_eventstreams(app, serveur, monkeypatch):
    agents = []

    def repondre(prise, lecture, _):
        while (ligne := lecture.readline().strip()):
            if ligne.lower().startswith(b"user-agent"):
                agents.append(ligne.decode())
        prise.sendall(b"HTTP/1.0 200 OK\r\nContent-Type: text/event-stream\r\n\r\n:ok\n\n")
        for e in (evenement(wiki="dewiki"), evenement()):
            prise.sendall(b"event: message\nid: []\ndata: " + json.dumps(e).encode() + b"\n\n")
        lecture.read()

    port = serveur(repondre)[1]
    monkeypatch.setattr(direct, "EVENTSTREAMS", f"http://127.0.0.1:{port}/")
    s = direct.EventStreams("Exemple")
    recues, etats = ecouter(app, s)
    attendre(lambda: recues)
    s.arreter()
    assert [m.revid for m in recues] == [42] and etats == [True]
    assert "Utilisateur:Exemple" in agents[0]


def test_xmlrcs_repond_au_ping_et_se_reconnecte(app, serveur, monkeypatch):
    recu = []

    def repondre(prise, lecture, visite):
        recu.append(lecture.readline())
        prise.sendall(b"<ok></ok>\n<ping></ping>\n")
        recu.append(lecture.readline())
        moitie = len(XML) // 2  # une ligne peut arriver en deux morceaux
        brut = XML.replace('"42"', f'"{41 + visite}"').encode()
        prise.sendall(brut[:moitie])
        time.sleep(0.05)
        prise.sendall(brut[moitie:] + b"\n")

    monkeypatch.setattr(direct.XmlRcs, "adresse", serveur(repondre))
    monkeypatch.setattr(direct, "ATTENTES", (0.05,))
    s = direct.XmlRcs()
    recues, etats = ecouter(app, s)
    attendre(lambda: len(recues) >= 2)
    s.arreter()
    assert recu[:2] == [b"S fr.wikipedia.org\n", b"pong\n"]
    assert [m.revid for m in recues[:2]] == [42, 43] and recues[0].page == "Modèle:L'eau"
    assert recues[0].espace == 10 and recues[0].commentaire == "a & b"
    assert etats[:3] == [True, False, True]


def test_irc(app, serveur, monkeypatch):
    recu = []

    def repondre(prise, lecture, _):
        recu.extend([lecture.readline(), lecture.readline()])
        prise.sendall(b":s 001 v :Bienvenue\r\nPING :abc\r\n")
        recu.extend([lecture.readline(), lecture.readline()])
        prise.sendall(b":s 366 v #fr.wikipedia :End\r\n"
                      + f":rc-pmtpa!r@s PRIVMSG #fr.wikipedia :{IRC}\r\n".encode())
        lecture.read()

    monkeypatch.setattr(direct.Irc, "adresse", serveur(repondre))
    s = direct.Irc("Exemple")
    recues, etats = ecouter(app, s)
    attendre(lambda: recues)
    s.arreter()
    assert recu[2:] == [b"JOIN #fr.wikipedia\n", b"PONG :abc\n"]
    assert b"Exemple" not in b"".join(recu)
    assert etats == [True] and recues[0].revid == 42


def test_completion_retablit_tailles_et_retours():
    file = FileAttente()
    base = dict(parent=1, page="Phare", espace=0, date=datetime.now(timezone.utc),
                commentaire="", taille_avant=6, taille_apres=0)
    file.ajouter([Modification(rcid=0, revid=2, auteur="A", **base)])
    file.ajouter([Modification(rcid=0, revid=3, auteur="B", **base)])
    assert set(file.modifications) == {2, 3}
    file.actualiser([{"revid": 3, "tags": ["mw-undo"], "ores": 0.2, "taille": 100}])
    m = file.modifications[3]
    assert set(file.modifications) == {3}  # A est déjà annulé
    assert (m.taille_avant, m.taille_apres, m.ores) == (106, 100, 0.2)


@pytest.fixture
def f(app, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))

    class Muette(direct.Direct):
        def demarrer(self):
            pass

    monkeypatch.setitem(direct.SOURCES, "irc", ("IRC", "IRC", Muette))
    fenetre = Fenetre(ClientDemo(), Reglages(source="irc"))
    fenetre.show()
    fenetre.demarrer()
    attendre(lambda: fenetre.depuis and not fenetre._flux_occupe)
    yield fenetre
    fenetre.close()


def test_la_fenetre_suit_la_source_et_se_replie(f):
    assert "relais" in f.etat.text() and f.minuterie_flux.interval() == 4000
    f.direct.connecte.emit(True)
    attendre(lambda: f.etat.text() == "En direct" and not f._flux_occupe)
    assert f.minuterie_flux.interval() == 60_000

    maintenant = datetime.now(timezone.utc)
    f.client.lignes.append({**f.client.lignes[0], "revid": 5000})
    f.direct.recue.emit(Modification(
        rcid=0, revid=5000, parent=1, page="Poussée", espace=0, auteur="Exemple-Club",
        date=maintenant, commentaire="", taille_avant=0, taille_apres=5))
    attendre(lambda: 5000 in {m.revid for m in f.modele.lignes})  # une fois le compte lu
    attendre(lambda: 5000 not in f.a_completer)  # l'API a donné balises et scores
    assert f.file.modifications[5000].ores is not None

    f.direct.connecte.emit(False)
    assert "relais" in f.etat.text() and f.minuterie_flux.interval() == 4000


def test_une_source_connectee_mais_muette_est_reperee(f):
    f.direct.connecte.emit(True)
    attendre(lambda: not f._flux_occupe)
    f._flux_occupe = True
    futur = datetime.now(timezone.utc).replace(year=2030)
    f._recevoir_flux([Modification(
        rcid=0, revid=6000 + i, parent=1, page=f"P{i}", espace=0, auteur="X", date=futur,
        commentaire="", taille_avant=0, taille_apres=5) for i in range(5)])
    assert not f.direct_actif and f.minuterie_flux.interval() == 4000


def test_changer_de_source_ferme_la_precedente(f):
    ancienne = f.direct
    f._choisir_source("api")
    assert ancienne._fin.is_set() and f.direct is None
    assert Reglages.charger().source == "api" and f.bouton_source.text() == "API"


def test_la_liste_part_vide_puis_montre_les_nouvelles(f):
    assert not f.modele.lignes and not f.file.modifications
    f._lire_flux()  # le recouvrement renvoie les anciennes : toujours rien
    attendre(lambda: not f._flux_occupe)
    assert not f.file.modifications
    f.client._publier(0, datetime.now(timezone.utc))
    f.client.lignes[-1]["revid"] = 7000
    f._lire_flux()
    attendre(lambda: not f._flux_occupe)
    assert set(f.file.modifications) == {7000}
