"""Aperçu, message seul, accueil, contributions, journal des actions et suivis."""


import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog
from test_actions import client, signature, wiki  # noqa: F401
from test_coeur import Faux, mod
from test_onglets import attendre, f, prete  # noqa: F401

from vigie import api, maj, source
from vigie.actions import Bilan, Envoi, Message, envoyer, message_accueil
from vigie.attente import FileAttente
from vigie.filtres import Filtres
from vigie.messages import Personnel
from vigie.modele import Auteur, Avertissements
from vigie.outils import DialogueApercu, DialogueSuivis
from vigie.suivis import Suivis, normaliser
from vigie.systeme import MACOS

MESSAGE = Message("Titre", "Bonjour ~~~~", "Résumé")


def compte(f, nom):  # noqa: F811
    m = next(m for m in f.modele.lignes if m.auteur == nom)
    f._montrer(m)
    prete(f)
    return m


# --- requêtes -----------------------------------------------------------------

def test_apercu_signale_les_modeles_absents():
    c = Faux({"parse": {
        "text": '<style>x{}</style><p>{{subst:Absent un|1=a}} <img src="https://x/y.png"></p>',
        "templates": [{"title": "Modèle:Absent deux", "exists": False},
                      {"title": "Modèle:Clr", "exists": True}]}})
    a = source.apercu(c, "x", "Discussion utilisateur:Y")
    assert a.manquants == ("Absent un", "Absent deux")
    assert "style" not in a.html and "img" not in a.html
    assert c.appels[0]["action"] == "parse" and c.appels[0]["pst"] == "1"


def test_contributions():
    c = Faux({"query": {"usercontribs": [
        {"revid": 5, "parentid": 4, "ns": 0, "title": "A", "user": "~2026-1", "size": 10,
         "sizediff": -3, "timestamp": "2026-12-24T10:00:00Z", "tags": ["mw-reverted"],
         "oresscores": [], "comment": ""},
        {"revid": 3, "parentid": 0, "ns": 2, "title": "B", "user": "~2026-1", "size": 7,
         "sizediff": 7, "timestamp": "2026-12-24T09:00:00Z", "tags": [], "comment": ""}]}})
    a, b = source.contributions(c, "~2026-1", True)
    assert a.deja_annulee and a.ecart == -3 and a.temporaire and not a.creation
    assert b.creation and b.ecart == 7


def test_message_seul(wiki, client):  # noqa: F811
    bilan = envoyer(client, Envoi("Vandale", MESSAGE), essai=False)
    [e] = wiki.ecritures
    assert e["title"] == "Discussion utilisateur:Vandale" and e["summary"] == "Résumé"
    assert e["appendtext"] == "Bonjour ~~~~" and bilan.revid == 14
    envoyer(client, Envoi("Vandale", MESSAGE), essai=True)
    assert len(wiki.ecritures) == 1


def test_message_seul_refuse_si_un_autre_est_arrive(wiki, client):  # noqa: F811
    wiki.discussion = f"== X ==\n<!-- avertissement-niveau-1 --> {signature(1)}"
    with pytest.raises(api.ErreurApi, match="autre message"):
        envoyer(client, Envoi("Vandale", MESSAGE), essai=False)
    envoyer(client, Envoi("Vandale", MESSAGE, Avertissements(1, 1)), essai=False)
    assert wiki.ecritures[0]["appendtext"].startswith("\n\n")


def test_accueil_une_seule_fois(wiki, client):  # noqa: F811
    wiki.discussion = "Bienvenue"
    with pytest.raises(api.ErreurApi, match="déjà une page"):
        envoyer(client, Envoi("Nouveau", MESSAGE, accueil=True), essai=False)
    wiki.discussion = ""
    envoyer(client, Envoi("Nouveau", MESSAGE, accueil=True), essai=False)
    assert len(wiki.ecritures) == 1


def test_modeles_d_accueil():
    m = mod(1)
    assert message_accueil(m).wikicode == (
        "{{Bienvenue nouveau|{{subst:REVISIONUSER}}|sign=~~~~}}")
    assert "IP méritante" in message_accueil(mod(1, temporaire=True)).wikicode
    v = message_accueil(m, Personnel("accueil", "Le mien", "", "Salut $compte"))
    assert v.wikicode == f"Salut {m.auteur} ~~~~" and v.resume == "Message de bienvenue"


