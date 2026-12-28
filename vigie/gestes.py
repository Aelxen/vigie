"""Ce que l'opérateur publie : retours, messages, suppressions, protections et blocages."""

import time
from dataclasses import replace
from datetime import datetime

from PySide6.QtCore import QPoint, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QDialog

from . import journal, source
from .actes import Acte, fusionner, marquer
from .actions import (
    MOTIFS,
    Demande,
    Envoi,
    Motif,
    Retablissement,
    envoyer,
    executer,
    marquer_relues,
    message_accueil,
    message_motif,
    message_prevu,
    message_vandalisme,
    motif_resume,
    nettoyer,
    retablir,
)
from .api import LimiteAtteinte
from .dialogues import (
    ROBOTS,
    DialogueBlocage,
    DialogueBrouillon,
    DialogueDemandeProtection,
    DialogueEchec,
    DialogueMotif,
    DialogueProtection,
    DialogueRetablissement,
    DialogueSerie,
    DialogueSignalement,
    DialogueSuppression,
    Echec,
    confirmer,
)
from .droits import Action, annuler_seule, choisir_action
from .messages import montre
from .modele import AUTEUR_MASQUE, Avertissements
from .moderation import (
    DemandeBrouillon,
    DemandeSuppression,
    Signalement,
    bloquer,
    createur,
    demander_protection,
    est_creation,
    proteger,
    refus_brouillon,
    renvoyer_au_brouillon,
    signaler,
    supprimer,
)
from .nettoyage import DialogueNettoyage
from .outils import DialogueApercu
from .preferences import Configuration, Etat

SCORES_NETTOYAGE = 20  # scores demandés à Lift Wing avant de proposer un nettoyage
ATTENTE_SCORES = 5000  # millisecondes
REFUS_GENERAUX = {"session", "ratelimited", "blocked", "autoblocked", "readonly"}
DELAI_LECTURE = 0.6  # une touche tapée trop tôt visait la modification précédente


