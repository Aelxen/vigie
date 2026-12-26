from datetime import datetime, timedelta, timezone
from xml.etree import ElementTree

import pytest

from vigie import genres, source
from vigie.api import Client, Limiteur, user_agent
from vigie.attente import FileAttente
from vigie.diff import analyser, en_html
from vigie.droits import Action, choisir_action
from vigie.filtres import COMPTES, Filtres
from vigie.icones import TRACES
from vigie.modele import Auteur, Modification, Serie
from vigie.risque import evaluer
from vigie.theme import CLAIR


TOUS = Filtres(comptes=tuple(cle for cle, _ in COMPTES))


def mod(n, page="P", auteur="A", ores=0.5, balises=(), **k):
    return Modification(
        rcid=n, revid=n, parent=n - 1, page=page, espace=0, auteur=auteur,
        date=datetime.now(timezone.utc), commentaire="", taille_avant=100,
        taille_apres=110, ores=ores, balises=frozenset(balises), **k,
    )


# --- lecture seule et limites -------------------------------------------------

@pytest.mark.parametrize("action", ["edit", "rollback", "login", "delete", None])
def test_le_client_refuse_toute_ecriture(action):
    with pytest.raises(ValueError):
        Client().lire(action=action)


def test_user_agent_sans_accent_ni_espace():
    ua = user_agent("Élan du Nord")
    assert ua.isascii() and "Utilisateur:%C3%89lan_du_Nord" in ua


def test_limiteur_reserve_une_part_aux_diffs():
    t = [0.0]
    lim = Limiteur(8, lambda: t[0])
    assert [lim.reserver(True) for _ in range(6)] == [0] * 6
    assert lim.reserver(True) == 60
    assert lim.reserver(False) == lim.reserver(False) == 0
    assert lim.reserver(False) == 60
    t[0] = 60
    assert lim.reserver(True) == 0
    lim.suspendre(30)
    assert lim.reserver(False) == 30


# --- file d'attente -----------------------------------------------------------

def test_meme_auteur_regroupe_en_gardant_le_pire_score():
    f = FileAttente()
    f.ajouter([mod(1, ores=0.9)])
    f.ajouter([mod(2, ores=0.1)])
    assert list(f.modifications) == [2] and f.modifications[2].ores == 0.9


def test_retour_par_un_autre_compte_retire_l_entree():
    f = FileAttente()
    f.ajouter([mod(1), mod(2, auteur="B", balises=["mw-rollback"])])
    assert list(f.modifications) == [2]


def test_retour_par_un_robot_retire_aussi():
    f = FileAttente()
    f.ajouter([mod(1), mod(2, auteur="Bot", balises=["mw-undo"], robot=True)])
    assert not f.modifications


def test_autre_compte_recouvre_sans_cacher():
    f = FileAttente()
    f.ajouter([mod(1), mod(2, auteur="B")])
    assert f.modifications[1].recouverte and not f.modifications[2].recouverte


def test_une_entree_retiree_ne_revient_pas():
    f = FileAttente()
    f.ajouter([mod(1)])
    f.retirer(1)
    assert f.ajouter([mod(1)]) == [] and not f.modifications


@pytest.fixture
def horloge(monkeypatch):
    instant = [1000.0]
    monkeypatch.setattr("vigie.attente.time.monotonic", lambda: instant[0])
    return instant


def test_annulee_ailleurs_disparait_a_la_relecture(horloge):
    f = FileAttente()
    f.ajouter([mod(1), mod(2, page="Q")])
    f.actualiser([{"revid": 1, "tags": ["mw-reverted"]}], disparues=[2])
    assert list(f.modifications) == [2]  # trop fraîche : le serveur peut être en retard
    horloge[0] += 60
    f.actualiser([], disparues=[2])
    assert not f.modifications


def test_page_supprimee_sauf_si_recreee():
    f = FileAttente()
    ancienne, recreee, gardee = mod(1, "P", "A"), mod(3, "P", "B"), mod(2, "Q", "C")
    f.ajouter([ancienne, gardee])
    f.mettre_de_cote(gardee)
    suppression = datetime.now(timezone.utc)
    recreee.date = suppression + timedelta(seconds=5)
    f.ajouter([recreee])
    f.noter_suppressions([("P", suppression), ("Q", suppression)])
    assert list(f.modifications) == [3] and ancienne.supprimee and not recreee.supprimee
    assert gardee.supprimee and 2 in f.de_cote  # l'onglet reste, avec un avis


