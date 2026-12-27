"""Lecture des demandes sur frwiki, et vérification de ce qu'elles sont devenues."""

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from ..api import ErreurApi
from .demandes import (
    CATEGORIE_SI, COMPTE, GENRES, PAR_CLE, TRAITEE, decouper, depuis_page,
    numeroter, sans_balises,
)

PAR_REQUETE = 50  # titres ou comptes par requête, permis à tous les comptes
NIVEAUX = {"autoconfirmed": "semi-protection", "editextendedsemiprotected": "semi-protection étendue",
           "sysop": "protection totale"}
JOURNAUX = {
    ("delete", "delete"): "Suppression", ("delete", "restore"): "Restauration",
    ("delete", "revision"): "Masquage de versions", ("delete", "delete_redir"): "Suppression",
    ("protect", "protect"): "Protection", ("protect", "modify"): "Protection changée",
    ("protect", "unprotect"): "Fin de protection", ("move", "move"): "Renommage",
    ("block", "block"): "Blocage", ("block", "reblock"): "Blocage changé",
    ("block", "unblock"): "Déblocage",
}


@dataclass
class Contexte:
    """Ce que le détail montre à côté de la demande."""

    html: str = ""
    ancre: str = ""
    modifications: list = field(default_factory=list)  # (date, auteur ou page, résumé, version)
    journal: list = field(default_factory=list)  # (date, action, auteur, motif)


def date_api(texte):
    return datetime.fromisoformat(texte.replace("Z", "+00:00"))


def en_date(date):
    """Date courte, à l'heure de l'ordinateur."""
    return f"{date.astimezone():%d/%m/%Y à %H:%M}"


def echeance(texte):
    if not texte or texte in ("infinity", "infinite"):
        return "sans limite de durée"
    return f"jusqu'au {en_date(date_api(texte))}"


def _tranches(valeurs):
    valeurs = sorted(set(valeurs))
    return [valeurs[i:i + PAR_REQUETE] for i in range(0, len(valeurs), PAR_REQUETE)]


def _contenu(page):
    versions = page.get("revisions")
    return versions[0].get("slots", {}).get("main", {}).get("content", "") if versions else ""


def _pages_de_demandes(client):
    genres = {g.page: g for g in GENRES if not g.page.startswith("Catégorie:")}
    r = client.lire(fond=True, action="query", prop="revisions", rvprop="content",
                    rvslots="main", titles="|".join(genres))
    demandes, absentes = [], []
    lues = {p["title"]: p for p in r["query"]["pages"]}
    for titre, genre in genres.items():
        page = lues.get(titre, {})
        if page.get("revisions"):
            demandes += decouper(genre, _contenu(page))
        else:
            absentes.append(genre.nom)
    return demandes, absentes


def _categorie(client, categorie, genre):
    # Le contenu donne le motif, la liste donne la date de pose du modèle.
    r = client.lire(
        fond=True, action="query", generator="categorymembers", gcmtitle=categorie,
        gcmtype="page|file", gcmlimit=PAR_REQUETE, prop="revisions", rvprop="content",
        rvslots="main", list="categorymembers", cmtitle=categorie, cmtype="page|file",
        cmprop="title|timestamp", cmlimit=PAR_REQUETE).get("query", {})
    dates = {m["title"]: date_api(m["timestamp"]) for m in r.get("categorymembers", [])}
    return [depuis_page(genre, p["title"], _contenu(p), dates.get(p["title"]))
            for p in r.get("pages", []) if p["ns"] not in (10, 12)]  # modèles et leur aide


def _reunir(demandes, bandeaux):
    """Ajoute les pages à bandeau, sans doubler celles qui sont déjà demandées."""
    connues = {d.cible: d for d in demandes if d.genre.cle == "suppression"}
    for b in bandeaux:
        if b.cible in connues:
            connues[b.cible].bandeau = True
        else:
            demandes.append(b)


def _etats_des_pages(client, titres):
    etats = {}
    for tranche in _tranches(titres):
        r = client.lire(fond=True, action="query", prop="info", inprop="protection",
                        titles="|".join(tranche))["query"]
        pages = {p["title"]: p for p in r.get("pages", [])}
        noms = {n["from"]: n["to"] for n in r.get("normalized", [])}
        for titre in tranche:
            page = pages.get(noms.get(titre, titre))
            if page and not page.get("invalid"):
                etats[titre] = page
    return etats


