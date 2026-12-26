"""Requêtes métier : chaque fonction correspond à une question de l'interface."""

import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from html import unescape

from .api import ErreurApi
from .diff import analyser, page_creee
from .modele import (
    AUTEUR_MASQUE, Auteur, Avertissements, Declenchement, Instabilite, Modification, Serie,
    lire_date, lire_ores,
)
from .rendu import simplifier

PROPS_RC = "title|ids|sizes|flags|user|userid|comment|timestamp|tags|oresscores"
PAGES_MAX = 5
WIKI = "https://fr.wikipedia.org"
JOURS_FILTRES = 90


@dataclass(frozen=True)
class Dossier:
    """Tout ce que l'écran montre d'une modification."""

    versions: list
    serie: Serie | None
    lignes: list
    avertissements: Avertissements
    instabilite: Instabilite | None = None
    seule: bool = False  # le diff montre une modification, et non toute la série


def modifications_recentes(client, depuis=None):
    """Modifications depuis `depuis`, ou les 200 dernières, et suppressions (page, date)."""
    parametres = dict(
        action="query", list="recentchanges", rctype="edit|new|log", rcprop=PROPS_RC + "|loginfo",
        rclimit="200",
    )
    if depuis:
        # Recouvrement : une ligne peut être publiée avec quelques secondes de retard.
        parametres["rcend"] = (depuis - timedelta(seconds=15)).strftime("%Y-%m-%dT%H:%M:%SZ")
    entrees = []
    for _ in range(PAGES_MAX if depuis else 1):
        reponse = client.lire(fond=True, **parametres)
        entrees += reponse["query"]["recentchanges"]
        if "continue" not in reponse:
            break
        parametres |= reponse["continue"]
    # Une ligne dont la version est masquée n'a rien à montrer.
    modifications = [Modification.depuis_api(e) for e in entrees
                     if e.get("type") != "log" and e.get("revid")]
    suppressions = [(e["title"], lire_date(e["timestamp"])) for e in entrees
                    if e.get("logtype") == "delete" and e.get("logaction") == "delete"
                    and e.get("title")]
    return modifications, suppressions


def creations_recentes(client):
    """Couples (page, compte) des dernières pages créées, de la plus ancienne à la plus récente."""
    reponse = client.lire(
        fond=True, action="query", list="recentchanges", rctype="new", rcprop="title|user",
        rclimit="500",
    )
    return [(e["title"], e["user"]) for e in reversed(reponse["query"]["recentchanges"])
            if e.get("title") and e.get("user")]


def auteurs(client, noms):
    reponse = client.lire(
        fond=True, action="query", list="users", ususers="|".join(noms),
        usprop="groups|editcount|registration|blockinfo",
    )
    return [
        Auteur.depuis_api(u)
        for u in reponse["query"]["users"]
        if not u.get("missing") and not u.get("invalid")
    ]


def compte_connecte(client):
    """Compte de la session, avec les droits que le mot de passe de robot accorde."""
    reponse = client.lire(action="query", meta="userinfo", uiprop="groups|rights|editcount")
    return Auteur.depuis_api(reponse["query"]["userinfo"])


def compte_operateur(client, nom):
    """Compte de l'opérateur avec ses droits publics, ou None s'il n'existe pas."""
    reponse = client.lire(
        action="query", list="users", ususers=nom, usprop="groups|rights|editcount"
    )
    u = reponse["query"]["users"][0]
    return None if u.get("missing") or u.get("invalid") else Auteur.depuis_api(u)


def relire(client, revids):
    """Balises et scores à jour. Renvoie (versions, revids disparus)."""
    reponse = client.lire(
        fond=True, action="query", prop="revisions", rvprop="ids|tags|oresscores|size",
        revids="|".join(map(str, revids)),
    )
    q = reponse.get("query", {})
    versions = [
        {"revid": v["revid"], "tags": v.get("tags", ()), "ores": lire_ores(v),
         "taille": v.get("size")}
        for page in q.get("pages", [])
        for v in page.get("revisions", [])
    ]
    if "continue" in reponse:  # réponse partielle : on ne peut rien conclure des absentes
        return versions, []
    # L'API ne range pas les versions supprimées dans « badrevids » pour qui peut les
    # consulter, comme un administrateur : seule leur absence les trahit.
    return versions, sorted(set(revids) - {v["revid"] for v in versions})


def historique(client, titre, fond=False):
    """Versions récentes de la page, de la plus récente à la plus ancienne."""
    return _page(client, titre, fond).get("revisions", [])


def _page(client, titre, fond):
    """Versions récentes et protections, en une seule requête."""
    return client.lire(
        fond=fond, action="query", prop="revisions|info", titles=titre, rvlimit="30",
        rvprop="ids|user|timestamp|size|comment|tags", inprop="protection",
    )["query"]["pages"][0]


