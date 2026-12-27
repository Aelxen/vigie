"""Découpe des pages de demandes de frwiki en demandes distinctes. Aucun accès au réseau."""

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

A_TRAITER, ATTENTE, TRAITEE, REFUSEE = "a_traiter", "attente", "traitee", "refusee"
NOMS_ETATS = {A_TRAITER: "À traiter", ATTENTE: "En examen", TRAITEE: "Traitée",
              REFUSEE: "Refusée"}
CLOSES = (TRAITEE, REFUSEE)

PAGE, COMPTE = "page", "compte"


@dataclass(frozen=True)
class Genre:
    """Une page de demandes, ou une catégorie quand `page` commence par « Catégorie: »."""

    cle: str
    nom: str  # dans le filtre de gauche
    page: str
    icone: str
    teinte: str
    cible: str = PAGE
    niveaux: str = "2"  # niveaux de titre qui ouvrent une demande


GENRES = [
    Genre("suppression", "Suppression immédiate", "Wikipédia:Demande de suppression immédiate",
          "corbeille", "eleve"),
    Genre("blocage", "Vandalisme en cours", "Wikipédia:Vandalisme en cours", "bloquer", "orange",
          COMPTE),
    Genre("protection", "Protection de page", "Wikipédia:Demande de protection de page",
          "proteger", "info"),
    Genre("intervention", "Page protégée à modifier",
          "Wikipédia:Demande d'intervention sur une page protégée", "article", "turquoise"),
    Genre("requete", "Requêtes aux admins", "Wikipédia:Requête aux administrateurs", "marteau",
          "violet"),
    Genre("restauration", "Restauration de page", "Wikipédia:Demande de restauration de page",
          "restaurer", "direct"),
    Genre("renommage", "Renommage", "Wikipédia:Demande de renommage", "renommer", "info"),
    Genre("fusion", "Fusion d'historiques", "Wikipédia:Demande de fusion d'historiques", "fusion",
          "turquoise"),
    Genre("purge", "Purge d'historique", "Wikipédia:Demande de purge d'historique", "purge",
          "orange", niveaux="23"),
    Genre("deblocage", "Déblocage", "Catégorie:Demande de déblocage", "deblocage", "violet",
          COMPTE),
]
PAR_CLE = {g.cle: g for g in GENRES}
CATEGORIE_SI = "Catégorie:Wikipédia:Suppression immédiate demandée"

MOIS = {m: i for i, m in enumerate(
    "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split(),
    1)}
_DATE = re.compile(
    r"(\d{1,2})(?:er)? (" + "|".join(MOIS) + r") (\d{4}) à (\d{1,2}):(\d{2}) \((CES?T)\)")
_COMMENTAIRE = re.compile(r"<!--.*?-->", re.S)
_INERTE = re.compile(r"<!--.*?-->|<nowiki>.*?</nowiki>", re.S | re.I)
_TITRE = re.compile(r"^(={1,6})(.+?)\1[ \t]*$", re.M)
_DEBUT = re.compile(r"\{\{\s*[A-Z]{2,5} début\s*((?:\|[^{}]*)?)\}\}")
_FIN = re.compile(r"\{\{\s*[A-Z]{2,5} fin\s*\}\}")
_STATUT = re.compile(r"\|\s*(?:statut|traitée?)\s*=\s*([^|]*)")
_LIEN_COMPTE = re.compile(
    r"\[\[:?\s*(?:Discussion[ _])?(?:Utilisat(?:eur|rice)|User(?:[ _]talk)?|Spécial:Contributions"
    r"|Special:Contributions)(?:\s*:|/)\s*([^|\]/#]+)", re.I)
_NON_SIGNE = re.compile(r"\{\{\s*(?:non|sans) sign(?:é|ature)\s*\|\s*(?:1\s*=\s*)?([^|{}]+)[^{}]*\}\}", re.I)
_COMPTE_VISE = re.compile(r"\{\{\s*u[+-]?\s*\|\s*(?:1\s*=\s*)?([^|{}]+)", re.I)


