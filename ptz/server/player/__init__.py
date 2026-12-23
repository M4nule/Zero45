# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Team page (also the single-player game).

page.py       the page: header, tabs, actions, sync with the game (start here)
build.py      tab "Bauen": cards for new and existing plants, panel "Euer Kraftwerkspark"
influence.py  tab "Einfluss"
simulator.py  tab "Simulator"
results.py    tabs "Ergebnisse" and "Verlauf", pop-up after a stage
blocks.py     result displays shared by simulator and results
tab.py        base class of the tabs"""
from ptz.server.player.page import build_player

__all__ = ["build_player"]
