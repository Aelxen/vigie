from datetime import timedelta

from vigie.admins.demandes import (
    A_TRAITER, ATTENTE, PAR_CLE, REFUSEE, TRAITEE, decouper, depuis_page, sans_balises,
)

PROTECTION = """= Requêtes traitées =
{{/Traitées}}
= Requêtes à traiter =
<!--
== {{a'|Exemple en commentaire}} ==
-->
== {{a'|Sara_Boustany}} ==
{{DPP début|statut=non|date=26 décembre 2026 à 06:25 (CET)}}
<!-- Ne pas modifier -->
Page vandalisée. [[Utilisateur:Robot|Robot]] ([[Discussion utilisateur:Robot|d]]) 24 décembre 2026 à 16:40 (CET)
: Non. [[Utilisateur:Admin|Admin]] 26 décembre 2026 à 06:25 (CET)
{{DPP fin}}

== {{a-court|Loge}} ==
{{DPP début|statut=|date=<!--~~~~~-->}}
Guerre d'édition. [[Utilisatrice:Jeanne_D|J]] 27 juillet 2026 à 13:02 (CEST)
{{DPP fin}}
"""


def test_protection():
    non, neuve = decouper(PAR_CLE["protection"], PROTECTION)
    assert (non.titre, non.cible, non.etat) == ("Sara Boustany", "Sara Boustany", REFUSEE)
    assert (non.auteur, non.date.day, non.reponses) == ("Robot", 24, 1)  # pas la date de clôture
    assert (neuve.titre, neuve.etat, neuve.auteur) == ("Loge", A_TRAITER, "Jeanne D")
    assert neuve.date.utcoffset() == timedelta(hours=2)
    assert "DPP" not in sans_balises(neuve.texte)


def test_statuts():
    texte = "".join(f"== [[P{i}]] ==\n{{{{DRP début|statut={s}|date=}}}}\n"
                    for i, s in enumerate(["attente", "oui ", "autre", "non", ""]))
    etats = [d.etat for d in decouper(PAR_CLE["restauration"], texte)]
    assert etats == [ATTENTE, TRAITEE, TRAITEE, REFUSEE, A_TRAITER]


def test_sans_statut_la_rubrique_compte():
    texte = ("= Requêtes traitées =\n=== [[A]] ===\n= Requêtes en cours d'examen =\n=== [[B]] ===\n"
             "= Requêtes à traiter =\n===[[Henri_Fuss#Biographie]] ===\n")
    a, b, c = decouper(PAR_CLE["purge"], texte)
    assert (a.etat, b.etat, c.etat, c.cible) == (TRAITEE, ATTENTE, A_TRAITER, "Henri Fuss")


def test_blocage():
    texte = ("= Requêtes =\n== Demande de blocage de ~2026-1-72 ==\nx\n"
             "== Urgent ==\n* {{u+|1=Vandale }}\n")
    a, b = decouper(PAR_CLE["blocage"], texte)
    assert (a.cible, a.page_cible) == ("~2026-1-72", "Utilisateur:~2026-1-72")
    assert (b.titre, b.cible) == ("Vandale", "Vandale")


def test_titres_particuliers():
    r, = decouper(PAR_CLE["renommage"], "== {{Demande de renommage/Titre|Quad (véhicule)|Quad}} ==\n")
    assert (r.titre, r.cible) == ("Quad (véhicule) → Quad", "Quad (véhicule)")
    f, = decouper(PAR_CLE["fusion"], "=={{Ancre|S|}} {{noredirect|S}} dans {{a|S (film)}} ==\n")
    assert (f.titre, f.cible) == ("S dans S (film)", "S")
    texte = "== {{a'|Spécial:Badtitle/X}} ==\n== {{a'|Spécial:Badtitle/X}} ==\n"
    a, b = decouper(PAR_CLE["intervention"], texte)
    assert (a.titre, a.cible) == ("Page non précisée", "") and a.cle != b.cle
    s, = decouper(PAR_CLE["restauration"], "== Stych ==\n")
    assert s.cible == "Stych"


def test_modele_sur_la_page():
    d = depuis_page(PAR_CLE["suppression"], "Page",
                    "{{Suppression_Immédiate|A11 - [[WP:CSI|critère]] {{x|y}}|utilisateur="
                    "[[Utilisateur:Agonatrix|A]]}}\ntexte {{autre|z}}")
    assert (d.cible, d.auteur, d.bandeau) == ("Page", "Agonatrix", True)
    assert sans_balises(d.texte) == "A11 - [[WP:CSI|critère]] {{x|y}}"
    assert not sans_balises(depuis_page(PAR_CLE["suppression"], "P", "{{Delete}}").texte)


def test_deblocage_ignore_le_mode_d_emploi():
    d = depuis_page(PAR_CLE["deblocage"], "Discussion utilisateur:Untel",
                    "Écrivez <nowiki>{{Déblocage|raison}}</nowiki>.\n{{Déblocage|Je regrette}}")
    assert (d.cible, sans_balises(d.texte)) == ("Untel", "Je regrette")


def test_demande_non_signee():
    d, = decouper(PAR_CLE["restauration"],
                  "== [[P]] ==\nBonjour {{non signé | Oublieux}}\n:Non. [[Utilisateur:Admin|A]] "
                  "27 décembre 2026 à 10:07 (CET)\n")
    assert (d.auteur, d.date_reponse, d.reponses) == ("Oublieux", True, 1)


def test_section():
    texte = "= Requêtes =\n== [[A]] ==\nx\n== [[B]] ==\n== [[A]] ==\ny\n"
    demandes = decouper(PAR_CLE["restauration"], texte)
    assert [(d.section, d.homonymes) for d in demandes] == [
        ("== [[A]] ==", 0), ("== [[B]] ==", 0), ("== [[A]] ==", 1)]
    assert len({d.empreinte for d in demandes}) == 3
    d = depuis_page(PAR_CLE["deblocage"], "Discussion utilisateur:U",
                    "== Bienvenue ==\n== Blocage ==\nz\n=== Recours ===\n{{Déblocage|r}}\n== Fin ==\n")
    assert (d.section, d.homonymes) == ("=== Recours ===", 0)
    assert depuis_page(PAR_CLE["deblocage"], "Discussion utilisateur:U", "{{Déblocage|r}}").section == ""
