# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Main file for the page tests (tests/test_pages.py): the real pages in local mode, without network set-up, with a
temporary games folder and a fast stand-in for the solver (one real result, computed once, for every team)."""
import importlib
import sys

from nicegui import ui

import page_support
from ptz.server import runtime

# the pages are registered when the module runs: run it again for every test (another test may have imported it)
sys.modules.pop("ptz.server.app", None)
srv = importlib.import_module("ptz.server.app")

srv.ARGS.update(local=True, join_urls=["http://test"])   # the options the server would get from cli.py
runtime.GAMES_DIR = page_support.GAMES_DIR
runtime.run_job = page_support.run_job
ui.run(storage_secret="page tests", language="de", reload=False)
