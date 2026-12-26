"""Liste : filtres, comptes masqués, modifications réunies ou non, aperçu et motif écrit."""

import json

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt, QTimer
from PySide6.QtGui import QEnterEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog
from test_actions import ADMIN, client, wiki  # noqa: F401
from test_coeur import TOUS, mod
from test_onglets import attendre, f, prete  # noqa: F401

from vigie import balises, genres, rendu, source
from vigie.actions import Demande, executer
from vigie.attente import FileAttente
from vigie.dialogues import DialogueSerie
from vigie.filtres import Filtres, type_compte
from vigie.liste import style_ecart
from vigie.modele import Auteur, Avertissements, Serie
from vigie.outils import DialogueFiltres
from vigie.preferences import Configuration, Etat
from vigie.reglages import Reglages
from vigie.suivis import Suivis
from vigie.theme import CLAIR, SOMBRE


def auteur(nom, *groupes, editions=None):
    return Auteur(nom, editions=editions, groupes=frozenset({"*", "user", *groupes}))


# --- filtres ------------------------------------------------------------------

def test_types_de_comptes():
    m = mod(1)
    assert [type_compte(m, a) for a in (
        auteur("A"), auteur("A", "autoconfirmed"), auteur("A", "autoconfirmed", "autopatrolled"),
        auteur("A", "autoconfirmed", "sysop"), auteur("A", "bot"), None, Auteur("A"))] == [
            "debutant", "confirme", "confiance", "confiance", "robot", None, None]
    assert type_compte(mod(1, auteur="~2026-1"), None) == "temporaire"
    assert type_compte(mod(1, robot=True), None) == "robot"


def test_filtres_de_comptes_et_de_contributions():
    q = FileAttente()
    q.ajouter([mod(1, "P", "~2026-1", temporaire=True), mod(2, "Q", "Neuf"), mod(3, "R", "Ancien"),
               mod(4, "S", "Admin")])
    q.noter_auteurs([auteur("~2026-1", editions=3), auteur("Neuf", editions=5),
                     auteur("Ancien", "autoconfirmed", editions=800),
                     auteur("Admin", "autoconfirmed", "sysop", editions=9000)])

    def vus(**k):
        return sorted(m.revid for m in q.visibles(filtres=Filtres(**k)))

    assert vus() == [1, 2, 3]
    assert vus(comptes=("temporaire",)) == [1]
    assert vus(comptes=("debutant", "confiance")) == [2, 4]
    assert vus(editions_max=100) == [1, 2] and vus(editions_max=4) == [1]
    assert vus(comptes=()) == []
    q.suivis = Suivis(comptes=["Admin"])
    assert vus(comptes=()) == [4]


def test_filtre_des_creations():
    q = FileAttente()
    q.ajouter([mod(1, "P", creation=True), mod(2, "Q", "B")])
    q.noter_auteurs([auteur("A"), auteur("B")])
    assert [[m.revid for m in q.visibles(filtres=Filtres(creations=c))]
            for c in ("avec", "sans", "seules")] == [[2, 1], [2], [1]]


def test_robots_gardes_sur_demande():
    q = FileAttente()
    q.ajouter([mod(1, "P", "Robot", robot=True)])
    q.robots = True
    q.ajouter([mod(2, "Q", "Robot", robot=True)])
    assert list(q.modifications) == [2]
    assert not q.visibles() and len(q.visibles(filtres=TOUS)) == 1


