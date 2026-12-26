"""Panneau « Tes actions », contributeurs annulés récemment et notifications."""

from datetime import datetime, timedelta

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog
from test_coeur import Faux, mod
from test_onglets import attendre, f  # noqa: F401
from test_outils import compte

from vigie import gestes
from vigie import source
from vigie.actes import Acte, PanneauActes
from vigie.actions import Bilan, Retablissement
from vigie.api import ErreurApi
from vigie.volet import Ligne


def lignes(panneau):
    return [w for i in range(panneau.corps.count())
            if isinstance(w := panneau.corps.itemAt(i).widget(), Ligne)]


def acte(texte="Fait.", revid=None, **k):
    return Acte("Page", texte, {"diff": revid} if revid else {"title": "Page"},
                heure=datetime.now(), **k)


# --- tes actions --------------------------------------------------------------

def test_panneau_sans_doublon(f):  # noqa: F811
    p = PanneauActes()
    p.remplir([], [])
    assert p.currentIndex() == 0
    ancien = Acte.depuis_retour(mod(5, balises=["mw-undo"]))
    p.remplir([acte("Un.", 5), acte("Non.", echec=True), acte("Oui.", 9, incident=True)],
              [ancien, Acte.depuis_retour(mod(4))])
    assert [x.etat for x in lignes(p)] == ["incomplète", "échec", "", ""]
    assert "3 actions" in p.bilan.text() and "Oui." in lignes(p)[0].detail
    p.remplir([], [ancien])
    assert len(lignes(p)) == 1 and p.bilan.text() == "Tes révocations avant cette session"
    p.deleteLater()


def test_date_d_un_acte_ancien():
    vieux = Acte("P", "", {}, heure=datetime.now() - timedelta(days=2))
    assert "/" in vieux.quand and "/" not in acte().quand


def test_retours_lus():
    ligne = {"title": "A", "ns": 0, "user": "Moi", "size": 1, "comment": "",
             "timestamp": "2026-12-24T10:00:00Z"}
    c = Faux({"query": {"usercontribs": [
        {**ligne, "revid": 5, "parentid": 4, "tags": ["mw-rollback"]},
        {**ligne, "revid": 4, "parentid": 3, "tags": ["mw-manual-revert"]},
        {**ligne, "revid": 3, "parentid": 2, "tags": []}]}})
    assert [m.revid for m in source.retours(c, "Moi")] == [5]


def test_retours_precedents_dans_la_fenetre(f):  # noqa: F811
    attendre(lambda: f.retours_anciens)
    assert [x.titre for x in lignes(f.panneau_actes)] == ["Pointe de Kerlouan", "Gare de Montclar"]


def repondre(monkeypatch, accord=True, cocher=True):
    vues = []

    def exec_(boite):
        vues.append(boite)
        boite.retrait.setChecked(cocher)
        return QDialog.DialogCode.Accepted if accord else QDialog.DialogCode.Rejected

    monkeypatch.setattr(gestes.DialogueRetablissement, "exec", exec_)
    return vues


def boutons(f):  # noqa: F811
    return [x.titre for x in lignes(f.panneau_actes) if x.bouton]


