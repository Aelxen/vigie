import socket

import pytest

from vigie import VERSION


@pytest.fixture(autouse=True)
def sans_github(monkeypatch):
    """Aucun test ne doit interroger GitHub."""
    monkeypatch.setattr("vigie.maj.derniere_version", lambda: VERSION)


@pytest.fixture(autouse=True)
def serveurs_rapides(monkeypatch):
    """Les faux serveurs demandent le nom de l'ordinateur : 35 secondes sur un Mac."""
    monkeypatch.setattr(socket, "getfqdn", lambda *_: "localhost")
