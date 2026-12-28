import time
from datetime import datetime, timezone

import pytest
from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QLabel

from vigie import VERSION
from vigie.actions import Bilan
from vigie.api import ErreurApi, Etape, LimiteAtteinte
from vigie.demo import ClientDemo
from vigie.dialogues import (
    Authentification, DialogueBlocage, DialogueBrouillon, DialogueCode, DialogueSignalement, DialogueSuppression, DialogueVersion,
)
from vigie.fenetre import Fenetre
from vigie.nettoyage import DialogueNettoyage
from vigie.reglages import Reglages
from vigie.taches import Executeur


@pytest.fixture(scope="session")
def app():
    yield QApplication.instance() or QApplication([])


def attendre(condition, delai=8):
    fin = time.monotonic() + delai
    while not condition():
        assert time.monotonic() < fin, "délai dépassé"
        QTest.qWait(20)


@pytest.fixture
def f(app, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    fenetre = Fenetre(ClientDemo(), Reglages(), demo=True)
    fenetre.atelier.panneaux["retour"].show()  # fermé au départ
    fenetre.show()
    fenetre.demarrer()
    # Cinq scènes : la sixième vient d'un compte de confiance, donc filtrée.
    attendre(lambda: len(fenetre.modele.lignes) == 5 and not fenetre.a_noter
             and not fenetre._scores_encours and fenetre.operateur)
    yield fenetre
    fenetre.close()


def touche(f, t):
    # Vers la liste, qui a le focus : ses propres touches ne doivent pas primer.
    QTest.keyClick(f.vue if f.vue.isVisible() else f, t)


def test_espace_parcourt_du_plus_risque_au_moins_risque(f):
    touche(f, Qt.Key.Key_Space)
    vues = []
    while f.courante:
        attendre(lambda: f.dossier_affiche)
        vues.append(f.file.risque(f.courante).score)
        touche(f, Qt.Key.Key_Space)
    assert len(vues) == 5 and vues == sorted(vues, reverse=True)
    assert f.titre.text() == "Tout est examiné"
    touche(f, Qt.Key.Key_Backspace)
    assert f.file.risque(f.courante).score == vues[-1]


def test_le_diff_et_l_action_prevue_s_affichent(f):
    touche(f, Qt.Key.Key_Space)
    attendre(lambda: f.dossier_affiche)
    assert "Rivière Aubrette" in f.titre.text()
    assert "blablabla" in f.texte.toPlainText()
    assert f.volet.action.text() == "Révocation possible"


def test_ignorer_retire_le_compte(f):
    touche(f, Qt.Key.Key_Space)
    nom = f.courante.auteur
    touche(f, Qt.Key.Key_I)
    assert f.courante.auteur != nom
    assert nom not in {m.auteur for m in f.modele.lignes}


def test_une_actualisation_garde_la_selection(f):
    touche(f, Qt.Key.Key_Space)
    avant = f.courante.revid
    f._regler("par_risque", False)
    assert f.courante.revid == avant
    assert f.vue.currentIndex().data(f.modele.ROLE).revid == avant


def test_annulation_ailleurs_signalee(f):
    touche(f, Qt.Key.Key_Space)
    attendre(lambda: f.dossier_affiche)
    f._recevoir_relecture(([{"revid": f.courante.revid, "tags": ["mw-reverted"]}], []))
    assert "annulée" in f.avis.text() and f.cadre_avis.isVisible()


def test_panne_du_diff_puis_reprise(f, monkeypatch):
    def panne(**_):
        raise ErreurApi("Connexion impossible à Wikimedia")

    with monkeypatch.context() as mp:
        mp.setattr(f.client, "lire", panne)
        touche(f, Qt.Key.Key_Space)
        attendre(lambda: "Connexion impossible" in f.texte.toPlainText())
    touche(f, Qt.Key.Key_F5)
    attendre(lambda: f.dossier_affiche)


def test_reglages_relus_et_fichier_abime(f):
    f._regler("score_min", 35)
    assert Reglages.charger().score_min == 35
    from vigie.reglages import dossier
    (dossier() / "reglages.json").write_text('{"score_min": "x", "theme": ["y"]}')
    assert Reglages.charger() == Reglages()


def test_nom_normalise(f):
    d = Authentification(f.client, f.reglages, f.executeur, f)
    d.saisie.setText(" élan_du  nord ")
    assert d.nom() == "Élan du nord"


def test_limite_atteinte_puis_diff_affiche_tout_seul(f, monkeypatch):
    lire, appels = f.client.lire, []

    def limite(**p):
        appels.append(p)
        if len(appels) == 1:
            raise LimiteAtteinte("Limite de requêtes atteinte", 0.2)
        return lire(**p)

    monkeypatch.setattr(f.client, "lire", limite)
    touche(f, Qt.Key.Key_Space)
    attendre(lambda: "tout seul" in f.texte.toPlainText())
    attendre(lambda: f.dossier_affiche)


def pret(f):
    """Affiche la première modification et laisse passer le délai de lecture."""
    touche(f, Qt.Key.Key_Space)
    attendre(lambda: f.dossier_affiche)
    f._diff_visible_depuis -= 1
    return f.courante


def test_revoquer_et_avertir_en_essai(f):
    m = pret(f)
    assert "Avertissement vandalisme" in f.volet.suite.text()
    touche(f, Qt.Key.Key_E)
    attendre(lambda: f.annonce.isVisible())
    assert "Essai" in f.annonce.texte.text() and m.page in f.annonce.texte.text()
    assert m.revid not in f.file.modifications and f.courante is not m


def test_touche_trop_rapide_ignoree(f):
    pret(f)
    touche(f, Qt.Key.Key_R)
    suivante = f.courante
    touche(f, Qt.Key.Key_R)
    assert f.courante is suivante


def test_action_en_echec_remet_la_modification(f, monkeypatch):
    m = pret(f)

    def refus(*_):
        raise ErreurApi("La page a changé")

    monkeypatch.setattr("vigie.gestes.executer", refus)
    touche(f, Qt.Key.Key_R)
    attendre(lambda: f._alerte_echec and f._alerte_echec.isVisible())
    assert m.revid in f.file.modifications and f.courante is not m
    textes = [e.text() for e in f._alerte_echec.findChildren(QLabel)]
    assert any("n'est pas passée" in t for t in textes) and "La page a changé." in textes
    QTest.keyClick(f._alerte_echec, Qt.Key.Key_Space)  # tapée pour passer à la suite
    assert f._alerte_echec.isVisible()
    f._alerte_echec.accord.click()
    assert f.courante is m


def test_echecs_simultanes_en_une_alerte(f):
    m = pret(f)
    f._actions_encours += 6
    for _ in range(5):
        f._action_en_echec(m, ErreurApi("Refusé"), "corbeille")
    f._blocage_en_echec(m, ErreurApi("Réponse perdue", "perdue"))
    attendre(lambda: f._alerte_echec and f._alerte_echec.isVisible())
    textes = [e.text() for e in f._alerte_echec.findChildren(QLabel)]
    assert "6 actions à vérifier" in textes and any("2 autres" in t for t in textes)
    f._alerte_echec.reject()
    f._alerte_echec = None
    f._actions_encours += 1
    f._blocage_en_echec(m, ErreurApi("Réponse perdue", "perdue"))
    attendre(lambda: f._alerte_echec and f._alerte_echec.isVisible())
    assert any("incertain" in e.text() for e in f._alerte_echec.findChildren(QLabel))
    f.close()  # une alerte oubliée bloquerait la fenêtre rouverte après une déconnexion
    assert QApplication.activeModalWidget() is None


class ClientConnexion:
    """Répond comme Client, sans réseau."""

    def __init__(self):
        self.appels, self.reponse = [], None

    def _noter(self, *appel):
        self.appels.append(appel)
        if isinstance(self.reponse, Exception):
            raise self.reponse
        return self.reponse

    def connecter(self, nom, secret):
        return self._noter("connecter", nom, secret)

    def completer(self, valeurs):
        self.reponse = None
        return self._noter("completer", valeurs)

    def identifier(self, nom):
        self.appels.append(("identifier", nom))


@pytest.fixture
def connexion(app, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    coffre = {}
    monkeypatch.setattr("vigie.coffre.lire", coffre.get)
    monkeypatch.setattr("vigie.coffre.garder", lambda n, s: coffre.update({n: s}) or True)
    monkeypatch.setattr("vigie.coffre.oublier", lambda n: coffre.pop(n, None))
    monkeypatch.setattr("vigie.maj.derniere_version", lambda: "0.0.1")
    executeur, boites = Executeur(), []

    def ouvrir(utilisateur=""):
        d = Authentification(ClientConnexion(), Reglages(utilisateur=utilisateur), executeur)
        boites.append(d)
        d.show()
        return d

    yield ouvrir, coffre
    executeur.arreter()
    # Montrée sans `exec`, une boîte n'est gardée par personne : le ramasse-miettes la
    # détruirait pendant le dessin d'une autre, et le programme de test planterait.
    for d in boites:
        d.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_connexion_avec_code_garde_le_mot_de_passe(connexion, monkeypatch, tmp_path):
    ouvrir, coffre = connexion
    monkeypatch.setattr(DialogueCode, "exec", lambda d: (
        next(iter(d._champs.values())).setText("123456"), QDialog.DialogCode.Accepted)[1])
    d = ouvrir()
    d.client.reponse = Etape("oathauth-ui", (("OATHToken", "Code"),))
    d.saisie.setText("exemple")
    d.mot_de_passe.setText("secret")
    d.accept()
    attendre(lambda: not d.isVisible())
    assert d.client.appels == [("connecter", "Exemple", "secret"),
                               ("completer", {"OATHToken": "123456"})]
    assert coffre == {"Exemple": "secret"}
    assert "secret" not in (tmp_path / "Vigie" / "reglages.json").read_text()
    assert Reglages.charger().utilisateur == "Exemple"


@pytest.mark.parametrize("groupes, admis", [(["sysop"], True), (["autopatrolled"], False)])
def test_mode_admins_verifie_le_statut(connexion, monkeypatch, groupes, admis):
    d = connexion[0]()
    # Un mot de passe de robot cache des droits, jamais le groupe.
    d.client.lire = lambda **_: {"query": {"userinfo": {"name": "Exemple", "groups": groupes,
                                                        "rights": ["read"]}}}
    d.client.utilisateur = "Exemple"
    d.segments_mode._boutons["admins"].click()
    assert not d.refus.isEnabled()  # pas de consultation sans compte
    d.saisie.setText("Exemple")
    d.mot_de_passe.setText("secret")
    d.accept()
    attendre(lambda: not d.isVisible() or d.accord.isEnabled())
    assert d.isVisible() is not admis
    assert Reglages.charger().mode == ("admins" if admis else "surveillance")
    if not admis:
        assert "pas administrateur" in d.message.text()
        assert d.client.appels[-1] == ("identifier", "")  # session refermée
        assert not connexion[1] and not d.refus.isEnabled()
        d.segments_mode._boutons["surveillance"].click()
        assert d.refus.isEnabled()


def test_connexion_refusee_reste_ouverte(connexion):
    d = connexion[0]()
    d.accept()
    assert "nom" in d.message.text() and not d.client.appels
    d.client.reponse = ErreurApi("Connexion refusée", "connexion")
    d.saisie.setText("Exemple")
    d.mot_de_passe.setText("faux")
    d.accept()
    assert not d.accord.isEnabled()
    attendre(lambda: d.accord.isEnabled())
    assert d.isVisible() and d.message.text() == "Connexion refusée."


def test_prerempli_mais_attend_la_validation(connexion):
    ouvrir, coffre = connexion
    coffre["Exemple"] = "secret"
    d = ouvrir("Exemple")
    QTest.qWait(100)
    assert (d.saisie.text(), d.mot_de_passe.text()) == ("Exemple", "secret")
    assert d.isVisible() and not d.client.appels
    d.accept()
    attendre(lambda: not d.isVisible())
    assert d.client.appels == [("connecter", "Exemple", "secret")]


def test_changer_de_nom_retire_le_mot_de_passe_prerempli(connexion):
    ouvrir, coffre = connexion
    coffre["Exemple"] = "secret"
    d = ouvrir("Exemple")
    QTest.keyClicks(d.saisie, "2")
    assert d.saisie.text() == "Exemple2" and not d.mot_de_passe.text()


def test_ne_plus_se_souvenir(connexion):
    ouvrir, coffre = connexion
    coffre["Exemple"] = "secret"
    d = ouvrir("Exemple")
    d.garder.setChecked(False)
    d.accept()
    attendre(lambda: not d.isVisible())
    assert not coffre and d.reglages.utilisateur == "Exemple"
    assert Reglages.charger().utilisateur == "" and not Reglages.charger().memoriser


def test_une_panne_garde_le_mot_de_passe(connexion):
    ouvrir, coffre = connexion
    coffre["Exemple"] = "secret"
    d = ouvrir("Exemple")
    d.client.reponse = ErreurApi("Réseau injoignable")
    d.accept()
    attendre(lambda: d.accord.isEnabled())
    assert d.isVisible() and coffre


def test_consulter_sans_connexion(connexion):
    d = connexion[0]()
    d.consulter()
    assert d.result() == QDialog.DialogCode.Accepted
    assert d.client.appels == [("identifier", "")]


def test_deconnexion(f):
    """La fenêtre se ferme pour rouvrir l'écran de connexion (voir test_fermeture)."""
    f._revenir_connexion()
    assert not f.reconnecter and f.isVisible()  # rien à quitter dans la démonstration
    f.demo = False
    f._actions_encours = 1
    f._revenir_connexion()
    assert not f.reconnecter and f.isVisible()  # une action en cours va à son terme
    assert "en cours" in f.annonce.texte.text()
    f._actions_encours = 0
    f.commandes["deconnecter"].setEnabled(True)
    f.commandes["deconnecter"].trigger()
    assert f.reconnecter and not f.isVisible()


def test_chaque_touche_du_compte_ouvre_sa_page(f, monkeypatch):
    ouverts = []
    monkeypatch.setattr(f, "_ouvrir", lambda **p: ouverts.append(p))
    m = pret(f)
    for t in "DAHUT":
        touche(f, getattr(Qt.Key, f"Key_{t}"))
    assert ouverts[3:] == [{"title": f"Spécial:Contributions/{m.auteur}"},
                           {"title": f"Discussion utilisateur:{m.auteur}"}]


def accepter(monkeypatch, classe, remplir):
    monkeypatch.setattr(classe, "exec", lambda d: (
        remplir(d), QDialog.DialogCode.Accepted)[1])


def test_filtre_nouvelles_pages_puis_suppression(f, monkeypatch):
    f._regler("articles_seuls", False)
    f._regler("creations", "seules")
    assert [m.creation for m in f.modele.lignes] == [True]
    assert f.compteur.text() == "1 nouvelle page"
    m = pret(f)
    assert f.volet.supprimer.isVisible() and f.volet.supprimer.text() == "Supprimer la page"

    def remplir(d):
        assert not d.accord.isEnabled()  # aucun motif choisi d'office
        d.choix.setCurrentIndex(1)
        assert d.accord.isEnabled()

    accepter(monkeypatch, DialogueSuppression, remplir)
    touche(f, Qt.Key.Key_S)
    attendre(lambda: f.annonce.isVisible())
    assert "Essai" in f.annonce.texte.text() and m.revid not in f.file.modifications


def test_brouillon_en_essai(f, monkeypatch):
    f._regler("articles_seuls", False)
    f._regler("creations", "seules")
    m = pret(f)
    assert m.espace != 0 and not f.volet.brouillon.isVisible()  # la scène crée un modèle ou autre
    assert not f.commandes["brouillon"].isEnabled()
    m.espace = 0
    f.dossier_affiche.serie.base = 5  # simple modification : ni bouton, ni commande
    f._afficher_fiche()
    f._actualiser_commandes()
    assert not f.volet.brouillon.isVisible() and not f.commandes["brouillon"].isEnabled()
    f._renvoyer_au_brouillon()
    assert "création de page" in f.annonce.texte.text()
    f.annonce.hide()
    f.dossier_affiche.serie.base = 0
    f._afficher_fiche()
    f._actualiser_commandes()
    assert f.volet.brouillon.isVisible() and f.commandes["brouillon"].isEnabled()

    def remplir(d):
        assert not d.accord.isEnabled() and d.redirection.isHidden()
        d.choix.setCurrentIndex(1)
        d.precision.setText("{{x}}")
        assert not d.accord.isEnabled()
        d.precision.setText("à retravailler")
        assert d.motif().endswith(" : à retravailler")

    accepter(monkeypatch, DialogueBrouillon, remplir)
    QTest.keyClick(f.vue, Qt.Key.Key_B, Qt.KeyboardModifier.ShiftModifier)
    attendre(lambda: f.annonce.isVisible())
    assert f"Utilisateur:{m.auteur}/Brouillon/{m.page}" in f.annonce.texte.text()


def test_supprimer_refuse_une_page_existante(f):
    pret(f)
    touche(f, Qt.Key.Key_S)
    assert "S ne sert" in f.annonce.texte.text() and not f.volet.supprimer.isVisible()


def test_bloquer_en_essai(f, monkeypatch):
    m = pret(f)
    vues = []
    accepter(monkeypatch, DialogueBlocage, lambda d: vues.append(d.demande()))
    restes = []
    monkeypatch.setattr(DialogueNettoyage, "exec", lambda d: restes.append(d) or 0)
    touche(f, Qt.Key.Key_B)
    attendre(lambda: f.annonce.isVisible())
    assert m.temporaire and vues[0].duree[1] == "3 months"
    assert "Blocage de" in f.annonce.texte.text() and f.courante is m
    attendre(lambda: restes)  # la suite du blocage


def test_blocage_d_un_compte_enregistre_sans_choix_d_office(f):
    m = next(x for x in f.modele.lignes if not x.temporaire)
    d = DialogueBlocage(f, m, True)
    assert d.demande() is None and not d.accord.isEnabled()
    d.duree.setCurrentIndex(3)
    d.motif.setCurrentIndex(1)
    assert d.accord.isEnabled()
    d.precision.setText("{{x}}")
    assert not d.accord.isEnabled()
    d.precision.clear()
    d.discussion.setChecked(False)
    assert not d.demande().prevenir


def test_sans_les_droits(f, monkeypatch):
    pret(f)
    f.operateur.droits = frozenset({"edit"})
    touche(f, Qt.Key.Key_B)  # un admin au mot de passe de robot trop limité
    assert "robot" in f.annonce.texte.text()
    f.operateur.groupes = frozenset({"autopatrolled"})
    f._afficher_fiche()
    assert f.volet.bloquer.text() == "Signaler"
    motifs = []
    accepter(monkeypatch, DialogueSignalement, lambda d: motifs.append(d.motif()))
    monkeypatch.setattr("vigie.gestes.signaler", lambda *a: Bilan("Signalé."))
    f.annonce.hide()
    touche(f, Qt.Key.Key_B)
    attendre(lambda: f.annonce.isVisible())
    assert f.annonce.texte.text() == "Signalé." and "Vandalisme" in motifs[0]


def test_mise_a_jour_seulement_si_acceptee(connexion, monkeypatch):
    faits = []
    monkeypatch.setattr("vigie.maj.derniere_version", lambda: "99.0")
    monkeypatch.setattr("vigie.maj.installable", lambda: True)
    monkeypatch.setattr("vigie.maj.relancer", lambda: faits.append("relance"))
    d = connexion[0]()
    attendre(lambda: d.version.choix.isVisible())
    assert "99.0" in d.version.texte.text() and VERSION in d.version.texte.text()
    d.version.refus.click()
    assert not d.version.choix.isVisible() and not faits and d.isVisible()

    def refuser(version):
        raise ErreurApi("Git a refusé")

    monkeypatch.setattr("vigie.maj.installer", refuser)
    d.version.accord.click()
    attendre(lambda: "refusé" in d.version.texte.text())
    assert d.accord.isEnabled() and not faits
    monkeypatch.setattr("vigie.maj.installer", faits.append)
    d.version.accord.click()
    attendre(lambda: not d.isVisible())
    assert faits == ["99.0", "relance"] and d.result() == QDialog.DialogCode.Rejected


def test_avancement_de_la_mise_a_jour(connexion, monkeypatch):
    monkeypatch.setattr("vigie.maj.derniere_version", lambda: "99.0")
    monkeypatch.setattr("vigie.maj.installable", lambda: True)
    d = connexion[0]()
    attendre(lambda: d.version.choix.isVisible())
    monkeypatch.setattr(d.version.executeur, "lancer", lambda *_, **__: None)
    d.version.accord.click()

    def montre(avancement):
        monkeypatch.setattr("vigie.maj.avancement", avancement)
        d.version._suivre()
        return d.version.texte.text().replace("\u00a0", " ")

    assert montre((449, 449)) == montre(None)  # la liste des sommes ne compte pas
    assert montre((12_000_000, 32_046_795)).endswith("99.0 : 12 Mo sur 32")
    assert montre((5_000_000, 0)).endswith("5 Mo reçus")
    assert montre(None).startswith("Installation de la version 99.0")
    d.version._installation_ratee(ErreurApi("Refus"))
    assert not d.version.suivi.isActive()


def test_version_a_jour_et_toujours_visible(connexion, f):
    d = connexion[0]()
    attendre(lambda: "est à jour" in d.version.texte.text())
    assert VERSION in d.version.texte.text() and f.bouton_version.text() == VERSION


def test_proposition_gardee_dans_la_fenetre(f, monkeypatch):
    monkeypatch.setattr("vigie.maj.reportees", set())
    monkeypatch.setattr("vigie.maj.derniere_version", lambda: "99.0")
    f._verifier_version()
    attendre(lambda: "99.0" in f.bouton_version.text())
    assert VERSION in f.bouton_version.text() and f.annonce.isVisible()
    f.annonce.hide()
    f._annoncer_version("99.0")
    assert not f.annonce.isVisible() and "99.0" in f.bouton_version.text()

    f.demo = False

    def repondre():
        d = f.findChild(DialogueVersion)
        attendre(lambda: d.version.choix.isVisible())
        d.version.refus.click()
        d.accept()

    QTimer.singleShot(0, repondre)
    f._montrer_version()
    assert f.bouton_version.text() == VERSION


def test_historique_corrige_la_creation_et_montre_les_statuts(f):
    m = next(x for x in f.modele.lignes if x.page == "Rivière Aubrette")
    m.creation = True  # supposée à tort
    f._montrer(m)
    attendre(lambda: f.dossier_affiche and "Exemple-Relecteur" in f.file.auteurs)
    assert not m.creation
    statuts = {nom: s and s.libelle for nom, s, *_ in f.volet.frise.versions}
    assert statuts == {"~2026-90002-34": "Compte temporaire", "Exemple-Relecteur": "Autopatrouillé"}


def test_une_creation_n_est_pas_envoyee_a_lift_wing(f):
    m = next(x for x in f.file.modifications.values() if not x.parent)
    f.a_noter = [m.revid]
    assert f._prochain_score() is None and not f.a_noter


def test_page_supprimee_ailleurs(f):
    f._montrer(next(m for m in f.modele.lignes if m.page == "Rivière Aubrette"))
    m = f.courante
    attendre(lambda: f.dossier_affiche)
    f._recevoir_flux([], [(m.page, datetime.now(timezone.utc))])
    assert m not in f.modele.lignes and "supprimée" in f.avis.text()
    assert not f.icones["revoquer"].isEnabled() and not f.volet.revenir.isVisible()
    f._diff_visible_depuis = 0
    encours = f._actions_encours
    f._agir()
    assert f._actions_encours == encours and "n'existe plus" in f.annonce.texte.text()


def test_f5_relit_toute_la_liste(f, monkeypatch):
    lots = []
    monkeypatch.setattr("vigie.source.relire", lambda _, revids: (lots.append(revids), ([], []))[1])
    f._montrer(None)
    QTest.keyClick(f, Qt.Key.Key_F5)
    attendre(lambda: lots)
    assert set(lots[0]) == {m.revid for m in f.modele.lignes}
