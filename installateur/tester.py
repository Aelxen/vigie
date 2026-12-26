"""Lance les tests sur GitHub et signale chaque échec dans la page du commit.

Les options données sont transmises à pytest.
"""

import os
import re
import subprocess
import sys

r = subprocess.run(
    [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=short",
     *sys.argv[1:]],
    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
    errors="replace", env={**os.environ, "QT_QPA_PLATFORM": "offscreen"}, timeout=900)
print(r.stdout)
if r.returncode:
    echecs = re.findall(r"^(?:FAILED|ERROR) .*", r.stdout, re.MULTILINE)
    for echec in echecs or [r.stdout[-800:].replace("\n", "%0A")]:
        print(f"::error::{echec}")
sys.exit(r.returncode)
