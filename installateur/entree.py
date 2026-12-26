"""Point d'entrée de la version installée, qui n'a ni Python ni Vigie.pyw."""

import os
import ssl
import sys
from pathlib import Path

from vigie.__main__ import main

# Python cherche ses certificats dans un dossier qui n'existe que là où il est installé.
if sys.platform == "darwin" and Path("/etc/ssl/cert.pem").exists():
    os.environ.setdefault("SSL_CERT_FILE", "/etc/ssl/cert.pem")

# L'OpenSSL embarqué vient de Debian, qui range ailleurs les certificats de confiance.
if sys.platform == "linux" and not ssl.get_default_verify_paths().cafile:
    for certificats in ("/etc/ssl/certs/ca-certificates.crt",
                        "/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem",
                        "/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/ca-bundle.pem"):
        if Path(certificats).exists():
            os.environ["SSL_CERT_FILE"] = certificats
            break

sys.exit(main())
