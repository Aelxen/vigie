"""Actions sur frwiki : retour à une version saine et message à l'auteur.

Chaque action est demandée par l'opérateur. Avant d'écrire, on relit la page :
si elle a changé depuis l'affichage du diff, rien n'est publié.
"""

import re
from dataclasses import dataclass

from . import source
from .api import ErreurApi
from .droits import Action, annuler_seule, choisir_action
from .messages import completer
from .modele import Avertissements


@dataclass(frozen=True)
class Motif:
    libelle: str
    resume: str
    parametre: str = ""  # paramètre de {{Maladresse}}, avec sa valeur
    message: str = ""  # wikicode de l'opérateur, à la place de {{Maladresse}}


MOTIFS = [
    Motif("Ajout sans source", "ajout [[WP:REF|non sourcé]]", "sources=oui"),
    Motif("Ton non neutre", "problème de [[WP:NPOV|neutralité de point de vue]]", "POV=oui"),
    Motif("Mise en page", "problèmes de mise en page", "wikif=oui"),
    Motif("Liens externes", "[[WP:LE|lien externe]] non encyclopédique", "LE=oui"),
]


RESUME_ACCUEIL = "Message de bienvenue"


def texte_libre(texte):
    """Texte rédigé par l'opérateur, sans caractère qui casserait un modèle."""
    texte = " ".join(texte.split())
    if not texte or re.search(r"[{}|]|~~~|<!--", texte):
        raise ValueError("Le motif ne doit pas contenir de modèle, de barre verticale ni de signature.")
    return texte


def motif_resume(texte):
    """Motif qui ne va que dans le résumé : tout y est permis."""
    return Motif("Autre motif", " ".join(texte.split()))


def motif_libre(texte):
    """Motif repris dans {{Maladresse}}."""
    texte = texte_libre(texte)
    return Motif("Autre motif", texte, f"autre={texte}")


@dataclass(frozen=True)
class Message:
    titre: str
    wikicode: str
    resume: str


def message_vandalisme(page, avertissements):
    """Avertissement suivant, ou None après un dernier avertissement."""
    if avertissements.niveau >= 3:
        return None
    if avertissements.niveau >= 1:
        return Message("Dernier avertissement", "{{subst:Dernier avertissement vandalisme}} ~~~~",
                       f"Dernier avertissement pour la page [[:{page}]]")
    return Message("Avertissement vandalisme",
                   f"{{{{subst:Avertissement vandalisme|1={page}}}}} ~~~~",
                   f"Avertissement pour la page [[:{page}]]")


def message_motif(m, revid, motif):
    page = m.page
    if motif.message:
        return Message(motif.libelle,
                       completer(motif.message, page=page, compte=m.auteur, version=revid),
                       f"Message au sujet de la page [[:{page}]]")
    return Message("Maladresse",
                   f"{{{{subst:Maladresse|1={page}|2={revid}|{motif.parametre}}}}} ~~~~",
                   f"Message au sujet de la page [[:{page}]]")


@dataclass(frozen=True)
class Demande:
    modification: object
    serie: object
    avertissements: Avertissements  # tels qu'affichés à l'opérateur
    vandalisme: bool = False  # avertir après le retour
    motif: Motif | None = None  # ajouté au résumé ; il n'envoie aucun message
    seule: bool = False  # annuler `modification`, sans le reste de la série

    @property
    def visee(self):
        """Ce que le retour enlève."""
        return self.serie.reduite_a(self.modification) if self.seule else self.serie


@dataclass(frozen=True)
class Bilan:
    texte: str
    revid: int | None = None
    a_bloquer: bool = False
    incident: bool = False  # le retour est fait, pas le message
    page: str = ""  # nouveau titre, si l'action a renommé la page
    message: int | None = None  # version de la page de discussion qui porte le message


def resume_retour(action, auteur, serie, motif):
    """Résumé de modification, ou None pour laisser celui de MediaWiki."""
    precision = motif.resume if motif else ""
    if action is Action.REVOQUER and not precision:
        return None
    lien = f"[[Special:Contributions/{auteur}|{auteur}]] ([[User talk:{auteur}|d]])"
    if action is Action.REVOQUER:
        debut = f"Révocation des modifications de {lien}"
    elif serie.nombre == 1:
        debut = f"Annulation de la [[Special:Diff/{serie.derniere}|modification]] de {lien}"
    else:
        debut = f"Annulation de {serie.nombre} modifications de {lien}"
    return debut + (f" : {precision}" if precision else "")


