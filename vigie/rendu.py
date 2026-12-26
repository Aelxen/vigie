"""Page rendue par frwiki, réduite à ce que Qt sait montrer.

Ni image, ni style, ni script : la mise en forme de la page ne doit ni gêner la lecture en
thème sombre, ni laisser un vandale choisir ce que Vigie va chercher.
"""

import re
from html import escape
from html.parser import HTMLParser

LONGUEUR_MAX = 200_000  # caractères de texte ; au-delà, l'affichage se figerait
GARDEES = {
    "p", "b", "strong", "i", "em", "u", "s", "del", "ins", "small", "big", "sup", "sub", "code",
    "pre", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "li", "dl", "dt", "dd",
    "table", "tr", "td", "th", "caption", "center", "div",
}
SEULES = {"br", "hr"}  # sans balise fermante
VIDES = SEULES | {"img", "link", "meta", "input", "source", "track", "wbr", "area", "col", "base",
                  "embed", "param"}
IGNOREES = {"style", "script", "math", "svg", "audio", "video", "map", "noscript", "template"}
CLASSES_IGNOREES = {"mw-editsection", "navbox", "mw-empty-elt", "mw-cite-backlink", "noprint"}


class _Simplificateur(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.sortie, self.longueur = [], 0
        self.ouvertes = []  # (balise lue, balise écrite ou None)
        self.saut = 0  # profondeur dans un élément laissé de côté

    @property
    def pleine(self):
        return self.longueur > LONGUEUR_MAX

    def handle_starttag(self, balise, attributs):
        a = {k: v or "" for k, v in attributs}
        if self.pleine:
            return
        if balise in VIDES:
            if self.saut:
                return
            if balise in SEULES:
                self.sortie.append(f"<{balise}>")
            elif balise == "img" and "mwe-math" in a.get("class", ""):
                self.sortie.append(escape(a.get("alt", "")))
            return
        if self.saut or self._ignoree(balise, a):
            self.saut += 1
            return
        ecrite = None
        if balise == "a":
            ecrite = "a"
            self.sortie.append(self._lien(a))
        elif balise == "figure":
            ecrite = "p"
            self.sortie.append("<p>[Image] ")
        elif balise in GARDEES:
            ecrite = balise
            cadre = ' border="1" cellspacing="0" cellpadding="5"' if balise == "table" else ""
            fusion = "".join(f' {k}="{a[k]}"' for k in ("colspan", "rowspan")
                             if re.fullmatch(r"\d{1,3}", a.get(k, "")))
            self.sortie.append(f"<{balise}{cadre}{fusion}>")
        self.ouvertes.append((balise, ecrite))

    @staticmethod
    def _ignoree(balise, a):
        style = re.sub(r"\s", "", a.get("style", "")).lower()
        return (balise in IGNOREES or "display:none" in style
                or bool(CLASSES_IGNOREES & set(a.get("class", "").split())))

    @staticmethod
    def _lien(a):
        """Couleur de Wikipédia ; l'adresse d'un lien externe se lit au survol."""
        adresse = a.get("href", "")
        externe = not adresse.startswith(("/wiki/", "/w/", "#", "./"))
        bulle = f' title="{escape(adresse[:300])}"' if externe and adresse else ""
        ton = "@absent@" if "new" in a.get("class", "").split() else "@lien@"
        return f'<a href="#"{bulle} style="color:{ton};text-decoration:none">'

    def handle_startendtag(self, balise, attributs):
        self.handle_starttag(balise, attributs)
        if balise not in VIDES:
            self.handle_endtag(balise)

    def handle_endtag(self, balise):
        if balise in VIDES:
            return
        if self.saut:
            self.saut -= 1
            return
        if not any(lue == balise for lue, _ in self.ouvertes):
            return
        while self.ouvertes:
            lue, ecrite = self.ouvertes.pop()
            if ecrite:
                self.sortie.append(f"</{ecrite}>")
            if lue == balise:
                break

    def handle_data(self, texte):
        if not self.saut and not self.pleine:
            self.longueur += len(texte)
            self.sortie.append(escape(texte).replace("@", "&#64;"))


def simplifier(html):
    """HTML réduit, où `habiller` posera les couleurs."""
    lecteur = _Simplificateur()
    lecteur.feed(html)
    lecteur.close()
    coupee = lecteur.pleine
    for _, ecrite in reversed(lecteur.ouvertes):
        if ecrite:
            lecteur.sortie.append(f"</{ecrite}>")
    if coupee:
        lecteur.sortie.append("<p><b>La suite est trop longue pour cet aperçu.</b></p>")
    return "".join(lecteur.sortie)


def habiller(html, c, note):
    """`c` : couleurs du thème ; `note` : phrase au-dessus de la page."""
    corps = html.replace("@lien@", c["info"]).replace("@absent@", c["eleve"])
    return (f'<p style="color:{c["discret"]}">{escape(note)}</p>'
            f'<div style="line-height:135%">{corps}</div>')