def test_anciens_filtres_repris(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    fichier = tmp_path / "Vigie" / "reglages.json"
    fichier.parent.mkdir()
    fichier.write_text(json.dumps({"confiance": True, "creations_seules": True}))
    r = Reglages.charger()
    assert "confiance" in r.comptes and r.creations == "seules"
    fichier.write_text(json.dumps({"comptes": ["robot", "x", 3], "creations": "?",
                                   "editions_max": -4}))
    r = Reglages.charger()
    assert (r.comptes, r.creations, r.editions_max) == (["robot"], "avec", 0)


def test_fenetre_des_filtres(f):  # noqa: F811
    d = DialogueFiltres(f, f.reglages, f._regler)
    d.show()
    d.comptes["confiance"].setChecked(True)
    assert "Exemple-Relecteur" in {m.auteur for m in f.modele.lignes}
    d.editions.setCurrentIndex(d.editions.findData(d.AUTRE))
    assert d.saisie.isVisible()
    QTest.keyClicks(d.saisie, "5")
    assert Reglages.charger().editions_max == 5
    assert all(m.auteur.startswith("~") for m in f.modele.lignes)
    d.refus.click()
    assert Filtres.depuis(f.reglages) == Filtres() and not d.saisie.isVisible()
    d.accept()


# --- comptes masqués ----------------------------------------------------------

def test_suivre_et_masquer_s_excluent(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    s = Suivis(["A", "B"], ["P"], ["B", "C"])
    assert s.masques == {"C"}
    s.basculer("masques", "A")
    assert s.comptes == {"B"} and s.masques == {"A", "C"}
    s.basculer("comptes", "C")
    assert s.masques == {"A"}
    assert s.masque(mod(1, "Q", "A")) and not s.masque(mod(1, "P", "A"))  # page suivie
    s.enregistrer()
    assert Suivis.charger() == s
    fichier = tmp_path / "Vigie" / "suivis.json"
    fichier.write_text(json.dumps({"comptes": ["A"], "pages": []}))  # avant la 1.18.0
    assert Suivis.charger() == Suivis(["A"])


def test_bouton_masquer(f):  # noqa: F811
    f._suivante()
    prete(f)
    nom = f.courante.auteur
    f.resize(1050, 700)
    attendre(lambda: f.bouton_suivante.compact or f.bouton_relue.compact or True)
    b = f.bouton_masquer
    assert b.isVisible() and b.text() == "Masquer ce compte" and not b.compact
    assert nom in b.toolTip() and "même après la fermeture" in b.toolTip()
    b.click()
    assert f.courante.auteur != nom and nom not in {m.auteur for m in f.modele.lignes}
    assert "Configuration > Comptes masqués" in f.annonce.texte.text()
    assert Suivis.charger().masques == {nom}
    f.annonce.bouton.click()
    assert nom in {m.auteur for m in f.modele.lignes} and not Suivis.charger().masques


def test_page_des_comptes_masques(f):  # noqa: F811
    f.file.suivis = Suivis(masques=["Zoé"])
    d = Configuration(f, Etat.lire(f.reglages, [], f.file.suivis), page="masques")
    page = d.masques
    page.saisie.setText("jean_test")
    page._ajouter()
    page.liste.setCurrentRow(1)
    page._retirer()
    assert page.suivis.masques == {"Jean test"} and f.file.suivis.masques == {"Zoé"}
    d.accept()
    assert d.etat.suivis == Suivis(masques=["Jean test"])


# --- modifications réunies ou non ---------------------------------------------

def test_une_ligne_par_modification():
    q = FileAttente()
    q.reunir = False
    a, b = mod(1, ores=0.9), mod(2, ores=0.1)
    q.ajouter([a, b, mod(3, auteur="B")])
    assert list(q.modifications) == [1, 2, 3] and b.ores == 0.1
    assert a.recouverte and b.recouverte and q.suite(a) is None
    q.retirer_serie(a, 2)
    assert list(q.modifications) == [3]


def test_changer_de_reunion_ne_perd_rien():
    q = FileAttente()
    creation = mod(1, creation=True)
    creation.parent = 0
    q.ajouter([creation, mod(2), mod(3)])
    assert list(q.modifications) == [3] and q.modifications[3].creation
    q.regler_reunion(False)
    assert {n: m.creation for n, m in q.modifications.items()} == {1: True, 2: False, 3: False}
    q.regler_reunion(True)
    assert list(q.modifications) == [3] and q.modifications[3].creation


def test_annuler_une_seule_modification(wiki, client):  # noqa: F811
    versions = source.historique(client, "Phare")
    serie = Serie.depuis_historique(versions, versions[0]["revid"])
    assert serie.nombre > 1
    m = mod(versions[1]["revid"], "Phare", "Vandale")
    m.parent = versions[1]["parentid"]
    executer(client, Demande(m, serie, Avertissements(), seule=True), ADMIN, essai=False)
    (ecrit,) = wiki.ecritures
    assert ecrit["action"] == "edit" and int(ecrit["undo"]) == m.revid
    assert int(ecrit["undoafter"]) == m.parent and f"Special:Diff/{m.revid}" in ecrit["summary"]


def serie_de(f, nombre, complete):  # noqa: F811
    s = f.dossier_affiche.serie
    s.nombre, s.complete = nombre, complete


@pytest.mark.parametrize("reunir, question", [(True, True), (False, False)])
def test_prevenir_avant_une_longue_serie(f, monkeypatch, reunir, question):  # noqa: F811
    vus, demandes = [], []

    def repondre(d):
        vus.append(d)
        if not reunir:
            d._celle_ci()
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(DialogueSerie, "exec", repondre)
    monkeypatch.setattr("vigie.gestes.executer", lambda c, d, *a: demandes.append(d) or (
        source.ErreurApi and __import__("vigie.actions").actions.Bilan("Fait.")))
    if not reunir:
        f.commandes["reunir"].trigger()
        assert not Reglages.charger().reunir
    f._suivante()
    prete(f)
    serie_de(f, 30, not question)
    f._agir()
    attendre(lambda: demandes)
    assert len(vus) == 1 and demandes[0].seule is not reunir


def test_etiquettes_de_serie(f):  # noqa: F811
    s = Serie(1, 9, 30, False, True, None, False)
    assert f._puce_serie(s, False).texte == "30 modifications d'affilée ou plus"
    s.complete, s.nombre = True, 3
    assert f._puce_serie(s, False).texte == "3 modifications d'affilée, réunies"
    assert "3 modifications" in f._puce_serie(s, True).texte


# --- couleurs -----------------------------------------------------------------

def test_mots_et_tons():
    assert genres.mot(mod(1)) == "" and genres.mot(mod(1, creation=True)) == "Nouvelle page"
    assert genres.mot(mod(1, balises=["mw-undo"])) == "Révocation"
    assert genres.mot(mod(1, balises=["mw-manual-revert"])) == "Retour"
    tons = {g.ton for _, liste in genres.LEGENDE for g in liste} - {"neutre"}
    for c in (CLAIR, SOMBRE):
        assert all(t in c and t + "_fond" in c for t in tons)
        assert "ligne_info" in c and "ligne_violet" in c


def test_octets_en_couleur():
    assert [style_ecart(n) for n in (12, -12, 0, 1000, -4500)] == [
        ("octets_plus", False), ("octets_moins", False), ("discret", False),
        ("octets_plus", True), ("octets_moins", True)]


# --- aperçu de la page --------------------------------------------------------

def test_apercu_sans_rien_de_dangereux():
    html = rendu.simplifier(
        '<div class="x" style="color:white"><style>p{}</style><script>alert(1)</script>'
        '<p>Un <b>mot</b> &lt;i&gt; <a href="//mal.example/a" class="external">ici</a>'
        '<img src="//x/y.png"><span style="display: none">caché</span></p>'
        '<table class="navbox"><tr><td>palette</td></tr></table><ul><li>fin</ul></div>')
    for absent in ("script", "alert", "img", "caché", "palette", "white", "p{}"):
        assert absent not in html
    assert "<b>mot</b>" in html and "&lt;i&gt;" in html and "fin" in html
    assert 'title="//mal.example/a"' in html and 'href="#"' in html
    assert html.count("<div>") == html.count("</div>")


def test_apercu_ouvert_pour_une_page_creee(f):  # noqa: F811
    f._regler("articles_seuls", False)
    f._regler("creations", "seules")
    f._suivante()
    prete(f)
    attendre(lambda: "Mon groupe" in f.texte.toPlainText())
    assert f.vue_apercu and "Aperçu simplifié" in f.texte.toPlainText()
    f._basculer_vue()
    assert not f.vue_apercu and "Aperçu simplifié" not in f.texte.toPlainText()
    f._regler("creations", "sans")
    f._montrer(f.modele.lignes[0])
    prete(f)
    assert not f.vue_apercu
    f.commandes["apercu_page"].trigger()
    attendre(lambda: "Aperçu simplifié" in f.texte.toPlainText())


# --- motif écrit --------------------------------------------------------------

def test_motif_ecrit_dans_le_panneau(f, monkeypatch):  # noqa: F811
    demandes = []
    monkeypatch.setattr("vigie.gestes.executer", lambda c, d, *a: demandes.append(d) or 1 / 0)
    monkeypatch.setattr(f, "_action_en_echec", lambda *a: None)
    f._suivante()
    prete(f)
    saisie = f.saisie
    assert not saisie.isVisible()  # caché jusqu'à « Motif »
    monkeypatch.setattr(f, "_derouler", lambda *a: None)
    f._choisir_motif()
    assert saisie.isVisible() and not f.bouton_motif.isVisible()
    saisie.setText("essai")
    assert f.bouton_motif.isVisible() and f.bouton_motif.text() == "Révoquer avec ce motif"
    saisie.clear()
    f.atelier.panneaux["retour"].close()  # le champ ne dépend pas de « Agir »
    f._ecrire_motif()
    QTest.keyClicks(saisie, "copie Remplie de sa brochure")  # aucune lettre n'agit
    assert saisie.text() == "copie Remplie de sa brochure"
    QTest.keyClick(saisie, Qt.Key.Key_Return)
    attendre(lambda: demandes)
    assert demandes[0].motif.resume == "copie Remplie de sa brochure"
    assert not demandes[0].vandalisme and saisie.text() == ""
    prete(f)
    assert not saisie.isVisible()  # une autre modification le cache
    f._ecrire_motif()
    QTest.keyClicks(saisie, "x")
    QTest.keyClick(saisie, Qt.Key.Key_Escape)
    assert saisie.text() == "" and len(demandes) == 1 and not saisie.isVisible()
    f.reglages.champ_motif = True
    f._actualiser_commandes()
    assert saisie.isVisible()


def test_message_et_accueil_dans_la_barre(f):  # noqa: F811
    f.atelier.panneaux["retour"].close()
    f._suivante()
    prete(f)
    vus = []

    def lire():
        menu = QApplication.activePopupWidget()
        vus.extend(a.text() for a in menu.actions())
        menu.close()

    QTimer.singleShot(100, lire)
    f.icones["message"].click()
    assert "Message seul" in vus[0] and f.icones["accueillir"].isEnabled()


# --- balises ------------------------------------------------------------------

def test_balises_reunies_et_en_francais():
    assert balises.a_montrer({"advanced mobile edit", "app-section-source", "ios app edit",
                              "mobile app edit", "mobile edit"}) == ["Application iPhone"]
    assert balises.a_montrer({"mobile edit", "mobile web edit", "mw-blank", "suppression de contenu",
                              "newcomer task", "newcomer task copyedit", "visualeditor"}) == [
        "Page blanchie", "Suppression de contenu", "Tâche pour novices", "Mobile"]
    assert balises.a_montrer({"mw-rollback", "wikieditor"}) == [] == balises.a_montrer(())


def test_etiquettes_du_diff(f):  # noqa: F811
    m = next(m for m in f.modele.lignes if "90001" in m.auteur)
    m.balises = frozenset({"ios app edit", "mobile edit", "app-section-source"})
    f._montrer(m)
    prete(f)
    textes = [f.puces.itemAt(i).widget().texte for i in range(f.puces.count())]
    assert textes.count("Application iPhone") == 1 and "Modification" not in textes
    assert not any("app" in t.split() for t in textes) and "app-section" in f.sous_titre.toolTip()


# --- annonces -----------------------------------------------------------------

def test_annonces_passageres(f, monkeypatch):  # noqa: F811
    a = f.annonce
    monkeypatch.setattr(type(a), "DUREE_LONGUE", 150)
    monkeypatch.setattr(type(a), "REPRISE", 50)
    a.montrer("Rien n'a été envoyé.", durable=True)
    assert a.isVisible()
    attendre(lambda: not a.isVisible())
    a.montrer("Rien n'a été envoyé.", durable=True)
    QApplication.sendEvent(a, QEnterEvent(QPointF(), QPointF(), QPointF()))
    QTest.qWait(300)
    assert a.isVisible()  # retenue par la souris
    QApplication.sendEvent(a, QEvent(QEvent.Type.Leave))
    attendre(lambda: not a.isVisible())
    a.montrer("Vigie s'est arrêtée brutalement.", permanente=True)
    QApplication.sendEvent(a, QEvent(QEvent.Type.Leave))
    QTest.qWait(200)
    assert a.isVisible()