def message_prevu(demande):
    """Message qui suivra le retour, ou None."""
    if demande.vandalisme:
        return message_vandalisme(demande.modification.page, demande.avertissements)
    return None


def message_accueil(m, personnel=None):
    """Accueil d'un nouveau compte : celui de l'opérateur, sinon celui de frwiki."""
    if personnel:
        return Message(personnel.nom, completer(personnel.message, page=m.page, compte=m.auteur),
                       personnel.motif or RESUME_ACCUEIL)
    modele = "Bienvenue IP méritante" if m.temporaire or m.anonyme else "Bienvenue nouveau"
    return Message(modele, f"{{{{{modele}|{{{{subst:REVISIONUSER}}}}|sign=~~~~}}}}", RESUME_ACCUEIL)


def marquer_relues(client, page, revids, essai):
    """Marque des versions comme relues sur frwiki, pour tous les patrouilleurs."""
    n = len(revids)
    quoi = (f"{n} modifications de «\u00a0{page}\u00a0» marquées comme relues" if n > 1
            else f"«\u00a0{page}\u00a0» marquée comme relue")
    if essai:
        return Bilan(f"Essai, rien n'est publié. {quoi}.")
    faites = 0
    for revid in revids:
        try:
            client.ecrire("patrol", revid=revid)
        except ErreurApi as e:
            if not faites:
                raise
            return Bilan(f"{faites} modification{'s' if faites > 1 else ''} sur {n} de "
                         f"«\u00a0{page}\u00a0» marquée{'s' if faites > 1 else ''} comme "
                         f"relue{'s' if faites > 1 else ''} : {e}.", incident=True)
        faites += 1
    return Bilan(quoi + ".")


@dataclass(frozen=True)
class Envoi:
    """Message déposé seul, sans retour sur la page."""

    compte: str
    message: Message
    avertissements: Avertissements = Avertissements()  # tels qu'affichés à l'opérateur
    accueil: bool = False


def envoyer(client, envoi, essai):
    discussion = f"Discussion utilisateur:{envoi.compte}"
    contenu = source.contenu(client, discussion)
    if envoi.accueil and contenu.strip():
        raise ErreurApi("Ce compte a déjà une page de discussion, rien n'a été envoyé")
    if not envoi.accueil and Avertissements.lire(contenu) != envoi.avertissements:
        raise ErreurApi("Ce compte vient de recevoir un autre message, rien n'a été envoyé")
    nom = f"Message «\u00a0{envoi.message.titre}\u00a0»"
    if essai:
        return Bilan(f"Essai, rien n'est publié. {nom} à «\u00a0{envoi.compte}\u00a0».")
    reponse = client.ecrire("edit", title=discussion, summary=envoi.message.resume,
                            appendtext=("\n\n" if contenu else "") + envoi.message.wikicode)
    return Bilan(f"{nom} envoyé à «\u00a0{envoi.compte}\u00a0».", reponse["edit"].get("newrevid"))


