"""File des modifications à examiner. Aucune dépendance à l'interface."""

import time
from datetime import datetime, timedelta, timezone

from .filtres import Filtres
from .risque import evaluer
from .suivis import Suivis

TAILLE_MAX = 400
AGE_MAX = timedelta(hours=2)
ATTENTE_AUTEUR = 20  # secondes ; au-delà, la ligne est montrée sans connaître le compte
DELAI_REPLICATION = 30  # une version toute fraîche peut manquer sur certains serveurs


class FileAttente:
    def __init__(self):
        self.modifications = {}  # revid -> Modification
        self.de_cote = {}  # revid -> Modification gardée dans un onglet, hors de la liste
        self.auteurs = {}  # nom -> Auteur
        self.annulees = {}  # compte -> modifications annulées dans les dernières 24 heures
        self.ignores = set()
        self.suivis = Suivis()
        self.robots = False  # garder aussi les modifications des robots
        self.reunir = True  # une ligne pour toutes les modifications d'un compte à la suite
        self._connus = {}  # revid -> date, pour ne pas reprendre une ligne déjà lue
        self._risques = {}
        self.createurs = {}  # page récente -> compte qui l'a créée et reste seul à la modifier
        self.passages = {}  # page -> dernière modification reçue, tous comptes confondus
        self._arrivees = {}  # revid -> instant d'entrée dans la file

    def ajouter(self, entrees):
        """Intègre des lignes de recentchanges ; renvoie les nouvelles à noter."""
        nouvelles = []
        for m in sorted(entrees, key=lambda e: e.revid):
            if m.revid in self._connus:
                continue
            self._connus[m.revid] = m.date
            self.passages[m.page] = m
            self._reperer_creation(m)
            self._recouvrir(m)
            if m.robot and not self.robots or m.deja_annulee or m.auteur in self.ignores:
                continue
            self.modifications[m.revid] = m
            self._arrivees[m.revid] = time.monotonic()
            nouvelles.append(m)
        self._elaguer()
        return [m for m in nouvelles if m.revid in self.modifications]

    def _reperer_creation(self, m):
        """Une retouche du créateur se lit avec la création, si le diff les réunit."""
        if m.creation:
            self.createurs[m.page] = m.auteur
        elif self.createurs.get(m.page) == m.auteur:
            m.creation = self.reunir
        else:
            self.createurs.pop(m.page, None)

    def noter_creations(self, creations):
        """Ajoute des pages créées avant l'ouverture de Vigie."""
        self.createurs = dict(creations) | self.createurs
        if self.reunir:
            self._marquer_creations()

    def _marquer_creations(self):
        for m in self.modifications.values():
            if self.createurs.get(m.page) == m.auteur:
                m.creation = True

    def passer(self, entrees):
        """Tient des modifications pour déjà lues, sans les proposer."""
        for m in entrees:
            self._connus[m.revid] = m.date

    def _recouvrir(self, nouvelle):
        """Met à jour les entrées de la même page, antérieures à `nouvelle`."""
        for ancienne in list(self.modifications.values()):
            if ancienne.page != nouvelle.page or ancienne.revid >= nouvelle.revid:
                continue
            if ancienne.auteur == nouvelle.auteur and not self.reunir:
                continue  # chacune garde sa ligne et son diff
            if ancienne.auteur == nouvelle.auteur and not ancienne.recouverte:
                # Même série : le diff cumulé la montre en entier. Le pire score
                # est conservé, sinon une retouche anodine cacherait la première.
                nouvelle.ores = _pire(ancienne.ores, nouvelle.ores)
                nouvelle.revocation = _pire(ancienne.revocation, nouvelle.revocation)
                nouvelle.mots = nouvelle.mots or ancienne.mots  # en attendant de relire le diff
                nouvelle.creation = nouvelle.creation or ancienne.creation
                nouvelle.absorbees = [*ancienne.absorbees, ancienne]
                ancienne.absorbees = []
                self.retirer(ancienne.revid)
            elif nouvelle.est_retour:
                self.retirer(ancienne.revid)
            else:
                ancienne.recouverte = True

    def regler_reunion(self, reunir):
        """Réunit les modifications d'un même compte, ou rend sa ligne à chacune."""
        if reunir == self.reunir:
            return
        self.reunir = reunir
        if reunir:
            for m in sorted(self.modifications.values(), key=lambda m: m.revid):
                self._recouvrir(m)
            self._marquer_creations()
        else:
            for m in [*self.modifications.values(), *self.de_cote.values()]:
                for x in m.absorbees:
                    x.creation = not x.parent
                    self.modifications[x.revid] = x
                m.absorbees = []
                m.creation = not m.parent
        self._risques.clear()

    def retirer_serie(self, m, derniere):
        """Retire ce que la révocation de la série de `m` vient d'annuler."""
        for x in list(self.modifications.values()):
            if x.page == m.page and x.auteur == m.auteur and x.revid <= derniere:
                self.retirer(x.revid)

    def _retirer_annulees(self, retour):
        for ancienne in list(self.modifications.values()):
            if (ancienne.page == retour.page and ancienne.revid < retour.revid
                    and ancienne.auteur != retour.auteur):
                self.retirer(ancienne.revid)

    def _elaguer(self):
        maintenant = datetime.now(timezone.utc)
        for m in list(self.modifications.values()):
            if maintenant - m.date > AGE_MAX:
                self.retirer(m.revid)
        exces = len(self.modifications) - TAILLE_MAX
        if exces > 0:
            moins_risquees = sorted(
                self.modifications.values(), key=lambda m: (
                    self.suivis.suit(m), not self.suivis.masque(m), self.risque(m).score, m.revid)
            )
            for m in moins_risquees[:exces]:
                self.retirer(m.revid)
        limite = maintenant - AGE_MAX * 2
        self._connus = {k: d for k, d in self._connus.items() if d > limite}
        self.passages = {p: m for p, m in self.passages.items() if m.date > limite}

    def _presente_depuis(self, m):
        return time.monotonic() - self._arrivees.get(m.revid, float("-inf"))

    def retirer(self, revid):
        self._risques.pop(revid, None)
        self._arrivees.pop(revid, None)
        return self.modifications.pop(revid, None)

    def remettre(self, m):
        self.de_cote.pop(m.revid, None)
        self.modifications[m.revid] = m

    def retablir(self, modifications):
        """Annule un retrait en bloc ; ce qui a été dépassé entre-temps le reste."""
        for m in modifications:
            if m.supprimee or m.auteur in self.ignores or self.suite(m):
                continue
            self.remettre(m)
            m.recouverte = m.recouverte or any(
                x.page == m.page and x.revid > m.revid for x in self.modifications.values())

    def mettre_de_cote(self, m):
        self.retirer(m.revid)
        self.de_cote[m.revid] = m

    def trouver(self, revid):
        return self.modifications.get(revid) or self.de_cote.get(revid)

    def suite(self, m):
        """Modification plus récente du même compte, que le diff de `m` réunirait, ou None."""
        if not self.reunir:
            return None
        return max((x for x in self.modifications.values()
                    if x.page == m.page and x.auteur == m.auteur and x.revid > m.revid),
                   key=lambda x: x.revid, default=None)

    def passage(self, m):
        """Dernière modification de la page si un autre compte l'a faite après `m`, ou None."""
        p = self.passages.get(m.page)
        return p if p and p.revid > m.revid and p.auteur != m.auteur else None

    def ignorer(self, nom):
        self.ignores.add(nom)
        for m in list(self.modifications.values()):
            if m.auteur == nom:
                self.retirer(m.revid)

    def noter_auteurs(self, auteurs):
        for a in auteurs:
            self.auteurs[a.nom] = a
        self._risques.clear()

    def noter_score(self, revid, probabilite):
        m = self.trouver(revid)
        if m:
            m.revocation = _pire(m.revocation, probabilite)
            self._risques.pop(revid, None)

    def noter_mots(self, m, trouves):
        """Garde les mots surveillés du diff de `m` ; vrai si le score a changé."""
        if m.mots == trouves:
            return False
        m.mots = trouves
        self._risques.pop(m.revid, None)
        return True

    def oublier_mots(self):
        """La liste des mots a changé : les diffs seront relus."""
        for m in [*self.modifications.values(), *self.de_cote.values()]:
            for x in [m, *m.absorbees]:
                x.mots = ()
        self._risques.clear()

    def actualiser(self, revisions, disparues=()):
        """Applique les balises et scores relus ; retire ce qui est déjà réglé."""
        for v in revisions:
            m = self.trouver(v["revid"])
            if not m:
                continue
            m.balises = frozenset(v.get("tags", ()))
            m.ores = _pire(m.ores, v.get("ores"))
            if v.get("taille") is not None:
                m.taille_avant, m.taille_apres = v["taille"] - m.ecart, v["taille"]
            self._risques.pop(m.revid, None)
            if m.deja_annulee:
                self.retirer(m.revid)
            elif m.est_retour:  # source sans balises : on ne l'apprend qu'ici
                self._retirer_annulees(m)
        for revid in disparues:
            m = self.trouver(revid)
            if m and self._presente_depuis(m) > DELAI_REPLICATION:
                m.supprimee = True
                self.retirer(revid)

    def noter_suppressions(self, suppressions):
        """Retire les pages supprimées ; une page recréée depuis reste."""
        for page, date in suppressions:
            for m in [*self.modifications.values(), *self.de_cote.values()]:
                if m.page == page and m.date <= date:
                    m.supprimee = True
                    self.retirer(m.revid)

    def risque(self, m):
        if m.revid not in self.modifications:
            return evaluer(m, self.auteurs.get(m.auteur))
        if m.revid not in self._risques:
            self._risques[m.revid] = evaluer(m, self.auteurs.get(m.auteur))
        return self._risques[m.revid]

    def visibles(self, par_risque=True, filtres=None):
        filtres = filtres or Filtres()
        choix = []
        for m in self.modifications.values():
            if self.suivis.suit(m):  # montrée malgré les filtres
                choix.append(m)
                continue
            if self.suivis.masque(m) or not filtres.page(m):
                continue
            auteur = self.auteurs.get(m.auteur)
            if self._presente_depuis(m) < ATTENTE_AUTEUR and filtres.doit_attendre(m, auteur):
                continue
            if filtres.compte(m, auteur) and self.risque(m).score >= filtres.score_min:
                choix.append(m)
        if par_risque:
            choix.sort(key=lambda m: (self.suivis.suit(m), self.risque(m).score, m.revid),
                       reverse=True)
        else:
            choix.sort(key=lambda m: (self.suivis.suit(m), m.revid), reverse=True)
        return choix


def _pire(a, b):
    connus = [x for x in (a, b) if x is not None]
    return max(connus) if connus else None
