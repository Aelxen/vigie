"""Arrivée des modifications : sources, scores, relectures et liste."""

import time
from dataclasses import replace

from PySide6.QtCore import QItemSelectionModel

from . import journal, mots, source
from .api import LimiteAtteinte
from .direct import SOURCES
from .filtres import Filtres
from .liste import ModeleListe, ecart
from .modele import AUTEUR_MASQUE, Auteur


class Flux:
    """Partie de `Fenetre`, qui réunit toutes ces classes."""

    # --- source en temps réel -------------------------------------------------

    def _choisir_source(self, cle):
        if cle == self.reglages.source:
            return
        self.reglages.source = cle
        self.reglages.enregistrer()
        self._ouvrir_source()
        self._lire_flux()

    def _ouvrir_source(self):
        if self.direct:
            self.direct.arreter()
        self.direct, self.direct_actif = None, False
        if self.reglages.source not in SOURCES:
            self.reglages.source = "api"
        nom, _, classe = SOURCES[self.reglages.source]
        self.bouton_source.changer(nom)
        if classe and not self.demo:
            self.direct = classe(self.client.utilisateur, self)
            self.direct.recue.connect(self._recevoir_direct)
            self.direct.connecte.connect(self._changer_direct)
            self.direct.demarrer()
            self._annoncer(f"Connexion à {nom}…", "discret")
        self._regler_cadence()

    def _changer_direct(self, actif):
        self.direct_actif = actif
        self._recues = 0
        self._regler_cadence()
        self._annoncer_flux()
        self._lire_flux()  # ce qui a été publié pendant la coupure

    def _recevoir_direct(self, m):
        if self.pause:  # la reprise relira tout par l'API
            return
        if not self.direct_actif:
            self._changer_direct(True)
        self._recues += 1
        journal.noter(SOURCES[self.reglages.source][0],
                      f"« {m.page} » par {m.auteur}, {ecart(m.ecart)}")
        if self.file.ajouter([m]):
            self.a_completer[m.revid] = time.monotonic()
            self._actualiser_liste()
            self._signaler_suivis([m])

    def _completer_direct(self):
        """Demande balises et scores ORES des modifications poussées par la source."""
        maintenant = time.monotonic()
        attente = 3 if self.client.identifie else 30
        if self._completion_occupee or maintenant - self._derniere_completion < attente:
            return
        # Une version toute fraîche n'est pas encore lisible sur tous les serveurs.
        revids = [r for r, arrivee in self.a_completer.items() if maintenant - arrivee > 2][:50]
        if not revids:
            return
        self._completion_occupee, self._derniere_completion = True, maintenant
        self.executeur.lancer(
            lambda: source.relire(self.client, revids), self._recevoir_completion,
            lambda _: setattr(self, "_completion_occupee", False), priorite=1,
        )

    def _recevoir_completion(self, resultat):
        self._completion_occupee = False
        versions, _ = resultat
        for v in versions:
            if self.a_completer.pop(v["revid"], None):
                self.a_noter.append(v["revid"])
        # Introuvable au bout d'une minute : la relecture générale tranchera.
        limite = time.monotonic() - 60
        self.a_completer = {r: t for r, t in self.a_completer.items() if t > limite}
        self.file.actualiser(versions)
        self._actualiser_liste()
        self._travail_de_fond()

    # --- requêtes périodiques -------------------------------------------------

    def _lire_flux(self):
        if self.pause or self._flux_occupe:
            return
        self._flux_occupe = True
        depuis = self.depuis
        self.executeur.lancer(
            lambda: source.modifications_recentes(self.client, depuis),
            lambda r: self._recevoir_flux(*r), self._flux_en_echec, priorite=2,
        )

    def _recevoir_flux(self, entrees, suppressions=()):
        self._flux_occupe = False
        recentes = [m for m in entrees if self.depuis and m.date > self.depuis]
        if self.direct_actif and not self._recues and len(recentes) >= 5:
            # Connectée mais muette : l'API reprend jusqu'au prochain envoi.
            self.direct_actif = False
            self._regler_cadence()
        self._recues = 0
        if self.depuis is None and not self.demo:
            # Première lecture : la liste part vide. Elle sert seulement de repère, pris
            # sur le serveur car l'horloge du PC peut être décalée.
            self.file.passer(entrees)
        if entrees:
            self.depuis = max([m.date for m in entrees] + ([self.depuis] if self.depuis else []))
        nouvelles = self.file.ajouter(entrees)
        self.file.noter_suppressions(suppressions)
        for m in nouvelles:
            journal.noter("Flux", f"« {m.page} » par {m.auteur}, {ecart(m.ecart)}")
        self.a_noter += [m.revid for m in nouvelles]
        self._annoncer_flux()
        self._actualiser_liste()
        self._signaler_suivis(nouvelles)
        self._travail_de_fond()

    def _annoncer_flux(self):
        if self.pause:
            return
        if self.direct and not self.direct_actif:
            nom = SOURCES[self.reglages.source][0]
            self._annoncer(f"{nom} ne répond pas, l'API prend le relais", "moyen")
        elif self.client.identifie:
            self._annoncer("En direct", "direct")
        elif self.direct:
            self._annoncer("En direct, scores au ralenti : indique ton compte", "moyen")
        else:
            self._annoncer("Au ralenti : indique ton compte pour lever la limite", "moyen")

    def _flux_en_echec(self, erreur):
        self._flux_occupe = False
        self._annoncer(f"{erreur}. Nouvel essai automatique.", "eleve")
        if not self.modele.lignes:
            self.liste_vide.setText(f"{erreur}.\nVigie réessaie automatiquement.")

    def _completer(self):
        if self.client.par_navigateur:
            self.client.verifier_echeance()
        if self.client.expiree:
            self.client.expiree = False
            self._compte_change()
            self.annonce.montrer("Ta connexion a expiré. Tu peux encore consulter.",
                                 "Se connecter", self._demander_compte, durable=True)
        if not self.pause:
            self._completer_direct()
        # En mode ralenti, les comptes sont demandés une fois par lecture du flux.
        if self.client.identifie:
            self._travail_de_fond()

    def _travail_de_fond(self):
        """Complète les comptes inconnus, puis les scores Lift Wing."""
        if self.pause:
            return
        inconnus = {m.auteur for m in self.file.modifications.values()
                    if m.auteur not in self.file.auteurs and m.auteur != AUTEUR_MASQUE}
        if inconnus and not self._auteurs_occupe:
            self._auteurs_occupe = True
            noms = sorted(inconnus)[:50]
            self.executeur.lancer(
                lambda: source.auteurs(self.client, noms),
                lambda comptes: self._recevoir_auteurs(noms, comptes),
                lambda _: setattr(self, "_auteurs_occupe", False),
            )
        if not self.client.identifie:
            return
        self._chercher_mots()
        while self._scores_encours < 2 and (revid := self._prochain_score()):
            self._scores_encours += 1
            self.executeur.lancer(
                lambda r=revid: self.client.score_revocation(r),
                lambda p, r=revid: self._recevoir_score(r, p),
                lambda e, r=revid: self._score_en_echec(r, e),
                priorite=-1,
            )

    # --- mots surveillés ------------------------------------------------------

    def _chercher_mots(self):
        """Lit d'avance les diffs de la liste, un à la fois, pour y chercher les mots surveillés."""
        if (not mots.liste() or not self.client.connecte or self._mots_occupe
                or time.monotonic() < self._mots_reprise):
            return
        # Un mot peut faire passer une modification au-dessus du score demandé.
        filtres = replace(Filtres.depuis(self.reglages), score_min=0)
        m = next((x for x in self.file.visibles(filtres=filtres)
                  if x.revid not in self._mots_lus), None)
        if m is None:
            return
        self._mots_occupe = True
        base = min((x.parent for x in (m, *m.absorbees)), default=0)
        cherches = mots.liste()

        def recevoir(lignes):
            self._mots_occupe = False
            if mots.liste() == cherches and self._noter_mots(m, lignes):
                self._actualiser_liste()
            self._chercher_mots()

        def echec(erreur):
            self._mots_occupe = False
            if isinstance(erreur, LimiteAtteinte):
                self._mots_reprise = time.monotonic() + erreur.attente
            else:  # page supprimée entre-temps, par exemple
                self._mots_lus.add(m.revid)
                self._chercher_mots()

        self.executeur.lancer(lambda: source.diff(self.client, base, m.revid, fond=True),
                              recevoir, echec, priorite=-2)

    def _noter_mots(self, m, lignes):
        """Retient les mots surveillés d'un diff qui vient d'être lu."""
        if not mots.liste():
            return False
        self._mots_lus.add(m.revid)
        trouves = mots.releves(lignes)
        change = self.file.noter_mots(m, trouves)
        if change and trouves:
            journal.noter("Mots", f"« {m.page} » : {', '.join(trouves)}", "moyen")
        return change

    def _regler_mots(self):
        """Prend en compte la liste de mots des réglages."""
        avant = mots.liste(), mots.points()
        mots.regler(self.reglages.mots, self.reglages.points_mots)
        if (mots.liste(), mots.points()) == avant:
            return
        self.file.oublier_mots()
        self._mots_lus.clear()
        for revid, (_, dossier) in self.dossiers.items():
            if m := self.file.trouver(revid):
                self._noter_mots(m, dossier.lignes)
        self._chercher_mots()

    def _prochain_score(self):
        """Modification la plus suspecte dont l'auteur n'est pas de confiance."""
        candidats = []
        for revid in self.a_noter:
            m = self.file.trouver(revid)
            if m is None or not m.parent or self.file.suivis.masque(m):  # Lift Wing compare à la version précédente
                continue
            auteur = self.file.auteurs.get(m.auteur)
            if auteur is None and m.auteur != AUTEUR_MASQUE:
                candidats.append((False, 0, revid))  # compte pas encore lu : attendre
            elif auteur is None or not auteur.de_confiance:
                candidats.append((True, m.ores or 0, revid))
        self.a_noter = [r for *_, r in candidats]
        prets = [c for c in candidats if c[0]]
        if not prets:
            return None
        revid = max(prets)[2]
        self.a_noter.remove(revid)
        return revid

    def _recevoir_auteurs(self, noms, comptes):
        self._auteurs_occupe = False
        self._noter_auteurs(noms, comptes)
        if self.client.identifie:
            self._travail_de_fond()

    def _noter_auteurs(self, noms, comptes):
        recus = {a.nom for a in comptes}
        # Sans réponse (adresse IP, compte renommé) : noté pour ne plus demander.
        self.file.noter_auteurs([*comptes, *(Auteur(n) for n in noms if n not in recus)])
        self._actualiser_liste()
        self._afficher_fiche()

    def _recevoir_score(self, revid, probabilite):
        self._scores_encours -= 1
        self.file.noter_score(revid, probabilite)
        if m := self.file.trouver(revid):
            journal.noter("Score", f"« {m.page} » : {self.file.risque(m).score} sur 100")
        self._actualiser_liste()
        if self.courante and self.courante.revid == revid:
            self._afficher_fiche()
        self._travail_de_fond()

    def _score_en_echec(self, revid, erreur):
        self._scores_encours -= 1
        # Seule une limite passagère mérite un nouvel essai.
        if isinstance(erreur, LimiteAtteinte):
            self.a_noter.append(revid)

    def _relire(self):
        """Retire ce qui a été annulé ou supprimé ailleurs, le plus risqué d'abord."""
        if self.pause:
            return
        # Sans connexion, le budget de requêtes ne permet qu'un lot par minute.
        self._relire_lots(None if self.client.connecte else 50)

    def _relire_lots(self, limite=None):
        revids = [*self.file.de_cote, *(m.revid for m in self._visibles())][:limite]
        for i in range(0, len(revids), 50):
            lot = revids[i:i + 50]
            self.executeur.lancer(
                lambda lot=lot: source.relire(self.client, lot), self._recevoir_relecture
            )

    def _actualiser(self):
        """F5 : relit le flux, la liste entière et la modification affichée."""
        self._lire_flux()
        self._relire_lots()
        if self.courante and not self.courante.supprimee:
            self._recharger()

    def _recevoir_relecture(self, resultat):
        self.file.actualiser(*resultat)
        self._actualiser_liste()

    # --- contributeurs annulés et notifications -------------------------------

    def _lire_annules(self):
        if not self.client.identifie:
            return

        def recevoir(annulees):
            self.file.annulees = annulees
            self.vue.viewport().update()
            self._afficher_fiche()

        self.executeur.lancer(
            lambda: source.comptes_annules(self.client), recevoir,
            lambda e: journal.noter("Compte", f"comptes annulés récemment non lus : {e}", "moyen"))

    # --- liste ----------------------------------------------------------------

    def _visibles(self):
        return self.file.visibles(self.reglages.par_risque, Filtres.depuis(self.reglages))

    def _actualiser_liste(self):
        lignes = self._visibles()
        barre = self.vue.verticalScrollBar()
        position = barre.value()
        choix = self.vue.selectionModel()
        choix.blockSignals(True)
        self.modele.remplacer(lignes)
        rang = self.modele.rang(self.courante.revid) if self.courante else -1
        if rang >= 0:
            choix.setCurrentIndex(
                self.modele.index(rang), QItemSelectionModel.SelectionFlag.ClearAndSelect
            )
        choix.blockSignals(False)
        barre.setValue(position)
        self.vue.viewport().update()
        if not lignes:
            self.liste_vide.setText(
                "Aucun type de compte n'est coché dans tes filtres." if not self.reglages.comptes
                else "Rien à examiner pour l'instant.\n"
                     "Les nouvelles modifications s'afficheront ici.")
        if lignes and self.pile_liste.currentIndex() == 0:
            self.pile_liste.setCurrentIndex(1)
            self.vue.setFocus()
        elif not lignes:
            self.pile_liste.setCurrentIndex(0)
        if lignes and not self.courante:
            self.titre.setText("Choisis une modification")
            self.sous_titre.setText("« Suivante » ouvre la première de la liste.")
        self._rafraichir_ages()
        self._signaler_changement()
        self._actualiser_commandes()
        self._precharger()

    def _rafraichir_ages(self):
        n = len(self.modele.lignes)
        s = "s" if n > 1 else ""
        self.compteur.setText(f"{n} nouvelle{s} page{s}" if self.reglages.creations == "seules"
                              else f"{n} à examiner")
        self.bouton_vider.setEnabled(n > 0)
        limite = self.client.limiteur
        self.compteur.setToolTip(
            f"{limite.utilises()} requêtes sur {limite.budget} dans la dernière minute"
        )
        self.vue.viewport().update()

    def _signaler_changement(self):
        """Prévient si la modification affichée a été dépassée entre-temps."""
        m = self.courante
        if not m or m in self.parcours:
            return
        if m.supprimee:
            self._avertir("Cette page vient d'être supprimée.")
            self._afficher_fiche()  # sans les boutons qui n'ont plus d'objet
            return
        passage = self.file.passage(m)
        if passage and self.dossier_affiche:
            self._signaler_passage(m, passage)
            return
        self._suivre_serie(m)
        if m.revid in self.file.modifications:
            return
        if self.file.suite(m):
            self._avertir("Ce compte vient de modifier encore la page. « Actualiser » affiche la suite.")
        elif m.revid not in self.file.de_cote:
            self._avertir("Cette modification vient d'être annulée ou dépassée.")
        elif m.deja_annulee:
            self._avertir("Cette modification est déjà annulée.")

    def _avertir(self, texte):
        self.avis.setText(texte)
        self.cadre_avis.setVisible(bool(texte))

    def _selection(self, index, _ancien=None):
        m = index.data(ModeleListe.ROLE) if index.isValid() else None
        if m and (not self.courante or m.revid != self.courante.revid):
            if self.onglet:  # une ligne choisie s'affiche toujours dans le flux
                self.onglet = None
                self.barre_onglets.regler(self.onglets, None)
            self._montrer(m)

    def _aller_au_rang(self, rang):
        if self.modele.lignes:
            rang = min(rang, len(self.modele.lignes) - 1)
            self.vue.setCurrentIndex(self.modele.index(rang))
        else:
            self._montrer(None)
