"""Couleurs de l'interface : styles, couleur d'accent et couleurs du diff.

L'interface reste neutre : la couleur est réservée au risque, au diff et à l'état du flux.
La couleur d'accent, facultative, ne touche que les boutons actifs et la sélection.
"""

CLAIR = {
    "sombre": False, "contour": False,  # filet autour des panneaux
    "fond": "#eceef1", "panneau": "#ffffff", "carte": "#f5f6f8", "haut": "#e6e9ed",
    "survol": "#f0f2f4", "trait": "#e0e3e8", "texte": "#15181d", "discret": "#5a6370",
    "primaire": "#15181d", "sur_primaire": "#ffffff", "focus": "#2f66d6",
    "choisi": "#e6e9ed", "segment": "#ffffff",  # ligne ou onglet choisi, vue choisie
    "eleve": "#c4281c", "eleve_fond": "#fce9e6", "moyen": "#8f5600", "moyen_fond": "#fbefd9",
    "faible": "#3f6b54", "faible_fond": "#e6f1ea",
    "info": "#1f5fbf", "info_fond": "#e4eefb", "direct": "#1f9254",
    "violet": "#7a45c8", "turquoise": "#0b7f8a", "orange": "#c75a00",
    "retrait": "#fdf1ec", "retrait_vif": "#f8c9b8", "retrait_encre": "#8a2a0d",
    "bulle": "#15181d", "bulle_trait": "#15181d", "sur_bulle": "#ffffff",
    "bulle_survol": "#343a42",
    "violet_fond": "#efe8fa",
    "ligne_info": "#eef5fd", "ligne_violet": "#f5f0fc",  # fonds de la liste
    "octets_plus": "#006400", "octets_moins": "#8b0000",  # comme sur Wikipédia
    "ajout": "#ebf5fd", "ajout_vif": "#b4daf6", "ajout_encre": "#0b4672",
    "retrait_marge": "#fdf1ec", "ajout_marge": "#ebf5fd",  # derrière les signes − et +
}
SOMBRE = {
    "sombre": True, "contour": False,
    "fond": "#0c0e11", "panneau": "#15181c", "carte": "#1c2025", "haut": "#292e35",
    "survol": "#1a1e22", "trait": "#282d34", "texte": "#eceef1", "discret": "#99a2ae",
    "primaire": "#f0f2f5", "sur_primaire": "#101317", "focus": "#7ba6ff",
    "choisi": "#292e35", "segment": "#292e35",
    "eleve": "#ff7a6e", "eleve_fond": "#3d1f1d", "moyen": "#f0b252", "moyen_fond": "#37290f",
    "faible": "#86b89b", "faible_fond": "#1b2d24",
    "info": "#82b4ff", "info_fond": "#17294a", "direct": "#4fce88",
    "violet": "#b99aff", "turquoise": "#4fd0d9", "orange": "#ff9d4d",
    "retrait": "#2b1c18", "retrait_vif": "#71341f", "retrait_encre": "#ffcdb8",
    "bulle": "#262b32", "bulle_trait": "#454d58", "sur_bulle": "#eceef1",
    "bulle_survol": "#39404a",
    "violet_fond": "#2b2145",
    "ligne_info": "#132033", "ligne_violet": "#201a30",
    "octets_plus": "#6fc58f", "octets_moins": "#f0948b",
    "ajout": "#142534", "ajout_vif": "#1d5480", "ajout_encre": "#c4e4fc",
    "retrait_marge": "#2b1c18", "ajout_marge": "#142534",
}
PAPIER = {
    **CLAIR,
    "fond": "#e9e1d0", "panneau": "#fbf6ea", "carte": "#f4ecdb", "haut": "#e8dec8",
    "survol": "#f3ebda", "trait": "#ded2b9", "texte": "#2b2419", "discret": "#695c46",
    "primaire": "#3a3022", "sur_primaire": "#fbf6ea", "focus": "#8a5a1c",
    "choisi": "#e8dec8", "segment": "#fbf6ea",
    "eleve": "#b3261a", "eleve_fond": "#f7ddd2", "moyen": "#855000", "moyen_fond": "#f6e3bd",
    "faible": "#3f6446", "faible_fond": "#e0ebd3",
    "info": "#285a9e", "info_fond": "#dfe6ea", "violet_fond": "#ebdfec",
    "ligne_info": "#eef0ea", "ligne_violet": "#f4eae8",
    "retrait": "#f8e6d8", "retrait_marge": "#f8e6d8",
    "ajout": "#e6eeee", "ajout_marge": "#e6eeee", "ajout_vif": "#b3d3e2",
    "bulle": "#2b2419", "bulle_trait": "#2b2419", "sur_bulle": "#fbf6ea", "bulle_survol": "#4a3f2e",
}
NUIT = {
    **SOMBRE,
    "contour": True,
    "fond": "#000000", "panneau": "#000000", "carte": "#101214", "haut": "#1f2327",
    "survol": "#121416", "trait": "#262a2f", "texte": "#dfe2e6", "discret": "#8f98a4",
    "choisi": "#1f2327", "segment": "#262a2f",
    "ligne_info": "#0a1626", "ligne_violet": "#171126",
    "retrait": "#21120e", "retrait_marge": "#21120e", "ajout": "#0a1a28", "ajout_marge": "#0a1a28",
    "bulle": "#1b1f24",
}
CONTRASTE_CLAIR = {
    **CLAIR,
    "contour": True,
    "fond": "#e4e7eb", "carte": "#f2f3f5", "haut": "#d8dce2", "trait": "#5f6875",
    "texte": "#000000", "discret": "#343b45", "primaire": "#000000", "focus": "#0039b3",
    "choisi": "#cfd9ea",
    "eleve": "#8f0f06", "moyen": "#5e3800", "faible": "#1d4a31", "info": "#0a3f8c",
    "violet": "#51249a", "turquoise": "#00505a", "orange": "#7d3500", "direct": "#0a5c2f",
    "retrait_vif": "#f3a88e", "retrait_encre": "#5a1500",
    "ajout_vif": "#8cc6f0", "ajout_encre": "#002d52",
    "octets_plus": "#004d00", "octets_moins": "#7a0000",
}
CONTRASTE_SOMBRE = {
    **SOMBRE,
    "contour": True,
    "fond": "#000000", "panneau": "#000000", "carte": "#14171a", "haut": "#30363d",
    "survol": "#1b1f23", "trait": "#8d96a2", "texte": "#ffffff", "discret": "#ccd3dc",
    "primaire": "#ffffff", "sur_primaire": "#000000", "focus": "#9dc0ff",
    "choisi": "#2a3a57", "segment": "#3a424b",
    "eleve": "#ffa79e", "moyen": "#ffcb7a", "faible": "#a9dcbd", "info": "#a9ccff",
    "violet": "#d2bfff", "turquoise": "#7be6ee", "orange": "#ffbb7d", "direct": "#7be6a8",
    "retrait_vif": "#8a3b20", "retrait_encre": "#ffffff",
    "ajout_vif": "#1f6296", "ajout_encre": "#ffffff",
    "bulle_trait": "#8d96a2",
    "octets_plus": "#93e0ae", "octets_moins": "#ffb3ac",
}

