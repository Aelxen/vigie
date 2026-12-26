import os, subprocess, sys, tempfile, time
sys.path[:0] = [os.getcwd()]
os.environ["APPDATA"] = tempfile.mkdtemp()
os.environ["QT_FONT_DPI"] = "96"
from PySide6.QtCore import QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenuBar
from vigie.demo import ClientDemo
from vigie.fenetre import Fenetre
from vigie.reglages import Reglages
app = QApplication(["vigie"]); app.setStyle("Fusion")
f = Fenetre(ClientDemo(), Reglages(articles_seuls=False), demo=True); f.show(); f.demarrer()
def attendre(c, d=30):
    a = time.monotonic()
    while not c() and time.monotonic() - a < d: QTest.qWait(20)
attendre(lambda: len(f.modele.lignes) == 8 and not f.a_noter)
f._montrer(f.modele.lignes[0]); attendre(lambda: f.dossier_affiche); QTest.qWait(800)
def prendre(n): subprocess.run(["screencapture", "-x", n + ".png"])
prendre("clair")
f._basculer_theme(); QTest.qWait(500)
b = f.findChild(QMenuBar); m = b.actions()[1].menu()
m.popup(b.mapToGlobal(QPoint(60, 34))); QTest.qWait(700); prendre("sombre"); m.close()
from PySide6.QtCore import QTimer
def photo(): prendre("aide"); QApplication.activeModalWidget().close()
QTimer.singleShot(1200, photo); f._aide()
os._exit(0)
