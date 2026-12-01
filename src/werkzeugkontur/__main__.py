# SPDX-License-Identifier: GPL-3.0-or-later
"""Einstieg: python -m werkzeugkontur"""

import sys

from .gui import main

# Schutzabfrage: der Rechenprozess der 3D-Vorschau (spawn) lädt dieses Modul erneut
if __name__ == "__main__":
    sys.exit(main())
