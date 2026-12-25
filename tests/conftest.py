import pytest

from vigie import VERSION


@pytest.fixture(autouse=True)
def sans_github(monkeypatch):
    """Aucun test ne doit interroger GitHub."""
    monkeypatch.setattr("vigie.maj.derniere_version", lambda: VERSION)