def test_rien_ne_s_affiche_pour_disparaitre_aussitot(horloge):
    f = FileAttente()
    f.ajouter([mod(1, "P", "A"), mod(2, "Q", "B"), mod(3, "R", "C")])
    assert f.visibles() == [] and len(f.visibles(filtres=TOUS)) == 3
    f.noter_auteurs([Auteur("A"), Auteur("B", groupes=frozenset({"sysop"}))])
    assert [m.revid for m in f.visibles()] == [1]
    horloge[0] += 30  # compte C toujours sans réponse : la ligne ne doit pas se perdre
    assert [m.revid for m in f.visibles()] == [3, 1]


def test_creation_anterieure_a_l_ouverture():
    f = FileAttente()
    f.ajouter([mod(5, "P", "A"), mod(6, "Q", "B")])
    f.noter_creations([("P", "A"), ("Q", "C"), ("R", "A")])
    assert f.modifications[5].creation and not f.modifications[6].creation
    f.ajouter([mod(7, "R", "A"), mod(8, "S", "A")])
    assert f.modifications[7].creation and not f.modifications[8].creation
    f.ajouter([mod(9, "R", "Z"), mod(10, "R", "A")])  # la série du créateur est rompue
    assert not f.modifications[10].creation


def test_tri_et_filtre_confiance():
    f = FileAttente()
    f.ajouter([mod(1, "P", "A", 0.2), mod(2, "Q", "B", 0.9), mod(3, "R", "C", 0.5)])
    f.noter_auteurs([Auteur("A"), Auteur("B", groupes=frozenset({"sysop"})), Auteur("C")])
    assert [m.revid for m in f.visibles()] == [3, 1]
    assert [m.revid for m in f.visibles(par_risque=False, filtres=TOUS)] == [3, 2, 1]


# --- score --------------------------------------------------------------------

def test_score_reel_de_frwiki():
    # Valeurs relevées le 24 décembre 2026 : une modification annulée, une bonne.
    assert evaluer(mod(1, ores=0.65, revocation=0.98)).niveau == "eleve"
    assert evaluer(mod(1, ores=0.07, revocation=0.10)).niveau == "faible"


def test_total_egal_a_la_somme_des_facteurs():
    r = evaluer(mod(1, ores=0.5, revocation=0.5, balises=["mw-blank"]))
    assert r.score == sum(p for _, p in r.bases + r.correctifs) == 65


# --- série et choix de l'action -----------------------------------------------

def v(revid, user, parent, tags=()):
    return {"revid": revid, "user": user, "parentid": parent, "tags": list(tags)}


HISTO = [v(5, "Z", 4), v(4, "X", 3), v(3, "X", 2), v(2, "Y", 1), v(1, "Y", 0)]


def test_serie_recouverte():
    s = Serie.depuis_historique(HISTO, 3)
    assert (s.base, s.derniere, s.nombre, s.au_sommet, s.auteur_precedent) == (2, 4, 2, False, "Y")
    assert choisir_action({"edit", "rollback"}, s).action is Action.ANNULER


def test_admin_revoque_et_les_autres_annulent():
    s = Serie.depuis_historique(HISTO[1:], 4)
    assert choisir_action({"edit", "rollback"}, s).action is Action.REVOQUER
    assert choisir_action({"edit"}, s).action is Action.ANNULER
    assert choisir_action(set(), s).action is Action.AUCUNE


def test_createur_de_la_page_et_deja_annule():
    s = Serie.depuis_historique(HISTO[3:], 2)
    assert s.base == 0 and s.complete
    assert choisir_action({"edit", "rollback"}, s).action is Action.AUCUNE
    s = Serie.depuis_historique([v(3, "Y", 2), v(2, "X", 1, ["mw-reverted"]), v(1, "Y", 0)], 2)
    assert choisir_action({"edit", "rollback"}, s).action is Action.AUCUNE


def test_noms_masques_jamais_regroupes():
    h = [{"revid": 2, "parentid": 1}, {"revid": 1, "parentid": 0}]
    assert Serie.depuis_historique(h, 2).nombre == 1


def test_debut_de_serie_hors_historique():
    s = Serie.depuis_historique([v(9, "X", 8), v(8, "X", 7)], 9)
    assert s.base == 7 and not s.complete


# --- diff ---------------------------------------------------------------------

DIFF = """<tr><td colspan="2" class="diff-lineno">Ligne 17 :</td><td colspan="2" class="diff-lineno">Ligne 18 :</td></tr>
<tr><td class="diff-marker"></td><td class="diff-context diff-side-deleted"><div>a &lt;ref&gt;</div></td><td class="diff-marker"></td><td class="diff-context diff-side-added"><div>a &lt;ref&gt;</div></td></tr>
<tr><td class="diff-marker" data-marker="−"></td><td class="diff-deletedline diff-side-deleted"><div>des États-<del class="diffchange">Unis…</del> fin</div></td><td class="diff-marker" data-marker="+"></td><td class="diff-addedline diff-side-added"><div>des États-<ins class="diffchange">&lt;img src=x&gt;</ins> fin</div></td></tr>
<tr><td colspan="2" class="diff-empty diff-side-deleted"></td><td class="diff-marker" data-marker="+"></td><td class="diff-addedline diff-side-added"><div>neuf</div></td></tr>"""