def contenu(client, titre, fond=False):
    """Wikicode actuel d'une page, vide si elle n'existe pas."""
    reponse = client.lire(
        fond=fond, action="query", prop="revisions", titles=titre, rvprop="content",
        rvslots="main",
    )
    versions = reponse["query"]["pages"][0].get("revisions")
    return versions[0]["slots"]["main"].get("content", "") if versions else ""


def existe(client, titre):
    page = client.lire(action="query", prop="info", titles=titre)["query"]["pages"][0]
    if page.get("invalid"):
        raise ErreurApi(f"Le titre «\u00a0{titre}\u00a0» n'est pas valable")
    return not page.get("missing")


def protections(client, titre):
    """Protections propres à la page : {type: (niveau, fin)}, « infinity » sans fin."""
    page = client.lire(action="query", prop="info", inprop="protection",
                       titles=titre)["query"]["pages"][0]
    # Une protection venue d'une autre page (« source ») ne se règle pas ici.
    propres = [p for p in page.get("protection", ()) if "source" not in p]
    if any(p.get("cascade") for p in propres):
        raise ErreurApi("Protection en cascade : règle-la sur frwiki")
    return {p["type"]: (p["level"], p["expiry"]) for p in propres}


def contributions(client, nom, temporaire=False):
    """Dernières modifications du compte, tous espaces compris, de la plus récente."""
    reponse = client.lire(
        fond=True, action="query", list="usercontribs", ucuser=nom, uclimit="20",
        ucprop="ids|title|timestamp|comment|size|sizediff|flags|tags|oresscores",
    )
    return [Modification.depuis_contribution(c, temporaire)
            for c in reponse["query"]["usercontribs"] if c.get("revid")]


RESTES_LUS = 50


@dataclass(frozen=True)
class Restes:
    """Ce qu'un compte laisse derrière lui."""

    modifications: list  # toujours la dernière version de leur page
    creations: list  # pages qu'il a créées, à examiner une par une
    partiel: bool  # il en reste de plus anciennes, non lues


def restes(client, nom, temporaire=False):
    """Modifications du compte encore en place et pages créées, de la plus récente."""
    def lire(genre):
        reponse = client.lire(
            action="query", list="usercontribs", ucuser=nom, uclimit=str(RESTES_LUS), ucshow=genre,
            ucprop="ids|title|timestamp|comment|size|sizediff|flags|tags|oresscores",
        )
        return [Modification.depuis_contribution(c, temporaire)
                for c in reponse["query"]["usercontribs"] if c.get("revid")], "continue" in reponse

    (sommets, suite), (creations, autres) = lire("top"), lire("new")
    creees = {m.page for m in creations}
    # Une page qu'il a créée n'a aucune version saine à laquelle revenir.
    return Restes([m for m in sommets if m.page not in creees and not m.creation], creations,
                  suite or autres)


def filtres(client, nom):
    """Filtres anti-abus déclenchés par le compte, du plus récent au plus ancien."""
    limite = datetime.now(timezone.utc) - timedelta(days=JOURS_FILTRES)
    reponse = client.lire(
        fond=True, action="query", list="abuselog", afluser=nom, afllimit="50",
        aflend=limite.strftime("%Y-%m-%dT%H:%M:%SZ"), aflprop="ids|filter|title|result|timestamp",
    )
    # Les filtres de test de frwiki notent des modifications sans rien leur reprocher.
    return [Declenchement.depuis_api(e) for e in reponse["query"]["abuselog"]
            if not e.get("filter", "").startswith("Filtre de test")]


def retours(client, nom):
    """Dernières annulations et révocations faites par ce compte, de la plus récente.

    Un retour fait à la main n'en est pas : MediaWiki en voit dès qu'une page retrouve un
    état antérieur, même si le compte n'a fait que corriger sa propre modification.
    """
    reponse = client.lire(
        fond=True, action="query", list="usercontribs", ucuser=nom, uclimit="100",
        ucprop="ids|title|timestamp|comment|size|tags|flags",
    )
    lues = (Modification.depuis_contribution(c, False)
            for c in reponse["query"]["usercontribs"] if c.get("revid"))
    return [m for m in lues if m.est_revocation]


def comptes_annules(client):
    """Comptes dont des modifications des dernières 24 heures ont été annulées : {nom: nombre}."""
    limite = datetime.now(timezone.utc) - timedelta(days=1)
    reponse = client.lire(
        fond=True, action="query", list="recentchanges", rctag="mw-reverted", rcprop="user",
        rctype="edit|new", rclimit="500", rcend=limite.strftime("%Y-%m-%dT%H:%M:%SZ"),
    )
    return Counter(e["user"] for e in reponse["query"]["recentchanges"] if "user" in e)


