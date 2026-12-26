"""Messages et motifs ajoutés par l'opérateur : fichier, fenêtre et actions."""

import pytest
from PySide6.QtWidgets import QDialog
from test_actions import ADMIN, client, demande, signature, wiki  # noqa: F401
from test_moderation import ADMIN as SYSOP
from test_moderation import demande as a_supprimer
from test_moderation import nouvelle  # noqa: F401
from test_onglets import attendre, f, prete  # noqa: F401

from vigie import messages
from vigie.actions import Motif, executer
from vigie.configuration import natifs
from vigie.dialogues import DialogueBlocage, DialogueSignalement, DialogueSuppression
from vigie.messages import Personnel, completer
from vigie.moderation import DUREES, Critere, DemandeBlocage, bloquer, supprimer
from vigie.preferences import Configuration, Etat
from vigie.suivis import Suivis


@pytest.fixture
def dossier(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    return tmp_path / "Vigie"


def test_completer():
    assert completer("$page, $compte, $pages, 5 $", page="A", compte="B") == (
        "A, B, $pages, 5 $ ~~~~")
    assert completer("{{subst:X|1=$page}} ~~~~", page=r"\1") == r"{{subst:X|1=\1}} ~~~~"


def test_saisies_refusees():
    def erreur(genre="blocage", nom="N", motif="M", message=""):
        return Personnel(genre, nom, motif, message).erreur()

    assert not erreur(motif="[[WP:V|Vandalisme]] répété")
    assert erreur(nom=" ") and erreur(motif="") and erreur("avertissement", motif="")
    assert not erreur("avertissement", motif="", message="Bonjour")
    for motif in ("{{x}}", "a|b", "~~~~", "[[a|{{b}}]]"):
        assert "Le motif" in erreur(motif=motif)
    assert "autant" in erreur(message="{{subst:X|1=$page}")


def test_fichier_garde_puis_mis_a_l_abri(dossier):
    assert messages.charger() == []
    m = Personnel("blocage", "Spam", "[[WP:SPAM|Spam]]", "é\n$duree")
    messages.enregistrer([m])
    assert messages.charger() == [m]
    (dossier / "messages.json").write_text("[{")
    assert messages.charger() == []
    assert (dossier / "messages.illisible.json").read_text() == "[{"


def test_avertissement_personnel(wiki, client):  # noqa: F811
    motif = Motif("Test", "essai de [[WP:BAS|bac à sable]]", message="Bonjour $compte : $page, $version")
    executer(client, demande(wiki, motif=motif), ADMIN, essai=False)
    retour, message = wiki.ecritures
    assert retour["summary"].endswith(": essai de [[WP:BAS|bac à sable]]")
    assert message["appendtext"] == "\n\nBonjour Vandale : Phare, 12 ~~~~"


def test_avertissement_sans_motif_garde_le_resume_de_mediawiki(wiki, client):  # noqa: F811
    executer(client, demande(wiki, motif=Motif("Test", "", message="Bonjour")), ADMIN, essai=False)
    assert "summary" not in wiki.ecritures[0] and len(wiki.ecritures) == 2


def test_suppression_personnelle(nouvelle, client):  # noqa: F811
    critere = Critere("", "Doublon", "[[Doublon]] manifeste", personnel="Voir $page")
    supprimer(client, a_supprimer(critere, espace=2, prevenir=True), SYSOP, essai=False)
    page, message = nouvelle.ecritures
    assert page["reason"] == "[[Doublon]] manifeste"
    assert message["appendtext"].strip() == "Voir Page = test ~~~~"
    nouvelle.ecritures.clear()
    supprimer(client, a_supprimer(critere), {"edit"}, essai=False)
    assert "raison=[[Doublon]] manifeste|" in nouvelle.ecritures[0]["prependtext"]


def test_blocage_personnel(wiki, client):  # noqa: F811
    bloquer(client, DemandeBlocage("V", DUREES[3], "m", message="$compte, $duree"), essai=False)
    assert wiki.ecritures[1]["text"] == "V, 3 jours ~~~~"


def test_choix_proposes_dans_les_dialogues(f):  # noqa: F811
    m = f.modele.lignes[0]
    p = [Personnel("x", "Le mien", "mon motif", "mon message")]
    d = DialogueBlocage(f, m, True, p)
    assert d.demande().message == ""
    d.motif.setCurrentIndex(d.motif.findText("Le mien"))
    assert (d.demande().motif, d.demande().message) == ("mon motif", "mon message")
    d = DialogueSignalement(f, m, True, p)
    assert "Vandalisme" in d.motif()
    d.choix.setCurrentIndex(d.choix.findText("Le mien"))
    d.precision.setText("encore")
    assert d.motif() == "mon motif : encore"
    d = DialogueSuppression(f, m, [], None, True, True, p)
    d.choix.setCurrentIndex(d.choix.findText("Le mien"))
    assert d.critere().resume == "mon motif" and d.prevenir.isChecked()


def test_configurer_puis_avertir(f, monkeypatch):  # noqa: F811
    def saisir(boite):
        d = boite.messages
        boite.ouvrir("general")
        d.ajout.click()
        boite.accept()
        assert boite.page == "messages"
        assert "nom" in d.erreur.text() and boite.result() != QDialog.DialogCode.Accepted
        d.nom.setText("Bac & sable")
        d.message.setPlainText("Bonjour $compte")  # note aussi le nom
        d._changer_genre("signalement")
        assert d.actuel is None and not d.message.isVisibleTo(d)
        d.ajout.click()
        d.retrait.click()
        boite.accept()
        return boite.result()

    monkeypatch.setattr(Configuration, "exec", saisir)
    f.commandes["configurer"].trigger()
    attendu = [Personnel("avertissement", "Bac & sable", "", "Bonjour $compte")]
    assert f.messages == attendu == messages.charger()

    f._suivante()
    prete(f)
    f.menu_motifs.aboutToShow.emit()
    f.menu_motifs.actions()[5].trigger()
    assert f.menu_motifs.actions()[5].text().endswith("Bac && sable")
    attendre(lambda: f.annonce.isVisible())
    assert "message «\u00a0Bac & sable\u00a0»" in f.annonce.texte.text()


def test_fermer_demande_avant_de_perdre_une_saisie(f, monkeypatch):  # noqa: F811
    questions = []
    monkeypatch.setattr("vigie.preferences.confirmer", lambda *a: questions.append(a) or False)
    d = Configuration(f, Etat.lire(f.reglages, [], Suivis()))
    d.show()
    d.messages.ajout.click()
    d.reject()
    assert questions and d.isVisible()
    d.messages.retrait.click()
    d.reject()
    assert len(questions) == 1 and not d.isVisible()


def test_messages_fournis_affiches_en_lecture_seule(f):  # noqa: F811
    boite = Configuration(f, Etat.lire(f.reglages, [], Suivis()), page="messages")
    d = boite.messages
    noms = [d.liste.item(i).text() for i in range(d.liste.count())]
    assert noms[:4] == ["Fournis par Vigie", "Avertissement vandalisme", "Dernier avertissement",
                        "Ajout sans source"]
    d.liste.setCurrentRow(3)
    assert d.message.toPlainText() == (
        "{{subst:Maladresse|1=$page|2=$version|sources=oui}} ~~~~")
    assert d.nom.isReadOnly() and d.message.isReadOnly() and not d.retrait.isVisibleTo(d)
    d.copie.click()
    assert d.liste.item(0).text() == "Ajoutés par toi" and not d.message.isReadOnly()
    d.nom.setText("Le mien")
    d._noter()
    assert [m.nom for m in d.messages] == ["Le mien"]
    assert natifs("avertissement")[2][0].nom == "Ajout sans source"


@pytest.mark.parametrize("genre", ["avertissement", "suppression", "blocage", "signalement"])
def test_une_copie_est_toujours_utilisable(genre):
    for m, _ in natifs(genre):
        assert not m.erreur(), m
