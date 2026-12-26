"""Client factice pour essayer Vigie sans connexion. Pages et comptes inventés."""

import difflib
import itertools
import re
from datetime import datetime, timedelta, timezone
from html import escape

from . import journal
from .api import ErreurApi, Limiteur
from .modele import MOIS

# page, compte, commentaire, ores, lift wing, balises, texte avant, texte après
SCENES = [
    ("Phare de Kerlouan", "~2026-90001-12", "", 0.86, 0.97, ["mobile edit"],
     "Le phare est mis en service en 1874.\nHaut de 41 mètres, il est bâti en granite.",
     "Le phare est mis en service en 1874 par mon tonton lol.\nHaut de 900 mètres, il est bâti en granite."),
    ("Bataille de Montclar", "Exemple-Durand", "/* Bilan */ correction", 0.41, 0.66,
     ["visualeditor"],
     "Les pertes sont estimées à 1 200 hommes<ref>{{Ouvrage|nom=Petit|titre=Montclar}}</ref>.",
     "Les pertes sont estimées à 12 000 hommes."),
    ("Cuisine des Alpes", "Exemple-Martin", "typo", 0.05, 0.08, ["wikieditor"],
     "Le fromage est affiné pendant trois mois dans une cave.",
     "Le fromage est affiné pendant trois mois dans une cave voûtée."),
    ("Rivière Aubrette", "~2026-90002-34", "Contenu remplacé", 0.79, 0.99, ["mw-replace"],
     "L'Aubrette est une rivière longue de 38 kilomètres.\n\n== Affluents ==\n* le Rieu ;\n* la Vernède.",
     "blablabla"),
    ("Union sportive de Valmont", "Exemple-Club", "Mise à jour de l'effectif", 0.24, 0.52, [],
     "Le club évolue en Régional 2 depuis 2019.",
     "Le club évolue en Régional 1 depuis 2026.\nLe meilleur club de la région, rejoignez-nous !"),
    ("Utilisateur:Exemple-Nouveau/Brouillon", "Exemple-Nouveau", "Mon premier article", 0.31, 0.44, [],
     "", "Mon groupe est le plus connu de la ville."),
    ("Modèle:Infobox Phare", "Exemple-Martin", "Paramètre hauteur", 0.08, 0.21, [],
     "| hauteur = {{{hauteur}}}", "| hauteur = {{{hauteur|}}}"),
    ("Catégorie:Phare en granite", "Exemple-Durand", "", 0.06, 0.12, [],
     "[[Catégorie:Phare]]", "[[Catégorie:Phare|Granite]]"),
    ("Jeanne Exemple", "Exemple-Relecteur", "Mise en forme", 0.04, 0.05, ["wikieditor"],
     "Jeanne Exemple est une botaniste française.",
     "'''Jeanne Exemple''' est une [[Botanique|botaniste]] française."),
]
# Ce que le premier compte laisse en place ailleurs : page, ores, lift wing, avant, après
RESTES = {
    800: ("Phare des Embruns", 0.91, 0.98, "Le phare domine la baie.", "Le phare domine la baie. PROUT"),
    810: ("Port de Kerlouan", 0.72, 0.90, "Le port abrite 40 bateaux.", "Le port abrite 4 000 sous-marins."),
    820: ("Marée noire de 1978", 0.12, 0.18, "Le pétrole a atteint la cote.",
          "Le pétrole a atteint la côte."),
    830: ("Tonton de Kerlouan", 0.88, 0.95, "", "Mon tonton est le roi du phare."),
}
ESPACES = {"Utilisateur": 2, "Modèle": 10, "Catégorie": 14}
CONFIANCE = {"Exemple-Relecteur"}
OPERATEUR = "Démonstration"


def _iso(d):
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def _marquer(a, b, balise):
    mots_a, mots_b = re.findall(r"\s+|\S+", a), re.findall(r"\s+|\S+", b)
    comparaison = difflib.SequenceMatcher(None, mots_a, mots_b, autojunk=False)
    sortie = []
    for op, i, j, _, _ in comparaison.get_opcodes():
        texte = escape("".join(mots_a[i:j]))
        sortie.append(texte if op == "equal" or not texte else f"<{balise}>{texte}</{balise}>")
    return "".join(sortie)


