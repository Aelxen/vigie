"""Modification affichée, onglets et fiches du compte."""

import time
from html import escape

from PySide6.QtCore import QTimer
from PySide6.QtGui import QTextLength, QTextTable

from . import balises, genres, journal, mots, raccourcis, source
from .api import LimiteAtteinte
from .composants import Puce, vider
from .diff import en_html
from .liste import ModeleListe, ecart, il_y_a
from .modele import AUTEUR_MASQUE, lire_date, retour_apres, retour_juste_avant
from .raccourcis import avec
from .rendu import habiller
from .suivis import Suivis
from .volet import VERSIONS_MONTREES

ONGLETS_MAX = 12
AVANCE = 3  # diffs chargés d'avance
DUREE_AVANCE = 300  # secondes ; au-delà, l'opérateur est sans doute parti
FRAICHEUR = 60  # durée de validité d'un dossier préchargé, en secondes


class Lecture:
    """Partie de `Fenetre`, qui réunit toutes ces classes."""

    # --- contributions du compte ----------------------------------------------

    def _lire_contributions(self, m):
        self._lire_du_compte(
            m, self.contributions, "contributions",
            lambda: source.contributions(self.client, m.auteur, m.temporaire),
            lambda liste: self.volet.montrer_contributions(m, liste))

    def _lire_filtres(self, m):
        self._lire_du_compte(m, self.filtres, "filtres déclenchés",
                             lambda: source.filtres(self.client, m.auteur),
                             self.volet.montrer_filtres)

    def _ouvrir_filtre(self, declenchement):
        if declenchement:
            self._ouvrir(title=f"Special:AbuseLog/{declenchement.numero}")
        elif self.courante:
            self._ouvrir(title="Special:AbuseLog", wpSearchUser=self.courante.auteur)

    def _lire_du_compte(self, m, cache, quoi, lire, montrer):
        """Montre ce que `lire` donne du compte affiché, lu au plus une fois par minute."""
        garde = cache.get(m.auteur)
        montrer(garde and garde[1])
        if (m.auteur == AUTEUR_MASQUE or not self.client.identifie
                or garde and time.monotonic() - garde[0] < FRAICHEUR):
            return

        def recevoir(liste):
            cache[m.auteur] = (time.monotonic(), liste)
            while len(cache) > 50:
                cache.pop(next(iter(cache)))
            if self.courante is m:
                montrer(liste)

        self.executeur.lancer(
            lire, recevoir,
            lambda e: journal.noter("Compte", f"{quoi} de {m.auteur} : lecture impossible, {e}",
                                    "moyen"), priorite=1)

    # --- onglets --------------------------------------------------------------

    def _menu_ligne(self, point):
        index = self.vue.indexAt(point)
        if not index.isValid():
            return
        m = index.data(ModeleListe.ROLE)
        menu = self._menu()
        menu.addAction("Garder dans un onglet").triggered.connect(lambda: self._garder_onglet(m))
        if m.auteur != AUTEUR_MASQUE:
            nom = m.auteur.replace("&", "&&")
            menu.addAction(f"Masquer «\u00a0{nom}\u00a0»").triggered.connect(
                lambda: self._masquer(m))
        page = m.page.replace("&", "&&")
        menu.addAction(f"Masquer la page «\u00a0{page}\u00a0»").triggered.connect(
            lambda: self._masquer(m, "pages_masquees"))
        menu.exec(self.vue.viewport().mapToGlobal(point))
        menu.deleteLater()

    def _ouvrir_onglet(self):
        """Ouvre et affiche la suivante de la liste ; l'onglet quitté garde son contenu."""
        en_flux = self.en_flux if self.onglet else self.courante
        rang = self.modele.rang(en_flux.revid) if en_flux else -1
        lignes = self.modele.lignes
        # Après celle du flux, sinon la plus haute de la liste.
        suivantes = lignes[rang + 1:] + lignes[:max(0, rang)]
        if not suivantes:
            self.annonce.montrer("Rien d'autre à ouvrir dans la liste pour l'instant.")
            return
        self._ouvrir_dans_onglet(suivantes[0])

    def _ouvrir_dans_onglet(self, m):
        m = self.file.trouver(m.revid) or m
        if not any(x is m for x in self.onglets):
            self._garder_onglet(m)
        if any(x is m for x in self.onglets):  # sauf si le nombre d'onglets est atteint
            self._afficher_onglet(m)

    def _garder_onglet(self, m):
        """Sort `m` de la liste vers un onglet, sans changer ce qui est affiché."""
        if not m or m is self.onglet:
            return
        if len(self.onglets) >= ONGLETS_MAX:
            self.annonce.montrer(f"{ONGLETS_MAX} onglets au plus. Fermes-en un d'abord.")
            return
        rang = max(0, self.modele.rang(m.revid))
        self.file.mettre_de_cote(m)
        self.onglets.append(m)
        self.barre_onglets.regler(self.onglets, self.onglet)
        if self.en_flux is m:
            self.en_flux = None
        if self.courante is m:  # le flux passe à la suivante
            self._quitter_puis(rang)
        else:
            self._actualiser_liste()

    def _afficher_onglet(self, m):
        """Affiche l'onglet de `m`, ou le flux si `m` vaut None."""
        if m is self.onglet:
            return
        if self.onglet is None:
            self.en_flux = self.courante
        self._basculer_vers(m)

    def _basculer_vers(self, m):
        self.onglet = m
        self.barre_onglets.regler(self.onglets, m)
        cible = m or self.en_flux
        if m is None:
            self.en_flux = None
        self._montrer(cible)
        self._actualiser_liste()

    def _fermer_onglet(self, m):
        i = next(i for i, x in enumerate(self.onglets) if x is m)
        del self.onglets[i]
        self.file.de_cote.pop(m.revid, None)
        self.parcours = [x for x in self.parcours if x.revid != m.revid][-99:] + [m]
        if self.onglet is m:
            self._basculer_vers(self.onglets[min(i, len(self.onglets) - 1)]
                                if self.onglets else None)
        else:
            self.barre_onglets.regler(self.onglets, self.onglet)
            self._actualiser_commandes()

    def _fermer_affiche(self):
        if self.onglet:
            self._fermer_onglet(self.onglet)

    def _suivante(self):
        if self.onglet:
            self._fermer_onglet(self.onglet)
            return
        if not self.courante:
            self._aller_au_rang(0)
            return
        m = self.courante
        rang = max(0, self.modele.rang(m.revid))
        self.parcours = [x for x in self.parcours if x.revid != m.revid][-99:] + [m]
        self.file.retirer(m.revid)
        self._quitter_puis(rang)

    def _vider_liste(self):
        """Retire ce que la liste montre. Les onglets et ce que les filtres cachent restent."""
        retirees = list(self.modele.lignes)
        if not retirees:
            return
        for m in retirees:
            self.file.retirer(m.revid)
        if self.onglet:
            self.en_flux = None
            self._actualiser_liste()
        else:
            self._quitter_puis(0)

        def retablir():
            self.file.retablir(retirees)
            self._actualiser_liste()

        n = len(retirees)
        self.annonce.montrer("1 modification retirée de la liste." if n == 1
                             else f"{n} modifications retirées de la liste.", "Annuler", retablir)

    def _quitter_puis(self, rang):
        """Actualise la liste sans sélection, puis choisit la ligne `rang`."""
        self.courante = None
        self._actualiser_liste()
        self._aller_au_rang(rang)

    def _precedente(self):
        if not self.parcours:
            return
        m = self.parcours.pop()
        self.file.remettre(m)
        if self.onglet:
            self.onglet = None
            self.barre_onglets.regler(self.onglets, None)
        self._montrer(m)
        self._actualiser_liste()
        rang = self.modele.rang(m.revid)
        if rang >= 0:
            self.vue.scrollTo(self.modele.index(rang))

    def _ignorer(self):
        if self.onglet:
            self.file.ignorer(self.onglet.auteur)
            self._fermer_onglet(self.onglet)
            self._actualiser_liste()
            return
        rang = max(0, self.modele.rang(self.courante.revid))
        self.file.ignorer(self.courante.auteur)
        self._quitter_puis(rang)

    def _masquer(self, m, genre="masques"):
        """Ne montre plus le compte ou la page de `m`, même après la fermeture, ou les réaffiche."""
        page = genre == "pages_masquees"
        nom = m and (m.page if page else m.auteur)
        if not nom or nom == AUTEUR_MASQUE:
            return
        suivis, contraire, e = self.file.suivis, Suivis.CONTRAIRES[genre], "e" if page else ""
        le = "la" if page else "le"
        suivi = nom in getattr(suivis, contraire)
        if nom in getattr(suivis, genre):
            self._changer_suivi(genre, nom)
            self.annonce.montrer(f"«\u00a0{nom}\u00a0» n'est plus masqué{e}.")
            return

        def concerne(x):
            return x and (x.page if page else x.auteur) == nom

        rang = max(0, self.modele.rang(self.courante.revid)) if self.courante else 0
        self._changer_suivi(genre, nom)
        for onglet in [x for x in self.onglets if concerne(x)]:
            self._fermer_onglet(onglet)
        if concerne(self.courante):
            self._quitter_puis(rang)

        def reafficher():
            if nom in getattr(self.file.suivis, genre):
                self._changer_suivi(genre, nom)
            if suivi and nom not in getattr(self.file.suivis, contraire):
                self._changer_suivi(contraire, nom)

        self.annonce.montrer(
            f"«\u00a0{nom}\u00a0» est masqué{e}"
            f"{f', et tu ne {le} suis plus' if suivi else ''}. "
            f"Tu peux {le} réafficher dans Configuration > Masqués.", "Annuler", reafficher, durable=True)

    # --- modification affichée ------------------------------------------------

    def _montrer(self, m):
        if not m or not self.courante or m.revid != self.courante.revid:
            self._motif_demande = False
            self.saisie.clear()  # un motif ne vaut que pour la modification qu'il vise
            if self.saisie.hasFocus():
                self.vue.setFocus()
        self.courante = m
        self.dossier_affiche = None
        self._passage_vu = 0
        self._vue_choisie = False
        self._montrer_apercu(bool(m and m.creation))
        self._precharge_echecs.clear()
        self._avertir("")
        if m is None:
            self.titre.setText("Tout est examiné")
            self.sous_titre.setText("Les nouvelles modifications apparaîtront dans la liste.")
            self.texte.clear()
            self.pile_texte.setCurrentWidget(self.accueil)
            self._montrer_details(False)
            return
        self.pile_texte.setCurrentWidget(self.texte)
        self._montrer_details(True)
        self.titre.setText(m.page)
        self.volet.montrer_contributions(m, None)
        self.volet.montrer_filtres(None)
        self.sous_titre.setText(m.commentaire or "Sans résumé de modification")
        self._poser_puces(m)
        self._afficher_fiche()
        dossier = self._dossier_garde(m)
        if dossier:
            self._recevoir_dossier(m, dossier)
            return
        self._dire_au_centre("Chargement…")
        if self._precharge_occupee and self._precharge_cible is m:
            return  # déjà en route : s'affiche dès son arrivée
        self._charger(m)

    def _charger(self, m):
        self.executeur.lancer(
            lambda: self._lire_dossier(m),
            lambda d: self._recevoir_dossier(m, d),
            lambda e: self._dossier_en_echec(m, e),
            priorite=3,
        )

    def _lire_dossier(self, m, fond=False):
        return source.dossier(self.client, m, fond, self.reglages.reunir)

    def _dire_au_centre(self, texte):
        self.texte.setHtml(f'<p style="color:{self.c["discret"]}">{escape(texte)}</p>')

    def _poser_puces(self, m):
        vider(self.puces)
        genre = genres.contribution(m)
        if genre is not genres.MODIFICATION:  # le cas ordinaire n'apprend rien
            self.puces.addWidget(Puce(genre.libelle, genre.ton, genre.icone))
        if m.relue:
            self.puces.addWidget(Puce("Relue", "faible", "coche"))
        self.puces.addWidget(Puce(f"il y a {il_y_a(m.date)}"))
        self.puces.addWidget(Puce(f"{ecart(m.ecart)} octets"))
        if m.mineure:
            self.puces.addWidget(Puce("Mineure"))
        # Le survol donne les vrais noms des balises, y compris de celles qui sont cachées.
        toutes = "Balises : " + ", ".join(sorted(m.balises)) if m.balises else ""
        for libelle in balises.a_montrer(m.balises):
            puce = Puce(libelle)
            puce.setToolTip(toutes)
            self.puces.addWidget(puce)
        self.sous_titre.setToolTip(toutes)

    def _montrer_details(self, visible):
        """Sans modification choisie, rien d'inutile ne reste à l'écran."""
        if not visible:
            vider(self.puces)
            self.volet.vider()
        self.segments_vue.setVisible(visible)
        self.barre_actions.setVisible(visible)
        self._actualiser_commandes()

    def _recevoir_dossier(self, m, dossier):
        self._garder(m, dossier)
        if not self.courante or self.courante.revid != m.revid:
            return
        self.dossier_affiche = dossier
        if not self._vue_choisie:  # l'historique vient de dire si la page est nouvelle
            self._montrer_apercu(m.creation)
        self._diff_visible_depuis = time.monotonic()
        self._poser_puces(m)
        self._afficher_diff()
        self._afficher_fiche()
        self._lire_statuts(dossier)
        self._lire_contributions(m)
        self._lire_filtres(m)
        self.texte.verticalScrollBar().setValue(0)
        serie = dossier.serie
        if serie and serie.nombre > 1:
            self.puces.addWidget(self._puce_serie(serie, dossier.seule))
        instable = self._instabilite(m)
        if instable:  # visible même si le panneau « Agir » est replié
            puce = Puce("Page souvent annulée", "eleve", "proteger")
            puce.setToolTip(avec(f"{instable}. Protection possible", "Maj+P"))
            self.puces.addWidget(puce)
        precedent = serie and retour_juste_avant(dossier.versions, serie)
        if precedent and not self._est_operateur(precedent):
            puce = Puce(f"Retour de {self._qui(precedent)} il y a "
                        f"{il_y_a(lire_date(precedent['timestamp']))}", "moyen", "retour")
            puce.setToolTip("Ce compte vient d'annuler une modification de cette page : "
                            "il la surveille peut-être encore.")
            self.puces.addWidget(puce)
        self._annoncer_etat(m, dossier)
        self._precharger()

    @staticmethod
    def _puce_serie(serie, seule):
        if seule:
            puce = Puce(f"Fait partie de {serie.compte} d'affilée", "moyen")
            puce.setToolTip("Le diff ne montre que celle-ci. Avant de révoquer, Vigie te demandera "
                            "s'il faut enlever toute la série.")
        elif serie.complete:
            puce = Puce(f"{serie.compte} d'affilée, réunies", "moyen")
            puce.setToolTip("Ce compte les a faites à la suite. Le diff les montre ensemble, et la "
                            "révocation les enlève toutes.")
        else:
            puce = Puce(f"{serie.nombre} modifications d'affilée ou plus", "moyen")
            puce.setToolTip(
                f"Ce compte a fait les {serie.nombre} dernières modifications que Vigie a pu lire, "
                "et peut-être d'autres avant. Le diff réunit seulement celles-là, mais la "
                "révocation enlève toute la série.")
        return puce

    def _est_operateur(self, version):
        return bool(self.operateur) and version.get("user") == self.operateur.nom

    @staticmethod
    def _qui(version):
        return f"«\u00a0{version.get('user', AUTEUR_MASQUE)}\u00a0»"

    def _annoncer_etat(self, m, dossier):
        """Dit au-dessus du diff si quelqu'un est déjà passé."""
        serie = dossier.serie
        if m.supprimee:
            self._avertir("Cette page vient d'être supprimée.")
            return
        if not serie or serie.au_sommet and not serie.annulee:
            return
        retour = retour_apres(dossier.versions, serie)
        if retour:
            quand = f"il y a {il_y_a(lire_date(retour['timestamp']))}"
            self._avertir(f"Tu as annulé cette modification {quand}." if self._est_operateur(retour)
                          else f"{self._qui(retour)} a déjà annulé cette modification {quand}.")
        elif serie.annulee:
            self._avertir("Cette modification est déjà annulée.")
        else:
            suivante = next(v for v in reversed(dossier.versions) if v["revid"] > serie.derniere)
            self._avertir(
                f"{self._qui(suivante)} a modifié la page il y a "
                f"{il_y_a(lire_date(suivante['timestamp']))}. "
                "Le diff montre seulement les modifications du compte examiné.")

    def _signaler_passage(self, m, passage):
        """Un autre compte vient de modifier la page pendant l'examen du diff."""
        versions = self.dossier_affiche.versions
        connue = max(self._passage_vu, versions[0]["revid"] if versions else 0)
        if passage.revid <= connue:
            return
        self._passage_vu = passage.revid
        if not self.operateur or passage.auteur != self.operateur.nom:
            quoi = "d'annuler cette modification" if passage.est_retour else "de modifier la page"
            self._avertir(f"«\u00a0{passage.auteur}\u00a0» vient {quoi}.")
        # Une version toute fraîche n'est pas encore lisible sur tous les serveurs.
        QTimer.singleShot(2000, lambda: self._relire_dossier(m, passage.revid))

    def _suivre_serie(self, m):
        """Sans réunion, le compte peut allonger sa série pendant qu'on lit un de ses diffs."""
        d, p = self.dossier_affiche, self.file.passages.get(m.page)
        if d and d.seule and p and p.auteur == m.auteur and p.revid > max(
                self._passage_vu, d.versions[0]["revid"] if d.versions else 0):
            self._passage_vu = p.revid
            QTimer.singleShot(2000, lambda: self._relire_dossier(m, p.revid))

    def _relire_dossier(self, m, revid):
        """Accorde les boutons à l'état de la page, sans toucher au diff affiché."""
        def recevoir(dossier):
            ancien = self.dossier_affiche
            if (self.courante is not m or not ancien or not dossier.versions
                    or dossier.versions[0]["revid"] < revid):
                return
            avant, apres = ancien.serie, dossier.serie
            if avant and apres and (dossier.seule or (avant.base, avant.derniere)
                                    == (apres.base, apres.derniere)):
                self._garder(m, dossier)
                self.dossier_affiche = dossier
                self._afficher_fiche()
                self._annoncer_etat(m, dossier)

        if self.courante is m:
            self.executeur.lancer(lambda: self._lire_dossier(m), recevoir, priorite=2)

    def _lire_statuts(self, dossier):
        """Lit les comptes de l'historique affiché, pour y montrer leur statut."""
        noms = sorted({
            v["user"] for v in dossier.versions[:VERSIONS_MONTREES]
            if v.get("user") and not v.get("temp") and not v.get("anon")
            and v["user"] not in self.file.auteurs
        })
        if noms:
            self.executeur.lancer(lambda: source.auteurs(self.client, noms),
                                  lambda comptes: self._noter_auteurs(noms, comptes), priorite=2)

    def _dossier_en_echec(self, m, erreur):
        if self.courante is not m:
            return
        if isinstance(erreur, LimiteAtteinte):
            suite = "Le diff s'affichera tout seul."
            QTimer.singleShot(int(erreur.attente * 1000) + 500, lambda: self._reessayer(m))
        else:
            suite = "« Actualiser » pour réessayer."
        self.texte.setHtml(f"<p>{escape(str(erreur))}.</p><p>{suite}</p>")

    def _reessayer(self, m):
        if self.courante is m and not self.dossier_affiche:
            self._montrer(m)

    def _garder(self, m, dossier):
        self.dossiers[m.revid] = (time.monotonic(), dossier)
        self._noter_mots(m, dossier.lignes)
        creation = not m.parent if dossier.seule else (
            dossier.serie.base == 0 if dossier.serie else m.creation)
        if m.creation != creation:
            m.creation = not m.creation  # l'historique fait foi
            QTimer.singleShot(0, self._actualiser_liste)
        while len(self.dossiers) > 30:
            self.dossiers.pop(next(iter(self.dossiers)))

    def _dossier_garde(self, m):
        """Dossier déjà chargé s'il est encore à jour, sinon None."""
        instant, dossier = self.dossiers.get(m.revid, (0, None))
        age = time.monotonic() - instant
        if not dossier or age >= FRAICHEUR:
            return None
        passage = self.file.passages.get(m.page)
        lue = dossier.versions[0]["revid"] if dossier.versions else 0
        # Un serveur en retard rendrait le même dossier : inutile d'insister aussitôt.
        return None if passage and passage.revid > lue and age > 5 else dossier

    def _precharger(self):
        """Charge d'avance les diffs que la touche Espace affichera, un à la fois.

        Il reste ainsi toujours une place pour ce que l'opérateur demande lui-même.
        """
        maintenant = time.monotonic()
        if (not self.client.identifie or not self.courante or not self.dossier_affiche
                or self._precharge_occupee or maintenant < self._precharge_reprise
                or maintenant - self._diff_visible_depuis > DUREE_AVANCE):
            return
        rang = self.modele.rang(self.courante.revid) + 1
        # Sans connexion, Wikimedia accorde bien moins de requêtes.
        suivantes = self.modele.lignes[rang:rang + (AVANCE if self.client.connecte else 1)]
        m = next((x for x in suivantes if x.revid not in self._precharge_echecs
                  and not self._dossier_garde(x)), None)
        if m is None:
            return
        self._precharge_occupee, self._precharge_cible = True, m

        def recevoir(dossier):
            self._precharge_occupee = False
            self._garder(m, dossier)
            if self.courante is m:  # choisie entre-temps
                if not self.dossier_affiche:
                    self._recevoir_dossier(m, dossier)
                return
            if m.creation and self.client.connecte:  # son aperçu s'ouvrira d'office
                self._lire_rendu(m, self._version_rendue(m, dossier), fond=True)
            self._precharger()

        def echec(erreur):
            self._precharge_occupee = False
            if self.courante is m and not self.dossier_affiche:
                self._charger(m)  # l'opérateur attend : la part réservée au fond ne compte plus
                return
            if isinstance(erreur, LimiteAtteinte):
                self._precharge_reprise = time.monotonic() + erreur.attente
            else:  # page supprimée entre-temps, par exemple : on passe à la suivante
                self._precharge_echecs.add(m.revid)
                self._precharger()

        self.executeur.lancer(
            lambda: self._lire_dossier(m, fond=True), recevoir, echec, priorite=2)

    def _recharger(self):
        m = self.courante
        cible = self.file.suite(m) or m
        if self.onglet and cible is not m:  # l'onglet garde la version la plus récente
            self.file.de_cote.pop(m.revid, None)
            self.file.mettre_de_cote(cible)
            self.onglets = [cible if x is m else x for x in self.onglets]
            self.onglet = cible
            self.barre_onglets.regler(self.onglets, cible)
        self.dossiers.pop(cible.revid, None)
        self._montrer(cible)
        self._actualiser_liste()

    def _afficher_diff(self):
        if self.vue_apercu:
            self._afficher_rendu()
        elif self.dossier_affiche:
            position = self.texte.verticalScrollBar().value()
            self.texte.setHtml(
                en_html(self.dossier_affiche.lignes, self.c, self.reglages.cote_a_cote,
                        mots.releves(self.dossier_affiche.lignes))
            )
            self._equilibrer_colonnes()
            # Une fois la barre de défilement apparue, la place a pu changer.
            QTimer.singleShot(0, self._equilibrer_colonnes)
            self.texte.verticalScrollBar().setValue(position)

    def _montrer_apercu(self, actif):
        self.vue_apercu = actif
        self.segments_vue.choisir("apercu" if actif else self.reglages.cote_a_cote)

    def _afficher_rendu(self):
        """La page elle-même, lue une fois par version."""
        m, dossier = self.courante, self.dossier_affiche
        if not m or not dossier:
            return
        revid = self._version_rendue(m, dossier)
        if revid in self.rendus:
            position = self.texte.verticalScrollBar().value()
            touche = raccourcis.nom("A")
            self.texte.setHtml(habiller(
                self.rendus[revid], self.c, "Aperçu simplifié, sans image. "
                f"{'La touche ' + touche if touche else 'Le bouton « Article »'} ouvre la vraie "
                "page."))
            self.texte.verticalScrollBar().setValue(position)
            return
        self._dire_au_centre("Chargement de l'aperçu…")
        self._lire_rendu(m, revid)

    @staticmethod
    def _version_rendue(m, dossier):
        return dossier.serie.derniere if dossier.serie and not dossier.seule else m.revid

    def _lire_rendu(self, m, revid, fond=False):
        if revid in self._rendus_demandes or revid in self.rendus:
            return
        self._rendus_demandes.add(revid)

        def recevoir(html):
            self._rendus_demandes.discard(revid)
            self.rendus[revid] = html
            while len(self.rendus) > 10:
                self.rendus.pop(next(iter(self.rendus)))
            if self.courante is m and self.vue_apercu:
                self._afficher_rendu()
                self.texte.verticalScrollBar().setValue(0)

        def echec(erreur):
            self._rendus_demandes.discard(revid)
            if self.courante is m and self.vue_apercu and fond:
                self._afficher_rendu()  # redemandé, cette fois en priorité
            elif self.courante is m and self.vue_apercu:
                self._dire_au_centre(f"Aperçu impossible : {erreur}. "
                                     "« Côte à côte » montre le wikicode.")

        self.executeur.lancer(lambda: source.rendu(self.client, revid, fond), recevoir, echec,
                              priorite=2 if fond else 3)

    def _equilibrer_colonnes(self):
        """Donne la même largeur aux deux versions, quel que soit leur contenu."""
        signe = QTextLength(QTextLength.Type.FixedLength, 26)
        place = (self.texte.viewport().width() - 2 * 26 - 6) // 2
        texte = QTextLength(QTextLength.Type.FixedLength, max(80, place))
        gouttiere = QTextLength(QTextLength.Type.FixedLength, 6)
        for table in self.texte.document().rootFrame().childFrames():
            if isinstance(table, QTextTable) and table.columns() == 5:
                f = table.format()
                f.setColumnWidthConstraints([signe, texte, gouttiere, signe, texte])
                table.setFormat(f)

    def _afficher_fiche(self):
        self._actualiser_commandes()
        m = self.courante
        if m:
            self.volet.montrer(m, self.file.risque(m), self.file.auteurs,
                               None if m.supprimee else self.dossier_affiche, self.operateur,
                               self.client.connecte, self._instabilite(m),
                               self.file.annulees.get(m.auteur, 0), self._lecture_seule())
            # Étroite, la fenêtre laisserait la colonne de droite couvrir le diff.
            QTimer.singleShot(0, self._ajuster_largeur)
