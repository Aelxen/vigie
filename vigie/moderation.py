"""Suppression de pages et blocage de comptes, ou leur demande aux administrateurs.

Les motifs reprennent les listes de frwiki : MediaWiki:Deletereason-dropdown,
MediaWiki:Ipbreason-dropdown et {{Suppression Immédiate}}.
"""

from dataclasses import dataclass

from . import source
from .actions import Bilan, Message, message_vandalisme, texte_libre
from .api import ErreurApi
from .messages import completer
from .modele import AUTEUR_MASQUE, Avertissements, Modification, Serie

PAGE_SUPPRESSION = "Wikipédia:Demande de suppression immédiate"
PAGE_VANDALISME = "Wikipédia:Vandalisme en cours"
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


def supprimer(client, demande, droits, essai):
    """Supprime la page, ou demande sa suppression sans le droit `delete`."""
    m, critere = demande.modification, demande.critere
    versions = source.historique(client, m)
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
            texte += f", puis message «\u00a0{message.titre}\u00a0» à {m.auteur}"
        return Bilan(texte + ".")

    if peut:
        client.ecrire("delete", title=m.page, reason=critere.resume)
        fait = f"«\u00a0{m.page}\u00a0» est supprimée"
    else:
        bandeau = f"{{{{Suppression Immédiate|raison={critere.raison}|utilisateur={demande.operateur}}}}}"
        if m.espace == 10:  # sinon le bandeau s'afficherait partout où sert le modèle
            bandeau = f"<noinclude>{bandeau}</noinclude>"
        client.ecrire("edit", title=m.page, prependtext=bandeau + "\n", nocreate="1",
                      summary=f"Demande de [[WP:SI|suppression immédiate]] : {critere.raison}")
        fait = f"Suppression de «\u00a0{m.page}\u00a0» demandée"
        try:
            client.ecrire(
                "edit", title=PAGE_SUPPRESSION, section="new",
                sectiontitle=f"{{{{a'|1={m.page}}}}}",
                text=f"* '''Motif''' : {critere.raison}\n* '''Demandée''' par ~~~~",
                summary=f"Demande de suppression de [[:{m.page}]]")
        except ErreurApi as e:
            return Bilan(f"Le bandeau est posé sur «\u00a0{m.page}\u00a0», mais la demande n'est "
                         f"pas inscrite sur {PAGE_SUPPRESSION} : {e}.", incident=True)
    return _prevenir(client, m.auteur, message, fait, demande.avertissements)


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
            return Bilan(f"{fait}. Message non envoyé : {nom} vient d'en recevoir un autre.",
                         incident=True)
        client.ecrire("edit", title=f"Discussion utilisateur:{nom}",
                      appendtext="\n\n" + message.wikicode, summary=message.resume)
    except ErreurApi as e:
        return Bilan(f"{fait}. Le message n'est pas parti : {e}.", incident=True)
    return Bilan(f"{fait}, message envoyé à {nom}.")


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
        return Bilan(f"Essai, rien n'est publié. Blocage de {demande.nom} {duree}{suite}.")
    options = {"nocreate": "1", "autoblock": "1"}  # réglages habituels de frwiki
    if demande.discussion:
        options["allowusertalk"] = "1"
    if not demande.courriel:
        options["noemail"] = "1"
    client.ecrire("block", user=demande.nom, expiry=valeur, reason=demande.motif, **options)
    fait = f"{demande.nom} est bloqué {duree}"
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
        raise ErreurApi(f"{m.auteur} figure déjà sur {PAGE_VANDALISME}")
    if essai:
        return Bilan(f"Essai, rien n'est publié. Signalement de {m.auteur} sur {PAGE_VANDALISME}.")
    nom = f"1={m.auteur}" if "=" in m.auteur else m.auteur
    client.ecrire(
        "edit", title=PAGE_VANDALISME, section="new", sectiontitle=titre,
        summary=f"Signalement de [[Special:Contributions/{m.auteur}|{m.auteur}]]",
        text=f"* Auteur du vandalisme : {{{{u+|{nom}}}}}\n"
             f"* Type de dégâts : {signalement.motif}\n"
             f"* Exemple : [[Spécial:Diff/{m.revid}|modification]] de [[:{m.page}]]\n\n"
             "<!-- Merci de ne pas modifier la ligne ci-dessous -->\nMessage déposé par --~~~~")
    return Bilan(f"{m.auteur} est signalé sur {PAGE_VANDALISME}.")
