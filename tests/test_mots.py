"""Mots surveillés, pages masquées et profils de filtres."""

import json

import pytest
from PySide6.QtWidgets import QDialog
from test_coeur import mod
from test_onglets import attendre, f, prete  # noqa: F401

from vigie import echange, mots
from vigie.attente import FileAttente
from vigie.demo import SCENES
from vigie.diff import analyser, en_html, page_creee
from vigie.filtres import Filtres, verifier_profils
from vigie.outils import DialogueFiltres
from vigie.preferences import Configuration, Etat, PageMasques
from vigie.reglages import Reglages
from vigie.risque import evaluer
from vigie.suivis import Suivis
from vigie.theme import CLAIR


@pytest.fixture(autouse=True)
def sans_mot():
    yield
    mots.regler([], mots.POINTS_ORIGINE)


def ligne(avant, apres):
    def cote(nom, texte):
        return "" if texte is None else f'<td class="diff-side-{nom}"><div>{texte}</div></td>'
    return analyser(f"<tr>{cote('deleted', avant)}{cote('added', apres)}</tr>")


# --- mots surveillés ----------------------------------------------------------

@pytest.mark.parametrize("mot, texte, trouve", [
    ("idiot", "Quel IDIOT !", ["IDIOT"]), ("con", "contre un con.", ["con"]),
    ("élève", "un eleve", ["eleve"]), ("eleve", "l’Élève", ["Élève"]),
    ("vend*", "vendeur, revend", ["vendeur"]), ("*phobe", "agoraphobe", ["agoraphobe"]),
    ("gros mot", "un gros\n mot", ["gros\n mot"]), ("l'arnaque", "à l’arnaque", ["l’arnaque"]),
    ("oeuf", "un œuf dur", ["œuf"]), ("!!!", "super!!!", ["!!!"]), ("c++", "du C++ ici", ["C++"]),
    ("a.b", "axb", []), ("idiot", "idiotie", []),
])
def test_recherche(mot, texte, trouve):
    assert [texte[d:x] for d, x, _ in mots.trouver(texte, [mot])] == trouve


def test_liste_nettoyee():
    assert mots.nettoyer(["  Gros   mot ", "gros mot", "", "*", "x" * 200, 3, "Été", "ete"]) == [
        "Gros mot", "Été"]


def test_seulement_dans_le_texte_ajoute():
    mots.regler(["idiot", "nul"], 20)
    assert mots.releves(ligne("Un idiot.", "Un idiot <ins>nul</ins>.")) == ("nul",)
    assert mots.releves(ligne("Un <del>idiot</del>", "Un")) == ()
    assert mots.releves(ligne(None, "Un idiot")) == ("idiot",)
    assert mots.releves(page_creee("Un idiot")) == ("idiot",)
    # Un paragraphe déplacé n'ajoute rien.
    assert mots.releves(ligne("Un idiot", None) + ligne(None, "Un idiot")) == ()


def test_surligne_et_echappe():
    lignes = ligne("Un <b>", "Un &lt;b&gt; <ins>idi</ins>ot &amp; fin")
    html = en_html(lignes, CLAIR, True, ("idiot",))
    assert html.count(f'background-color:{CLAIR["moyen"]}') == 2  # coupé par la marque
    assert "&lt;b&gt;" in html and "&amp; fin" in html
    assert CLAIR["moyen"] not in en_html(lignes, CLAIR)


def test_points_dans_le_score():
    mots.regler(["idiot"], 30)
    m = mod(1, ores=0.2)
    avant = evaluer(m).score
    m.mots = ("idiot",)
    assert evaluer(m).score == avant + 30
    assert evaluer(m).correctifs[-1] == ("Mot surveillé : idiot", 30)
    mots.regler(["idiot"], 0)
    assert evaluer(m).score == avant


def test_mots_gardes_quand_la_serie_s_allonge():
    q = FileAttente()
    q.ajouter([mod(1, "P")])
    q.noter_mots(q.trouver(1), ("idiot",))
    q.ajouter([mod(2, "P")])
    assert q.trouver(2).mots == ("idiot",)
    q.oublier_mots()
    assert q.trouver(2).mots == ()


def test_liste_lue_d_avance(f, monkeypatch):  # noqa: F811
    """Le score monte sans que l'opérateur ouvre la modification."""
    scene = next(s for s in SCENES if s[6] and s[0].split(":")[0] == s[0])
    mot = next(x.strip(".,;:!?'()[]") for x in scene[7].split()
               if x.isalpha() and len(x) > 3 and x.lower() not in scene[6].lower())

    def exec_(d):
        d.reglables["mots"].saisie.setPlainText(f"{mot}\n\n")
        d.reglables["mots"].champs["points_mots"].setCurrentIndex(mots.POINTS.index(50))
        d.accept()
        return d.result()

    monkeypatch.setattr(Configuration, "exec", exec_)
    f.commandes["configurer"].trigger()
    assert Reglages.charger().mots == [mot]
    m = next(m for m in f.file.modifications.values() if m.page == scene[0])
    attendre(lambda: m.mots == (mot,))
    assert ("Mot surveillé : " + mot, 50) in f.file.risque(m).correctifs
    f._montrer(m)
    prete(f)
    f._choisir_vue(True)
    assert f.c["moyen"] in f.texte.toHtml()


# --- pages masquées -----------------------------------------------------------

