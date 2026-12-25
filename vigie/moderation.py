"""Suppression et protection de pages, blocage de comptes, ou leur demande aux administrateurs.

Les motifs reprennent les listes de frwiki : MediaWiki:Deletereason-dropdown,
MediaWiki:Ipbreason-dropdown, MediaWiki:Protect-dropdown et {{Suppression Immédiate}}.
"""

import ipaddress
import re
from dataclasses import dataclass

from . import source
from .actions import Bilan, Message, message_vandalisme, texte_libre
from .api import ErreurApi
from .messages import completer
from .modele import AUTEUR_MASQUE, Avertissements, Modification, Serie, lire_date

PAGE_SUPPRESSION = "Wikipédia:Demande de suppression immédiate"
PAGE_VANDALISME = "Wikipédia:Vandalisme en cours"
PAGE_PROTECTION = "Wikipédia:Demande de protection de page"
INDEFINI = "infinite"


@dataclass(frozen=True)
class Critere:
    code: str
    libelle: str
    resume: str  # motif inscrit au journal des suppressions
    message: str = ""  # modèle prévenant le créateur d'un article
    personnel: str = ""  # wikicode de l'opérateur, pour toute page

    @property
    def titre(self):
        return f"{self.code} - {self.libelle}" if self.code else self.libelle

    @property
    def raison(self):
        """Motif des demandes, écrit comme le fait {{Suppression Immédiate}}."""
        return self.titre if self.code else self.resume


CRITERES = [
    Critere("G1", "Page manifestement aberrante",
            "Page incompréhensible ou manifestement aberrante - [[WP:CSI#G1|G1]]", "BSI BàS"),
    Critere("G2", "Page non encyclopédique en l'état",
            "Page non encyclopédique en l'état - [[WP:CSI#G2|G2]]", "BSI BàS"),
    Critere("G3", "Vandalisme ou canular manifeste",
            "[[Wikipédia:Vandalisme|Vandalisme]] ou [[Wikipédia:Ne créez pas de canulars|canular]] "
            "manifeste - [[WP:CSI#G3|G3]]"),
    Critere("G5", "Page créée par un contributeur banni ou bloqué",
            "Page créée par un contributeur banni ou bloqué indéfiniment - [[WP:CSI#G5|G5]]"),
    Critere("G10", "Page destinée à diffamer, menacer ou harceler",
            "Page dont le seul but est de diffamer, menacer, intimider ou harceler leur sujet, ou "
            "une quelconque autre entité - [[WP:CSI#G10|G10]]"),
    Critere("G11", "Publicité ou promotion manifeste",
            "[[Wikipédia:Ce que Wikipédia n'est pas#Un support publicitaire gratuit|Publicité ou "
            "promotion manifeste]] - [[WP:CSI#G11|G11]]", "BSI promo"),
    Critere("G12", "Violation manifeste des droits d'auteur",
            "[[Aide:Violation du droit d'auteur|Violation manifeste des droits d'auteur]] - "
            "[[WP:CSI#G12|G12]]"),
    Critere("A2", "Article en langue étrangère",
            "Article en langue étrangère / Article not in French - [[WP:CSI#A2|A2]]"),
    Critere("A11", "Article ne répondant pas aux critères d'admissibilité",
            "Ne répond pas ou ne fournit pas de preuve (sources) du respect des [[Wikipédia:"
            "Critères d'admissibilité des articles|critères d'admissibilité des articles]] - "
            "[[WP:CSI#A11|A11]]", "BSI CAA"),
    Critere("A12", "Travail inédit manifeste",
            "[[Wikipédia:Travaux inédits|Travail inédit]] ou [[Wikipédia:Vérifiabilité|impossible "
            "à vérifier]] - [[WP:CSI#A12|A12]]"),
    Critere("A13", "Utilisation abusive d'IA générative",
            "Article [[Wikipédia:Intelligence artificielle générative|généré par IA]] - "
            "[[WP:CSI#A13|A13]]"),
]


def criteres(espace):
    """Les critères A ne valent que pour les articles."""
    return [c for c in CRITERES if espace == 0 or not c.code.startswith("A")]


def critere_libre(texte):
    texte = texte_libre(texte)
    return Critere("", texte, texte)