def _etats_des_comptes(client, comptes):
    etats = {}
    for tranche in _tranches(comptes):
        r = client.lire(fond=True, action="query", list="users", usprop="blockinfo",
                        ususers="|".join(tranche))["query"]
        etats.update((u["name"], u) for u in r.get("users", []))
    return etats


def _constater_page(d, page):
    absente = bool(page.get("missing"))
    if d.genre.cle == "suppression":
        if absente:
            d.etat = TRAITEE
            d.faits.append(("La page n'existe pas ou plus.", "faible"))
        elif d.bandeau:
            d.faits.append(("Le bandeau de suppression immédiate est sur la page.", "info"))
        return
    if d.genre.cle == "restauration":
        if not absente:
            d.faits.append(("Une page existe actuellement sous ce titre.", "info"))
        return
    if absente:
        d.faits.append(("La page n'existe pas ou plus.", "moyen"))
    if d.genre.cle not in ("protection", "intervention"):
        return
    for regle in page.get("protection", []):
        if regle["type"] in ("edit", "create") and "source" not in regle:
            quoi = "Création bloquée" if regle["type"] == "create" else "Page déjà protégée"
            niveau = NIVEAUX.get(regle["level"], regle["level"])
            d.faits.append((f"{quoi} : {niveau}, {echeance(regle.get('expiry'))}.", "info"))


_REDIRECTION = re.compile(r"\s*#REDIRECT(?:ION)?\s*:?\s*\[\[\s*:?([^\]|#]+)", re.I)


def _majuscule(titre):
    titre = " ".join(titre.replace("_", " ").split())
    return titre[:1].upper() + titre[1:]


def _redirections_neuves(client, titres):
    """Cible des redirections de `titres` qui n'ont qu'une version dans leur historique."""
    cibles = {}
    for tranche in _tranches(titres):
        r = client.lire(fond=True, action="query", prop="revisions", rvprop="ids|content",
                        rvslots="main", titles="|".join(tranche))["query"]
        for page in r.get("pages", []):
            m = _REDIRECTION.match(_contenu(page))
            if m and page["revisions"][0].get("parentid") == 0:
                cibles[page["title"]] = _majuscule(m[1])
    return cibles


def _constater_renommages(client, demandes, pages):
    """Distingue les renommages qui demandent un administrateur de ceux que chacun peut faire.

    Règle de Wikipédia:Demande de renommage : le titre voulu est libre, ou n'est qu'une
    redirection vers le titre actuel, sans autre version.
    """
    def verrou(page, action):
        return any(p["type"] == action and p["level"] == "sysop" and "source" not in p
                   for p in page.get("protection", []))

    demandes = [d for d in demandes if d.nouveau and d.cible in pages and d.nouveau in pages
                and not pages[d.cible].get("missing")]
    neuves = _redirections_neuves(client, [pages[d.nouveau]["title"] for d in demandes
                                           if pages[d.nouveau].get("redirect")])
    for d in demandes:
        ancienne, voulue = pages[d.cible], pages[d.nouveau]
        if verrou(ancienne, "move"):
            raison = "le renommage de la page est réservé aux administrateurs"
        elif voulue.get("missing"):
            raison = "la création du titre voulu est bloquée" if verrou(voulue, "create") else ""
        elif verrou(voulue, "edit") or verrou(voulue, "move"):
            raison = "le titre voulu est protégé"
        elif neuves.get(voulue["title"]) == _majuscule(ancienne["title"]):
            raison = ""
        elif voulue.get("redirect"):
            raison = "le titre voulu est une redirection qui mène ailleurs ou qui a déjà un historique"
        else:
            raison = "le titre voulu est déjà pris"
        d.sans_admin = not raison
        d.faits.append((f"Un administrateur est nécessaire : {raison}." if raison else
                        "Renommage possible sans administrateur.", "info" if raison else "faible"))


def _constater_compte(d, compte):
    if compte.get("missing") or compte.get("invalid"):
        return
    if "blockid" not in compte:
        if d.genre.cle == "deblocage":
            d.etat = TRAITEE
            d.faits.append(("Le compte n'est pas bloqué.", "faible"))
        return
    partiel = bool(compte.get("blockpartial"))
    d.faits.append((f"{'Blocage partiel' if partiel else 'Compte bloqué'} par "
                    f"{compte.get('blockedby', '?')}, {echeance(compte.get('blockexpiry'))}.",
                    "moyen" if partiel else "faible"))
    if d.genre.cle != "blocage" or partiel:
        return
    # Un blocage plus ancien que la demande n'y répond pas : elle peut viser son contournement.
    pose = compte.get("blockedtimestamp")
    if not d.date or not pose or date_api(pose) >= d.date - timedelta(hours=1):
        d.etat = TRAITEE