def _rendre(wikicode):
    """Rendu sommaire des textes de la démonstration."""
    html = escape(wikicode, quote=False)
    html = re.sub(r"(?s)&lt;ref&gt;.*?&lt;/ref&gt;", "<sup>[1]</sup>", html)
    html = re.sub(r"\[\[(?:[^]|]*\|)?([^]|]*)\]\]", r'<a href="/wiki/">\1</a>', html)
    html = re.sub(r"'''(.+?)'''", r"<b>\1</b>", html)
    html = re.sub(r"(?m)^== (.+) ==$", r"<h2>\1</h2>", html)
    html = re.sub(r"(?m)^\* (.+)$", r"<ul><li>\1</li></ul>", html)
    return "".join(x if x.startswith("<h2") or x.startswith("<ul") else f"<p>{x}</p>"
                   for x in html.split("\n") if x)


def _table(avant, apres):
    repere = '<td colspan="2" class="diff-lineno">Ligne 1 :</td>'
    rangs = [f"<tr>{repere}{repere}</tr>"]
    for a, b in itertools.zip_longest(avant.split("\n"), apres.split("\n")):
        genre = "diff-context" if a == b else "diff-changed"
        cotes = []
        for texte, autre, cote, balise in ((a, b, "deleted", "del"), (b, a, "added", "ins")):
            if texte is None:
                cotes.append(f'<td class="diff-empty diff-side-{cote}"></td>')
            else:
                corps = _marquer(texte, autre or "", balise)
                cotes.append(f'<td class="{genre} diff-side-{cote}"><div>{corps}</div></td>')
        rangs.append("<tr>" + "".join(cotes) + "</tr>")
    return "".join(rangs)