DUREES = [  # libellé, valeur pour l'API, paramètres de {{Bloqué}}
    ("2 heures", "2 hours", "2|heures"),
    ("12 heures", "12 hours", "12|heures"),
    ("1 jour", "1 day", "1|jour"),
    ("3 jours", "3 days", "3|jours"),
    ("1 semaine", "1 week", "1|semaine"),
    ("2 semaines", "2 weeks", "2|semaines"),
    ("1 mois", "1 month", "1|mois"),
    ("3 mois", "3 months", "3|mois"),
    ("6 mois", "6 months", "6|mois"),
    ("1 an", "1 year", "1|an"),
    ("Indéfiniment", INDEFINI, ""),
]
DUREE_TEMPORAIRE = "3 months"  # usage de frwiki : ces comptes expirent d'ici là

MOTIFS_BLOCAGE = [
    ("Vandalisme", "[[Wikipédia:Vandalisme|Vandalisme]]"),
    ("Compte créé pour vandaliser", "Compte créé pour [[Wikipédia:Vandalisme|vandaliser]]"),
    ("Publicité ou promotion", "Compte utilisé uniquement à des fins [[Wikipédia:NOPUB|"
     "publicitaires ou promotionnelles]]"),
    ("Attaques personnelles ou insultes",
     "[[Wikipédia:Pas d'attaque personnelle|Attaques personnelles ou insultes]]"),
    ("Modifications non constructives", "Modifications non constructives"),
    ("Insertion d'informations fausses", "Insertion d'informations fausses"),
    ("Suppression de contenu sans justification", "Suppression de contenu sans justification"),
    ("Guerre d'édition", "[[Wikipédia:Guerre d'édition|Guerre d'édition]]"),
    ("Articles non encyclopédiques répétés", "Création répétée d'[[Wikipédia:Wikipédia est une "
     "encyclopédie|articles non encyclopédiques]]"),
    ("Faux-nez ou contournement de blocage", "Abus d'utilisation de comptes multiples "
     "([[Wikipédia:Faux-nez|faux-nez]]) ou contournement de blocage"),
    ("Nom d'utilisateur inapproprié", "[[Wikipédia:Nom d'utilisateur|Nom d'utilisateur]] "
     "inapproprié, injurieux ou diffamant"),
]


def motif_complet(motif, precision):
    return f"{motif} : {texte_libre(precision)}" if precision.strip() else motif


# --- suppression --------------------------------------------------------------

@dataclass(frozen=True)
class DemandeSuppression:
    modification: Modification
    sommet: int  # dernière version de la page, telle qu'affichée à l'opérateur
    critere: Critere
    operateur: str
    prevenir: bool = False
    avertissements: Avertissements = Avertissements()


def message_suppression(m, critere, avertissements):
    """Message au créateur de la page, ou None s'il n'en existe pas pour ce motif."""
    resume = f"Suppression de la page [[:{m.page}]]"
    if critere.personnel:
        return Message(critere.libelle,
                       completer(critere.personnel, page=m.page, compte=m.auteur), resume)
    if critere.code == "G3":
        return message_vandalisme(m.page, avertissements)
    if m.espace != 0 or not critere.message:  # ces modèles parlent d'un article
        return None
    return Message("Suppression de page", f"{{{{subst:{critere.message}|1={m.page}}}}} ~~~~",
                   resume)


class DemandeIncomplete(ErreurApi):
    """Le bandeau de suppression est posé, mais la page n'est pas sur la liste."""


def supprimer(client, demande, droits, essai):
    """Supprime la page, ou demande sa suppression sans le droit `delete`."""
    m, critere = demande.modification, demande.critere
    versions = source.historique(client, m.page)
    if not versions:
        raise ErreurApi("La page n'existe plus")
    serie = Serie.depuis_historique(versions, m.revid)
    if versions[0]["revid"] != demande.sommet or serie is None or serie.base != 0:
        raise ErreurApi("La page a changé depuis son affichage, rien n'a été publié")
    peut = "delete" in droits
    message = None
    if demande.prevenir and m.auteur != AUTEUR_MASQUE:
        message = message_suppression(m, critere, demande.avertissements)
    if not peut:
        _verifier_demande_possible(client, m)

    if essai:
        nom = "Suppression" if peut else "Demande de suppression"
        texte = f"Essai, rien n'est publié. {nom} de «\u00a0{m.page}\u00a0»"
        if message:
            texte += f", puis message «\u00a0{message.titre}\u00a0» à «\u00a0{m.auteur}\u00a0»"
        return Bilan(texte + ".")

    if peut:
        client.ecrire("delete", title=m.page, reason=critere.resume)
        fait = f"«\u00a0{m.page}\u00a0» est supprimée"
    else:
        try:
            _demander_suppression(client, m.page, m.espace, critere.raison, demande.operateur)
        except DemandeIncomplete as e:
            return Bilan(f"{e}.", incident=True)
        fait = f"Suppression de «\u00a0{m.page}\u00a0» demandée"
    return _prevenir(client, m.auteur, message, fait, demande.avertissements)