class Gestes:
    """Partie de `Fenetre`, qui réunit toutes ces classes."""

    # --- actions sur frwiki ---------------------------------------------------

    def _choisir_essai(self, essai):
        self.reglages.essai = essai
        self.reglages.enregistrer()
        self._accorder_essai()
        self.annonce.montrer(
            "Mode essai : les actions sont décrites, rien n'est publié." if essai
            else "Mode réel : tes actions sont publiées tout de suite sur frwiki."
        )

    def _agir(self, vandalisme=False, motif=None):
        m, dossier = self.courante, self.dossier_affiche
        if not m:
            return
        if not self.client.connecte or not self.operateur:
            self._demander_compte()
            return
        if self._refuser_lecture_seule():
            return
        if not dossier or time.monotonic() - self._diff_visible_depuis < DELAI_LECTURE:
            return
        if m.supprimee:
            self.annonce.montrer("Cette page n'existe plus.")
            return
        if not dossier.serie:
            self.annonce.montrer("Modification trop ancienne : passe par l'historique.")
            return
        decision = choisir_action(self.operateur.droits, dossier.serie)
        if decision.action is Action.AUCUNE:
            self.annonce.montrer(decision.motif)
            return
        seule = False
        if dossier.serie.nombre > 1 and (dossier.seule or not dossier.serie.complete):
            boite = DialogueSerie(self, m, dossier.serie, decision.action,
                                  dossier.seule and annuler_seule(
                                      self.operateur.droits, m).action is not Action.AUCUNE)
            if boite.exec() != QDialog.DialogCode.Accepted or self.courante is not m:
                return
            seule = boite.seule
        auteur = self.file.auteurs.get(m.auteur)
        soi_meme = m.auteur == self.operateur.nom
        if soi_meme:
            question = "C'est ta propre modification. L'annuler ?"
        elif auteur and auteur.de_confiance:
            question = f"«\u00a0{m.auteur}\u00a0» est un compte de confiance. Continuer ?"
        else:
            question = ""
        if question and not confirmer(self, question):
            return
        if self.courante is not m:  # la liste a pu changer pendant la question
            return
        motif = motif or self._motif_ecrit()
        demande = Demande(m, dossier.serie, dossier.avertissements,
                          vandalisme and not soi_meme, None if soi_meme else motif, seule)
        droits = self.operateur.droits
        essai = self.demo or self.reglages.essai
        if not self._message_accepte(m, message_prevu(demande)) or self.courante is not m:
            return
        self._suivante()
        self._publier(lambda: executer(self.client, demande, droits, essai),
                      lambda bilan: self._retour_fait(demande, bilan),
                      lambda erreur: self._action_en_echec(m, erreur))

    def _retour_fait(self, demande, bilan):
        if bilan.revid and not demande.seule:  # les autres lignes de la série n'ont plus d'objet
            self.file.retirer_serie(demande.modification, demande.serie.derniere)
            self._actualiser_liste()
        self._action_faite(demande.modification, bilan)

    def _marquer_relue(self):
        """Relue sur frwiki avec le droit `patrol`, sinon seulement dans Vigie."""
        m, dossier = self.courante, self.dossier_affiche
        if not m:
            return
        if (not self.client.connecte or self._lecture_seule() or not self._peut("patrol")
                or m.supprimee):
            m.relue = True
            self._suivante()
            texte = "Marquée comme lue dans Vigie."
            if (self.client.connecte and not m.supprimee and not self._relecture_expliquee
                    and not self._lecture_seule()):
                self._relecture_expliquee = True  # une fois suffit
                texte += (" Pour l'indiquer aussi sur frwiki, il faut le droit de relire : les "
                          "autopatrouillés et les administrateurs l'ont, un mot de passe de robot "
                          "doit l'accorder.")
            self.annonce.montrer(texte)
            return
        if not dossier or time.monotonic() - self._diff_visible_depuis < DELAI_LECTURE:
            return
        revids = (m.versions_lues(dossier.versions, dossier.serie)
                  if dossier.serie and not dossier.seule else [m.revid])
        essai = self.demo or self.reglages.essai
        m.relue = True
        self._suivante()
        self._publier(lambda: marquer_relues(self.client, m.page, revids, essai),
                      lambda bilan: self._action_faite(m, bilan, "relue"),
                      lambda erreur: self._relecture_en_echec(m, erreur))

    def _relecture_en_echec(self, m, erreur):
        m.relue = False
        self._action_en_echec(m, erreur, "relue")

    def _publier(self, fonction, suite, echec):
        self._actions_encours += 1
        self.executeur.lancer(fonction, suite, echec, priorite=5)

    def _alerter(self, geste, cible, erreur, page, voir, m=None):
        """Ouvre une grande alerte. `m` : modification que l'opérateur peut vouloir revoir."""
        revoir = (lambda: self._revoir(m)) if m and self.modele.rang(m.revid) >= 0 else None
        self._echecs.append(Echec(geste, cible, str(erreur),
                                  getattr(erreur, "code", "") == "perdue", page, voir, revoir))
        # Des échecs simultanés, connexion coupée par exemple, tiennent dans une seule boîte.
        QTimer.singleShot(150, self._montrer_echecs)

    def _montrer_echecs(self):
        if not self._echecs or not self.isVisible():
            return
        if QApplication.activeModalWidget() or QApplication.activePopupWidget():
            QTimer.singleShot(400, self._montrer_echecs)  # ne passe pas devant une autre boîte
            return
        echecs, self._echecs = self._echecs, []
        self._alerte_echec = DialogueEchec(self, echecs, self._montrer_actes)
        self._alerte_echec.finished.connect(self._alerte_echec.deleteLater)
        self._alerte_echec.open()
        QApplication.alert(self)

    def _revoir(self, m):
        rang = self.modele.rang(m.revid)
        if rang >= 0:
            self._selection(self.modele.index(rang))
            self._actualiser_liste()

    def _noter_acte(self, cible, icone, texte, lien, echec=False, incident=False, retour=None):
        self.actes.append(Acte(cible, texte, lien, icone, echec, incident, datetime.now(), retour))
        self._remplir_actes()

    def _remplir_actes(self):
        self.panneau_actes.remplir(self.actes, self.retours_anciens)
        self.commandes.permettre(annuler_dernier=self._dernier_retour())

    def _dernier_retour(self):
        return next((a for a in fusionner(self.actes, self.retours_anciens) if a.retour), None)

    def _annuler_dernier(self):
        acte = self._dernier_retour()
        if acte:
            self._retablir(acte)
        else:
            self.annonce.montrer("Aucune de tes révocations récentes ne peut être annulée.")

    def _retablir(self, acte):
        """Revient sur une révocation de l'opérateur, et sur le message qui l'accompagnait."""
        if not self._autorise("edit"):
            return
        essai = self.demo or self.reglages.essai
        boite = DialogueRetablissement(self, acte, essai)
        if boite.exec() != QDialog.DialogCode.Accepted:
            return
        r = acte.retour
        if not any(a.retour == r for a in [*self.actes, *self.retours_anciens]):
            return  # la liste a pu changer pendant la question
        demande = r if boite.retrait.isChecked() else replace(r, message=None)
        operateur = self.operateur.nom
        lien = {"title": r.page, "action": "history"}
        self._marquer_acte(r, retour=None)  # un seul départ

        def fait(bilan):
            self._actions_encours -= 1
            if essai:
                self._marquer_acte(r, retour=r)
            else:
                self._marquer_acte(r, revenu=True)
                self._oublier_compte(r.compte)
            self._noter_bilan(r.page, "retour", bilan, lien)
            voir = ("Voir", lambda: self._ouvrir(diff=bilan.revid)) if bilan.revid else ()
            self.annonce.montrer(bilan.texte, *voir, durable=bilan.incident)

        def rate(erreur):
            self._actions_encours -= 1
            if getattr(erreur, "code", "") != "perime":
                self._marquer_acte(r, retour=r)
            journal.noter("Action", f"« {r.page} » : {erreur}", "eleve")
            self._noter_acte(r.page, "retour", f"{erreur}.", lien, True)
            self._alerter("Le rétablissement", r.page, erreur, "Historique",
                          lambda: self._ouvrir(**lien))

        self._publier(lambda: retablir(self.client, demande, operateur, essai), fait, rate)

    def _marquer_acte(self, r, **etat):
        self.actes = marquer(self.actes, r, **etat)
        self.retours_anciens = marquer(self.retours_anciens, r, **etat)
        self._remplir_actes()

    def _noter_bilan(self, cible, icone, bilan, lien, retour=None):
        """`lien` : page à ouvrir depuis le panneau si rien n'a été publié."""
        self._noter_acte(cible, icone, bilan.texte,
                         {"diff": bilan.revid} if bilan.revid else lien, incident=bilan.incident,
                         retour=retour)
        journal.noter("Action", bilan.texte, "moyen" if bilan.incident else "direct")

    def _action_faite(self, m, bilan, icone="retour"):
        self._actions_encours -= 1
        retour = (Retablissement(m.page, bilan.revid, m.auteur if bilan.message else "", bilan.message)
                  if icone == "retour" and bilan.revid else None)
        self._noter_bilan(m.page, icone, bilan, {"title": bilan.page or m.page, "action": "history"},
                          retour)
        self.contributions.pop(m.auteur, None)
        if bilan.a_bloquer:
            bouton = "Bloquer" if self._peut("block") else "Signaler"
            self.annonce.montrer(
                f"{bilan.texte} Ce compte avait déjà reçu un dernier avertissement.", bouton,
                lambda: self._bloquer(m), durable=True)
        elif bilan.revid:
            self.annonce.montrer(bilan.texte, "Voir", lambda: self._ouvrir(diff=bilan.revid),
                                 durable=bilan.incident)
        else:
            self.annonce.montrer(bilan.texte, durable=bilan.incident)

    def _action_en_echec(self, m, erreur, icone="retour"):
        """Rien n'est sûr d'être publié : la modification revient dans la liste."""
        self._actions_encours -= 1
        journal.noter("Action", f"« {m.page} » : {erreur}", "eleve")
        self._noter_acte(m.page, icone, f"{erreur}.", {"title": m.page, "action": "history"}, True)
        self.dossiers.pop(m.revid, None)
        self.parcours = [x for x in self.parcours if x is not m]
        self.file.remettre(m)
        self._actualiser_liste()
        def historique():
            self._ouvrir(title=m.page, action="history")

        if icone == "relue":  # sans gravité : la page n'a pas changé
            self.annonce.montrer(f"«\u00a0{m.page}\u00a0» : {erreur}.", "Historique", historique,
                                 durable=True)
            return
        geste = {"retour": "La révocation" if self._peut("rollback") else "L'annulation",
                 "corbeille": "La suppression" if self._peut("delete")
                 else "La demande de suppression",
                 "brouillon": "Le renvoi au brouillon"}[icone]
        self._alerter(geste, m.page, erreur, "Historique", historique, m)

    def _motiver_sous_icone(self):
        self._choisir_motif(self.icones["motiver"])

    def _derouler(self, menu, bouton):
        """Ouvre `menu` sous `bouton`, ou sur le diff si son panneau est masqué."""
        if bouton.isVisible() and not bouton.visibleRegion().isEmpty():
            point = bouton.mapToGlobal(QPoint(0, bouton.height() + 4))
        else:
            point = self.texte.mapToGlobal(QPoint(26, 16))
        menu.exec(point)

    def _choisir_motif(self, bouton=None):
        if not self.client.connecte:
            self._demander_compte()
            return
        if self._refuser_lecture_seule():
            return
        m = self.courante
        if not m or not self.dossier_affiche:
            return
        self._montrer_champ_motif()
        menu = self._menu()
        menu.setObjectName("choix")
        self._remplir_motifs(menu)
        self._derouler(menu, bouton or self.volet.motiver)
        menu.deleteLater()

    def _remplir_motifs(self, menu):
        m = self.courante
        menu.addAction("Révoquer avec un motif, sans message").setEnabled(False)
        for i, motif in enumerate((x for x in self._motifs() if x.resume), 1):
            a = menu.addAction(self._numeroter(i, motif.libelle))
            a.triggered.connect(lambda _=False, x=motif: self._agir_si(m, x))
        a = menu.addAction("&0   Écrire un motif")
        a.triggered.connect(self._ecrire_motif)
        menu.addSeparator()
        menu.addAction("Ajouter un motif…").triggered.connect(
            lambda: self._configurer("messages"))

    def _motifs(self):
        return [x for x in MOTIFS if montre("avertissement", x.libelle)] + [Motif(p.nom, p.motif, message=p.message)
                         for p in self._personnels("avertissement")]

    @staticmethod
    def _numeroter(i, libelle):
        # Une esperluette seule soulignerait la lettre suivante.
        return f"{'&' if i < 10 else ''}{i}   {libelle.replace('&', '&&')}"

    def _personnels(self, genre):
        return [p for p in self.messages if p.genre == genre]

    def _configurer(self, page="general"):
        avant = Etat.lire(self.reglages, self.messages, self.file.suivis)
        boite = Configuration(self, avant, self._apercevoir, page, self.demo)
        if boite.exec() == QDialog.DialogCode.Accepted:
            self._appliquer_configuration(avant, boite.etat)

    def _agir_si(self, m, motif):
        if self.courante is m:
            self._agir(motif=motif)

    def _ecrire_motif(self):
        """Place le curseur dans le champ sous le diff."""
        if not self.client.connecte:
            self._demander_compte()
            return
        if self._refuser_lecture_seule():
            return
        if not self._montrer_champ_motif():
            self.annonce.montrer("Aucun retour n'est possible sur cette modification.")
            return
        self.activateWindow()  # la touche a pu venir d'un panneau détaché
        self.saisie.setFocus()

    def _montrer_champ_motif(self):
        """Montre le champ jusqu'à la modification suivante ; faux si aucun retour n'est possible."""
        self._motif_demande = self.commandes["motiver"].isEnabled()
        self._actualiser_commandes()
        return self._motif_demande

    def _quitter_motif(self):
        self._motif_demande = False
        self._actualiser_commandes()
        self.vue.setFocus()

    def _motif_ecrit(self):
        texte = self.saisie.text().strip()
        return motif_resume(texte) if texte and not self.rang_motif.isHidden() else None

    # --- messages seuls -------------------------------------------------------

    def _apercevoir(self, parent, message, compte="Exemple", envoyer=False):
        boite = DialogueApercu(parent, self.client, self.executeur, message, compte, envoyer)
        return boite.exec() == QDialog.DialogCode.Accepted

    def _message_accepte(self, m, message):
        """Montre le message avant l'envoi, si l'opérateur l'a demandé."""
        if not message or not self.reglages.apercu:
            return True
        return self._apercevoir(self, message, m.auteur, envoyer=True)

    def _apercu_pour(self, m):
        return lambda parent, message: self._apercevoir(parent, message, m.auteur)

    def _basculer_apercu(self):
        self.reglages.apercu = not self.reglages.apercu
        self.reglages.enregistrer()

    def _peut_ecrire_a(self, m):
        if not self.client.connecte or not self.operateur:
            self._demander_compte()
            return False
        if self._refuser_lecture_seule():
            return False
        return bool(m) and m.auteur not in (AUTEUR_MASQUE, self.operateur.nom)

    def _choisir_message(self, bouton=None):
        """Menu des messages envoyés sans revenir sur la modification."""
        m, dossier = self.courante, self.dossier_affiche
        if not self._peut_ecrire_a(m) or not dossier:
            return
        revid = dossier.serie.derniere if dossier.serie else m.revid
        menu = self._menu()
        menu.setObjectName("choix")
        menu.addAction("Message seul, sans toucher à la page").setEnabled(False)
        vandalisme = message_vandalisme(m.page, dossier.avertissements)
        a = menu.addAction(f"&1   {vandalisme.titre}" if vandalisme
                           else "Dernier avertissement déjà reçu")
        a.setEnabled(bool(vandalisme))
        a.triggered.connect(lambda: self._envoyer(m, vandalisme, dossier.avertissements))
        for i, motif in enumerate(self._motifs(), 2):
            a = menu.addAction(self._numeroter(i, motif.libelle))
            a.triggered.connect(lambda _=False, x=motif: self._envoyer(
                m, message_motif(m, revid, x), dossier.avertissements))

        def libre():
            boite = DialogueMotif(self)
            if boite.exec() == QDialog.DialogCode.Accepted:
                self._envoyer(m, message_motif(m, revid, boite.motif), dossier.avertissements)

        menu.addAction("&0   Autre motif…").triggered.connect(libre)
        self._derouler(menu, bouton or self.volet.message)
        menu.deleteLater()

    def _accueillir(self, bouton=None):
        m = self.courante
        if (not self._peut_ecrire_a(m) or not self.dossier_affiche
                or time.monotonic() - self._diff_visible_depuis < DELAI_LECTURE):
            return
        personnels = self._personnels("accueil")
        natif = message_accueil(m)
        choix = [message_accueil(m, p) for p in personnels]
        if not choix or montre("accueil", natif.titre):
            choix.append(natif)
        if len(choix) == 1:
            self._envoyer(m, choix[0], accueil=True)
            return
        menu = self._menu()
        menu.setObjectName("choix")
        menu.addAction("Message d'accueil").setEnabled(False)
        for i, message in enumerate(choix, 1):
            menu.addAction(self._numeroter(i, message.titre)).triggered.connect(
                lambda _=False, x=message: self._envoyer(m, x, accueil=True))
        self._derouler(menu, bouton or self.volet.accueillir)
        menu.deleteLater()

    def _envoyer(self, m, message, recus=None, accueil=False):
        if m.auteur in self._envois:
            self.annonce.montrer(f"Un message à «\u00a0{m.auteur}\u00a0» est déjà en train de partir.")
            return
        auteur = self.file.auteurs.get(m.auteur)
        if auteur and auteur.de_confiance and not confirmer(
                self, f"«\u00a0{m.auteur}\u00a0» est un compte de confiance. Continuer ?"):
            return
        if not self._message_accepte(m, message):
            return
        envoi = Envoi(m.auteur, message, recus or Avertissements(), accueil)
        essai = self.demo or self.reglages.essai
        discussion = f"Discussion utilisateur:{m.auteur}"
        self._envois.add(m.auteur)

        def fait(bilan):
            self._actions_encours -= 1
            self._envois.discard(m.auteur)
            self._noter_bilan(m.auteur, "discussion", bilan, {"title": discussion})
            if not bilan.revid:
                self.annonce.montrer(bilan.texte)
                return
            self.annonce.montrer(bilan.texte, "Voir", lambda: self._ouvrir(diff=bilan.revid))
            self._oublier_compte(m.auteur)

        def rate(erreur):
            self._actions_encours -= 1
            self._envois.discard(m.auteur)
            journal.noter("Action", f"{m.auteur} : {erreur}", "eleve")
            self._noter_acte(m.auteur, "discussion", f"{erreur}.", {"title": discussion}, True)
            self._alerter("Le message", m.auteur, erreur, "Discussion",
                          lambda: self._ouvrir(title=discussion))

        self._publier(lambda: envoyer(self.client, envoi, essai), fait, rate)

    def _oublier_compte(self, nom):
        """Relit ce compte : ses avertissements ont changé."""
        if not nom:
            return
        for revid in list(self.dossiers):
            connue = self.file.trouver(revid)
            if connue is None or connue.auteur == nom:
                del self.dossiers[revid]
        if self.courante and self.courante.auteur == nom:
            self._montrer(self.courante)

    # --- journal et suivis ----------------------------------------------------

    def _montrer_actes(self):
        self._montrer_panneau(self.atelier.panneaux["actes"], True)

    def _ouvrir_mes_contributions(self):
        if self.operateur:
            self._ouvrir(title=f"Spécial:Contributions/{self.operateur.nom}")

    def _lire_retours(self):
        """Tes annulations d'avant l'ouverture, pour que le panneau ne parte pas de rien."""
        compte = self.client.utilisateur

        def recevoir(liste):
            if self.client.connecte and self.client.utilisateur == compte:
                self.retours_anciens = [Acte.depuis_retour(m) for m in liste]
                self._remplir_actes()

        self.executeur.lancer(
            lambda: source.retours(self.client, self.operateur.nom), recevoir,
            lambda e: journal.noter("Compte", f"tes retours précédents non lus : {e}", "moyen"))

    # --- suppression et blocage -----------------------------------------------

    def _lecture_seule(self):
        return bool(self.client.connecte and self.operateur and self.operateur.lecture_seule)

    def _refuser_lecture_seule(self):
        """Explique pourquoi rien ne part, et renvoie vrai si le compte ne peut que lire."""
        if self._lecture_seule():
            self._dire_lecture_seule()
        return self._lecture_seule()

    def _dire_lecture_seule(self):
        self.annonce.montrer(
            "Vigie est en lecture seule : ton compte n'a pas le statut d'autopatrouillé. Tu peux "
            "tout consulter, mais ni révoquer, ni avertir, ni signaler. Une fois le statut "
            "obtenu, reconnecte-toi.", "Les statuts",
            lambda: self._ouvrir(title="Aide:Statuts des utilisateurs"), durable=True)

    def _peut(self, droit):
        return bool(self.operateur) and droit in self.operateur.droits

    def _autorise(self, droit):
        """Vrai si l'action, ou sa demande aux administrateurs, est possible."""
        if not self.client.connecte or not self.operateur:
            self._demander_compte()
            return False
        if self._refuser_lecture_seule():
            return False
        if "sysop" in self.operateur.groupes and not self._peut(droit):
            nom = {"delete": "supprimer", "block": "bloquer", "move": "renommer une page",
                   "protect": "protéger une page", "edit": "modifier une page"}[droit]
            if self.client.par_navigateur:
                self.annonce.montrer(
                    f"La connexion par le navigateur ne permet pas de {nom}. Connecte-toi avec "
                    "ton mot de passe pour cette action.",
                    "Changer de compte", self._revenir_connexion, durable=True)
                return False
            self.annonce.montrer(
                f"Ton mot de passe de robot ne permet pas de {nom}. Coche ce droit puis "
                "reconnecte-toi.", "Ouvrir", lambda: QDesktopServices.openUrl(QUrl(ROBOTS)),
                durable=True)
            return False
        return True

    def _supprimer(self):
        m, dossier = self.courante, self.dossier_affiche
        if not self._autorise("delete") or not m or not dossier:
            return
        if m.supprimee:
            self.annonce.montrer("Cette page n'existe plus.")
            return
        if not dossier.serie or dossier.serie.base != 0:
            self.annonce.montrer("S ne sert qu'aux pages créées par le compte affiché.")
            return
        droits, essai = self.operateur.droits, self.demo or self.reglages.essai
        boite = DialogueSuppression(self, m, dossier.versions, dossier.avertissements,
                                    "delete" in droits, essai, self._personnels("suppression"),
                                    self._apercu_pour(m))
        if boite.exec() != QDialog.DialogCode.Accepted:
            return
        demande = DemandeSuppression(
            m, dossier.versions[0]["revid"], boite.critere(), self.operateur.nom,
            boite.prevenir.isChecked(), dossier.avertissements)
        if self.courante is m:
            self._suivante()
        self._publier(lambda: supprimer(self.client, demande, droits, essai),
                      lambda bilan: self._action_faite(m, bilan, "corbeille"),
                      lambda erreur: self._action_en_echec(m, erreur, "corbeille"))

    def _renvoyer_au_brouillon(self):
        m, dossier = self.courante, self.dossier_affiche
        if not self._autorise("move") or not m or not dossier:
            return
        refus = ("Cette page n'existe plus." if m.supprimee
                 else "Ton compte n'a pas le droit de renommer une page." if not self._peut("move")
                 else "Le renvoi au brouillon ne sert que pour une création de page."
                 if not est_creation(dossier.serie) else refus_brouillon(m, dossier.versions))
        if refus:
            self.annonce.montrer(refus)
            return
        droits, essai = self.operateur.droits, self.demo or self.reglages.essai
        nom = createur(dossier.versions)
        boite = DialogueBrouillon(self, m, dossier.versions, nom, "suppressredirect" in droits,
                                  essai)
        if boite.exec() != QDialog.DialogCode.Accepted:
            return
        demande = DemandeBrouillon(m, dossier.versions[0]["revid"], nom, boite.motif(),
                                   self.operateur.nom, boite.redirection.isChecked())
        if self.courante is m:
            self._suivante()
        self._publier(lambda: renvoyer_au_brouillon(self.client, demande, droits, essai),
                      lambda bilan: self._action_faite(m, bilan, "brouillon"),
                      lambda erreur: self._action_en_echec(m, erreur, "brouillon"))

    def _proteger(self):
        """Lit la protection en place, puis demande laquelle poser."""
        m = self.courante
        if not self._autorise("protect") or not m:
            return
        if not self._peut("protect"):
            if m.supprimee:
                self.annonce.montrer("Cette page n'existe plus.")
                return
            essai = self.demo or self.reglages.essai
            instable = self._instabilite(m)
            boite = DialogueDemandeProtection(self, m.page, essai, str(instable or ""))
            if boite.exec() == QDialog.DialogCode.Accepted:
                motif = boite.motif()
                self._publier_protection(
                    m, lambda: demander_protection(self.client, m.page, motif, essai))
            return

        def lire():
            return source.protections(self.client, m.page), not source.existe(self.client, m.page)

        self.executeur.lancer(
            lire, lambda lu: self._choisir_protection(m, *lu),
            lambda e: self.annonce.montrer(f"«\u00a0{m.page}\u00a0» : {e}."), priorite=4)

    def _choisir_protection(self, m, vues, creation):
        # L'opérateur a pu passer à autre chose ou ouvrir une boîte pendant la lecture.
        if self.courante is not m or QApplication.activeModalWidget() or not self._peut("protect"):
            return
        essai = self.demo or self.reglages.essai
        boite = DialogueProtection(self, m.page, creation, vues, essai)
        if boite.exec() == QDialog.DialogCode.Accepted:
            demande = boite.demande()
            self._publier_protection(m, lambda: proteger(self.client, demande, essai))

    def _instabilite(self, m):
        """Révocations répétées qui justifient de proposer une protection, ou None."""
        dossier = self.dossier_affiche
        if not dossier or m.supprimee or m.page in self.pages_traitees:
            return None
        return dossier.instabilite

    def _publier_protection(self, m, fonction):
        lien = {"title": "Spécial:Journal/protect", "page": m.page}
        essai = self.demo or self.reglages.essai

        def fait(bilan):
            self._actions_encours -= 1
            self._noter_bilan(m.page, "proteger", bilan, lien)
            self.annonce.montrer(bilan.texte, durable=bilan.incident)
            if not essai:
                self.pages_traitees.add(m.page)
                self._afficher_fiche()

        def echec(erreur):
            self._actions_encours -= 1
            journal.noter("Action", f"« {m.page} » : {erreur}", "eleve")
            self._noter_acte(m.page, "proteger", f"{erreur}.", lien, True)
            self._alerter("La protection" if self._peut("protect") else "La demande de protection",
                          m.page, erreur, "Journal", lambda: self._ouvrir(**lien))

        self._publier(fonction, fait, echec)

    def _bloquer(self, m):
        if not self._autorise("block") or not m or m.auteur == AUTEUR_MASQUE:
            return
        if m.auteur == self.operateur.nom:
            self.annonce.montrer("C'est ton propre compte.")
            return
        auteur = self.file.auteurs.get(m.auteur)
        if auteur and auteur.de_confiance and not confirmer(
                self, f"«\u00a0{m.auteur}\u00a0» est un compte de confiance. Continuer ?"):
            return
        essai = self.demo or self.reglages.essai
        directe = self._peut("block")
        boite = (DialogueBlocage(self, m, essai, self._personnels("blocage"),
                                 self._apercu_pour(m)) if directe
                 else DialogueSignalement(self, m, essai, self._personnels("signalement")))
        if boite.exec() != QDialog.DialogCode.Accepted:
            return
        if directe:
            demande = boite.demande()
            fonction = lambda: bloquer(self.client, demande, essai)  # noqa: E731
        else:
            signalement = Signalement(m, boite.motif())
            fonction = lambda: signaler(self.client, signalement, essai)  # noqa: E731
        self._publier(fonction, lambda bilan: self._blocage_fait(m, bilan, directe),
                      lambda erreur: self._blocage_en_echec(m, erreur))

    def _blocage_fait(self, m, bilan, bloque):
        self._actions_encours -= 1
        self._noter_bilan(m.auteur, "bloquer", bilan, {
            "title": "Spécial:Journal/block", "page": f"Utilisateur:{m.auteur}"})
        self.file.auteurs.pop(m.auteur, None)  # relu, pour afficher son nouvel état
        self.annonce.montrer(bilan.texte, durable=bilan.incident)
        if bloque:
            self._lire_restes(m, apres_blocage=True)

    # --- nettoyage ------------------------------------------------------------

    def _nettoyer(self, m):
        """Propose d'annuler ce que le compte de `m` laisse en place."""
        if not self._autorise("edit") or not self._peut_ecrire_a(m):
            return
        auteur = self.file.auteurs.get(m.auteur)
        if auteur and auteur.de_confiance and not confirmer(
                self, f"«\u00a0{m.auteur}\u00a0» est un compte de confiance. Continuer ?"):
            return
        self.annonce.montrer(f"Lecture des modifications de «\u00a0{m.auteur}\u00a0»…")
        self._lire_restes(m)

    def _lire_restes(self, m, apres_blocage=False):
        nom = m.auteur
        if nom in self._nettoyages:
            return
        self._nettoyages.add(nom)

        def recevoir(restes):
            if not restes.modifications and not restes.creations:
                self._nettoyages.discard(nom)
                if not apres_blocage:
                    self.annonce.montrer(f"«\u00a0{nom}\u00a0» n'a plus aucune modification en place.")
                return
            self._noter_restes(restes, lambda: self._proposer_nettoyage(nom, restes, apres_blocage))

        def echec(erreur):
            self._nettoyages.discard(nom)
            journal.noter("Compte", f"modifications de {nom} non lues : {erreur}", "moyen")
            self.annonce.montrer(f"Modifications de «\u00a0{nom}\u00a0» non lues : {erreur}.",
                                 "Contributions", lambda: self._ouvrir(
                                     title=f"Spécial:Contributions/{nom}"), durable=True)

        self.executeur.lancer(lambda: source.restes(self.client, nom, m.temporaire),
                              recevoir, echec, priorite=2)

    def _noter_restes(self, restes, suite):
        """Demande les scores manquants, puis continue ; sans attendre un serveur lent."""
        attendus = {m.revid: m for m in restes.modifications[:SCORES_NETTOYAGE]}
        fini = False

        def terminer():
            nonlocal fini
            if not fini:
                fini = True
                suite()

        def recevoir(revid, valeur=None):
            m = attendus.pop(revid)
            if not fini:  # la fenêtre déjà ouverte ne change plus
                m.revocation = valeur
            if not attendus:
                terminer()

        if not attendus:
            terminer()
            return
        QTimer.singleShot(ATTENTE_SCORES, terminer)
        for revid in list(attendus):
            self.executeur.lancer(lambda r=revid: self.client.score_revocation(r),
                                  lambda v, r=revid: recevoir(r, v),
                                  lambda _, r=revid: recevoir(r), priorite=1)

    def _proposer_nettoyage(self, nom, restes, apres_blocage):
        if not self.isVisible():  # Vigie s'est fermée pendant la lecture des scores
            return
        if QApplication.activeModalWidget() or QApplication.activePopupWidget():
            # Une autre boîte est ouverte : on ne lui passe pas devant.
            n = len(restes.modifications) + len(restes.creations)
            self.annonce.montrer(
                f"«\u00a0{nom}\u00a0» laisse {n} page{'s' if n > 1 else ''} à vérifier.", "Nettoyer",
                lambda: self._proposer_nettoyage(nom, restes, apres_blocage), durable=True)
            self._nettoyages.discard(nom)
            return
        essai = self.demo or self.reglages.essai
        boite = DialogueNettoyage(self, nom, restes, self.client, self.executeur, self.c,
                                  self._peut("rollback"), essai, apres_blocage)
        boite.examiner.connect(self._ouvrir_dans_onglet)
        accord = boite.exec() == QDialog.DialogCode.Accepted
        choix = boite.choix()
        self._nettoyages.discard(nom)
        if accord and choix and self.client.connecte:
            self._nettoyer_suite(nom, choix, len(choix), essai)

    def _nettoyer_suite(self, nom, reste, total, essai, faites=0):
        """Une page à la fois : un refus général arrête la suite."""
        m, *suivantes = reste
        droits = self.operateur.droits

        def continuer(faites, arret=""):
            if suivantes and not arret and self.client.connecte and self.operateur:
                self._nettoyer_suite(nom, suivantes, total, essai, faites)
                return
            self.contributions.pop(nom, None)
            self._actualiser_liste()
            debut = "Essai, rien n'est publié. " if essai else ""
            texte = (f"{debut}{faites} page{'s' if faites > 1 else ''} sur {total} "
                     f"nettoyée{'s' if faites > 1 else ''} pour «\u00a0{nom}\u00a0».")
            if arret:
                texte += f" Arrêt : {arret}."
            journal.noter("Action", texte, "direct" if faites == total else "moyen")
            if faites < total:
                self._alerter("Le nettoyage complet", nom, texte.rstrip("."), "Mes actions",
                              self._montrer_actes)
            else:
                self.annonce.montrer(texte, "Mes actions", self._montrer_actes)

        lien = {"title": m.page, "action": "history"}

        def fait(bilan):
            self._actions_encours -= 1
            retour = Retablissement(m.page, bilan.revid) if bilan.revid else None
            self._noter_bilan(m.page, "retour", bilan, lien, retour)
            if not essai:
                self.file.retirer(m.revid)
            continuer(faites + 1)

        def rate(erreur):
            self._actions_encours -= 1
            journal.noter("Action", f"« {m.page} » : {erreur}", "eleve")
            self._noter_acte(m.page, "retour", f"{erreur}.", lien, True)
            general = isinstance(erreur, LimiteAtteinte) or erreur.code in REFUS_GENERAUX
            continuer(faites, str(erreur) if general else "")

        self._publier(lambda: nettoyer(self.client, m, droits, essai), fait, rate)

    def _blocage_en_echec(self, m, erreur):
        self._actions_encours -= 1
        journal.noter("Action", f"{m.auteur} : {erreur}", "eleve")
        self._noter_acte(m.auteur, "bloquer", f"{erreur}.", {
            "title": "Spécial:Journal/block", "page": f"Utilisateur:{m.auteur}"}, True)
        self._alerter("Le blocage" if self._peut("block") else "Le signalement", m.auteur, erreur,
                      "Journal", lambda: self._ouvrir(title="Spécial:Journal/block",
                                                      page=f"Utilisateur:{m.auteur}"))
