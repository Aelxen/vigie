"""Passage d'un autre patrouilleur et diffs chargés d'avance."""

import threading
import time
from datetime import datetime, timedelta, timezone

import pytest
from test_coeur import mod
from test_onglets import attendre, f  # noqa: F401
from test_outils import compte

from vigie import lecture, source
from vigie.api import ErreurApi, LimiteAtteinte
from vigie.attente import FileAttente
from vigie.modele import Serie, retour_apres, retour_juste_avant


def version(revid, user, minutes=60, *tags):
    date = datetime.now(timezone.utc) - timedelta(minutes=minutes)
    return {"revid": revid, "parentid": revid - 1, "user": user, "tags": list(tags),
            "timestamp": date.strftime("%Y-%m-%dT%H:%M:%SZ"), "size": 1, "comment": ""}


def test_qui_a_annule():
    v = [version(6, "Autre"), version(5, "Sage", 2, "mw-rollback"),
         version(4, "Vandale", 3, "mw-reverted"), version(3, "Passant")]
    serie = Serie.depuis_historique(v, 4)
    assert retour_apres(v, serie)["revid"] == 5
    assert retour_apres(v[2:], serie) is None
    # Le compte examiné qui se corrige lui-même n'est pas un patrouilleur.
    assert retour_apres([version(5, "Vandale", 2, "mw-undo"), *v[2:]], serie) is None


@pytest.mark.parametrize("minutes, user, vu", [
    (4, "Sage", True), (30, "Sage", False), (4, "Vandale", False)])
def test_retour_juste_avant(minutes, user, vu):
    v = [version(5, "Vandale", 1), version(4, "Autre", 2),
         version(3, user, minutes, "mw-undo"), version(2, "Autre")]
    assert bool(retour_juste_avant(v, Serie.depuis_historique(v, 5))) is vu


def test_passage():
    file = FileAttente()
    a, b, c = mod(5, page="P", auteur="A"), mod(6, page="P", auteur="B"), mod(7, page="P", auteur="A")
    file.ajouter([a])
    assert file.passage(a) is None
    b.robot = True  # un robot annule aussi
    file.ajouter([b])
    assert file.passage(a) is b
    file.ajouter([c])
    assert file.passage(a) is None and file.passage(b) is c


def passer(f, m, monkeypatch, *tags):  # noqa: F811
    """Un autre compte modifie la page affichée."""
    revid = m.revid + 100
    p = mod(revid, page=m.page, auteur="Exemple-Sage", balises=list(tags))
    p.date = datetime.now(timezone.utc)
    versions = [version(revid, "Exemple-Sage", 0, *tags),
                *f.dossier_affiche.versions]
    if tags:
        versions[1] = {**versions[1], "tags": ["mw-reverted"]}
    d = f.dossier_affiche
    nouveau = source.Dossier(versions, Serie.depuis_historique(versions, m.revid), d.lignes,
                             d.avertissements, d.instabilite)
    monkeypatch.setattr(source, "dossier", lambda *a, **k: nouveau)
    monkeypatch.setattr(lecture.QTimer, "singleShot", lambda _, suite: suite())
    f._recevoir_flux([p])
    return nouveau


def test_annulation_par_un_autre_pendant_l_examen(f, monkeypatch):  # noqa: F811
    m = compte(f, "~2026-90001-12")
    html = f.texte.toHtml()
    nouveau = passer(f, m, monkeypatch, "mw-rollback")
    assert f.courante is m and "Exemple-Sage" in f.avis.text() and "vient d'annuler" in f.avis.text()
    attendre(lambda: f.dossier_affiche is nouveau)
    assert "a déjà annulé" in f.avis.text() and f.cadre_avis.isVisible()
    assert f.volet.revenir.isHidden() and not f.commandes["revoquer"].isEnabled()
    assert f.texte.toHtml() == html  # le diff lu ne bouge pas
    f._actualiser_liste()
    assert "a déjà annulé" in f.avis.text()


def test_modification_par_un_autre_pendant_l_examen(f, monkeypatch):  # noqa: F811
    m = compte(f, "~2026-90001-12")
    nouveau = passer(f, m, monkeypatch)
    assert "vient de modifier la page" in f.avis.text()
    attendre(lambda: f.dossier_affiche is nouveau)
    assert "a modifié la page" in f.avis.text() and f.commandes["revoquer"].isEnabled()


def test_dossier_depasse_n_est_pas_repris(f):  # noqa: F811
    m = compte(f, "~2026-90001-12")
    dossier = f.dossier_affiche
    f.dossiers[m.revid] = (time.monotonic() - 10, dossier)
    assert f._dossier_garde(m) is dossier
    f.file.passages[m.page] = mod(m.revid + 100, page=m.page)
    assert f._dossier_garde(m) is None
    f.dossiers[m.revid] = (time.monotonic(), dossier)
    assert f._dossier_garde(m) is dossier  # serveur en retard : pas de boucle