def _demander_suppression(client, page, espace, raison, operateur):
    """Pose le bandeau, puis inscrit la page sur la liste des demandes."""
    bandeau = f"{{{{Suppression Immédiate|raison={raison}|utilisateur={operateur}}}}}"
    if espace == 10:  # sinon le bandeau s'afficherait partout où sert le modèle
        bandeau = f"<noinclude>{bandeau}</noinclude>"
    client.ecrire("edit", title=page, prependtext=bandeau + "\n", nocreate="1",
                  summary=f"Demande de [[WP:SI|suppression immédiate]] : {raison}")
    try:
        client.ecrire(
            "edit", title=PAGE_SUPPRESSION, section="new",
            sectiontitle=f"{{{{a'|1={page}}}}}",
            text=f"* '''Motif''' : {raison}\n* '''Demandée''' par ~~~~",
            summary=f"Demande de suppression de [[:{page}]]")
    except ErreurApi as e:
        raise DemandeIncomplete(f"Le bandeau est posé sur «\u00a0{page}\u00a0», mais la demande "
                                f"n'est pas inscrite sur {PAGE_SUPPRESSION} : {e}") from e


def _verifier_demande_possible(client, m):
    if m.espace in (8, 828):
        raise ErreurApi("Un bandeau casserait cette page : demande sa suppression à la main")
    debut = source.contenu(client, m.page)[:2000].lower()
    if any(modele in debut for modele in ("{{suppression imm", "{{si|", "{{si}}", "{{dsi")):
        raise ErreurApi("La suppression de cette page est déjà demandée")


def _prevenir(client, nom, message, fait, vus):
    if not message:
        return Bilan(fait + ".")
    try:
        if source.avertissements(client, nom) != vus:
            return Bilan(f"{fait}. Message non envoyé : «\u00a0{nom}\u00a0» vient d'en recevoir un autre.",
                         incident=True)
        client.ecrire("edit", title=f"Discussion utilisateur:{nom}",
                      appendtext="\n\n" + message.wikicode, summary=message.resume)
    except ErreurApi as e:
        return Bilan(f"{fait}. Le message n'est pas parti : {e}.", incident=True)
    return Bilan(f"{fait}, message envoyé à «\u00a0{nom}\u00a0».")


# --- renvoi au brouillon ------------------------------------------------------

MOTIFS_BROUILLON = [  # MediaWiki:Movepage-reason-dropdown, puis un motif courant du journal
    ("Non encyclopédique en l'état", "Non encyclopédique en l'état"),
    ("Admissibilité non démontrée par des sources",
     "Ne fournit pas de preuve (sources) du respect des [[Wikipédia:Critères d'admissibilité des "
     "articles|critères d'admissibilité de Wikipédia]] : déplacement au brouillon"),
    ("Non publiable en l'état", "Non publiable en l'état"),
]
REDIRECTION = "R1 - Redirection inappropriée, peu pertinente, voire incongrue"
ESSAIS_TITRE = 5


@dataclass(frozen=True)
class DemandeBrouillon:
    modification: Modification
    sommet: int  # dernière version de la page, telle qu'affichée à l'opérateur
    createur: str
    motif: str
    operateur: str
    redirection: bool = True  # demander la suppression de celle qui reste


def _ephemere(nom):
    """Compte temporaire ou adresse IP : personne ne retrouverait le brouillon."""
    if nom.startswith("~2"):
        return True
    try:
        ipaddress.ip_address(nom)
    except ValueError:
        return False
    return True


def createur(versions):
    """Compte qui a créé la page, ou None si l'historique lu ne remonte pas jusque-là."""
    if not versions or versions[-1].get("parentid") != 0:
        return None
    return versions[-1].get("user", AUTEUR_MASQUE)


def refus_brouillon(m, versions):
    """Pourquoi la page ne peut pas être renvoyée au brouillon, ou None si elle le peut."""
    if m.espace != 0:
        return "Seul un article peut être renvoyé au brouillon."
    nom = createur(versions)
    if nom is None:
        return "L'historique est trop long pour retrouver le créateur de la page."
    if nom == AUTEUR_MASQUE:
        return "Le nom du créateur de la page est masqué."
    if _ephemere(nom):
        return "Page créée par un compte temporaire : pas de renvoi au brouillon."
    return None