def test_revenir_sur_une_revocation(f, monkeypatch):  # noqa: F811
    attendre(lambda: f.retours_anciens)
    # La seconde page a été modifiée depuis.
    assert boutons(f) == ["Pointe de Kerlouan"] and f.commandes["annuler_dernier"].isEnabled()
    demandes = []
    monkeypatch.setattr(gestes, "retablir",
                        lambda c, r, nom, essai: demandes.append((r, essai)) or Bilan("Fait.", 960))
    monkeypatch.setattr(f, "demo", False)
    f.reglages.essai = False
    repondre(monkeypatch, accord=False)
    lignes(f.panneau_actes)[0].bouton.click()
    assert boutons(f) and not demandes
    f._noter_acte("Page", "retour", "Révoquée.", {"diff": 955},
                  retour=Retablissement("Page", 955, "Vandale", 956))
    assert boutons(f) == ["Page", "Pointe de Kerlouan"]
    repondre(monkeypatch)
    QTest.keyClick(f, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert boutons(f) == ["Pointe de Kerlouan"]  # un seul départ
    attendre(lambda: len(f.actes) == 2)
    assert demandes == [(Retablissement("Page", 955, "Vandale", 956), False)]
    assert [x.etat for x in lignes(f.panneau_actes)][:2] == ["", "rétablie"]
    repondre(monkeypatch, cocher=False)
    f._annuler_dernier()
    attendre(lambda: len(f.actes) == 3)
    assert demandes[1][0].message is None and not boutons(f)
    assert not f.commandes["annuler_dernier"].isEnabled()


@pytest.mark.parametrize("code, reste", [("perime", []), ("", ["Pointe de Kerlouan"])])
def test_revenir_en_echec(f, monkeypatch, code, reste):  # noqa: F811
    attendre(lambda: f.retours_anciens)

    def refuser(*_):
        raise ErreurApi("Refusé", code)

    monkeypatch.setattr(gestes, "retablir", refuser)
    repondre(monkeypatch)
    f._annuler_dernier()
    attendre(lambda: f.actes)
    assert boutons(f) == reste and f.actes[0].echec


def test_revocation_publiee_peut_etre_annulee(f):  # noqa: F811
    m = compte(f, "~2026-90001-12")
    f._actions_encours += 2
    f._action_faite(m, Bilan("Faite.", 77, message=78))
    assert f.actes[-1].retour == Retablissement(m.page, 77, m.auteur, 78)
    f._action_faite(m, Bilan("Supprimée.", 79), "corbeille")
    assert f.actes[-1].retour is None


def test_disposition_d_avant_le_panneau(f):  # noqa: F811
    """Une disposition enregistrée sans ce panneau est gardée, et le panneau trouve une place."""
    a = f.atelier
    p = a.panneaux["actes"]
    a.panneaux["versions"].close()
    p.setObjectName("inconnu")  # nom absent de la disposition enregistrée
    ancienne = a.etat()
    p.setObjectName("actes")
    assert a.restaurer(ancienne)
    assert a.panneaux["versions"].isHidden() and not p.isHidden() and not p.isFloating()
    assert a.dockWidgetArea(p) == a.dockWidgetArea(a.panneaux["liste"])


# --- contributeurs annulés ----------------------------------------------------

def test_comptes_annules():
    c = Faux({"query": {"recentchanges": [{"user": "A"}, {"user": "A"}, {"user": "B"}, {}]}})
    assert source.comptes_annules(c) == {"A": 2, "B": 1}
    assert c.appels[0]["rctag"] == "mw-reverted"


def test_indicateur(f):  # noqa: F811
    attendre(lambda: f.file.annulees)
    m = compte(f, "~2026-90001-12")
    assert "2 modifications annulées en 24 h" in [g.libelle for g in f.modele.genres(m)]
    puces = [f.volet.statuts.itemAt(i).widget().texte for i in range(f.volet.statuts.count())]
    assert "2 modifications annulées en 24 h" in puces
    f.file.auteurs[m.auteur].groupes = frozenset({"bot"})
    assert not any("annulée" in g.libelle for g in f.modele.genres(m))
    autre = compte(f, "Exemple-Martin")
    assert not any("annulée" in g.libelle for g in f.modele.genres(autre))


# --- notifications ------------------------------------------------------------

def notification(n, genre="mention", url="https://fr.wikipedia.org/wiki/X?markasread=1"):
    return {"id": n, "type": genre, "*": {
        "header": "<bdi>\u2068A &amp; B\u2069</bdi> t'a  mentionné",
        "links": {"primary": {"url": url}}}}


def test_lecture_des_notifications():
    c = Faux({"query": {"notifications": {"list": [
        notification(3), notification(8, "edit-user-talk", "https://exemple.org/x"),
        {"id": -1, "type": "foreign"}, {"id": 2, "type": "x", "*": {"links": {"primary": []}}}]}}})
    a, b, d = source.notifications(c)
    assert (a.numero, a.message, a.adresse) == (8, True, "")
    assert b.texte == "A & B t'a mentionné" and b.adresse.startswith("https://fr.wikipedia.org/")
    assert d.texte == "Nouvelle notification." and d.adresse == ""


def test_annonce_une_seule_fois(f, monkeypatch):  # noqa: F811
    f.client.delai_notification = timedelta(0)
    f._lire_notifications()
    attendre(lambda: f.notification.isVisible())
    assert f.notification.texte.text() == (
        "Exemple-Relecteur a laissé un message sur votre page de discussion.")
    assert f.reglages.notification_vue == 7
    f.notification.hide()
    lues = []
    monkeypatch.setattr(f, "_annoncer_notifications", lambda x, g=f._annoncer_notifications: (
        lues.append(x), g(x)))
    f._lire_notifications()
    attendre(lambda: lues)
    assert lues[0] and not f.notification.isVisible()


def test_sans_le_droit_seule_la_discussion_est_vue(f, monkeypatch):  # noqa: F811
    appels = []

    def refuser(_):
        appels.append(1)
        raise ErreurApi("Refusé", "permissiondenied")

    lectures = []
    monkeypatch.setattr(source, "notifications", refuser)
    monkeypatch.setattr(source, "message_recu", lambda _: lectures.append(1) or True)
    f._lire_notifications()
    attendre(lambda: f.notification.isVisible())
    assert "message sur ta page de discussion" in f.notification.texte.text()
    f.notification.hide()
    f._lire_notifications()
    attendre(lambda: len(lectures) == 2)
    assert len(appels) == 1 and not f.notification.isVisible()
    ouverts = []
    monkeypatch.setattr(f, "_ouvrir", lambda **k: ouverts.append(k))
    f._ouvrir_ma_discussion()
    assert ouverts[0]["title"].startswith("Discussion utilisateur:")


def test_arret_des_notifications(f, monkeypatch):  # noqa: F811
    f.commandes["notifications"].trigger()
    assert not f.reglages.notifications
    monkeypatch.setattr(source, "notifications", lambda _: 1 / 0)
    f._lire_notifications()
    assert not f.notification.isVisible()
