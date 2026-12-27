"""Nettoyage de ce qu'un compte laisse en place, surtout après un blocage."""

import pytest
from PySide6.QtWidgets import QDialog, QLabel
from test_actions import client, wiki  # noqa: F401
from test_coeur import Faux, mod
from test_onglets import attendre, f  # noqa: F401
from test_outils import compte

from vigie import api, gestes, source
from vigie.actions import Bilan, nettoyer
from vigie.api import ErreurApi, LimiteAtteinte

ADMIN = frozenset({"edit", "rollback"})
VANDALE = "~2026-90001-12"


def ligne(revid, titre, parent=1):
    return {"revid": revid, "parentid": parent, "title": titre, "ns": 0, "user": "V", "size": 1,
            "comment": "", "timestamp": "2026-12-24T10:00:00Z", "tags": [], "top": True}


# --- lecture ------------------------------------------------------------------

def test_restes():
    c = Faux({"query": {"usercontribs": [ligne(9, "A"), ligne(8, "Sa page"), ligne(7, "Autre", 0)]}},
             {"query": {"usercontribs": [ligne(5, "Sa page", 0), ligne(7, "Autre", 0)]},
              "continue": {"uccontinue": "x"}})
    r = source.restes(c, "V")
    # Une page retouchée par son créateur reste une création.
    assert [m.page for m in r.modifications] == ["A"] and r.partiel
    assert [m.page for m in r.creations] == ["Sa page", "Autre"]
    assert [p["ucshow"] for p in c.appels] == ["top", "new"]


# --- publication --------------------------------------------------------------

def test_nettoyer(client, wiki):  # noqa: F811
    bilan = nettoyer(client, mod(12, page="Page", auteur="Vandale"), ADMIN, False)
    [e] = wiki.ecritures
    assert e["action"] == "rollback" and e["user"] == "Vandale" and bilan.revid == 13


def test_nettoyer_sans_revocation(client, wiki):  # noqa: F811
    nettoyer(client, mod(12, page="Page", auteur="Vandale"), frozenset({"edit"}), False)
    [e] = wiki.ecritures
    assert (e["undo"], e["undoafter"]) == ("12", "10")  # toute la série


@pytest.mark.parametrize("auteur", ["Autre", "Vandale"])
def test_nettoyer_refuse_une_page_changee(client, wiki, auteur):  # noqa: F811
    wiki.versions.insert(0, wiki.version(13, 12, auteur))
    with pytest.raises(api.ErreurApi, match="a changé"):
        nettoyer(client, mod(12, page="Page", auteur="Vandale"), ADMIN, False)
    assert not wiki.ecritures


def test_nettoyer_refuse_une_creation(client, wiki):  # noqa: F811
    wiki.versions = [wiki.version(12, 11, "Vandale"), wiki.version(11, 0, "Vandale")]
    with pytest.raises(api.ErreurApi, match="créé la page"):
        nettoyer(client, mod(12, page="Page", auteur="Vandale"), ADMIN, False)
    assert not wiki.ecritures


# --- fenêtre ------------------------------------------------------------------

def boite(monkeypatch, agir=lambda b: None, accord=True):
    vues = []

    def exec_(b):
        vues.append(b)
        attendre(lambda: "Chargement" not in b.texte.toPlainText())
        agir(b)
        return QDialog.DialogCode.Accepted if accord else QDialog.DialogCode.Rejected

    monkeypatch.setattr(gestes.DialogueNettoyage, "exec", exec_)
    return vues


def test_choix_par_defaut_et_diff(f, monkeypatch):  # noqa: F811
    m = compte(f, VANDALE)

    def voir(b):
        b.pages[1].ligne.click()
        attendre(lambda: "PROUT" in b.texte.toPlainText())
        assert b.pages[1].ligne.choisie and not b.pages[0].ligne.choisie

    vues = boite(monkeypatch, voir, accord=False)
    f.commandes["nettoyer"].trigger()
    attendre(lambda: vues and not f._nettoyages)
    b = vues[0]
    assert {p.m.page: p.case.isChecked() for p in b.pages} == {
        m.page: True, "Phare des Embruns": True, "Port de Kerlouan": True,
        "Marée noire de 1978": False}
    assert [p.m.page for p in b.creations] == ["Tonton de Kerlouan"]
    assert b.pages[1].m.revocation == 0.98 and "3 pages" in b.accord.text()
    assert not f.actes  # refusé : rien ne part


def test_nettoyage_en_essai(f, monkeypatch):  # noqa: F811
    compte(f, VANDALE)
    boite(monkeypatch)
    f.commandes["nettoyer"].trigger()
    attendre(lambda: len(f.actes) == 3 and not f._actions_encours)
    assert all(a.etat == "essai" for a in f.actes)
    assert "3 pages sur 3" in f.annonce.texte.text() and "Essai" in f.annonce.texte.text()


def publier(f, monkeypatch, reponses):  # noqa: F811
    faites = []

    def faux(_client, m, _droits, _essai):
        faites.append(m)
        r = reponses[len(faites) - 1]
        if isinstance(r, Exception):
            raise r
        return Bilan("Faite.", r)

    monkeypatch.setattr(gestes, "nettoyer", faux)
    monkeypatch.setattr(f, "demo", False)
    f.reglages.essai = False
    boite(monkeypatch)
    f._nettoyer(f.courante)
    return faites


