"""Protection des pages, et sa demande aux administrateurs."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from test_actions import client, wiki  # noqa: F401
from test_fenetre import accepter, app, attendre, f, pret  # noqa: F401

from vigie import api, source
from vigie.dialogues import DialogueDemandeProtection, DialogueProtection
from vigie.moderation import (
    AUCUN, DUREES_PROTECTION, PAGE_PROTECTION, DemandeProtection, decrire_protections,
    demander_protection, proteger,
)

SEMAINE = DUREES_PROTECTION[3]
FIN = "2027-01-01T14:00:42Z"
EN_PLACE = {"edit": ("autoconfirmed", FIN), "move": ("autoconfirmed", FIN)}


def regle(genre, niveau="autoconfirmed", fin=FIN, **k):
    return {"type": genre, "level": niveau, "expiry": fin, **k}


def demande(niveau="autoconfirmed", creation=False, vues=None, duree=SEMAINE):
    return DemandeProtection("Phare", creation, niveau, duree, "motif", vues or {})


def test_semi_protection(wiki, client):  # noqa: F811
    wiki.existantes = {"Phare"}
    bilan = proteger(client, demande(), essai=True)
    assert "Semi-protection de" in bilan.texte and not wiki.ecritures
    proteger(client, demande(), essai=False)
    e = wiki.ecritures[0]
    assert (e["action"], e["title"], e["reason"]) == ("protect", "Phare", "motif")
    assert e["protections"] == "edit=autoconfirmed|move=autoconfirmed"
    assert e["expiry"] == "1 week|1 week"


def test_les_autres_protections_sont_gardees(wiki, client):  # noqa: F811
    wiki.existantes = {"Phare"}
    wiki.protections = [regle("edit"), regle("upload", "sysop", "infinity"),
                        regle("move", "sysop", source="Autre page")]
    vues = source.protections(client, "Phare")
    assert set(vues) == {"edit", "upload"}
    proteger(client, demande("sysop", vues=vues), essai=False)
    assert wiki.ecritures[0]["protections"] == "edit=sysop|move=sysop|upload=sysop"
    assert wiki.ecritures[0]["expiry"] == "1 week|1 week|infinity"


def test_creation_et_retrait(wiki, client):  # noqa: F811
    proteger(client, demande("sysop", creation=True), essai=False)
    assert wiki.ecritures[0]["protections"] == "create=sysop"
    wiki.existantes, wiki.protections = {"Phare"}, [regle("edit"), regle("move")]
    bilan = proteger(client, demande(AUCUN, vues=EN_PLACE), essai=False)
    assert "plus protégée" in bilan.texte
    assert wiki.ecritures[1]["protections"] == "edit=all|move=all"
    assert wiki.ecritures[1]["expiry"] == "infinite|infinite"


def test_rien_si_la_situation_a_change(wiki, client):  # noqa: F811
    with pytest.raises(api.ErreurApi, match="n'existe plus"):
        proteger(client, demande(), essai=False)
    wiki.existantes = {"Phare"}
    with pytest.raises(api.ErreurApi, match="recréée"):
        proteger(client, demande(creation=True), essai=False)
    wiki.protections = [regle("edit")]
    with pytest.raises(api.ErreurApi, match="entre-temps"):
        proteger(client, demande(), essai=False)
    wiki.protections = [regle("edit", "sysop", cascade=True)]
    with pytest.raises(api.ErreurApi, match="cascade"):
        source.protections(client, "Phare")
    assert not wiki.ecritures


def test_demande_aux_administrateurs(wiki, client):  # noqa: F811
    # Forme relevée sur la page le 25 décembre 2026.
    close = "= Requêtes à traiter =\n== {{a'|Phare}} ==\n{{DPP début|statut=oui|date=hier}}\nx"
    wiki.contenus[PAGE_PROTECTION] = close + "\n== {{a'|Grand_Phare}} ==\n{{DPP début|statut=}}"
    demander_protection(client, "Phare", "Spam", essai=False)
    e = wiki.ecritures[0]
    assert (e["section"], e["sectiontitle"]) == ("new", "{{a'|1=Phare}}")
    assert e["text"].startswith("{{DPP début|statut=|date=<!--~~~~~-->}}\n")
    assert "\nSpam\n\n~~~~<!--" in e["text"] and e["text"].endswith("\n{{DPP fin}}")
    with pytest.raises(api.ErreurApi, match="déjà en attente"):
        demander_protection(client, "Grand Phare", "Spam", essai=False)


def test_description():
    assert decrire_protections(EN_PLACE) == (
        "semi-protection (modification et renommage), jusqu'au 01/01/2027")
    assert decrire_protections({"create": ("sysop", "infinity")}) == (
        "protection complète (création), sans date de fin")


# --- fenêtre ------------------------------------------------------------------

def test_boite(f):  # noqa: F811
    d = DialogueProtection(f, "Phare", False, EN_PLACE, True)
    assert d.demande() is None and not d.accord.isEnabled()
    d.duree.setCurrentIndex(4)
    d.motif.setCurrentIndex(1)
    assert d.demande().duree == SEMAINE and "Vandalisme" in d.demande().motif
    d.niveau.setCurrentIndex(d.niveau.count() - 1)  # retirer : un motif rédigé est requis
    assert d.demande() is None and not d.duree.isEnabled() and d.accord.text() == "Retirer"
    d.precision.setText("Erreur de manipulation")
    assert (d.demande().niveau, d.demande().motif) == (AUCUN, "Erreur de manipulation")


def test_touche_en_essai(f, monkeypatch):  # noqa: F811
    pret(f)

    def choisir(d):
        d.duree.setCurrentIndex(2)
        d.motif.setCurrentIndex(1)

    accepter(monkeypatch, DialogueProtection, choisir)
    QTest.keyClick(f, Qt.Key.Key_P, Qt.KeyboardModifier.ShiftModifier)
    attendre(lambda: "Semi-protection de" in f.annonce.texte.text())
    assert "pour 1 jour" in f.annonce.texte.text() and not f.pause


def test_demande_sans_le_droit(f, monkeypatch):  # noqa: F811
    pret(f)
    f.operateur.droits, f.operateur.groupes = frozenset({"edit"}), frozenset({"autopatrolled"})
    vus = []
    accepter(monkeypatch, DialogueDemandeProtection, lambda d: (
        d.choix.setCurrentIndex(1), vus.append(d.motif())))
    monkeypatch.setattr("vigie.gestes.demander_protection", lambda _c, page, motif, essai: (
        vus.append((page, essai)) or type("B", (), dict(
            texte="Demandée.", incident=False, revid=None))()))
    f._proteger()
    attendre(lambda: f.annonce.texte.text() == "Demandée.")
    assert "Vandalisme" in vus[0] and vus[1][1] is True and not f._actions_encours