# --- diffs d'avance -----------------------------------------------------------

def charges(f):  # noqa: F811
    return [m.revid in f.dossiers for m in f.modele.lignes]


def test_trois_diffs_d_avance(f, monkeypatch):  # noqa: F811
    encours, pires = [], []
    lire = source.dossier

    def compter(client, m, fond=False, reunir=True):
        if fond:
            encours.append(m)
            pires.append(len(encours))
        try:
            return lire(client, m, fond, reunir)
        finally:
            if fond:
                encours.pop()

    monkeypatch.setattr(source, "dossier", compter)
    f._suivante()
    attendre(lambda: charges(f) == [True] * 4 + [False] and not f._precharge_occupee)
    assert max(pires) == 1 and len(pires) == 3  # jamais deux à la fois
    f._suivante()
    assert f.dossier_affiche  # affiché sans attendre
    attendre(lambda: charges(f) == [True] * 4)


def test_un_seul_diff_d_avance_sans_connexion(f):  # noqa: F811
    f.client.connecte = False
    f._suivante()
    attendre(lambda: charges(f)[1] and not f._precharge_occupee)
    assert charges(f) == [True, True, False, False, False]


@pytest.mark.parametrize("erreur, attendu", [
    (LimiteAtteinte("Limite", 40), [True, False, False, False, False]),
    (ErreurApi("Disparue"), [True, False, True, True, False])])
def test_echec_d_un_diff_d_avance(f, monkeypatch, erreur, attendu):  # noqa: F811
    lire, essais = source.dossier, []
    cible = f.modele.lignes[1].revid

    def refuser(client, m, fond=False, reunir=True):
        if fond and m.revid == cible:
            essais.append(m)
            raise erreur
        return lire(client, m, fond, reunir)

    monkeypatch.setattr(source, "dossier", refuser)
    f._suivante()
    attendre(lambda: essais and charges(f) == attendu and not f._precharge_occupee)
    f._actualiser_liste()
    assert not f._precharge_occupee and len(essais) == 1


def test_rien_d_avance_si_l_operateur_est_parti(f):  # noqa: F811
    f._suivante()
    attendre(lambda: sum(charges(f)) == 4 and not f._precharge_occupee)
    f.dossiers.clear()
    f._diff_visible_depuis -= lecture.DUREE_AVANCE + 1
    f._actualiser_liste()
    assert not f._precharge_occupee


def test_diff_d_avance_en_route_non_redemande(f, monkeypatch):  # noqa: F811
    """Arrivé trop vite sur la suivante, l'opérateur profite de la lecture déjà commencée."""
    lire, appels, feu = source.dossier, [], threading.Event()
    cible = f.modele.lignes[1]

    def lent(client, m, fond=False, reunir=True):
        appels.append((m.revid, fond))
        if m is cible:
            feu.wait(5)
        return lire(client, m, fond, reunir)

    monkeypatch.setattr(source, "dossier", lent)
    f._suivante()
    attendre(lambda: (cible.revid, True) in appels)
    f._suivante()
    assert f.courante is cible and not f.dossier_affiche
    feu.set()
    attendre(lambda: f.dossier_affiche)
    assert [a for a in appels if a[0] == cible.revid] == [(cible.revid, True)]


def test_diff_d_avance_en_echec_redemande_en_priorite(f, monkeypatch):  # noqa: F811
    lire, appels, feu = source.dossier, [], threading.Event()
    cible = f.modele.lignes[1]

    def refuser(client, m, fond=False, reunir=True):
        if m is cible:
            appels.append(fond)
            if fond:
                feu.wait(5)
                raise LimiteAtteinte("Limite", 40)
        return lire(client, m, fond, reunir)

    monkeypatch.setattr(source, "dossier", refuser)
    f._suivante()
    attendre(lambda: appels)
    f._suivante()
    feu.set()
    attendre(lambda: f.dossier_affiche)
    assert f.courante is cible and appels == [True, False]


def test_apercu_d_une_creation_prepare_d_avance(f):  # noqa: F811
    cible = f.modele.lignes[1]
    cible.creation = True
    f._lire_rendu(cible, cible.revid, fond=True)
    attendre(lambda: cible.revid in f.rendus)
    f.rendus.clear()
    demandes = []
    f._lire_rendu = lambda m, revid, fond=False: demandes.append((m, fond))
    f._garder = lambda m, d: f.dossiers.__setitem__(m.revid, (time.monotonic(), d))
    f._suivante()
    attendre(lambda: (cible, True) in demandes)