def est_creation(serie):
    """Vrai si la modification étudiée crée la page."""
    return serie is not None and serie.base == 0


def adresse_brouillon(nom, page):
    return f"Utilisateur:{nom}/Brouillon/{page}"


def titre_brouillon(client, page, nom):
    """Premier titre libre : le brouillon à ce titre, puis « … (2) », etc."""
    base = adresse_brouillon(nom, page)
    for i in range(1, ESSAIS_TITRE + 1):
        titre = base if i == 1 else f"{base} ({i})"
        if not source.existe(client, titre):
            return titre
    raise ErreurApi(f"{nom} a déjà plusieurs brouillons à ce titre, rien n'a été publié")


def renvoyer_au_brouillon(client, demande, droits, essai):
    """Renomme l'article en sous-page de son créateur.

    Aucun message : OrlodrimBot prévient déjà les créateurs de ces renommages.
    """
    m = demande.modification
    versions = source.historique(client, m.page)
    if not versions:
        raise ErreurApi("La page n'existe plus")
    if versions[0]["revid"] != demande.sommet or createur(versions) != demande.createur:
        raise ErreurApi("La page a changé depuis son affichage, rien n'a été publié")
    refus = refus_brouillon(m, versions)
    if refus:
        raise ErreurApi(refus.rstrip("."))
    titre = titre_brouillon(client, m.page, demande.createur)
    sans_trace = "suppressredirect" in droits
    demander = demande.redirection and not sans_trace
    if essai:
        suite = ", puis demande de suppression de la redirection" if demander else ""
        return Bilan(f"Essai, rien n'est publié. Renvoi de «\u00a0{m.page}\u00a0» vers "
                     f"«\u00a0{titre}\u00a0»{suite}.")
    options = {"noredirect": "1"} if sans_trace else {}
    client.ecrire("move", **{"from": m.page, "to": titre}, reason=demande.motif, movetalk="1",
                  **options)
    fait = f"«\u00a0{m.page}\u00a0» est maintenant «\u00a0{titre}\u00a0»"
    if sans_trace:
        return Bilan(fait + ".", page=titre)
    if not demander:
        return Bilan(fait + ". Une redirection reste à l'ancien titre.", page=titre)
    try:
        _demander_suppression(client, m.page, 0, REDIRECTION, demande.operateur)
    except DemandeIncomplete as e:
        return Bilan(f"{fait}. {e}.", incident=True, page=titre)
    except ErreurApi as e:
        return Bilan(f"{fait}. La suppression de la redirection n'a pas pu être demandée : {e}.",
                     incident=True, page=titre)
    return Bilan(fait + ", suppression de la redirection demandée.", page=titre)


# --- protection ---------------------------------------------------------------

NIVEAUX = [  # libellé, valeur pour l'API
    ("Semi-protection (comptes récents exclus)", "autoconfirmed"),
    ("Semi-protection étendue (autopatrouillés)", "editextendedsemiprotected"),
    ("Protection complète (administrateurs)", "sysop"),
]
NOMS_NIVEAUX = {"autoconfirmed": "semi-protection", "sysop": "protection complète",
                "editextendedsemiprotected": "semi-protection étendue"}
AUCUN = "all"  # valeur de l'API qui retire la protection
DUREES_PROTECTION = [  # MediaWiki:Protect-expiry-options
    ("1 heure", "1 hour"), ("1 jour", "1 day"), ("3 jours", "3 days"), ("1 semaine", "1 week"),
    ("2 semaines", "2 weeks"), ("1 mois", "1 month"), ("3 mois", "3 months"),
    ("6 mois", "6 months"), ("1 an", "1 year"), ("Indéfiniment", INDEFINI),
]
MOTIFS_PROTECTION = [
    ("Vandalisme récurrent", "[[Wikipédia:Vandalisme|Vandalisme récurrent]]"),
    ("Spam insistant", "[[Wikipédia:Spam|Spam insistant]]"),
    ("Guerre d'édition", "[[Wikipédia:Guerre d'édition|Guerre d'édition]]"),
    ("Ajouts non sourcés récurrents",
     "Ajouts [[Wikipédia:Citez vos sources|non sourcés]] récurrents"),
    ("Modèle ou module très utilisé", "Modèle ou module très utilisé"),
    ("Page personnelle d'un utilisateur bloqué ou banni",
     "Page personnelle d'un utilisateur [[Wikipédia:Blocage en écriture|bloqué indéfiniment]] ou "
     "[[Wikipédia:Bannissement|banni]]"),
    ("Page cible d'un utilisateur bloqué ou banni",
     "Page cible d'un utilisateur [[Wikipédia:Blocage en écriture|bloqué indéfiniment]] ou "
     "[[Wikipédia:Bannissement|banni]]"),
    ("Élection, arbitrage ou vote clos", "Élection, arbitrage ou vote clos"),
    ("À la demande du contributeur, sur sa page",
     "À la demande d'un contributeur concernant sa propre page utilisateur"),
]
MOTIFS_CREATION = [
    ("Recréation après un débat d'admissibilité",
     "Recréation d'une page supprimée suite à [[Wikipédia:Débat d'admissibilité|une discussion "
     "concernant son admissibilité]]"),
    ("Recréation d'une page hors critères d'admissibilité",
     "Recréation d'une page manifestement [[Aide:Admissibilité d'un article|hors critères "
     "d'admissibilité]]"),
    ("Recréation d'une page aberrante", "Recréation d'une page manifestement aberrante"),
]


