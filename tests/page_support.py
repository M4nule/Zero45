# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Helpers for the page tests: a fast solver stand-in and small shortcuts for the simulated users."""
from __future__ import annotations

import asyncio
import atexit
import re
import shutil
import tempfile
from pathlib import Path

import httpx
from nicegui import app, core
from nicegui.storage import Storage
from nicegui.testing import User

from ptz.game import runner

# saved games and browser storage of the tests go to a temporary folder, not to games/ and .nicegui/
TMP = Path(tempfile.mkdtemp(prefix="ptz-page-tests-"))
atexit.register(shutil.rmtree, TMP, ignore_errors=True)
GAMES_DIR = TMP / "games"
Storage.path = TMP / "storage"
app.storage = Storage()
_RESULT: dict = {}


async def run_job(fn, *args):
    """Instead of the solver processes: the engine runs once (in this process), every later calculation gets a copy
    of that result. Other jobs (warm-up, system check) are skipped."""
    if fn is not runner.run_engine:
        return 0.1
    if "r" not in _RESULT:
        _RESULT["r"] = runner.run_engine(args[0])
    summary, disp = _RESULT["r"]
    return dict(summary), disp.copy()


def new_user() -> User:
    """Another browser (own cookies, own storage) in the same simulated server."""
    return User(httpx.AsyncClient(transport=httpx.ASGITransport(core.app), base_url="http://test"))


async def tick(seconds: float = 1.3):
    """Let the pages' 1-second timers run (sync between devices, projector, game master)."""
    await asyncio.sleep(seconds)


def pin_of(user: User) -> str:
    text = " ".join(str(getattr(e, "text", "")) for e in user.current_layout.descendants())
    return re.search(r"\b(\d{6})\b", text).group(1)
