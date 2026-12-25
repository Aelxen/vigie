"""Suppression, blocage et signalement face au faux frwiki de test_actions."""

from datetime import datetime, timezone

import pytest
from test_actions import client, signature, wiki  # noqa: F401

from vigie import api
from vigie.modele import Avertissements, Modification
from vigie.moderation import (
    CRITERES, DUREES, DemandeBlocage, DemandeSuppression, Signalement, bloquer, critere_libre,
    DemandeBrouillon, createur, criteres, motif_complet, refus_brouillon, renvoyer_au_brouillon,
    signaler, supprimer,
)

ADMIN = frozenset({"edit", "rollback", "delete", "block"})
CODES = {c.code: c for c in CRITERES}


@pytest.fixture
def nouvelle(wiki):  # noqa: F811
    wiki.versions = [wiki.version(12, 11, "Vandale"), wiki.version(11, 0, "Vandale")]
    return wiki


def demande(code="G2", espace=0, sommet=12, **k):
    m = Modification(1, 12, 11, "Page = test", espace, "Vandale", datetime.now(timezone.utc),
                     "", 0, 9, creation=True)
    critere = code if not isinstance(code, str) else CODES[code]
    return DemandeSuppression(m, sommet, critere, "Exemple", **k)


def test_suppression_par_un_admin(nouvelle, client):  # noqa: F811
    supprimer(client, demande(prevenir=True), ADMIN, essai=False)
    page, message = nouvelle.ecritures
    assert (page["action"], page["title"]) == ("delete", "Page = test")
    assert page["reason"].endswith("[[WP:CSI#G2|G2]]")
    assert message["title"] == "Discussion utilisateur:Vandale"
    assert message["appendtext"].strip() == "{{subst:BSI BàS|1=Page = test}} ~~~~"


def test_demande_de_suppression_sans_le_droit(nouvelle, client):  # noqa: F811
    supprimer(client, demande("G11"), {"edit"}, essai=False)
    bandeau, liste = nouvelle.ecritures
    assert bandeau["prependtext"] == (
        "{{Suppression Immédiate|raison=G11 - Publicité ou promotion manifeste"
        "|utilisateur=Exemple}}\n")
    assert liste["title"] == "Wikipédia:Demande de suppression immédiate"
    assert (liste["section"], liste["sectiontitle"]) == ("new", "{{a'|1=Page = test}}")
    assert liste["text"].endswith("'''Demandée''' par ~~~~")


def test_modele_et_module(nouvelle, client):  # noqa: F811
    supprimer(client, demande(espace=10), {"edit"}, essai=False)
    assert nouvelle.ecritures[0]["prependtext"].startswith("<noinclude>{{Suppression")
    with pytest.raises(api.ErreurApi, match="à la main"):
        supprimer(client, demande(espace=828), {"edit"}, essai=False)


def test_suppression_refusee_si_la_page_n_est_plus_celle_affichee(nouvelle, client):  # noqa: F811
    nouvelle.versions.insert(0, nouvelle.version(15, 12, "Autre"))
    with pytest.raises(api.ErreurApi, match="a changé"):
        supprimer(client, demande(), ADMIN, essai=False)
    # Même relue, une page que le compte n'a pas créée n'est jamais supprimée.
    nouvelle.versions = [nouvelle.version(12, 10, "Vandale"), nouvelle.version(10, 9, "Sage")]
    with pytest.raises(api.ErreurApi):
        supprimer(client, demande(), ADMIN, essai=False)
    assert not nouvelle.ecritures


def test_suppression_deja_demandee(nouvelle, client):  # noqa: F811
    nouvelle.contenus["Page = test"] = "{{Suppression immédiate|G3}}\nbla"
    with pytest.raises(api.ErreurApi, match="déjà demandée"):
        supprimer(client, demande(), {"edit"}, essai=False)


def test_bandeau_pose_mais_liste_en_echec(nouvelle, client):  # noqa: F811
    nouvelle.panne = "Wikipédia:Demande de suppression immédiate"
    bilan = supprimer(client, demande(prevenir=True), {"edit"}, essai=False)
    assert bilan.incident and "bandeau est posé" in bilan.texte and len(nouvelle.ecritures) == 1


def test_message_adapte_au_motif(nouvelle, client):  # noqa: F811
    supprimer(client, demande("G3", prevenir=True, avertissements=Avertissements()), ADMIN, False)
    assert "Avertissement vandalisme" in nouvelle.ecritures[1]["appendtext"]
    nouvelle.ecritures.clear()
    supprimer(client, demande("G2", espace=2, prevenir=True), ADMIN, False)
    supprimer(client, demande(critere_libre("doublon de Chat"), prevenir=True), ADMIN, False)
    assert [e["action"] for e in nouvelle.ecritures] == ["delete", "delete"]


def test_essai_ne_publie_rien(nouvelle, client):  # noqa: F811
    for droits in (ADMIN, {"edit"}):
        supprimer(client, demande(prevenir=True), droits, essai=True)
    bloquer(client, DemandeBlocage("Vandale", DUREES[0], "x"), essai=True)
    signaler(client, Signalement(demande().modification, "x"), essai=True)
    assert not nouvelle.ecritures


def test_blocage(wiki, client):  # noqa: F811
    trois_mois = next(d for d in DUREES if d[1] == "3 months")
    bloquer(client, DemandeBlocage("Vandale", trois_mois, "[[Vandalisme]]"), essai=False)
    blocage, message = wiki.ecritures
    assert (blocage["user"], blocage["expiry"], blocage["reason"]) == (
        "Vandale", "3 months", "[[Vandalisme]]")
    assert blocage["allowusertalk"] == blocage["nocreate"] == blocage["autoblock"] == "1"
    assert "noemail" not in blocage and "reblock" not in blocage
    assert message["text"] == "{{subst:Bloqué|3|mois}} ~~~~"


