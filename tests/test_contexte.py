"""Protection proposée pour une page instable, et filtres anti-abus du compte."""

from datetime import datetime, timedelta, timezone

import pytest
from test_coeur import Faux, mod
from test_fenetre import accepter, pret
from test_onglets import attendre, f  # noqa: F401
from test_outils import compte

from vigie import source
from vigie.api import ErreurApi
from vigie.dialogues import DialogueDemandeProtection
from vigie.modele import Instabilite
from vigie.volet import LigneFiltre

MAINTENANT = datetime(2026, 12, 25, 12, tzinfo=timezone.utc)


def version(jours, nom, *balises):
    date = MAINTENANT - timedelta(days=jours)
    return {"timestamp": date.strftime("%Y-%m-%dT%H:%M:%SZ"), "user": nom, "tags": list(balises)}


INSTABLE = [version(0.1, "R", "mw-rollback"), version(0.2, "A", "mw-reverted"),
            version(1, "B", "mw-reverted"), version(2, "R", "mw-undo"),
            version(3.5, "C", "mw-reverted"), version(3.6, "C", "mw-reverted")]


def lire(versions, protections=()):
    return Instabilite.lire(versions, protections, MAINTENANT)


def test_page_instable():
    vue = lire(INSTABLE)
    assert vue == Instabilite(4, 3, 4)
    assert str(vue) == "4 modifications annulées en 4 jours, de 3 comptes"
    assert "24 heures" in str(Instabilite(3, 3, 1))


@pytest.mark.parametrize("versions", [
    [], INSTABLE[:4],  # deux comptes seulement
    INSTABLE[1:3] + INSTABLE[4:],  # aucun retour visible
    [*INSTABLE[:4], version(6, "C", "mw-reverted")],  # trop ancien
    [*INSTABLE[:4], {k: v for k, v in INSTABLE[4].items() if k != "user"}],  # nom masqué
])
def test_page_calme(versions):
    assert lire(versions) is None


def test_page_deja_protegee():
    assert lire(INSTABLE, [{"type": "edit", "level": "autoconfirmed"}]) is None
    assert lire(INSTABLE, [{"type": "move", "level": "sysop"}])


@pytest.mark.parametrize("espace, proposee", [(0, True), (10, True), (1, False), (4, False)])
def test_espaces_concernes(monkeypatch, espace, proposee):
    ecart = datetime.now(timezone.utc) - MAINTENANT
    versions = []
    for i, v in enumerate(INSTABLE):
        date = source.lire_date(v["timestamp"]) + ecart
        versions.append({**v, "revid": 9 - i, "parentid": 8 - i,
                         "timestamp": date.strftime("%Y-%m-%dT%H:%M:%SZ")})
    c = Faux({"query": {"pages": [{"revisions": versions, "protection": []}]}})
    c.connecte = False
    monkeypatch.setattr(source, "diff", lambda *_: [])
    m = mod(9)
    m.espace = espace
    assert bool(source.dossier(c, m).instabilite) is proposee
    assert len(c.appels) == 1 and c.appels[0]["inprop"] == "protection"


def entree(n, filtre, effet, **k):
    return {"id": n, "filter": filtre, "title": "P", "result": effet,
            "timestamp": "2026-12-25T10:00:00Z", **k}


def test_filtres():
    c = Faux({"query": {"abuselog": [
        entree(6, "Insultes", "disallow"), entree(5, "Insultes", "warn"),
        entree(4, "Filtre de test 3", ""), entree(3, "Lien", "tag"), entree(2, "", ""),
        entree(1, "Lien", "warn,disallow")]}})
    vus = source.filtres(c, "~2026-1")
    assert [(d.numero, d.etat, d.bloquee) for d in vus] == [
        (6, "bloquée", True), (5, "avertie", False), (3, "balisée", False), (2, "notée", False),
        (1, "bloquée", True)]
    assert vus[3].filtre == "Filtre sans nom" and c.appels[0]["afluser"] == "~2026-1"


def test_filtres_dans_la_fiche(f, monkeypatch):  # noqa: F811
    m = compte(f, "~2026-90001-12")
    v = f.volet
    attendre(lambda: not v.filtres.isHidden())
    assert v.bilan_filtres.text() == (
        "4 filtres anti-abus déclenchés en 90 jours, dont 2 tentatives bloquées")
    lignes = [v.lignes_filtres.itemAt(i).widget() for i in range(v.lignes_filtres.count())]
    assert len(lignes) == 3 and all(isinstance(x, LigneFiltre) for x in lignes)
    f._afficher_fiche()  # la fiche est refaite à chaque lecture
    puces = [v.statuts.itemAt(i).widget().texte for i in range(v.statuts.count())]
    assert puces.count("4 filtres déclenchés") == 1
    ouverts = []
    monkeypatch.setattr(f, "_ouvrir", lambda **k: ouverts.append(k))
    lignes[0].click()
    v.tous_les_filtres.click()
    assert ouverts == [{"title": "Special:AbuseLog/90"},
                       {"title": "Special:AbuseLog", "wpSearchUser": m.auteur}]
    compte(f, "Exemple-Martin")
    attendre(lambda: "Exemple-Martin" in f.filtres)
    assert v.filtres.isHidden()


def test_filtres_refuses(f, monkeypatch):  # noqa: F811
    def refuser(*_):
        raise ErreurApi("Droits insuffisants", "permissiondenied")

    monkeypatch.setattr(source, "filtres", refuser)
    f.filtres.clear()
    m = compte(f, "~2026-90001-12")
    attendre(lambda: m.auteur in f.contributions)
    assert f.volet.filtres.isHidden() and not f.annonce.isVisible()


def test_protection_proposee(f, monkeypatch):  # noqa: F811
    pret(f)
    compte(f, "~2026-90001-12")
    v = f.volet
    assert not v.instable.isHidden() and "de 3 comptes" in v.motif_protection.text()
    assert any(f.puces.itemAt(i).widget().texte == "Page souvent annulée"
               for i in range(f.puces.count()))
    assert v.proteger.text() == "Protéger la page"
    f.operateur.droits, f.operateur.groupes = frozenset({"edit"}), frozenset({"autopatrolled"})
    f._afficher_fiche()
    assert v.proteger.text() == "Demander la protection"
    vus = []
    accepter(monkeypatch, DialogueDemandeProtection, lambda d: (
        d.choix.setCurrentIndex(1), vus.append(d.motif())))
    v.proteger.click()
    attendre(lambda: vus and not f._actions_encours)
    assert "3 modifications annulées en 4 jours, de 3 comptes" in vus[0]
    f._afficher_fiche()
    assert not v.instable.isHidden()  # en Essai, rien n'est fait
    f.pages_traitees.add(f.courante.page)
    f._afficher_fiche()
    assert v.instable.isHidden()
    compte(f, "Exemple-Martin")
    assert v.instable.isHidden()