def test_lecture_du_diff():
    repere, contexte, change, ajout = analyser(DIFF)
    assert repere.genre == "repere" and repere.apres == [("Ligne 18 :", False)]
    assert contexte.genre == "contexte" and contexte.avant == [("a <ref>", False)]
    assert change.avant == [("des États-", False), ("Unis…", True), (" fin", False)]
    assert ajout.avant is None and ajout.apres == [("neuf", False)]


@pytest.mark.parametrize("cote", [True, False])
def test_le_rendu_echappe_le_wikicode(cote):
    html = en_html(analyser(DIFF), CLAIR, cote)
    assert "<img" not in html and "&lt;img src=x&gt;" in html


# --- requêtes -----------------------------------------------------------------

class Faux:
    def __init__(self, *reponses):
        self.reponses, self.appels = list(reponses), []

    def lire(self, fond=False, **p):
        self.appels.append(p)
        return self.reponses.pop(0)


def test_flux_suit_la_pagination_et_recouvre():
    ligne = {"rcid": 1, "revid": 2, "timestamp": "2026-12-24T23:08:26Z", "type": "edit",
             "oresscores": [], "title": "T", "user": "~2026-1", "temp": True}
    c = Faux({"query": {"recentchanges": [ligne]}, "continue": {"rccontinue": "x"}},
             {"query": {"recentchanges": [
                 {**ligne, "rcid": 3, "revid": 0},
                 {"type": "log", "logtype": "delete", "logaction": "delete", "title": "Supprimée",
                  "revid": 0, "timestamp": "2026-12-24T23:00:20Z"},
                 {"type": "log", "logtype": "delete", "logaction": "restore", "title": "Rétablie",
                  "revid": 0, "timestamp": "2026-12-24T23:00:20Z"}]}})
    depuis = datetime(2026, 12, 24, 23, 0, 20, tzinfo=timezone.utc)
    [m], suppressions = source.modifications_recentes(c, depuis)
    assert suppressions == [("Supprimée", depuis)]
    assert m.temporaire and m.ores is None
    assert c.appels[0]["rcend"] == "2026-12-24T23:00:05Z"
    assert c.appels[1]["rccontinue"] == "x"


def test_version_supprimee_vue_par_un_administrateur():
    # Forme de la réponse quand le compte a le droit « deletedhistory » : pas de badrevids.
    vivante = {"title": "A", "revisions": [{"revid": 1, "tags": [], "size": 5}]}
    c = Faux({"query": {"pages": [vivante, {"title": "B", "missing": True}]}},
             {"continue": {}, "query": {"pages": [vivante]}})
    versions, disparues = source.relire(c, [1, 2])
    assert [v["revid"] for v in versions] == [1] and disparues == [2]
    assert source.relire(c, [1, 2])[1] == []  # réponse partielle


# --- types --------------------------------------------------------------------

def test_types_de_contributeur():
    vieux = datetime(2020, 1, 1, tzinfo=timezone.utc)
    hier = datetime.now(timezone.utc) - timedelta(days=1)
    m = mod(1)
    assert genres.contributeur(mod(1, temporaire=True)) is genres.TEMPORAIRE
    assert genres.contributeur(m, None) is genres.ENREGISTRE
    assert genres.contributeur(m, Auteur("A", 5, vieux)) is genres.NOUVEAU
    assert genres.contributeur(m, Auteur("A", 300, hier)) is genres.NOUVEAU
    assert genres.contributeur(m, Auteur("A", 300, vieux)) is genres.ENREGISTRE
    autopatrouille = Auteur("A", 5, hier, frozenset({"autopatrolled"}))
    assert genres.contributeur(m, autopatrouille) is genres.AUTOPATROUILLE


@pytest.mark.parametrize("numero, attendu", [
    (0, genres.ARTICLE), (2, genres.UTILISATEUR), (10, genres.MODELE), (828, genres.MODULE),
    (14, genres.CATEGORIE), (4, genres.AUTRE),
])
def test_types_d_espace(numero, attendu):
    m = mod(1)
    m.espace = numero
    assert genres.espace(m) is attendu


def test_creation_suivie_d_une_retouche_reste_une_creation():
    f = FileAttente()
    f.ajouter([mod(1, creation=True), mod(2)])
    assert f.modifications[2].creation


def test_chaque_icone_est_dessinee():
    tous = [g for _, liste in genres.LEGENDE for g in liste] + list(genres.ESPACES.values())
    assert {g.icone for g in tous} <= set(TRACES)
    for trace in TRACES.values():
        ElementTree.fromstring(f"<svg>{trace}</svg>")
