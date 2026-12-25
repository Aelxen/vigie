from PySide6.QtGui import QColor, QImage
from PySide6.QtSvg import QSvgRenderer

from vigie.accueil import DialogueAccueil, chemin_image
from vigie.reglages import Reglages, dossier

from test_fenetre import app, accepter, f  # noqa: F401


def test_page_d_attente_puis_diff(f):  # noqa: F811
    assert f.pile_texte.currentWidget() is f.accueil
    assert f.accueil.texte == "Les poires vaincront" and isinstance(f.accueil.image, QSvgRenderer)
    f._suivante()
    assert f.courante and f.pile_texte.currentWidget() is f.texte
    f._montrer(None)
    assert f.pile_texte.currentWidget() is f.accueil


def test_image_et_phrase_personnelles(f, tmp_path, monkeypatch):  # noqa: F811
    photo = tmp_path / "photo.jpg"
    image = QImage(3000, 1500, QImage.Format.Format_RGB32)
    image.fill(QColor("red"))
    assert image.save(str(photo))

    def remplir(d):
        d.prendre(str(photo))
        d.phrase.setText("  À table  ")
        DialogueAccueil.accept(d)

    accepter(monkeypatch, DialogueAccueil, remplir)
    f.accueil.bouton.click()
    photo.unlink()  # la copie suffit
    f._regler_accueil()
    assert f.accueil.texte == "À table" and f.accueil.image.width() == 1200
    assert Reglages.charger().accueil_image == "accueil.png"

    def rechanger(d):
        d.phrase.setText("Encore")
        DialogueAccueil.accept(d)  # l'image déjà gardée reste

    accepter(monkeypatch, DialogueAccueil, rechanger)
    f.accueil.bouton.click()
    assert f.accueil.texte == "Encore" and f.accueil.image.width() == 1200
    (dossier() / "accueil.png").unlink()
    f._regler_accueil()
    assert isinstance(f.accueil.image, QSvgRenderer)  # retour à la poire


def test_dialogue_refuse_un_fichier_et_masque(f, tmp_path):  # noqa: F811
    faux = tmp_path / "faux.png"
    faux.write_text("bonjour")
    d = DialogueAccueil(f, True, "", "Les poires vaincront")
    d.prendre(str(faux))
    assert d.image == "" and "ne sait pas lire" in d.erreur.text()
    d.montrer.setChecked(False)
    assert d.apercu.image is None and d.apercu.texte == ""
    d._remettre()
    assert d.montrer.isChecked() and d.apercu.image is not None
    d.close()


def test_nom_d_image_confine_au_dossier(f):  # noqa: F811
    assert chemin_image("../../secret.png") == str(dossier() / "secret.png")


def test_vider_la_liste(f):  # noqa: F811
    f._suivante()
    f._garder_onglet(f.courante)
    f._afficher_onglet(None)
    n = len(f.modele.lignes)
    caches = len(f.file.modifications) - n
    assert n > 1
    f.bouton_vider.click()
    assert not f.modele.lignes and len(f.file.modifications) == caches
    assert f.courante is None and len(f.onglets) == 1 and not f.bouton_vider.isEnabled()
    assert f.annonce.texte.text().startswith(f"{n} modifications")
    f.annonce.bouton.click()
    assert len(f.modele.lignes) == n and f.bouton_vider.isEnabled()


def test_annonces_sombres_en_theme_sombre():
    from vigie.theme import CLAIR, SOMBRE

    def clarte(couleur):
        return QColor(couleur).lightness()

    assert CLAIR.keys() == SOMBRE.keys()
    for cle in ("bulle", "info_fond"):
        assert clarte(SOMBRE["panneau"]) < clarte(SOMBRE[cle]) < 80
    assert clarte(SOMBRE["sur_bulle"]) > 200