@dataclass
class Demande:
    genre: Genre
    titre: str  # tel qu'il se lit, sans wikicode
    cible: str = ""  # page ou compte visé, vide si le titre n'en désigne aucun
    texte: str = ""  # wikicode de la section, titre compris
    etat: str = A_TRAITER
    auteur: str = ""
    date: datetime | None = None
    date_reponse: bool = False  # demande non datée : `date` est celle de la première réponse
    reponses: int = 0  # signatures après celle de la demande
    bandeau: bool = False  # la page porte le bandeau de suppression immédiate
    sur_place: bool = False  # faite par un modèle sur la page visée, sans page de demandes
    faits: list = field(default_factory=list)  # constats de Vigie : couples (texte, ton)
    nouveau: str = ""  # titre voulu, pour un renommage
    sans_admin: bool = False  # renommage que tout compte confirmé peut faire
    section: str = ""  # ligne de titre de la section où la demande se trouve
    homonymes: int = 0  # titres identiques plus haut dans la page
    rang: int = 0  # distingue deux demandes par ailleurs identiques

    @property
    def cle(self):
        """Reste la même d'une actualisation à l'autre, tant que la demande existe."""
        return self.genre.cle, self.titre, self.date, self.rang

    @property
    def empreinte(self):
        """`cle` sous une forme qui s'enregistre."""
        date = self.date.astimezone(timezone.utc).isoformat() if self.date else ""
        return "|".join((self.genre.cle, date, str(self.rang), self.titre))

    @property
    def page_cible(self):
        """Titre de la page à ouvrir pour la cible."""
        if self.cible and self.genre.cible == COMPTE:
            return f"Utilisateur:{self.cible}"
        return self.cible

    @property
    def close(self):
        return self.etat in CLOSES


def lire_date(m):
    """Heure de Paris d'une signature, ramenée au temps universel ; None si elle est fausse."""
    jour, mois, annee, heure, minute, fuseau = m.groups()
    try:
        return datetime(int(annee), MOIS[mois], int(jour), int(heure), int(minute),
                        tzinfo=timezone(timedelta(hours=2 if fuseau == "CEST" else 1)))
    except ValueError:
        return None


def _etat_statut(valeur):
    valeur = valeur.strip().lower()
    if not valeur:
        return A_TRAITER
    if valeur.startswith(("attente", "en attente", "encours", "en cours")):
        return ATTENTE
    if valeur.startswith(("non", "refus")):
        return REFUSEE
    return TRAITEE  # « oui », « autre » et les variantes propres à une page


def _etat_rubrique(titre):
    """État que donne le titre de niveau 1 sous lequel se trouve la demande."""
    titre = titre.lower()
    if "examen" in titre:
        return ATTENTE
    if "à traiter" in titre:
        return A_TRAITER
    if "traitées" in titre or "sans suite" in titre:
        return TRAITEE
    return REFUSEE if "refusées" in titre else A_TRAITER


def _propre(texte):
    """Texte lisible d'un titre : liens et modèles de lien remplacés par ce qu'ils montrent."""
    texte = re.sub(r"\{\{\s*Ancre\s*\|[^{}]*\}\}", "", texte, flags=re.I)
    texte = re.sub(r"\{\{\s*Demande de renommage/Titre\s*\|([^{}|]*)\|([^{}|]*)[^{}]*\}\}",
                   r"\1 → \2", texte)
    texte = re.sub(r"\{\{[^{}|]*\|\s*(?:1\s*=)?([^{}|]*)[^{}]*\}\}", r"\1", texte)
    texte = re.sub(r"\[\[:?([^\]|]*)\|([^\]]+)\]\]", r"\2", texte)
    texte = re.sub(r"\[\[:?([^\]]*)\]\]", r"\1", texte)
    texte = re.sub(r"<[^>]*>|'{2,}", "", texte)
    return " ".join(texte.replace("_", " ").split())


