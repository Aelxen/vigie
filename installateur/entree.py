"""Point d'entrée de la version installée, qui n'a ni Python ni Vigie.pyw."""

import sys

from vigie.__main__ import main

sys.exit(main())