def alerte(f):  # noqa: F811
    attendre(lambda: f._alerte_echec and f._alerte_echec.isVisible())
    texte = " ".join(e.text() for e in f._alerte_echec.findChildren(QLabel))
    f._alerte_echec.reject()
    return texte


def test_une_page_refusee_n_arrete_pas_les_autres(f, monkeypatch):  # noqa: F811
    m = compte(f, VANDALE)
    faites = publier(f, monkeypatch, [71, ErreurApi("La page a changé", "perime"), 73])
    attendre(lambda: len(f.actes) == 3 and not f._actions_encours)
    assert len(faites) == 3 and [a.echec for a in f.actes] == [False, True, False]
    assert f.actes[0].retour.revid == 71  # peut être annulée depuis « Mes actions »
    assert "2 pages sur 3" in alerte(f) and m.revid not in f.file.modifications


@pytest.mark.parametrize("erreur", [LimiteAtteinte("Limite", 40), ErreurApi("Trop", "ratelimited")])
def test_un_refus_general_arrete_tout(f, monkeypatch, erreur):  # noqa: F811
    compte(f, VANDALE)
    faites = publier(f, monkeypatch, [erreur])
    attendre(lambda: f.actes and not f._actions_encours)
    assert len(faites) == 1 and "Arrêt" in alerte(f)


def test_page_changee_pendant_le_choix(f, monkeypatch):  # noqa: F811
    compte(f, VANDALE)

    def changer(b):
        p = b.pages[0]
        d = source.dossier(f.client, p.m)
        d.serie.au_sommet = False
        b._recevoir(p, d)
        assert not p.case.isEnabled() and p not in b.choix() and "a changé" in b.texte.toPlainText()

    vues = boite(monkeypatch, changer, accord=False)
    f._nettoyer(f.courante)
    attendre(lambda: vues and not f._nettoyages)


def test_creation_examinee_dans_un_onglet(f, monkeypatch):  # noqa: F811
    compte(f, VANDALE)
    vues = boite(monkeypatch, lambda b: b.creations[0].ligne.bouton.click(), accord=False)
    f._nettoyer(f.courante)
    attendre(lambda: vues and not f._nettoyages)
    assert f.courante.page == "Tonton de Kerlouan" and f.onglet is f.courante
    attendre(lambda: f.dossier_affiche)
    assert f.commandes["supprimer"].isEnabled()


# --- après un blocage ---------------------------------------------------------

def test_propose_apres_un_blocage_mais_pas_un_signalement(f, monkeypatch):  # noqa: F811
    m = compte(f, VANDALE)
    vues = boite(monkeypatch, accord=False)
    f._actions_encours += 2
    f._blocage_fait(m, Bilan("Signalé."), False)
    assert not f._nettoyages
    f._blocage_fait(m, Bilan("Bloqué."), True)
    attendre(lambda: vues and not f._nettoyages)


def test_rien_a_nettoyer(f, monkeypatch):  # noqa: F811
    m = compte(f, VANDALE)
    vues = boite(monkeypatch)
    monkeypatch.setattr(source, "restes", lambda *a: source.Restes([], [], False))
    f._lire_restes(m, apres_blocage=True)
    attendre(lambda: not f._nettoyages)
    assert not vues and "aucune" not in f.annonce.texte.text()
    f._nettoyer(m)
    attendre(lambda: "aucune modification" in f.annonce.texte.text())


def test_ne_passe_pas_devant_une_autre_boite(f, monkeypatch):  # noqa: F811
    m = compte(f, VANDALE)
    vues = boite(monkeypatch, accord=False)
    autre = QDialog(f)
    autre.setModal(True)
    autre.show()
    f._lire_restes(m, apres_blocage=True)
    attendre(lambda: "5 pages à vérifier" in f.annonce.texte.text())
    assert not vues
    autre.close()
    autre.deleteLater()


def test_scores_lents(f, monkeypatch):  # noqa: F811
    """Un serveur de scores muet ne bloque pas la proposition."""
    m = compte(f, VANDALE)
    monkeypatch.setattr(gestes, "ATTENTE_SCORES", 50)
    lancer = f.executeur.lancer
    monkeypatch.setattr(f.client, "score_revocation", None)
    monkeypatch.setattr(f.executeur, "lancer", lambda fct, suite, echec=None, priorite=0: (
        None if priorite == 1 else lancer(fct, suite, echec, priorite)))
    vues = boite(monkeypatch, accord=False)
    f._lire_restes(m)
    attendre(lambda: vues)
    assert vues[0].pages[1].m.revocation is None and vues[0].pages[1].case.isChecked()


def test_rien_ne_s_ouvre_apres_la_fermeture(f, monkeypatch):  # noqa: F811
    vues = boite(monkeypatch)
    f.hide()
    f._proposer_nettoyage("X", source.Restes([mod(1)], [], False), True)
    assert not vues