def _page_visee(titre):
    """Première page citée dans un titre de demande."""
    titre = re.sub(r"\{\{\s*Ancre\s*\|[^{}]*\}\}", "", titre, flags=re.I)
    m = (re.search(r"\{\{[^{}|]+\|\s*(?:1\s*=)?\s*([^{}|]+)", titre)
         or re.search(r"\[\[\s*([^\]|]+)", titre))
    if not m:
        return ""
    page = m[1].partition("#")[0].strip().lstrip(":")
    # Un formulaire de frwiki écrit ce titre invalide quand la page n'a pas été précisée.
    return "" if "Badtitle" in page else " ".join(page.replace("_", " ").split())


def _nouveau_titre(titre):
    m = re.search(r"\{\{\s*Demande de renommage/Titre\s*\|[^{}|]*\|([^{}|]*)", titre, re.I)
    return " ".join(m[1].replace("_", " ").split()).lstrip(":") if m else ""


def _signature(corps):
    """Auteur, date, vrai si cette date est celle d'une réponse, et nombre de réponses."""
    dates, oubli = list(_DATE.finditer(corps)), _NON_SIGNE.search(corps)
    if not dates:
        return (oubli[1].strip() if oubli else ""), None, False, 0
    if oubli and oubli.start() < dates[0].start():
        dedans = dates[0].start() < oubli.end()  # le modèle peut donner la date
        return oubli[1].strip(), lire_date(dates[0]), not dedans, len(dates) - dedans
    comptes = _LIEN_COMPTE.findall(corps[:dates[0].start()])
    auteur = " ".join(comptes[-1].replace("_", " ").split()) if comptes else ""
    return auteur, lire_date(dates[0]), False, len(dates) - 1


def _demande(genre, titre, texte, rubrique):
    corps = _COMMENTAIRE.sub("", texte)
    debut = _DEBUT.search(corps)
    statut = _STATUT.search(debut[1]) if debut else None
    # La date du modèle est celle de la clôture, pas celle de la demande.
    auteur, date, date_reponse, reponses = _signature(_DEBUT.sub("", corps.partition("\n")[2]))
    lisible = _propre(_COMMENTAIRE.sub("", titre))
    if genre.cible == COMPTE:
        m = re.match(r"Demande de blocage (?:de |d')(.+)", lisible, re.I)
        vise = _COMPTE_VISE.search(corps)
        cible = m[1] if m else vise[1].strip() if vise else ""
        lisible = cible or lisible
    else:
        cible = _page_visee(_COMMENTAIRE.sub("", titre))
        if "Badtitle" in lisible:
            lisible = "Page non précisée"
        elif not cible and genre.cle == "restauration":
            cible = lisible  # souvent écrit sans lien
    return Demande(genre, lisible or "Demande sans titre", cible, texte.strip(),
                   _etat_statut(statut[1]) if statut else _etat_rubrique(rubrique),
                   auteur, date, date_reponse, reponses, nouveau=_nouveau_titre(titre))


def _effacer_inerte(wikicode):
    """Copie de même longueur, sans ce que Wikipédia n'interprète pas."""
    return _INERTE.sub(lambda m: re.sub(r"[^\n]", " ", m[0]), wikicode)


def decouper(genre, wikicode):
    """Demandes d'une page, dans l'ordre où elles y figurent."""
    lisse = _effacer_inerte(wikicode)
    rubrique, demandes, ouverte = "", [], None

    def fermer(fin):
        if ouverte:
            titre, debut, sous = ouverte
            d = _demande(genre, titre, wikicode[debut:fin], sous)
            d.section, d.homonymes = _section(wikicode, lisse, debut)
            demandes.append(d)

    for m in _TITRE.finditer(lisse):
        niveau = str(len(m[1]))
        if niveau != "1" and niveau not in genre.niveaux:
            continue
        fermer(m.start())
        ouverte = None
        if niveau == "1":
            rubrique = m[2]
        else:
            ouverte = m[2].strip(), m.start(), rubrique
    fermer(len(wikicode))
    numeroter(demandes)
    return demandes