def executer(client, demande, droits, essai):
    """Fait le retour, puis dépose le message éventuel. `essai` : ne publie rien."""
    m, vue = demande.modification, demande.serie
    versions = source.historique(client, m.page)
    serie = source.Serie.depuis_historique(versions, m.revid)
    if serie is None or (serie.base, serie.derniere, serie.au_sommet) != (
        vue.base, vue.derniere, vue.au_sommet
    ):
        raise ErreurApi("La page a changé depuis l'affichage du diff, rien n'a été publié")
    visee = demande.visee
    decision = annuler_seule(droits, m) if demande.seule else choisir_action(droits, serie)
    if decision.action is Action.AUCUNE:
        raise ErreurApi(decision.motif.rstrip("."))

    resume = resume_retour(decision.action, m.auteur, visee, demande.motif)
    message = message_prevu(demande)
    a_bloquer = demande.vandalisme and message is None

    nom_action = decision.action.value
    if essai:
        texte = f"Essai, rien n'est publié. {nom_action} sur «\u00a0{m.page}\u00a0»"
        if message:
            texte += f", puis message «\u00a0{message.titre}\u00a0» à «\u00a0{m.auteur}\u00a0»"
        return Bilan(texte + ".", a_bloquer=a_bloquer)

    if decision.action is Action.REVOQUER:
        options = {"summary": resume} if resume else {}
        reponse = client.ecrire("rollback", title=m.page, user=m.auteur, **options)
        revid = reponse["rollback"].get("revid")
    else:
        reponse = client.ecrire("edit", title=m.page, undo=visee.derniere, undoafter=visee.base,
                                summary=resume, nocreate="1")
        if "nochange" in reponse["edit"]:
            raise ErreurApi("La page est déjà revenue à la version précédente")
        revid = reponse["edit"].get("newrevid")

    fait = f"{nom_action} faite sur «\u00a0{m.page}\u00a0»"
    if not message:
        return Bilan(fait + ".", revid, a_bloquer)
    try:
        # Quelqu'un d'autre a pu écrire à ce compte pendant l'examen du diff.
        if source.avertissements(client, m.auteur) != demande.avertissements:
            return Bilan(f"{fait}. Message non envoyé : «\u00a0{m.auteur}\u00a0» vient d'en recevoir un autre.",
                         revid, incident=True)
        envoye = client.ecrire("edit", title=f"Discussion utilisateur:{m.auteur}",
                               appendtext="\n\n" + message.wikicode, summary=message.resume)
    except ErreurApi as e:
        return Bilan(f"{fait}. Le message n'est pas parti : {e}.", revid, incident=True)
    return Bilan(f"{fait}, message «\u00a0{message.titre}\u00a0» envoyé.", revid,
                 message=envoye["edit"].get("newrevid"))


def nettoyer(client, m, droits, essai):
    """Annule `m` si elle est toujours la dernière version de sa page."""
    serie = source.Serie.depuis_historique(source.historique(client, m.page), m.revid)
    if serie is None or not serie.au_sommet or serie.derniere != m.revid:
        raise ErreurApi("La page a changé entre-temps, rien n'a été publié", "perime")
    return executer(client, Demande(m, serie, Avertissements()), droits, essai)


@dataclass(frozen=True)
class Retablissement:
    """Retour de l'opérateur sur lequel il peut revenir."""

    page: str
    revid: int  # version créée par son retour
    compte: str = ""  # compte prévenu par Vigie
    message: int | None = None  # version de la page de discussion qui porte ce message


def _derniere_version(client, page, revid, operateur):
    """Version `revid` si elle est toujours la dernière de la page, sinon None."""
    versions = source.historique(client, page)
    v = versions[0] if versions else {}
    return v if v.get("revid") == revid and v.get("user") == operateur else None


def retablir(client, r, operateur, essai):
    """Remet en place ce que l'opérateur a annulé, puis retire le message éventuel."""
    version = _derniere_version(client, r.page, r.revid, operateur)
    if not version or not version.get("parentid"):
        raise ErreurApi("La page a changé depuis ton retour, rien n'a été publié", "perime")
    fait = f"Modification remise en place sur «\u00a0{r.page}\u00a0»"
    if essai:
        suite = f", puis message à «\u00a0{r.compte}\u00a0» retiré" if r.message else ""
        return Bilan(f"Essai, rien n'est publié. {fait}{suite}.")
    reponse = client.ecrire(
        "edit", title=r.page, undo=r.revid, undoafter=version["parentid"], nocreate="1",
        summary=f"Annulation de ma [[Special:Diff/{r.revid}|révocation]], faite par erreur")["edit"]
    if "nochange" in reponse:
        raise ErreurApi("Cette modification est déjà en place", "perime")
    revid = reponse.get("newrevid")
    if not r.message:
        return Bilan(fait + ".", revid)
    try:
        _retirer_message(client, r, operateur)
    except ErreurApi as e:
        return Bilan(f"{fait}. Ton message à «\u00a0{r.compte}\u00a0» n'a pas été retiré : {e}.",
                     revid, incident=True)
    return Bilan(f"{fait}, message à «\u00a0{r.compte}\u00a0» retiré.", revid)


def _retirer_message(client, r, operateur):
    page = f"Discussion utilisateur:{r.compte}"
    version = _derniere_version(client, page, r.message, operateur)
    if not version:
        raise ErreurApi("la discussion a changé depuis")
    # Le message a pu créer la page : il n'y a alors aucune version à laquelle revenir.
    retrait = ({"undo": r.message, "undoafter": version["parentid"]} if version.get("parentid")
               else {"text": "", "baserevid": r.message})
    client.ecrire("edit", title=page, nocreate="1", **retrait,
                  summary="Retrait de mon message, envoyé par erreur")
