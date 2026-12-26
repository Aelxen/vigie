"""Seuils réglables : couleur des scores, nettoyage et alerte de protection."""

from dataclasses import astuple, dataclass

JAMAIS = 101  # au-dessus du score le plus haut


@dataclass(frozen=True)
class Seuils:
    moyen: int = 35
    eleve: int = 60
    nettoyage: int = 60  # pages cochées d'avance après un blocage
    comptes: int = 3  # comptes différents dont une modification a été annulée
    retours: int = 2
    jours: int = 5  # 0 pour ne jamais proposer la protection

    def alerte(self):
        return self.comptes, self.retours, self.jours

    def valides(self):
        return (all(type(x) is int for x in astuple(self))
                and 1 <= self.moyen < self.eleve <= 100 and 1 <= self.nettoyage <= JAMAIS
                and 1 <= self.comptes <= 30 and 1 <= self.retours <= 30 and 0 <= self.jours <= 30)


_actuels = Seuils()


def regler(seuils):
    global _actuels
    _actuels = seuils if seuils.valides() else Seuils()


def actuels():
    return _actuels