@dataclass(frozen=True)
class DemandeProtection:
    page: str
    creation: bool  # la page n'existe plus : c'est sa création qui est protégée
    niveau: str  # valeur de NIVEAUX, ou AUCUN
    duree: tuple  # élément de DUREES_PROTECTION, sans effet avec AUCUN
    motif: str
    vues: dict  # protections montrées à l'opérateur


def decrire_protections(protections):
    """Phrase courte sur les protections en place, ou une chaîne vide."""
    noms = {"edit": "modification", "move": "renommage", "create": "création", "upload": "import"}
    groupes = {}
    for genre, regle in protections.items():
        groupes.setdefault(regle, []).append(noms.get(genre, genre))
    phrases = []
    for (niveau, fin), genres in groupes.items():
        fin = ("sans date de fin" if fin.startswith("infini")
               else f"jusqu'au {lire_date(fin):%d/%m/%Y}")
        phrases.append(f"{NOMS_NIVEAUX.get(niveau, niveau)} ({' et '.join(genres)}), {fin}")
    return " ; ".join(phrases)


def proteger(client, demande, essai):
    """Protège la page, modifie sa protection ou la retire."""
    page, retirer = demande.page, demande.niveau == AUCUN
    if source.protections(client, page) != demande.vues:
        raise ErreurApi("La protection a changé entre-temps, rien n'a été publié")
    if source.existe(client, page) == demande.creation:
        raise ErreurApi("La page a été recréée, rien n'a été publié" if demande.creation
                        else "La page n'existe plus")
    regles = {genre: (demande.niveau, demande.duree[1])
              for genre in (("create",) if demande.creation else ("edit", "move"))}
    # L'API retire toute protection qui n'est pas répétée.
    regles.update({g: r for g, r in demande.vues.items()
                   if g not in regles and (g == "create") == demande.creation})
    duree = "" if retirer else (" indéfiniment" if demande.duree[1] == INDEFINI
                                else f" pour {demande.duree[0]}")
    nom = "" if retirer else NOMS_NIVEAUX[demande.niveau]
    if essai:
        quoi = "Retrait de la protection" if retirer else nom[0].upper() + nom[1:]
        return Bilan(f"Essai, rien n'est publié. {quoi} de «\u00a0{page}\u00a0»{duree}.")
    client.ecrire(
        "protect", title=page, reason=demande.motif,
        protections="|".join(f"{g}={niveau}" for g, (niveau, _) in regles.items()),
        expiry="|".join(INDEFINI if niveau == AUCUN else fin for niveau, fin in regles.values()))
    if retirer:
        return Bilan(f"«\u00a0{page}\u00a0» n'est plus protégée.")
    quoi = "La création de " if demande.creation else ""
    return Bilan(f"{quoi}«\u00a0{page}\u00a0» est protégée{duree} ({nom}).")


def _protection_demandee(wikicode, page):
    """Vrai si une demande sur cette page attend encore une réponse."""
    for section in re.split(r"^(?===[^=])", wikicode, flags=re.M):
        titre, _, corps = section.partition("\n")
        titre = titre.replace("_", " ")
        if (re.search(r"[|=\[:]\s*" + re.escape(page) + r"\s*[}|\]]", titre)
                and not re.search(r"\|\s*statut\s*=\s*(oui|fait|non)\b", corps)):
            return True
    return False