STYLES = {"clair": CLAIR, "papier": PAPIER, "contraste_clair": CONTRASTE_CLAIR,
          "sombre": SOMBRE, "nuit": NUIT, "contraste_sombre": CONTRASTE_SOMBRE}
NOMS_STYLES = [
    ("Celui du système", "systeme"), ("Clair", "clair"), ("Papier, clair et chaud", "papier"),
    ("Contraste élevé, clair", "contraste_clair"), ("Sombre", "sombre"),
    ("Nuit, noir complet", "nuit"), ("Contraste élevé, sombre", "contraste_sombre")]
CONTRASTES = {"contraste_clair": "contraste_sombre", "contraste_sombre": "contraste_clair"}

# Ni rouge ni orange : ils désignent le risque.
ACCENTS = {  # clé -> nom, couleur sur fond clair, couleur sur fond sombre
    "style": ("Celle du style", "", ""),
    "bleu": ("Bleu", "#1d57b8", "#8ab4ff"),
    "turquoise": ("Turquoise", "#0a6570", "#5fd0da"),
    "vert": ("Vert", "#22693f", "#7fd3a0"),
    "violet": ("Violet", "#6a3bb5", "#bda3ff"),
    "rose": ("Rose", "#a02c6d", "#f29ac6"),
}

DIFFS = {  # clé -> nom, couleurs sur fond clair, couleurs sur fond sombre
    "vigie": ("Celles de Vigie", {}, {}),
    "wikipedia": ("Celles de Wikipédia", {
        "retrait": "", "retrait_marge": "#ffe49c", "retrait_vif": "#ffe49c", "retrait_encre": "#202122",
        "ajout": "", "ajout_marge": "#a3d3ff", "ajout_vif": "#a3d3ff", "ajout_encre": "#202122",
    }, {
        "retrait": "", "retrait_marge": "#453217", "retrait_vif": "#453217", "retrait_encre": "#f8f9fa",
        "ajout": "", "ajout_marge": "#233566", "ajout_vif": "#233566", "ajout_encre": "#f8f9fa",
    }),
    # Orange et bleu restent distincts dans toutes les formes courantes de daltonisme ; le
    # trait dit la même chose sans couleur.
    "daltoniens": ("Pour daltoniens", {
        "retrait": "#fff1dc", "retrait_marge": "#f2b35e", "retrait_vif": "#ffc870",
        "retrait_encre": "#3d2500",
        "ajout": "#e3f0fb", "ajout_marge": "#7db8e8", "ajout_vif": "#94c9f2", "ajout_encre": "#00294a",
    }, {
        "retrait": "#2a1d08", "retrait_marge": "#7d5200", "retrait_vif": "#855700",
        "retrait_encre": "#fff3df",
        "ajout": "#0b1f33", "ajout_marge": "#0a568f", "ajout_vif": "#0a5c99", "ajout_encre": "#eaf5ff",
    }),
}
TAILLES_DIFF = (85, 100, 115, 130, 150)  # en pourcentage
POLICES = {  # clé -> nom, police
    "style": ("Celle de Vigie", ""),
    "empattements": ("À empattements", "Georgia, 'Liberation Serif', 'DejaVu Serif', serif"),
    "fixe": ("À chasse fixe",
             "'Cascadia Mono', Consolas, Menlo, 'DejaVu Sans Mono', monospace"),
}