# --- suivis -------------------------------------------------------------------

def test_suivis_en_haut_malgre_les_filtres():
    q = FileAttente()
    a, b = mod(1, "P", "A"), mod(2, "Q", "B")
    a.espace = 4
    q.ajouter([a, b])
    q.noter_auteurs([Auteur("A", groupes=frozenset({"sysop"})), Auteur("B")])
    assert q.visibles() == [b]
    q.suivis = Suivis(comptes={"A"})
    assert q.visibles(filtres=Filtres(score_min=90)) == [a] and q.visibles(par_risque=False) == [a, b]


def test_suivis_gardes(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    s = Suivis.charger()
    assert s.basculer("pages", normaliser("  éléphant_d'Asie "))
    s.basculer("comptes", "A")
    s.basculer("comptes", "A")
    s.enregistrer()
    assert Suivis.charger().pages == {"Éléphant d'Asie"} and not Suivis.charger().comptes
    (tmp_path / "Vigie" / "suivis.json").write_text("[1")
    assert not Suivis.charger().pages


def test_suivre_depuis_la_fenetre(f):  # noqa: F811
    m = compte(f, "Exemple-Martin")
    QTest.keyClick(f, Qt.Key.Key_U, Qt.KeyboardModifier.ShiftModifier)
    assert {x.auteur for x in f.modele.lignes[:2]} == {m.auteur}  # le modèle, filtré jusque-là, aussi
    assert "Tu suis" in f.annonce.texte.text()
    assert "Ne plus suivre ce compte" in f.commandes["suivre_compte"].text()
    d = DialogueSuivis(f, f.file.suivis, f._changer_suivi)
    d.saisie.setText("rivière Aubrette")
    d.genre = "pages"
    d._ajouter()
    assert f.file.suivis.pages == {"Rivière Aubrette"}
    d._montrer("comptes")
    d._retirer()
    assert not f.file.suivis.comptes
    f.annonce.hide()
    f._signaler_suivis([x for x in f.modele.lignes if x.page == "Rivière Aubrette"])
    assert "Rivière Aubrette" in f.annonce.texte.text() and f.annonce.isVisible()


# --- fenêtre ------------------------------------------------------------------

def test_contributions_ouvertes_dans_un_onglet(f):  # noqa: F811
    m = compte(f, "~2026-90001-12")
    v = f.volet
    attendre(lambda: v.lignes_contributions.count() == 2)
    assert "dont 1 annulée" in v.bilan_contributions.text()
    premiere, seconde = (v.lignes_contributions.itemAt(i).widget() for i in range(2))
    assert not premiere.isEnabled()  # celle déjà affichée
    seconde.click()
    assert f.courante.revid == 901 and f.onglet is f.courante and m in f.modele.lignes


def test_volet_supprimer_et_bloquer_reagissent_au_clic(f, monkeypatch):  # noqa: F811
    compte(f, "~2026-90001-12")
    vus = []
    monkeypatch.setattr("vigie.gestes.DialogueBlocage.exec",
                        lambda d: vus.append(d) or QDialog.DialogCode.Rejected)
    f.volet.bloquer.click()
    assert vus
    f.volet.supprimer.click()
    assert "S ne sert" in f.annonce.texte.text()


def choisir(texte):
    def agir():
        menu = QApplication.activePopupWidget()
        next(a for a in menu.actions() if texte in a.text()).trigger()
        menu.close()
    QTimer.singleShot(100, agir)


def test_avertir_seulement_puis_journal(f):  # noqa: F811
    m = compte(f, "Exemple-Durand")
    choisir("Ajout sans source")
    QTest.keyClick(f, Qt.Key.Key_L)
    attendre(lambda: f.actes)
    assert f.courante is m and f.actes[0].etat == "essai" and "Message «\u00a0Maladresse\u00a0» à «\u00a0Exemple-Durand\u00a0»" in f.actes[0].texte
    ouverts = []
    f._ouvrir = lambda **k: ouverts.append(k)
    f.atelier.panneaux["actes"].close()
    if MACOS:  # sans vrai bureau, la fenêtre reste inactive après un menu, et sans raccourci
        f.commandes["actes"].trigger()
    else:
        QTest.keyClick(f, Qt.Key.Key_J, Qt.KeyboardModifier.ControlModifier)
    assert not f.atelier.panneaux["actes"].isHidden()
    f.panneau_actes.corps.itemAt(1).widget().click()
    assert ouverts == [{"title": "Discussion utilisateur:Exemple-Durand"}]


def test_message_envoye_fait_relire_les_avertissements(f, monkeypatch):  # noqa: F811
    m = compte(f, "Exemple-Durand")
    monkeypatch.setattr("vigie.gestes.envoyer", lambda *a: Bilan("Envoyé.", 77))
    ancien = f.dossier_affiche
    f._envoyer(m, MESSAGE, Avertissements())
    f._envoyer(m, MESSAGE, Avertissements())  # double appui : un seul départ
    attendre(lambda: f.actes)
    attendre(lambda: f.dossier_affiche and f.dossier_affiche is not ancien)
    assert len(f.actes) == 1 and f.actes[0].lien == {"diff": 77}


def test_accueillir(f):  # noqa: F811
    compte(f, "Exemple-Durand")
    assert not f.volet.accueillir.isVisible()
    QTest.keyClick(f, Qt.Key.Key_N)
    attendre(lambda: f.actes)
    assert "Bienvenue nouveau" in f.actes[0].texte


def test_apercu_avant_envoi(f, monkeypatch):  # noqa: F811
    m = compte(f, "~2026-90001-12")
    f.commandes["apercu"].trigger()
    assert f.reglages.apercu
    reponses = [QDialog.DialogCode.Rejected, QDialog.DialogCode.Accepted]
    vus = []
    monkeypatch.setattr(DialogueApercu, "exec", lambda d: vus.append(d) or reponses.pop(0))
    QTest.keyClick(f, Qt.Key.Key_E)
    assert vus and f.courante is m and not f._actions_encours
    QTest.keyClick(f, Qt.Key.Key_R)  # sans message, rien à montrer
    attendre(lambda: f.actes)
    assert len(vus) == 1


def test_dialogue_d_apercu(f, monkeypatch):  # noqa: F811
    d = DialogueApercu(f, f.client, f.executeur, MESSAGE, "X", envoyer=True)
    attendre(lambda: "Bonjour" in d.texte.toPlainText())
    assert d.accord.text() == "Envoyer" and not d.alerte.text()
    monkeypatch.setattr(source, "apercu", lambda *a: source.Apercu("", ("Absent",)))
    d = DialogueApercu(f, f.client, f.executeur, MESSAGE, "X", envoyer=True)
    attendre(lambda: d.alerte.text())
    assert "Absent" in d.alerte.text() and d.accord.text() == "Envoyer quand même"


# --- version installée --------------------------------------------------------

def test_version_publiee(monkeypatch):
    assert maj._lire_publication('{"url": "x", "tag_name": "v1.2.0", "name": "y"}') == "1.2.0"
    with pytest.raises(api.ErreurApi):
        maj._lire_publication("{}")




def test_boite_fermee_detruite_par_qt_seul(f):  # noqa: F811
    """Le ramasse-miettes la détruisait parfois pendant un parcours de Qt : plantage."""
    import gc

    from PySide6.QtCore import QEvent, QTimer
    from PySide6.QtWidgets import QApplication, QDialog

    from vigie import dialogues

    detruites = []

    class Boite(dialogues.Dialogue):
        def __init__(self):
            super().__init__(f, "Essai", "Essai")
            self.boucle = lambda: self  # cycle, comme en font les signaux reliés
            self.destroyed.connect(lambda: detruites.append(True))

    def ouvrir():
        boite = Boite()
        QTimer.singleShot(0, boite.reject)
        assert boite.exec() == QDialog.DialogCode.Rejected
        assert boite.windowTitle() == "Essai"  # encore lisible par l'appelant

    ouvrir()
    gc.collect()
    assert not detruites
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    attendre(lambda: detruites)
    assert not dialogues._ouvertes