class ClientDemo:
    identifie = connecte = True
    expiree = par_navigateur = False
    utilisateur = OPERATEUR
    delai_notification = timedelta(seconds=45)

    def __init__(self):
        self.limiteur = Limiteur(120)
        self.lignes = []
        self._debut = datetime.now(timezone.utc)
        for i in range(len(SCENES)):
            self._publier(i, self._debut - timedelta(seconds=40 * (len(SCENES) - i)))

    def identifier(self, _utilisateur):
        pass

    def _publier(self, i, date):
        page, compte, commentaire, ores, _, balises, avant, apres = SCENES[i % len(SCENES)]
        n = 1000 + 10 * i
        tour = i // len(SCENES)
        self.lignes.append({
            "rcid": n, "revid": n, "old_revid": n - 1 if avant else 0,
            "ns": ESPACES.get(page.split(":")[0], 0), "type": "edit" if avant else "new",
            "title": page + (f" ({tour + 1})" if tour else ""), "user": compte,
            "temp": compte.startswith("~"), "timestamp": _iso(date), "comment": commentaire,
            "oldlen": len(avant.encode()), "newlen": len(apres.encode()), "tags": balises,
            "oresscores": {"damaging": {"true": ores, "false": 1 - ores}},
        })

    def _scene(self, revid):
        if int(revid) in RESTES:
            page, ores, lift, avant, apres = RESTES[int(revid)]
            return page, SCENES[0][1], "", ores, lift, [], avant, apres
        return SCENES[(int(revid) - 1000) // 10 % len(SCENES)]

    def ecrire(self, *_, **__):
        raise ErreurApi("La démonstration ne publie rien")

    def score_revocation(self, revid):
        return self._scene(revid)[4]

    def lire(self, fond=False, **p):
        self.limiteur.reserver(fond)
        journal.noter("Démonstration", journal.decrire(p), "discret", True)
        if p["action"] == "compare":
            scene = self._scene(p["torev"])
            return {"compare": {"body": _table(scene[6], scene[7])}}
        if p.get("rctag"):
            return {"query": {"recentchanges": [{"user": SCENES[i][1]} for i in (0, 0, 3)]}}
        if p.get("meta") == "notifications":
            return {"query": {"notifications": {"list": self._notifications()}}}
        if p.get("list") == "recentchanges":
            maintenant = datetime.now(timezone.utc)
            ecoulees = int((maintenant - self._debut).total_seconds() // 25)
            while len(self.lignes) < min(len(SCENES) + ecoulees, 60):
                self._publier(len(self.lignes), maintenant)
            lignes = [e for e in self.lignes if e["type"] in p["rctype"].split("|")]
            return {"query": {"recentchanges": lignes[::-1]}}
        if "oldid" in p:
            return {"parse": {"text": _rendre(self._scene(p["oldid"])[7])}}
        if p["action"] == "parse":
            texte = escape(p["text"]).replace("\n", "<br>").replace("{{subst:", "{{<i>subst</i>:")
            return {"parse": {"text": f"<p>{texte}</p>", "templates": []}}
        if p.get("ucshow"):
            return {"query": {"usercontribs": self._restes(p["ucuser"], p["ucshow"] == "new")}}
        if p.get("list") == "usercontribs":
            return {"query": {"usercontribs": self._contributions(p["ucuser"])}}
        if p.get("list") == "abuselog":
            return {"query": {"abuselog": self._filtres(p["afluser"])}}
        if p.get("list") == "users":
            return {"query": {"users": [self._compte(n) for n in p["ususers"].split("|")]}}
        if p.get("meta") == "userinfo":
            return {"query": {"userinfo": self._compte(OPERATEUR)}}
        if p.get("titles", "").startswith("Discussion utilisateur:"):
            return {"query": {"pages": [self._discussion(p["titles"])]}}
        if p.get("prop") == "info":  # aucun brouillon n'existe encore
            connue = any(e["title"] == p["titles"] for e in self.lignes)
            return {"query": {"pages": [{"title": p["titles"], "missing": not connue}]}}
        if "titles" in p:
            e = next(x for x in self.lignes + self._restes(SCENES[0][1], None)
                     if x["title"] == p["titles"])
            avant = _iso(self._debut - timedelta(days=3))
            if e["type"] == "new":
                return {"query": {"pages": [{"revisions": [
                    {"revid": e["revid"], "parentid": 0, "user": e["user"], "tags": [],
                     "timestamp": e["timestamp"], "comment": e["comment"], "size": e["newlen"]},
                ]}]}}
            return {"query": {"pages": [{"revisions": [
                {"revid": e["revid"], "parentid": e["old_revid"], "user": e["user"],
                 "timestamp": e["timestamp"], "comment": e["comment"], "size": e["newlen"],
                 "tags": e["tags"]},
                {"revid": e["old_revid"], "parentid": 1, "user": "Exemple-Relecteur",
                 "timestamp": avant, "comment": "Sources", "size": e["oldlen"], "tags": []},
                *(self._disputes(e) if e["title"] == SCENES[0][0] else ()),
            ]}]}}
        if p.get("rvprop") == "content":
            texte = self._scene(p["revids"])[7]
            return {"query": {"pages": [{"revisions": [{"slots": {"main": {"content": texte}}}]}]}}
        revids = {int(r) for r in str(p["revids"]).split("|")}
        return {"query": {"pages": [
            {"revisions": [{"revid": e["revid"], "tags": e["tags"], "oresscores": e["oresscores"]}]}
            for e in self.lignes if e["revid"] in revids
        ]}}

    def _disputes(self, e):
        """La page du premier scénario est vandalisée depuis plusieurs jours."""
        suite = [("Exemple-Relecteur", "Révocation", "mw-rollback"),
                 ("~2026-90003-56", "", "mw-reverted"),
                 ("~2026-90004-78", "lol", "mw-reverted"),
                 ("Exemple-Relecteur", "Annulation", "mw-undo"),
                 ("~2026-90005-90", "", "mw-reverted")]
        return [{"revid": e["old_revid"] - i, "parentid": e["old_revid"] - i - 1, "user": nom,
                 "timestamp": _iso(self._debut - timedelta(days=3, hours=2 * i)),
                 "comment": commentaire, "size": e["oldlen"] + 12 * (balise == "mw-reverted"),
                 "tags": [balise]} for i, (nom, commentaire, balise) in enumerate(suite, 1)]

    def _notifications(self):
        """Une notification arrive un peu après l'ouverture."""
        if datetime.now(timezone.utc) - self._debut < self.delai_notification:
            return []
        return [{"id": 7, "type": "edit-user-talk", "*": {
            "header": "<bdi>Exemple-Relecteur</bdi> a laissé un message sur <b>votre page de "
                      "discussion</b>.", "links": {"primary": {"url": ""}}}}]

    def _filtres(self, nom):
        if nom != SCENES[0][1]:
            return []
        return [{"id": 90 - i, "filter": filtre, "title": page, "result": effet,
                 "timestamp": _iso(self._debut - timedelta(minutes=minutes))}
                for i, (filtre, page, effet, minutes) in enumerate((
                    ("Insultes fréquentes", "Phare de Kerlouan", "disallow", 7),
                    ("Insultes fréquentes", "Phare de Kerlouan", "warn", 8),
                    ("Suppression de contenu", "Pointe de Kerlouan", "tag", 9),
                    ("Répétition de caractères", "Pointe de Kerlouan", "disallow", 11)))]

    def _restes(self, nom, creees):
        """`creees` : seulement les pages créées, seulement les autres, ou None pour tout."""
        lignes = [{**e, "parentid": e["old_revid"], "size": e["newlen"], "top": True,
                   "sizediff": e["newlen"] - e["oldlen"]}
                  for e in reversed(self.lignes) if e["user"] == nom]
        for i, (revid, (page, ores, _, avant, apres)) in enumerate(RESTES.items()):
            if nom == SCENES[0][1]:
                lignes.append({
                    "revid": revid, "old_revid": revid - 1 if avant else 0, "title": page, "ns": 0,
                    "parentid": revid - 1 if avant else 0, "user": nom, "comment": "", "tags": [],
                    "timestamp": _iso(self._debut - timedelta(minutes=9 + 3 * i)), "top": True,
                    "type": "edit" if avant else "new", "oldlen": len(avant), "newlen": len(apres),
                    "size": len(apres), "sizediff": len(apres) - len(avant),
                    "oresscores": {"damaging": {"true": ores, "false": 1 - ores}}})
        return [e for e in lignes if creees is None or creees == (not e["parentid"])]

    def _contributions(self, nom):
        if nom == OPERATEUR:
            return [{"revid": 950 - i, "parentid": 940 - i, "title": page, "user": nom, "size": 1,
                     "timestamp": _iso(self._debut - timedelta(hours=3 + 20 * i)),
                     "comment": f"Révocation des modifications de {compte}",
                     "tags": ["mw-rollback"], "top": i == 0}
                    for i, (page, compte) in enumerate((("Pointe de Kerlouan", "~2026-90006-11"),
                                                        ("Gare de Montclar", "~2026-90007-22")))]
        lignes = [{**e, "parentid": e["old_revid"], "size": e["newlen"],
                   "sizediff": e["newlen"] - e["oldlen"]}
                  for e in reversed(self.lignes) if e["user"] == nom]
        if nom == SCENES[0][1]:  # une modification plus ancienne, déjà annulée
            lignes.append({**lignes[-1], "revid": 901, "parentid": 900, "comment": "coucou",
                           "timestamp": _iso(self._debut - timedelta(minutes=8)),
                           "tags": ["mw-reverted"]})
        return lignes

    def _discussion(self, titre):
        """Le compte du premier scénario a déjà reçu un avertissement hier."""
        if titre.split(":", 1)[1] != SCENES[0][1]:
            return {"missing": True}
        d = self._debut - timedelta(days=1)
        texte = (f"== Votre modification a été annulée ==\nBonjour<!-- avertissement-niveau-1 --> "
                 f"Exemple-Relecteur {d.day} {MOIS[d.month - 1]} {d.year} à {d:%H:%M} (CET)")
        return {"revisions": [{"slots": {"main": {"content": texte}}}]}

    def _compte(self, nom):
        if nom.startswith("~"):
            return {"name": nom, "editcount": 2, "groups": ["*", "temp"],
                    "registration": _iso(self._debut - timedelta(minutes=9))}
        groupes = ["*", "user", "autoconfirmed"]
        droits = ["read", "edit"]
        if nom in CONFIANCE:
            groupes.append("autopatrolled")
        if nom == OPERATEUR:
            groupes.append("sysop")
            droits += ["rollback", "delete", "block", "move", "suppressredirect", "patrol", "protect"]
        editions = 4200 if nom in CONFIANCE else 3 if nom == "Exemple-Nouveau" else 37
        return {"name": nom, "editcount": editions, "groups": groupes,
                "rights": droits, "registration": "2024-03-02T10:00:00Z"}
