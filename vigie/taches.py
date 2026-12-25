"""Exécution des requêtes hors du fil de l'interface."""

import itertools
import logging

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

from .api import ErreurApi


class _Signaux(QObject):
    fini = Signal(int, object, object)  # numéro de tâche, résultat, erreur


class _Tache(QRunnable):
    def __init__(self, numero, fonction):
        super().__init__()
        self.numero = numero
        self.setAutoDelete(False)
        self.fonction = fonction
        self.signaux = _Signaux()

    def run(self):
        try:
            resultat, erreur = self.fonction(), None
        except ErreurApi as e:
            resultat, erreur = None, e
        except Exception:
            logging.exception("Erreur inattendue dans une tâche")
            resultat, erreur = None, ErreurApi("Réponse inattendue, détails dans vigie.log")
        self.signaux.fini.emit(self.numero, resultat, erreur)


class Executeur(QObject):
    """Lance `fonction()` en arrière-plan puis appelle `suite` ou `echec` ici."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._groupe = QThreadPool(self)
        self._groupe.setMaxThreadCount(3)  # simultanéité conseillée par Wikimedia
        self._numeros = itertools.count(1)
        self._encours = {}
        self._arrete = False

    def lancer(self, fonction, suite, echec=None, priorite=0):
        tache = _Tache(next(self._numeros), fonction)
        # Le récepteur est ce QObject : le signal revient donc dans son fil.
        tache.signaux.fini.connect(self._terminer)
        self._encours[tache.numero] = (tache, suite, echec)
        self._groupe.start(tache, priorite)

    @Slot(int, object, object)
    def _terminer(self, numero, resultat, erreur):
        _, suite, echec = self._encours.pop(numero)
        if self._arrete:
            return
        if erreur is None:
            suite(resultat)
        elif echec:
            echec(erreur)

    def arreter(self):
        """Oublie les réponses à venir, sans attendre les requêtes en cours.

        Une requête peut durer 30 secondes, et détruire l'exécuteur les attend toutes :
        il faut le garder jusqu'à la sortie du programme.
        """
        self._arrete = True
        self._groupe.clear()

    def presser(self):
        """Lance tout de suite les tâches qui attendaient la fin d'une autre."""
        self._groupe.setMaxThreadCount(8)
