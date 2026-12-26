"""Lecture du diff de MediaWiki et rendu dans la mise en forme de Vigie.

Le HTML reçu n'est jamais affiché tel quel : on n'en garde que le texte et les
passages marqués, puis on réécrit tout avec échappement.
"""

from dataclasses import dataclass
from html import escape
from html.parser import HTMLParser

from . import mots


@dataclass
class Ligne:
    genre: str  # "repere", "contexte" ou "change"
    avant: list | None = None  # morceaux (texte, marqué), None si le côté est vide
    apres: list | None = None


class _Lecteur(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lignes = []
        self._reperes = []
        self._cotes = {}
        self._contexte = False
        self._cible = None
        self._marque = 0

    def handle_starttag(self, balise, attributs):
        classes = (dict(attributs).get("class") or "").split()
        if balise == "tr":
            self._reperes, self._cotes, self._contexte = [], {}, False
        elif balise == "td":
            self._marque = 0
            self._cible = None
            if "diff-lineno" in classes:
                self._cible = []
                self._reperes.append(self._cible)
            elif "diff-marker" in classes or "diff-empty" in classes:
                pass
            elif "diff-side-deleted" in classes or "diff-side-added" in classes:
                self._contexte = "diff-context" in classes
                self._cible = []
                cote = "avant" if "diff-side-deleted" in classes else "apres"
                self._cotes[cote] = self._cible
        elif balise in ("ins", "del"):
            self._marque += 1

    def handle_endtag(self, balise):
        if balise in ("ins", "del"):
            self._marque = max(0, self._marque - 1)
        elif balise == "td":
            self._cible = None
        elif balise == "tr":
            if self._reperes:
                self.lignes.append(Ligne("repere", *(self._reperes + [None])[:2]))
            elif self._cotes:
                genre = "contexte" if self._contexte else "change"
                self.lignes.append(
                    Ligne(genre, self._cotes.get("avant"), self._cotes.get("apres"))
                )

    def handle_data(self, texte):
        if self._cible is not None and texte:
            self._cible.append((texte, self._marque > 0))


def analyser(html):
    lecteur = _Lecteur()
    lecteur.feed(html)
    lecteur.close()
    return lecteur.lignes


def page_creee(texte):
    """Lignes d'une page nouvelle : tout est ajouté."""
    return [Ligne("change", None, [(t, False)]) for t in texte.split("\n") if t.strip()]


def _decouper(morceaux, passages):
    """Morceaux (texte, marqué, surveillé), coupés aux bords des `passages`."""
    bords = sorted({x for debut, fin, _ in passages for x in (debut, fin)})
    sortie, position = [], 0
    for texte, marque in morceaux:
        coupes = [0, *(b - position for b in bords if 0 < b - position < len(texte)), len(texte)]
        for i, j in zip(coupes, coupes[1:]):
            surveille = any(d <= position + i < f for d, f, _ in passages)
            sortie.append((texte[i:j], marque, surveille))
        position += len(texte)
    return sortie


def _morceaux(morceaux, fond, encre, passages=(), c=None, trait=""):
    """`trait` : souligne ou barre aussi les passages marqués, pour qui distingue mal les couleurs."""
    sortie = []
    # Un paragraphe entièrement marqué se lit mieux sur la seule teinte de fond.
    partiel = any(not marque and texte.strip() for texte, marque in morceaux)
    trait = f";text-decoration:{trait}" if trait else ""
    for texte, marque, surveille in _decouper(morceaux, passages):
        propre = escape(texte)
        if surveille:
            propre = (
                f'<span style="background-color:{c["moyen"]};color:{c["panneau"]};'
                f'font-weight:600">{propre}</span>'
            )
        elif marque and partiel:
            propre = (
                f'<span style="background-color:{fond};color:{encre};font-weight:600{trait}">'
                f"{propre}</span>"
            )
        sortie.append(propre)
    return "".join(sortie) or "&nbsp;"


def en_html(lignes, c, cote_a_cote=True, surveilles=()):
    """`c` : couleurs du thème (voir styles.py). `surveilles` : mots à faire ressortir."""
    if not lignes:
        return f'<p style="color:{c["discret"]}">Aucune différence de texte.</p>'
    largeur = "49%" if cote_a_cote else "97%"
    police = f";font-family:{c['diff_police']}" if c.get("diff_police") else ""

    def cellule(morceaux, cle, signe, passages=()):
        """Deux colonnes : le signe, puis le texte."""
        if morceaux is None:
            return "<td></td><td></td>"
        if cle is None:
            fond, corps = "", _morceaux(morceaux, "", "")
            encre = c["discret"]
        else:
            fond = f'bgcolor="{c[cle]}"'
            trait = ("line-through" if cle == "retrait" else "underline") if c.get("diff_traits") else ""
            corps = _morceaux(morceaux, c[cle + "_vif"], c[cle + "_encre"], passages, c, trait)
            encre = c["texte"]
        bord = f'bgcolor="{c[cle + "_marge"]}"' if cle else ""
        encre_signe = c["discret"] if not cle or c[cle + "_marge"] == c[cle] else c[cle + "_encre"]
        marge = (
            f'<td {bord} width="1%" style="padding:7px 0 7px 10px">'
            f'<span style="color:{encre_signe}">{signe or "&nbsp;"}</span></td>'
        )
        return (
            f'{marge}<td {fond} width="{largeur}" style="padding:7px 12px 7px 8px">'
            f'<p style="margin:0;line-height:135%;color:{encre}{police}">{corps}</p></td>'
        )

    def avant(m):
        return cellule(m, "retrait", "−")

    def apres(ligne):
        return cellule(ligne.apres, "ajout", "+", mots.ajoutes(ligne, surveilles))

    petit = 9 * c.get("diff_taille", 100) / 100
    vide = '<td width="6" style="font-size:1pt"></td>'  # gouttière entre les deux versions
    colonnes = 5 if cote_a_cote else 2
    rangs = []
    for n, ligne in enumerate(lignes):
        if ligne.genre == "repere":
            repere = _morceaux(ligne.apres or ligne.avant or [], "", "")
            haut = 4 if n == 0 else 20
            rangs.append(
                f'<tr><td colspan="{colonnes}" style="padding:{haut}px 0 6px 10px">'
                f'<span style="color:{c["discret"]};font-size:{petit:.1f}pt;font-weight:600">'
                f"{repere}</span></td></tr>"
            )
        elif cote_a_cote:
            if ligne.genre == "contexte":
                gauche, droite = cellule(ligne.avant, None, ""), cellule(ligne.apres, None, "")
            else:
                gauche, droite = avant(ligne.avant), apres(ligne)
            rangs.append(f"<tr>{gauche}{vide}{droite}</tr>")
        elif ligne.genre == "contexte":
            rangs.append(f"<tr>{cellule(ligne.apres, None, '')}</tr>")
        else:
            if ligne.avant is not None:
                rangs.append(f"<tr>{avant(ligne.avant)}</tr>")
            if ligne.apres is not None:
                rangs.append(f"<tr>{apres(ligne)}</tr>")
    return (
        '<table width="100%" cellspacing="0" cellpadding="0" border="0">'
        + "".join(rangs) + "</table>"
    )
