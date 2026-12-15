# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Base class of the team page's tabs: short names for what every tab needs from the page."""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

from ptz.engine.model import assumptions
from ptz.game import core

if TYPE_CHECKING:
    from ptz.server.player.page import TeamPage


class Tab:
    """One tab of the team page. self.page is the page (actions, dialogs, other tabs)."""

    def __init__(self, page: TeamPage):
        self.page = page
        self.rt = page.rt
        self.st = page.rt.state
        self.cfg = self.st["cfg"]
        self.tid = page.tid
        self.a = assumptions()

    def team(self) -> dict:
        return self.st["teams"][self.tid]

    def year(self) -> int:
        return core.stage_years()[self.st["stage"]]


def slider_value(e) -> float | None:
    """Value of a slider event, or None for anything that is not a finite number (sent by the browser)."""
    try:
        v = float(e.args)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None
