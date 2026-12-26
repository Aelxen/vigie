"""Balises de frwiki à montrer sur le diff : ce qu'elles apprennent, en français et une seule fois."""

# Outil ou éditeur utilisé, sans intérêt pour juger la modification.
TECHNIQUES = ("app-", "discussiontools", "editcheck-", "editsuggestion-", "visualeditor", "wikieditor",
              "OAuth CID:")
# Déjà dites par la première étiquette, ou par l'état de la modification.
REDITES = {"mw-rollback", "mw-undo", "mw-manual-revert"}
# Du plus précis au plus général : seule la première présente est montrée.
APPAREILS = (
    ("ios app edit", "Application iPhone"), ("android app edit", "Application Android"),
    ("mobile app edit", "Application mobile"), ("advanced mobile edit", "Mobile"),
    ("mobile web edit", "Mobile"), ("mobile edit", "Mobile"),
)
FAMILLES = (("newcomer task", "Tâche pour novices"), ("contenttranslation", "Traduction de contenu"),
            ("sectiontranslation", "Traduction de contenu"))
NOMS = {
    "mw-reverted": "Déjà annulée", "mw-replace": "Contenu remplacé", "mw-blank": "Page blanchie",
    "mw-new-redirect": "Nouvelle redirection", "mw-removed-redirect": "Redirection supprimée",
    "mw-changed-redirect-target": "Redirection modifiée", "mw-recreated": "Page recréée",
    "mw-contentmodelchange": "Modèle de contenu modifié",
    "disambiguator-link-added": "Lien vers une homonymie", "nowiki": "Nowiki dans un article",
    "lol dans un article": "Probable vandalisme", "blanchiment": "Blanchiment partiel",
    "paidedits": "Contribution rémunérée possible", "IA": "IA possible",
    "massmessage-delivery": "MassMessage",
}


def a_montrer(balises):
    """Libellés des étiquettes : le contenu d'abord, l'appareil à la fin."""
    appareils = {b for b, _ in APPAREILS}
    libelles = set()
    for b in balises:
        if b in appareils or b in REDITES or b.startswith(TECHNIQUES):
            continue
        famille = next((nom for debut, nom in FAMILLES if b.startswith(debut)), None)
        libelles.add(famille or NOMS.get(b) or b[:1].upper() + b[1:])
    appareil = next((nom for b, nom in APPAREILS if b in balises), None)
    return sorted(libelles) + ([appareil] if appareil else [])
