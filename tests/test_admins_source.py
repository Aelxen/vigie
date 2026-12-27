from vigie.admins.demandes import A_TRAITER, PAR_CLE, TRAITEE, decouper
from vigie.admins.source import _constater_renommages, charger, contexte, nettoyer

PAGES = {
    "Wikipédia:Demande de suppression immédiate":
        "= Requêtes =\n== {{a'|Partie}} ==\nx\n== {{a'|Restée}} ==\ny\n",
    "Wikipédia:Vandalisme en cours":
        "== Demande de blocage de Avant ==\n[[Utilisateur:A|A]] 26 décembre 2026 à 12:00 (CET)\n"
        "== Demande de blocage de Après ==\n[[Utilisateur:A|A]] 26 décembre 2026 à 12:00 (CET)\n"
        "== Demande de blocage de Partiel ==\n[[Utilisateur:A|A]] 26 décembre 2026 à 12:00 (CET)\n",
}


def contenu(titre, texte, ns=4):
    return {"title": titre, "ns": ns, "revisions": [{"slots": {"main": {"content": texte}}}]}


class FauxClient:
    def __init__(self):
        self.appels = []

    def lire(self, fond=False, **p):
        self.appels.append(p)
        if p["action"] == "parse":
            return {"parse": {"text": f"<p>{p['text']}</p>", "sections": [{"anchor": "Ancre"}]}}
        if p.get("generator"):
            if "déblocage" in p["gcmtitle"]:
                return {}  # catégorie vide : l'API ne renvoie pas « query »
            return {"query": {
                "pages": [contenu("Restée", "{{SI|motif}}", 0), contenu("Autre", "{{SI|motif}}", 0),
                          contenu("Modèle:SI", "", 10)],
                "categorymembers": [{"title": "Autre", "timestamp": "2026-12-26T10:00:00Z"}]}}
        if p.get("list") == "users":
            bloc = {"blockid": 1, "blockedby": "Admin", "blockexpiry": "infinite"}
            return {"query": {"users": [
                {"name": "Avant", **bloc, "blockedtimestamp": "2026-12-01T00:00:00Z"},
                {"name": "Après", **bloc, "blockedtimestamp": "2026-12-26T11:30:00Z"},
                {"name": "Partiel", **bloc, "blockpartial": True,
                 "blockedtimestamp": "2026-12-26T11:30:00Z"}]}}
        if p.get("prop") == "info":
            return {"query": {"pages": [{"title": "Partie", "missing": True}, {"title": "Restée"},
                                        {"title": "Autre"}]}}
        if p.get("list") == "logevents":
            version = {"timestamp": "2026-12-26T10:00:00Z", "user": "A", "revid": 5}
            return {"query": {"pages": [{"title": "Partie", "revisions": [version]}], "logevents": [
                {"type": "delete", "action": "delete", "timestamp": "2026-12-26T10:00:00Z"},
                {"type": "patrol", "action": "patrol", "timestamp": "2026-12-26T10:00:00Z"}]}}
        return {"query": {"pages": [contenu(t, x) for t, x in PAGES.items()]}}


def test_charger():
    demandes, absentes = charger(FauxClient())
    etats = {d.titre: d.etat for d in demandes}
    assert etats == {"Partie": TRAITEE, "Restée": A_TRAITER, "Autre": A_TRAITER,
                     "Avant": A_TRAITER, "Après": TRAITEE, "Partiel": A_TRAITER}
    par_titre = {d.titre: d for d in demandes}
    assert par_titre["Restée"].bandeau and not par_titre["Restée"].sur_place
    assert par_titre["Autre"].sur_place and par_titre["Autre"].date
    assert "Protection de page" in absentes


def test_contexte():
    client = FauxClient()
    demandes, _ = charger(client)
    c = contexte(client, demandes[0])
    assert c.ancre == "Ancre" and "x" in c.html
    demandes[0].homonymes = 1
    assert contexte(client, demandes[0]).ancre == "Ancre_2"
    assert c.modifications[0][1:] == ("A", "", 5)
    assert [x[1:] for x in c.journal] == [("Suppression", "compte masqué", "")]


def test_nettoyer():
    html = nettoyer('<h2 id="a">T</h2><mw:x data="1"/><p style="color:red">'
                    '<img src="//x"><a href="/wiki/A">A</a><a href="//b.org">B</a></p>')
    assert html == '<p><a href="https://fr.wikipedia.org/wiki/A">A</a><a href="https://b.org">B</a></p>'


def test_renommages_qui_demandent_un_admin():
    cas = {"libre": True, "verrouille": False, "pris": False, "retour": True, "Ancienne": False,
           "ailleurs": False}
    demandes = decouper(PAR_CLE["renommage"], "".join(
        f"== {{{{Demande de renommage/Titre|page|{t}}}}} ==\n" for t in cas)
        + "== {{Demande de renommage/Titre|bloquée|libre}} ==\n")
    assert demandes[0].nouveau == "libre"

    def redirection(titre, cible, parent):
        return {"title": titre, "revisions": [{"parentid": parent, "slots": {"main": {
            "content": f"#REDIRECTION [[{cible}]]"}}}]}

    class Client:
        def lire(self, **p):
            assert "Pris" not in p["titles"]  # seules les redirections sont lues
            return {"query": {"pages": [redirection("Retour", "page", 0),
                                        redirection("Ancienne", "Page", 4),
                                        redirection("Ailleurs", "Autre", 0)]}}

    pages = {"page": {"title": "Page"}, "libre": {"title": "Libre", "missing": True},
             "verrouille": {"title": "Verrouille", "missing": True,
                            "protection": [{"type": "create", "level": "sysop"}]},
             "pris": {"title": "Pris"},
             "bloquée": {"title": "Bloquée", "protection": [{"type": "move", "level": "sysop"}]},
             **{t: {"title": t.capitalize(), "redirect": True} for t in ("retour", "Ancienne", "ailleurs")}}
    _constater_renommages(Client(), demandes, pages)
    assert [d.sans_admin for d in demandes] == [*cas.values(), False]
    assert "titre voulu est déjà pris" in demandes[2].faits[0][0]
