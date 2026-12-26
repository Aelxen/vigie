"""Notifications de frwiki, comptes et pages suivis."""


from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication

from . import journal, source
from .api import ErreurApi
from .modele import AUTEUR_MASQUE
from .outils import DialogueSuivis


class Veille:
    """Partie de `Fenetre`, qui réunit toutes ces classes."""

    # --- contributeurs annulés et notifications -------------------------------

    def _basculer_notifications(self):
        self.reglages.notifications = not self.reglages.notifications
        self.reglages.enregistrer()
        self.notification.hide()
        self._lire_notifications()

    def _lire_notifications(self):
        if not self.client.connecte or not self.reglages.notifications:
            return
        compte, refusees = self.client.utilisateur, self._notifications_refusees

        def lire():
            if not refusees:
                try:
                    return source.notifications(self.client), False
                except ErreurApi as e:
                    if e.code != "permissiondenied":
                        raise
            return None, source.message_recu(self.client)

        def recevoir(lu):
            if not self.client.connecte or self.client.utilisateur != compte:
                return
            liste, message = lu
            if liste is not None:
                self._annoncer_notifications(liste)
                return
            if not self._notifications_refusees:
                self._notifications_refusees = True
                journal.noter("Compte", "cette connexion ne donne pas accès à tes notifications "
                              "(droit « Afficher mes notifications ») : seuls les messages sur ta "
                              "page de discussion sont signalés", "moyen")
            if message and not self._message_annonce:
                self._notifier("Tu as un nouveau message sur ta page de discussion.",
                               self._ouvrir_ma_discussion)
            self._message_annonce = message

        self.executeur.lancer(
            lire, recevoir,
            lambda e: journal.noter("Compte", f"notifications non lues : {e}", "moyen"))

    def _annoncer_notifications(self, liste):
        vue = self.reglages.notification_vue
        nouvelles = [n for n in liste if n.numero > vue]
        if not nouvelles:
            return
        self.reglages.notification_vue = nouvelles[0].numero
        self.reglages.enregistrer()
        derniere = next((n for n in nouvelles if n.message), nouvelles[0])
        if len(nouvelles) == 1:
            self._notifier(derniere.texte, lambda: self._ouvrir_notification(derniere))
        else:
            nombre = "Au moins 20" if len(nouvelles) >= 20 else len(nouvelles)
            self._notifier(f"{nombre} notifications non lues. {derniere.texte}",
                           lambda: self._ouvrir(title="Spécial:Notifications"))

    def _notifier(self, texte, action):
        journal.noter("Compte", texte, "direct")
        self.notification.montrer(texte, "Voir", action, permanente=True)
        QApplication.alert(self)  # signale la fenêtre si une autre est devant

    def _ouvrir_notification(self, n):
        if n.adresse and not self.demo:
            QDesktopServices.openUrl(QUrl(n.adresse))
        else:
            self._ouvrir(title="Spécial:Notifications")

    def _ouvrir_ma_discussion(self):
        self._ouvrir(title=f"Discussion utilisateur:{self.client.utilisateur.split('@')[0]}")

    def _montrer_suivis(self):
        DialogueSuivis(self, self.file.suivis, self._changer_suivi).exec()

    def _changer_suivi(self, genre, nom):
        suivi = self.file.suivis.basculer(genre, nom)
        if suivi and genre == "comptes":
            self.file.ignores.discard(nom)
        try:
            self.file.suivis.enregistrer()
        except OSError as e:
            self.annonce.montrer(f"Suivi non enregistré : {e.strerror or e}.", durable=True)
        self._actualiser_liste()
        self._actualiser_commandes()
        return suivi

    def _suivre(self, genre):
        m = self.courante
        nom = m and (m.auteur if genre == "comptes" else m.page)
        if not nom or nom == AUTEUR_MASQUE:
            return
        suivi = self._changer_suivi(genre, nom)
        self.annonce.montrer(f"Tu suis «\u00a0{nom}\u00a0»." if suivi
                             else f"Tu ne suis plus «\u00a0{nom}\u00a0».")

    def _signaler_suivis(self, nouvelles):
        for m in nouvelles:
            if self.file.suivis.suit(m):
                texte = f"«\u00a0{m.page}\u00a0» vient d'être modifiée par «\u00a0{m.auteur}\u00a0»"
                journal.noter("Suivi", texte, "direct")
                if not self.annonce.isVisible():  # un compte rendu d'action passe avant
                    self.annonce.montrer(f"{texte}.", "Ouvrir",
                                         lambda m=m: self._ouvrir_dans_onglet(m))