ORIGINE = {"theme": "systeme", "accent": "style", "diff_couleurs": "vigie", "diff_taille": 100,
           "diff_police": "style"}
PERMIS = {"theme": [cle for _, cle in NOMS_STYLES], "accent": ACCENTS, "diff_couleurs": DIFFS,
          "diff_taille": TAILLES_DIFF, "diff_police": POLICES}


def verifier(r):
    """Remplace dans `r` chaque choix inconnu, venu d'une autre version par exemple."""
    for champ, permis in PERMIS.items():
        if r[champ] not in permis:
            r[champ] = ORIGINE[champ]


def melanger(a, b, part):
    """Couleur faite de `part` de `a`, et de `b` pour le reste."""
    paires = ((int(a[i:i + 2], 16), int(b[i:i + 2], 16)) for i in (1, 3, 5))
    return "#" + "".join(f"{round(x * part + y * (1 - part)):02x}" for x, y in paires)


def composer(choix, sombre_systeme=False):
    """Toutes les couleurs pour ces `choix`, dont les clés sont celles d'`ORIGINE`."""
    choix = {**ORIGINE, **choix}
    style = choix["theme"]
    if style == "systeme":
        style = "sombre" if sombre_systeme else "clair"
    c = dict(STYLES[style])
    rang = 2 if c["sombre"] else 1
    if accent := ACCENTS[choix["accent"]][rang]:
        c.update(primaire=accent, focus=accent,
                 sur_primaire="#0b0d10" if c["sombre"] else "#ffffff",
                 choisi=melanger(accent, c["panneau"], 0.18 if c["sombre"] else 0.16))
        c["segment"] = c["choisi"]
    c.update({k: v or c["panneau"] for k, v in DIFFS[choix["diff_couleurs"]][rang].items()})
    c["diff_traits"] = choix["diff_couleurs"] == "daltoniens"
    c["diff_taille"] = choix["diff_taille"]
    c["diff_police"] = POLICES[choix["diff_police"]][1]
    return c