def demander_protection(client, page, motif, essai):
    """Inscrit la page sur « Demande de protection de page », avec {{DPP début}}."""
    if _protection_demandee(source.contenu(client, PAGE_PROTECTION), page):
        raise ErreurApi(f"Une demande est déjà en attente sur {PAGE_PROTECTION}")
    if essai:
        return Bilan(f"Essai, rien n'est publié. Demande de protection de «\u00a0{page}\u00a0» sur "
                     f"{PAGE_PROTECTION}.")
    client.ecrire(
        "edit", title=PAGE_PROTECTION, section="new", sectiontitle=f"{{{{a'|1={page}}}}}",
        summary=f"Demande de protection pour [[:{page}]]",
        text="{{DPP début|statut=|date=<!--~~~~~-->}}\n"
             "<!-- Ne pas modifier la ligne qui précède -->\n\n"
             f"{motif}\n\n~~~~<!-- Ne pas modifier la ligne qui suit -->\n{{{{DPP fin}}}}")
    return Bilan(f"Protection de «\u00a0{page}\u00a0» demandée sur {PAGE_PROTECTION}.")


# --- blocage ------------------------------------------------------------------

@dataclass(frozen=True)
class DemandeBlocage:
    nom: str
    duree: tuple  # élément de DUREES
    motif: str
    discussion: bool = True  # le compte peut écrire sur sa page de discussion
    courriel: bool = True
    prevenir: bool = True
    message: str = ""  # wikicode de l'opérateur, à la place de {{Bloqué}}


def message_blocage(demande):
    libelle, valeur, parametres = demande.duree
    if demande.message:
        return completer(demande.message, compte=demande.nom, duree=libelle.lower())
    if valeur == INDEFINI:
        return f"{{{{subst:Compte bloqué indéfiniment|1={demande.motif}}}}} ~~~~"
    return f"{{{{subst:Bloqué|{parametres}}}}} ~~~~"


def bloquer(client, demande, essai):
    libelle, valeur, _ = demande.duree
    duree = "indéfiniment" if valeur == INDEFINI else f"pour {libelle}"
    if essai:
        suite = ", puis message sur sa page de discussion" if demande.prevenir else ""
        return Bilan(f"Essai, rien n'est publié. Blocage de «\u00a0{demande.nom}\u00a0» {duree}{suite}.")
    options = {"nocreate": "1", "autoblock": "1"}  # réglages habituels de frwiki
    if demande.discussion:
        options["allowusertalk"] = "1"
    if not demande.courriel:
        options["noemail"] = "1"
    client.ecrire("block", user=demande.nom, expiry=valeur, reason=demande.motif, **options)
    fait = f"«\u00a0{demande.nom}\u00a0» est bloqué {duree}"
    if not demande.prevenir:
        return Bilan(fait + ".")
    try:
        client.ecrire("edit", title=f"Discussion utilisateur:{demande.nom}", section="new",
                      sectiontitle="Blocage", text=message_blocage(demande),
                      summary="Notification de blocage")
    except ErreurApi as e:
        return Bilan(f"{fait}. Le message n'est pas parti : {e}.", incident=True)
    return Bilan(f"{fait}, message envoyé.")


@dataclass(frozen=True)
class Signalement:
    modification: Modification
    motif: str


def signaler(client, signalement, essai):
    """Demande un blocage sur « Vandalisme en cours »."""
    m = signalement.modification
    titre = f"Demande de blocage de {m.auteur}"
    if titre in source.contenu(client, PAGE_VANDALISME):
        raise ErreurApi(f"«\u00a0{m.auteur}\u00a0» figure déjà sur {PAGE_VANDALISME}")
    if essai:
        return Bilan(f"Essai, rien n'est publié. Signalement de «\u00a0{m.auteur}\u00a0» sur {PAGE_VANDALISME}.")
    nom = f"1={m.auteur}" if "=" in m.auteur else m.auteur
    client.ecrire(
        "edit", title=PAGE_VANDALISME, section="new", sectiontitle=titre,
        summary=f"Signalement de [[Special:Contributions/{m.auteur}|{m.auteur}]]",
        text=f"* Auteur du vandalisme : {{{{u+|{nom}}}}}\n"
             f"* Type de dégâts : {signalement.motif}\n"
             f"* Exemple : [[Spécial:Diff/{m.revid}|modification]] de [[:{m.page}]]\n\n"
             "<!-- Merci de ne pas modifier la ligne ci-dessous -->\nMessage déposé par --~~~~")
    return Bilan(f"«\u00a0{m.auteur}\u00a0» est signalé sur {PAGE_VANDALISME}.")