def test_blocage_indefini_sans_acces(wiki, client):  # noqa: F811
    bloquer(client, DemandeBlocage("V", DUREES[-1], "motif", False, False, False), essai=False)
    [blocage] = wiki.ecritures
    assert blocage["expiry"] == "infinite" and blocage["noemail"] == "1"
    assert "allowusertalk" not in blocage
    bloquer(client, DemandeBlocage("V", DUREES[-1], "a=b"), essai=False)
    assert wiki.ecritures[-1]["text"] == "{{subst:Compte bloqué indéfiniment|1=a=b}} ~~~~"


def test_blocage_refuse(wiki, client):  # noqa: F811
    wiki.panne = "block"
    with pytest.raises(api.ErreurApi):
        bloquer(client, DemandeBlocage("V", DUREES[0], "motif"), essai=False)
    assert not wiki.ecritures


def test_signalement(wiki, client):  # noqa: F811
    s = Signalement(demande().modification, "Vandalisme")
    signaler(client, s, essai=False)
    [envoi] = wiki.ecritures
    assert envoi["title"] == "Wikipédia:Vandalisme en cours" and envoi["section"] == "new"
    assert envoi["sectiontitle"] == "Demande de blocage de Vandale"
    assert "{{u+|Vandale}}" in envoi["text"] and "Spécial:Diff/12" in envoi["text"]
    wiki.contenus["Wikipédia:Vandalisme en cours"] = "== Demande de blocage de Vandale ==\n"
    with pytest.raises(api.ErreurApi, match="figure déjà"):
        signaler(client, s, essai=False)


def test_motifs():
    assert {c.code[0] for c in criteres(2)} == {"G"} and len(criteres(0)) == len(CRITERES)
    assert motif_complet("Vandalisme", " ") == "Vandalisme"
    assert motif_complet("Vandalisme", "répété") == "Vandalisme : répété"
    with pytest.raises(ValueError):
        motif_complet("Vandalisme", "{{x}}")


# --- renvoi au brouillon ------------------------------------------------------

DEPLACEUR = {"edit", "move"}


def renvoi(**k):
    return DemandeBrouillon(demande().modification, 12, "Vandale", "Non encyclopédique en l'état",
                            "Exemple", **k)


def test_brouillon_par_un_admin(nouvelle, client):  # noqa: F811
    bilan = renvoyer_au_brouillon(client, renvoi(), DEPLACEUR | {"suppressredirect"}, essai=False)
    [envoi] = nouvelle.ecritures  # OrlodrimBot se charge du message
    assert (envoi["action"], envoi["from"]) == ("move", "Page = test")
    assert envoi["to"] == bilan.page == "Utilisateur:Vandale/Brouillon/Page = test"
    assert envoi["reason"] == "Non encyclopédique en l'état" and envoi["noredirect"] == "1"


def test_brouillon_sans_droit_sur_les_redirections(nouvelle, client):  # noqa: F811
    renvoyer_au_brouillon(client, renvoi(), DEPLACEUR, essai=False)
    deplacement, bandeau, liste = nouvelle.ecritures
    assert "noredirect" not in deplacement
    assert bandeau["title"] == "Page = test" and "R1 - Redirection" in bandeau["prependtext"]
    assert liste["title"] == "Wikipédia:Demande de suppression immédiate"
    nouvelle.ecritures.clear()
    bilan = renvoyer_au_brouillon(client, renvoi(redirection=False), DEPLACEUR, essai=False)
    assert len(nouvelle.ecritures) == 1 and "Une redirection reste" in bilan.texte
    nouvelle.panne = "edit"
    bilan = renvoyer_au_brouillon(client, renvoi(), DEPLACEUR, essai=False)
    assert bilan.incident and "est maintenant" in bilan.texte


def test_brouillon_au_titre_deja_pris(nouvelle, client):  # noqa: F811
    nouvelle.existantes = {"Utilisateur:Vandale/Brouillon/Page = test"}
    bilan = renvoyer_au_brouillon(client, renvoi(), DEPLACEUR, essai=True)
    assert "Page = test (2)" in bilan.texte and not nouvelle.ecritures


def test_brouillon_refuse_si_la_page_a_change(nouvelle, client):  # noqa: F811
    nouvelle.versions.insert(0, nouvelle.version(15, 12, "Autre"))
    with pytest.raises(api.ErreurApi, match="a changé"):
        renvoyer_au_brouillon(client, renvoi(), DEPLACEUR, essai=False)
    assert not nouvelle.ecritures


@pytest.mark.parametrize("nom, attendu", [
    ("Vandale", None), ("~2026-90001-12", "temporaire"), ("192.0.2.4", "temporaire"),
    ("2001:DB8::1", "temporaire"), (None, "masqué"),
])
def test_qui_a_droit_a_un_brouillon(wiki, nom, attendu):  # noqa: F811
    m = demande().modification
    creation = wiki.version(11, 0, nom)
    if nom is None:
        del creation["user"]
    # Une retouche d'un autre compte n'empêche pas le renvoi : seul le créateur compte.
    versions = [wiki.version(12, 11, "~2026-1"), creation]
    refus = refus_brouillon(m, versions)
    assert refus is None if attendu is None else attendu in refus
    assert "trop long" in refus_brouillon(m, versions[:1]) and createur(versions[:1]) is None
    assert "article" in refus_brouillon(demande(espace=10).modification, versions)