def charger(client):
    """Toutes les demandes, avec leur état vérifié, et les noms des pages illisibles."""
    demandes, absentes = _pages_de_demandes(client)
    for categorie, genre in ((CATEGORIE_SI, PAR_CLE["suppression"]),
                             (PAR_CLE["deblocage"].page, PAR_CLE["deblocage"])):
        _reunir(demandes, _categorie(client, categorie, genre))
    ouvertes = [d for d in demandes if d.cible and not d.close]
    pages = _etats_des_pages(client, [d.cible for d in ouvertes if d.genre.cible != COMPTE]
                             + [d.nouveau for d in ouvertes if d.nouveau])
    comptes = _etats_des_comptes(client, [d.cible for d in ouvertes if d.genre.cible == COMPTE])
    for d in ouvertes:
        if d.genre.cible == COMPTE:
            _constater_compte(d, comptes.get(d.cible[:1].upper() + d.cible[1:], {}))
        elif d.cible in pages:
            _constater_page(d, pages[d.cible])
    _constater_renommages(client, ouvertes, pages)
    numeroter(demandes)
    return demandes, absentes


def contexte(client, d):
    """Demande mise en forme, dernières modifications et journal de la cible."""
    c = Contexte()
    texte = sans_balises(d.texte)
    if texte or d.section:
        r = client.lire(action="parse", title=d.genre.page, contentmodel="wikitext",
                        text=f"{d.section}\n{texte}", prop="text|sections", disableeditsection="1",
                        disablelimitreport="1", disabletoc="1")["parse"]
        c.html = nettoyer(r["text"]) if texte else ""
        if d.section and r.get("sections"):
            # Wikipédia numérote les titres identiques d'une même page à partir du deuxième.
            c.ancre = r["sections"][0]["anchor"] + (f"_{d.homonymes + 1}" if d.homonymes else "")
    if d.cible:
        try:
            _historique(client, d, c)
        except ErreurApi as e:
            if e.code == "limite" or not e.code:
                raise
            # Un titre que Wikipédia refuse ne doit pas cacher la demande.
    return c


def _historique(client, d, c):
    compte = d.genre.cible == COMPTE
    parametres = {"action": "query", "list": "logevents", "letitle": d.page_cible,
                  "leprop": "type|user|timestamp|comment", "lelimit": "20"}
    if compte:
        parametres.update(list="logevents|usercontribs", ucuser=d.cible, uclimit="8",
                          ucprop="ids|title|timestamp|comment", letype="block")
    else:
        parametres.update(prop="revisions", titles=d.cible, rvlimit="8",
                          rvprop="ids|timestamp|user|comment")
    r = client.lire(**parametres)["query"]
    if compte:
        c.modifications = [(date_api(m["timestamp"]), m["title"], m.get("comment", ""), m["revid"])
                           for m in r.get("usercontribs", [])]
    else:
        versions = (r.get("pages") or [{}])[0].get("revisions", [])
        c.modifications = [(date_api(m["timestamp"]), m.get("user", "compte masqué"),
                            m.get("comment", ""), m["revid"]) for m in versions]
    for e in r.get("logevents", []):
        action = JOURNAUX.get((e.get("type"), e.get("action")))
        if action:
            c.journal.append((date_api(e["timestamp"]), action, e.get("user", "compte masqué"),
                              e.get("comment", "")))
    del c.journal[6:]


def nettoyer(html):
    """Ne garde que ce que Qt sait montrer : ni image, ni style, ni titre de section."""
    html = re.sub(r"<(style|script|h[1-6])\b.*?</\1>", "", html, flags=re.S)
    html = re.sub(r"</?(?:img|link|meta|mw:)[^>]*>", "", html)
    html = re.sub(r"""\s(?:style|class|bgcolor|color|width|height)=(?:"[^"]*"|'[^']*')""", "", html)
    # Un modèle laisse des paragraphes vides, que Qt montrerait comme de grands blancs.
    html = re.sub(r"<p>(?:\s|<br ?/?>|&#160;)*</p>", "", html)
    html = re.sub(r'href="//', 'href="https://', html)
    return re.sub(r'href="/(?!/)', 'href="https://fr.wikipedia.org/', html)
