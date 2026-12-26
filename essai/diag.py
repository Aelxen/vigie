import cProfile, os, pstats, sys, tempfile, time
sys.path[:0] = [os.getcwd(), "tests"]
os.environ["APPDATA"] = tempfile.mkdtemp()
os.environ.setdefault("QT_FONT_DPI", "96")
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from vigie.demo import ClientDemo
from vigie.fenetre import Fenetre
from vigie.reglages import Reglages
app = QApplication(["vigie"]); app.setStyle("Fusion")
t0 = time.monotonic()
def top(nom):
    global t0
    print(f"== {nom} {time.monotonic()-t0:.2f}s", flush=True); t0 = time.monotonic()
def profil(nom, quoi):
    pr = cProfile.Profile(); a = time.monotonic(); pr.enable(); r = quoi(); pr.disable()
    print(f"== {nom} {time.monotonic()-a:.2f}s", flush=True)
    pstats.Stats(pr, stream=sys.stdout).sort_stats("tottime").print_stats(7)
    return r
f = profil("creer", lambda: Fenetre(ClientDemo(), Reglages(articles_seuls=False), demo=True))
profil("montrer", f.show)
profil("demarrer", f.demarrer)
def attendre(c, d=30):
    a = time.monotonic()
    while not c() and time.monotonic() - a < d: QTest.qWait(20)
attendre(lambda: len(f.modele.lignes) == 8 and not f.a_noter)
top("liste prete")
profil("ouvrir", lambda: (f._montrer(f.modele.lignes[0]), attendre(lambda: f.dossier_affiche)))
profil("theme", f._basculer_theme)
def agir():
    m = QApplication.activePopupWidget()
    print("menu", m, flush=True)
    a = [x for x in m.actions() if "source" in x.text()]
    (a or m.actions())[0].trigger(); m.close()
QTimer.singleShot(200, agir)
QTest.keyClick(f, Qt.Key.Key_L); attendre(lambda: f.actes, 5)
f.atelier.panneaux["actes"].close()
print("actif", QApplication.activeWindow(), "popup", QApplication.activePopupWidget(), "modal", QApplication.activeModalWidget(), "focus", QApplication.focusWidget())
QTest.keyClick(f, Qt.Key.Key_J, Qt.KeyboardModifier.ControlModifier)
print("J direct", f.atelier.panneaux["actes"].isHidden()); QTest.qWait(300)
QTest.keyClick(f, Qt.Key.Key_J, Qt.KeyboardModifier.ControlModifier)
print("J apres attente", f.atelier.panneaux["actes"].isHidden(), QApplication.activeWindow())
QTest.keyClick(f, Qt.Key.Key_L, Qt.KeyboardModifier.ControlModifier) if False else None
top("divers")
profil("fermer", f.close)
os._exit(0)
