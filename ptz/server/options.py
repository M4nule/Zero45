# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Server options: set once at start (cli.py) from the command line and environment, read by the pages."""
from __future__ import annotations

import os
import secrets

DEFAULT_PASSWORD = "energiewende"
ARGS = {"password": os.environ.get("PTZ_PASSWORD") or DEFAULT_PASSWORD, "join_urls": [], "local": False,
        "host_remote": False, "own_ips": {"127.0.0.1", "::1"}, "stop_at": None,
        # game master logins are valid until the server stops (the browser storage itself is kept on disk)
        "host_token": secrets.token_hex(16)}
