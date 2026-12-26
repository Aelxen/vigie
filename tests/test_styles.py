"""Styles, accents, couleurs du diff et liste compacte."""

from itertools import product

import pytest
from test_onglets import f, prete  # noqa: F401
from test_preferences import boite, choisir, configurer

from vigie import echange, styles
from vigie.diff import Ligne, en_html
from vigie.reglages import Reglages
from vigie.theme import couleurs, feuille

LIGNES = [Ligne("change", [("vu ", False), ("hier", True)], [("vu ", False), ("demain", True)])]


def contraste(a, b):
    def clarte(x):
        v = [int(x[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        v = [n / 12.92 if n <= 0.04045 else ((n + 0.055) / 1.055) ** 2.4 for n in v]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    haut, bas = sorted((clarte(a), clarte(b)), reverse=True)
    return (haut + 0.05) / (bas + 0.05)


def test_chaque_style_est_complet():
    assert set(styles.STYLES) | {"systeme"} == set(styles.PERMIS["theme"])
    for c in styles.STYLES.values():
        assert c.keys() == styles.CLAIR.keys()


@pytest.mark.parametrize("style", styles.STYLES)
def test_tout_se_lit(style):
    minimum = 7 if style.startswith("contraste") else 4.5
    faibles = []
    for accent, diff in product(styles.ACCENTS, styles.DIFFS):
        c = styles.composer({"theme": style, "accent": accent, "diff_couleurs": diff})
        paires = [("texte", "panneau", minimum), ("texte", "choisi", minimum),
                  ("discret", "panneau", minimum), ("discret", "choisi", 4.5),
                  ("discret", "fond", 4.5), ("sur_primaire", "primaire", 4.5),
                  ("focus", "panneau", 3), ("texte", "retrait", minimum), ("texte", "ajout", minimum),
                  ("retrait_encre", "retrait_vif", 4.5), ("ajout_encre", "ajout_vif", 4.5),
                  ("octets_plus", "choisi", 4.5), ("octets_moins", "choisi", 4.5),
                  *((n, n + "_fond", 4.5) for n in ("eleve", "moyen", "faible", "info", "violet")),
                  *((n, "panneau", minimum) for n in ("eleve", "moyen", "faible", "info"))]
        faibles += [(accent, diff, a, b, round(contraste(c[a], c[b]), 2))
                    for a, b, m in paires if contraste(c[a], c[b]) < m]
    assert not faibles


def test_accent_et_risque_independants():
    neutre, rose = styles.composer({}), styles.composer({"accent": "rose"})
    assert rose["primaire"] == rose["focus"] != neutre["primaire"]
    assert all(neutre[k] == rose[k] for k in ("eleve", "moyen", "faible", "ajout", "retrait"))
    assert styles.composer({}, True)["sombre"] and not neutre["sombre"]


def test_diff_pour_daltoniens_et_texte():
    simple = en_html(LIGNES, styles.composer({}))
    assert "text-decoration" not in simple and "font-family" not in simple
    html = en_html(LIGNES, styles.composer(
        {"diff_couleurs": "daltoniens", "diff_police": "fixe", "diff_taille": 150}))
    assert html.count("line-through") == 1 == html.count("underline") and "monospace" in html
    assert "15.75pt" in feuille(styles.composer({"diff_taille": 150}))


def test_choix_inconnus_remplaces():
    r = Reglages(theme="rose", accent="or", diff_taille=7, theme_clair="nuit")
    r.verifier()
    assert r.apparence() == styles.ORIGINE and r.theme_clair == "clair"
    lus = echange.verifier_reglages({"theme": "papier", "diff_couleurs": "x", "compacte": True})
    assert (lus["theme"], lus["diff_couleurs"], lus["compacte"]) == ("papier", "vigie", True)


def test_bouton_lune_et_soleil(f, monkeypatch):  # noqa: F811
    configurer(f, monkeypatch, lambda d: choisir(d, "apparence", "theme", "papier"))
    f._basculer_theme()
    assert f.reglages.theme == "sombre" and f.c["sombre"]
    f._basculer_theme()
    assert f.reglages.theme == "papier"
    configurer(f, monkeypatch, lambda d: choisir(d, "apparence", "theme", "contraste_sombre"))
    f._basculer_theme()
    assert f.reglages.theme == "contraste_clair"


def test_liste_compacte_a_chaud(f, monkeypatch):  # noqa: F811
    f._suivante()
    prete(f)
    avant = f.vue.visualRect(f.modele.index(0)).height()
    configurer(f, monkeypatch, lambda d: d.reglables["apparence"].champs["compacte"].setChecked(True))
    f.vue.grab()
    assert f.vue.visualRect(f.modele.index(0)).height() * 2 < avant
    assert Reglages.charger().compacte
    assert f.modele.lignes[0].auteur in f.modele.data(f.modele.index(0), 3)  # infobulle


def test_apercu_sans_rien_changer(f):  # noqa: F811
    actuelles = dict(couleurs())
    d = boite(f, "apparence")
    page = d.reglables["apparence"]
    choisir(d, "apparence", "theme", "nuit")
    choisir(d, "apparence", "accent", "vert")
    page.champs["compacte"].setChecked(True)
    assert page.apercu.c["panneau"] == "#000000" and page.apercu.dessin.compacte
    page.apercu.grab()
    choisir(d, "apparence", "theme", "systeme")
    assert couleurs() == actuelles == f.c
    d.origine.click()
    assert d.lire() == d.depart
    d.reject()