def _section(wikicode, lisse, position):
    """Titre de la section qui contient `position`, et combien le portent plus haut."""
    titres = [m for m in _TITRE.finditer(lisse) if m.start() <= position]
    if not titres:
        return "", 0
    dernier = titres.pop()
    memes = sum(m[2].strip().lower() == dernier[2].strip().lower() for m in titres)
    return wikicode[dernier.start():dernier.end()], memes


def numeroter(demandes):
    """Donne une clé distincte à chaque demande."""
    vues = set()
    for d in demandes:
        while d.cle in vues:
            d.rang += 1
        vues.add(d.cle)


def _fermante(texte, debut):
    """Position qui suit le modèle ouvert en `debut`, ou la fin du texte."""
    profondeur = 0
    for m in re.compile(r"\{\{|\}\}").finditer(texte, debut):
        profondeur += 1 if m[0] == "{{" else -1
        if not profondeur:
            return m.end()
    return len(texte)


def _champs(modele):
    """Paramètres d'un modèle, sans couper dans les liens ni les modèles qu'il contient."""
    champs, profondeur, courant, numero = {}, 0, "", 0
    morceaux = []
    for x in re.split(r"(\{\{|\}\}|\[\[|\]\]|\|)", modele[2:].removesuffix("}}")):
        profondeur += (x in ("{{", "[[")) - (x in ("}}", "]]"))
        if x == "|" and profondeur == 0:
            morceaux.append(courant)
            courant = ""
        else:
            courant += x
    morceaux.append(courant)
    for x in morceaux[1:]:
        m = re.match(r"\s*([\wé]+)\s*=(.*)", x, re.S)
        if m:
            champs[m[1].lower()] = m[2].strip()
        else:
            numero += 1
            champs[str(numero)] = x.strip()
    return champs


_MODELE_SI = re.compile(r"\{\{\s*(?:Suppression[ _]Immédiate|SI|Delete|Supprimer)\s*(?=[|}])", re.I)
_MODELE_DEBLOCAGE = re.compile(r"\{\{\s*Déblocage\s*(?=[|}])", re.I)


def depuis_page(genre, titre, wikicode, date=None):
    """Demande faite par un modèle posé sur la page `titre`, trouvée par sa catégorie."""
    motif = _MODELE_DEBLOCAGE if genre.cible == COMPTE else _MODELE_SI
    # Le dernier : une page de discussion garde souvent d'anciennes demandes.
    lisse = _effacer_inerte(wikicode)
    m = max(motif.finditer(lisse), key=lambda x: x.start(), default=None)
    champs = _champs(wikicode[m.start():_fermante(wikicode, m.start())]) if m else {}
    texte = champs.get("raison") or champs.get("motif") or champs.get("1") or ""
    auteurs = _LIEN_COMPTE.findall(" ".join(champs.values()))
    auteur = " ".join(auteurs[-1].replace("_", " ").split()) if auteurs else ""
    cible = titre
    if genre.cible == COMPTE:
        cible = auteur = titre.partition(":")[2].partition("/")[0]
    # Même forme qu'une section : une ligne de titre, puis le texte.
    section, homonymes = _section(wikicode, lisse, m.start()) if m else ("", 0)
    return Demande(genre, cible, cible, f"== {cible} ==\n{texte}", auteur=auteur, date=date,
                   bandeau=genre.cible == PAGE, sur_place=True, section=section, homonymes=homonymes)


def sans_balises(wikicode):
    """Section prête à être mise en forme : sans son titre ni les modèles qui l'encadrent."""
    return _FIN.sub("", _DEBUT.sub("", wikicode.partition("\n")[2])).strip()