def test_pages_masquees(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    s = Suivis(pages_masquees=PageMasques.BACS)
    assert s.masque(mod(1, "Aide:Bac à sable")) and s.masque(mod(1, "Aide:Bac à sable/En-tête"))
    assert not s.masque(mod(1, "Aide:Sommaire"))
    s.basculer("pages", "Aide:Bac à sable/En-tête")
    assert not s.masque(mod(1, "Aide:Bac à sable/En-tête"))  # suivre l'emporte
    s.basculer("pages_masquees", "Aide:Bac à sable/En-tête")
    assert not s.pages
    s.enregistrer()
    assert Suivis.charger() == s
    assert Suivis(pages_masquees=["U:*/Brouillon*"]).page_masquee("U:A/Brouillon/B")


def test_masquer_une_page(f):  # noqa: F811
    f._suivante()
    prete(f)
    page = f.courante.page
    f.commandes["masquer_page"].trigger()
    assert page not in {m.page for m in f.modele.lignes} and f.courante.page != page
    assert "est masquée" in f.annonce.texte.text()
    f.annonce.bouton.click()
    assert page in {m.page for m in f.modele.lignes}


def test_configuration_des_pages_masquees(f):  # noqa: F811
    d = Configuration(f, Etat.lire(f.reglages, [], Suivis()), page="masques")
    page = d.masques
    page.choisir("pages_masquees")
    page.bacs.click()
    assert page.bacs.isHidden() and page.liste.count() == 2
    page.saisie.setText("*")
    page._ajouter()
    page.saisie.setText("projet:Essai")
    page._ajouter()
    d.accept()
    assert d.etat.suivis.pages_masquees == {*PageMasques.BACS, "Projet:Essai"}


# --- profils de filtres -------------------------------------------------------

def boutons(f):  # noqa: F811
    tous = [f.profils.itemAt(i).widget() for i in range(f.profils.count())]
    return {b.text(): b for b in tous}


def test_profils_en_un_clic(f):  # noqa: F811
    assert f.barre_profils.isHidden()
    d = DialogueFiltres(f, f.reglages, f._regler)
    d.creations.setCurrentIndex(d.creations.findData("seules"))
    d.nom.setText("  Nouvelles   pages ")
    d.garder.click()
    d.refus.click()  # filtres d'origine
    assert Filtres.depuis(f.reglages) == Filtres() and boutons(f)["Nouvelles pages"].genre == "secondaire"
    boutons(f)["Nouvelles pages"].click()
    assert f.reglages.creations == "seules" and all(m.creation for m in f.modele.lignes)
    assert boutons(f)["Nouvelles pages"].genre == "info"
    assert Reglages.charger().profils[0]["nom"] == "Nouvelles pages"
    boutons(f)["Nouvelles pages"].click()  # une seconde fois : retour à l'origine
    assert Filtres.depuis(f.reglages) == Filtres()
    d.montrer()
    d.profils.setCurrentIndex(d.profils.findData("Nouvelles pages"))
    d._choisir_profil()
    assert f.reglages.creations == "seules"
    d.retrait.click()
    assert not f.reglages.profils and f.barre_profils.isHidden() and f.reglages.creations == "seules"
    d.accept()


def test_profil_suit_les_seuils(f):  # noqa: F811
    d = DialogueFiltres(f, f.reglages, f._regler)
    d.score.setCurrentIndex(2)
    d.nom.setText("Urgent")
    d.garder.click()
    f._regler_tous({"score_min": 0, "seuil_eleve": 80})
    boutons(f)["Urgent"].click()
    assert f.reglages.score_min == 80


def test_profils_douteux_ecartes():
    bon = {"nom": "A", "score": "", "articles_seuls": True, "comptes": ["robot", "x"],
           "editions_max": 5, "creations": "avec"}
    lus = verifier_profils([bon, {**bon, "nom": ""}, {**bon, "nom": "B", "creations": "?"}, 3,
                            {**bon, "nom": "C", "comptes": None}, dict(bon)])
    assert lus == [{**bon, "comptes": ["robot"]}]


def test_export_et_import(f, tmp_path):  # noqa: F811
    r = Reglages(mots=["idiot"], points_mots=30)
    r.profils = verifier_profils([{"nom": "A", "score": "moyen", "articles_seuls": False,
                                   "comptes": ["robot"], "editions_max": 0, "creations": "sans"}])
    fichier = tmp_path / "v.json"
    fichier.write_text(echange.composer(Etat.lire(r, [], Suivis()).reglages, [],
                                        Suivis(pages_masquees=["P"]), {"reglages", "suivis"}))
    d = Configuration(f, Etat.lire(Reglages(), [], Suivis()))
    d.sauvegarde.cases["suivis"].setChecked(True)
    d.importer_de(fichier)
    d.accept()
    assert d.result() == QDialog.DialogCode.Accepted
    assert (d.etat.reglages["mots"], d.etat.reglages["points_mots"]) == (["idiot"], 30)
    assert d.etat.reglages["profils"] == r.profils and d.etat.suivis.pages_masquees == {"P"}
    fichier.write_text(json.dumps({"vigie": "1.18.0", "format": 1, "reglages": {"theme": "clair"}}))
    d.importer_de(fichier)  # d'avant la 1.19.0 : ne vide ni les mots ni les profils
    assert d.lire().reglages["mots"] == ["idiot"] and d.lire().reglages["profils"]
