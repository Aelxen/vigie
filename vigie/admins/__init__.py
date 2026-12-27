"""Mode réservé aux administrateurs : les demandes qui leur sont adressées sur frwiki."""

GROUPE = "sysop"  # celui des administrateurs


def est_admin(compte):
    """On teste le groupe, pas les droits : un mot de passe de robot cache ceux qu'il n'a pas."""
    return compte is not None and GROUPE in compte.groupes