@dataclass(frozen=True)
class Notification:
    numero: int
    texte: str
    adresse: str  # vide si le lien ne mène pas à frwiki
    message: bool  # message sur la page de discussion

    @classmethod
    def depuis_api(cls, e):
        modele = e.get("*") or {}
        texte = unescape(re.sub(r"<[^>]+>", "", modele.get("header", "")))
        texte = " ".join(re.sub("[\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", texte).split())
        lien = (modele.get("links") or {}).get("primary") or {}
        adresse = lien.get("url") or ""
        return cls(int(e["id"]), texte or "Nouvelle notification.",
                   adresse if adresse.startswith(WIKI + "/") else "",
                   e.get("type") == "edit-user-talk")


def notifications(client):
    """Notifications non lues, de la plus récente à la plus ancienne."""
    reponse = client.lire(
        fond=True, action="query", meta="notifications", notprop="list", notfilter="!read",
        notformat="model", notlimit="20", uselang="fr",
    )
    # Le regroupement fait par frwiki ajoute parfois une entrée sans numéro.
    lues = [Notification.depuis_api(e) for e in reponse["query"]["notifications"].get("list", ())
            if str(e.get("id", "")).isdigit()]
    return sorted(lues, key=lambda n: -n.numero)


def message_recu(client):
    """Vrai si la page de discussion du compte connecté a un message non lu."""
    reponse = client.lire(fond=True, action="query", meta="userinfo", uiprop="hasmsg")
    return bool(reponse["query"]["userinfo"].get("messages"))


@dataclass(frozen=True)
class Apercu:
    html: str
    manquants: tuple  # modèles qui n'existent pas


def apercu(client, wikicode, titre):
    """Rendu d'un message tel que frwiki le publierait. Rien n'est enregistré."""
    p = client.lire(
        action="parse", text=wikicode, title=titre, contentmodel="wikitext", pst="1",
        prop="text|templates", disablelimitreport="1", disableeditsection="1",
    )["parse"]
    html = p["text"]
    # Un modèle absent reste tel quel s'il est substitué, sinon il figure dans la liste.
    manquants = [nom.strip() for nom in re.findall(r"\{\{subst:([^|{}<]+)", html)]
    manquants += [t["title"].split(":", 1)[-1] for t in p.get("templates", ())
                  if not t.get("exists")]
    html = re.sub(r"(?s)<style.*?</style>|<(?:link|img)\b[^>]*>", "", html)
    return Apercu(html, tuple(dict.fromkeys(manquants)))


def rendu(client, revid, fond=False):
    """Page telle que la version `revid` l'affiche, simplifiée. Rien n'est enregistré."""
    p = client.lire(fond, action="parse", oldid=revid, prop="text", disablelimitreport="1",
                    disableeditsection="1", disabletoc="1")["parse"]
    return simplifier(p["text"])


def avertissements(client, nom, fond=False):
    """Messages préformatés récents sur la page de discussion du compte."""
    return Avertissements.lire(contenu(client, f"Discussion utilisateur:{nom}", fond))


def diff(client, avant, apres, fond=False):
    """Lignes du diff entre deux versions ; `avant` vaut 0 pour une création."""
    if avant:
        reponse = client.lire(
            fond=fond, action="compare", fromrev=avant, torev=apres, prop="diff"
        )
        return analyser(reponse["compare"].get("body", ""))
    reponse = client.lire(
        fond=fond, action="query", prop="revisions", revids=apres, rvprop="content",
        rvslots="main",
    )
    pages = reponse["query"].get("pages")
    versions = pages[0].get("revisions") if pages else None
    if not versions:
        raise ErreurApi("Cette version n'existe plus")
    return page_creee(versions[0]["slots"]["main"].get("content", ""))


def dossier(client, m, fond=False, reunir=True):
    """Historique, série, diff et avertissements déjà reçus.

    `reunir` : le diff montre toute la série du compte, et non la seule modification `m`.
    """
    page = _page(client, m.page, fond)
    versions = page.get("revisions", [])
    serie = Serie.depuis_historique(versions, m.revid)
    if serie and reunir:
        lignes = diff(client, serie.base, serie.derniere, fond)
    else:  # version plus ancienne que l'historique lu, ou page renommée
        lignes = diff(client, m.parent, m.revid, fond)
    recus = Avertissements()
    if client.connecte and m.auteur != AUTEUR_MASQUE:
        recus = avertissements(client, m.auteur, fond)
    # Les pages de discussion et du projet, dont le bac à sable, suivent d'autres usages.
    concernee = m.espace % 2 == 0 and m.espace != 4
    instabilite = Instabilite.lire(versions, page.get("protection", ())) if concernee else None
    return Dossier(versions, serie, lignes, recus, instabilite, not reunir)
