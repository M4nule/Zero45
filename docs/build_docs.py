# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Build the PDFs in docs/ from their sources, in German and English.

    uv run --frozen python docs/build_docs.py            # all documents
    uv run --frozen python docs/build_docs.py spickzettel # only the ones whose name contains this

Sources (edit these, not the PDFs):
- docs/src/*.de.md and *.en.md: quick reference, cheat sheet for the game master, background. Markdown with
  {{ … }} placeholders: numbers (stages, thresholds, tokens, cards …) come from the game's own settings and data, so
  they always match the game. Layout: docs/src/style.css.
- The rules are the game's own rules page (/regeln), printed: they change with the game automatically.

Needs Microsoft Edge, Google Chrome or Chromium (prints the pages to PDF; Edge is part of Windows). Another browser:
set PTZ_BROWSER to its program file. The game server is started briefly in local mode for the rules page.
"""
from __future__ import annotations

import datetime as dt
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import jinja2      # noqa: E402  (both come with NiceGUI)
import markdown2   # noqa: E402
import yaml       # noqa: E402

from ptz.engine.model import (assumptions, capacity_factors, demand_total_twh, fixed_capacities,  # noqa: E402
                              peak_demand_mw)
from ptz.game import core  # noqa: E402
from ptz.i18n import force_lang, reset_lang, tr  # noqa: E402
from ptz.server import rules  # noqa: E402
from ptz.server.theme import RISK_DE, STAGE_LABELS, de  # noqa: E402

DOCS = ROOT / "docs"
SRC = DOCS / "src"
# source, PDF, language (the rules come from the game's page /regeln)
DOCUMENTS = [
    ("kurzanleitung.de.md", "Zero45_Kurzanleitung.pdf", "de"),
    ("kurzanleitung.en.md", "Zero45_Quick_reference_EN.pdf", "en"),
    ("spickzettel.de.md", "Zero45_Spickzettel_Spielleitung.pdf", "de"),
    ("spickzettel.en.md", "Zero45_Cheat_sheet_game_master_EN.pdf", "en"),
    ("hintergrund.de.md", "Zero45_Hintergrund.pdf", "de"),
    ("hintergrund.en.md", "Zero45_Background_EN.pdf", "en"),
    ("/regeln", "Zero45_Spielregeln.pdf", "de"),
    ("/regeln", "Zero45_Rules_EN.pdf", "en"),
]


# ----------------------------------------------------------------------------- numbers from the game
def context(lang: str) -> dict:
    """Everything the documents quote from the game, formatted in the document's language."""
    token = force_lang(lang)
    try:
        cfg = core.default_config()
        a = assumptions()
        years = core.stage_years()[:cfg["stages"]]
        game = core.new_game(cfg)
        tid, _ = core.add_team(game, "x")
        core.start_stage(game)
        team, cap = game["teams"][tid], core.portfolio(game, tid)
        notes = rules.stage_notes(cfg)

        def n(v, d=0):
            return de(v, d)
        stages = []
        for i, y in enumerate(years):
            stages.append({
                "no": i + 1, "label": STAGE_LABELS[i], "year": y,
                "short": STAGE_LABELS[i] if i == 0 else f"{years[i - 1] + 1}–{str(y)[2:]}", "demand": n(demand_total_twh(y)),
                "peak": n(peak_demand_mw(y) / 1e3), "coal": n(a["existing_params"]["coal_max_mw"][y] / 1e3),
                "tokens": cfg["build_tokens"][i], "co2_price": n(a["prices"]["co2"][y]),
                "co2_goal": n(cfg["co2_mt_thresholds"][i][0]), "clean_goal": n(cfg["clean_thresholds"][i][0]),
                "cost_goal": n(cfg["cost_thresholds"][i][0]), "note": notes[i] if i < len(notes) else "",
                "reserve": n(fixed_capacities(y)["reserve"] / 1e3, 1),
                "clean": [n(v) for v in cfg["clean_thresholds"][i]], "co2": [n(v) for v in cfg["co2_mt_thresholds"][i]],
                "cost": [n(v) for v in cfg["cost_thresholds"][i]],
            })
        y0 = years[0]
        cf = capacity_factors(y0)
        techs = {}
        for t in core.NEW_TECHS:
            per = core.mw_per_token(team, t, y0, cfg)
            techs[t] = {"name": core.LABELS[t], "invest": n(core.invest_eur_kw(t, y0), 2 if t == "h2_storage" else 0),
                        "per_token": n(per / 1e6, 1) if t == "h2_storage" else n(per / 1e3, 1),
                        "cf": n(cf[t]) if t in cf else "", "risk": RISK_DE[cfg["backlash_risk"][t]]}
        cards = [(tr(group) + " · " + tr(when), [(core.INFLUENCE[k][0], core.INFLUENCE[k][1]) for k in keys])
                 for group, when, keys in core.INFLUENCE_GROUPS]
        return {
            "lang": lang, "date": (dt.date.today().strftime("%d.%m.%Y") if lang == "de"
                                   else dt.date.today().strftime("%d %B %Y")),
            "stages": stages, "n_stages": cfg["stages"], "max_points": 15 * cfg["stages"],
            "lole": [n(v) for v in cfg["lole_thresholds"]],
            "token_bn": n(cfg["token_value_bn"]), "tokens": " / ".join(str(x) for x in cfg["build_tokens"]),
            "borrow": cfg["max_borrow_tokens"], "borrow_pct": n(100 * cfg["borrow_premium"]),
            "influence_start": cfg["influence_tokens_start"], "influence_price": cfg["influence_token_price"],
            "sims": cfg["simulations_per_stage"], "timers": " / ".join(str(x) for x in cfg["timer_minutes"]),
            "max_teams": cfg["max_teams"], "backlash_cut": n(100 * cfg.get("final_backlash_cut", 0.5)),
            "disaster": " / ".join(n(100 * p) for p in cfg["disaster_probability"]),
            "disaster_first": n(100 * cfg["disaster_probability"][0]),
            "disaster_last": n(100 * cfg["disaster_probability"][-1]),
            "weather": {k: n(100 * v) for k, v in cfg["weather_probabilities"].items()},
            "demand_sd": n(100 * cfg["demand_shock_sd"]),
            "techs": techs, "cards": cards,
            "firm_start": n(core.firm_capacity(cap) / 1e3), "peak_start": stages[0]["peak"],
            "gas_per_token": techs["gas_new"]["per_token"],
            "start": {k: n(team["start_cap"].get(k, team["cap"].get(k, 0)) / 1e3, 1)
                      for k in ("coal", "gas", "biomass", "ror", "onwind_old", "offwind_old")},
            "pv_start": n((team["start_cap"].get("solar_utility", 0) + team["start_cap"].get("solar_rooftop", 0)) / 1e3, 1),
            "h2_import": [{"year": y, "gw": n(a["technologies"]["h2_import"]["capacity_mw"][y] / 1e3),
                           "el": n(a["technologies"]["h2_import"]["capacity_mw"][y] / 1e3
                                   * a["technologies"]["gas_new"]["efficiency"]),
                           "price": n(a["technologies"]["h2_import"]["price"][y])}
                          for y in years if a["technologies"]["h2_import"]["capacity_mw"][y] > 0],
            "flex_shift": " / ".join(n(a["flexibility"]["shift_mw"][y] / 1e3) for y in years),
            "flex_shed": " / ".join(n(a["flexibility"]["shed_mw"][y] / 1e3) for y in years),
            "flex_price": n(a["flexibility"]["shed_price"]), "flex_hours": a["flexibility"]["shed_max_hours"],
            "biomass_twh": n(a["existing_params"]["biomass"]["energy_twh"]),
            "backlash_new": " / ".join(n(100 * cfg["backlash_rates_new"][k]) for k in ("none", "low", "moderate", "high")),
            "backlash_old": " / ".join(n(100 * cfg["backlash_rates_existing"][k])
                                       for k in ("none", "low", "moderate", "high")),
            "disaster_types": {k: n(100 * v) for k, v in cfg["disaster_type_weights"].items()},
            "storm_hit": n(100 * cfg["storm_hit_probability"]),
            "learning": n(100 * cfg["learning_rate_per_token"]),
            "learning_sd": n(100 * cfg["learning_rate_per_token"] * cfg["learning_sd_factor"], 1),
            "preset1": " / ".join(map(str, _preset("1_workshop_90")["timer_minutes"])),
            "preset2": " / ".join(map(str, _preset("2_round_2")["timer_minutes"])),
            "preset_sims": _preset("1_workshop_90").get("simulations_per_stage", cfg["simulations_per_stage"]),
            "jump_pct": n(100 * (demand_total_twh(years[1]) / demand_total_twh(years[0]) - 1)),
            "onwind_left": n(100 * core.old_fleet(team, "onwind_old", years[-1]) / team["start_cap"]["onwind_old"]),
        }
    finally:
        reset_lang(token)


def _preset(name: str) -> dict:
    return yaml.safe_load((ROOT / "ptz" / "config" / "presets" / f"{name}.yaml").read_text(encoding="utf-8"))


# ----------------------------------------------------------------------------- HTML
def render(source: str, lang: str) -> str:
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(SRC), undefined=jinja2.StrictUndefined,
                             autoescape=False)
    text = env.get_template(source).render(**context(lang))
    body = markdown2.markdown(text, extras=["tables", "markdown-in-html", "cuddled-lists", "header-ids"])
    css = (SRC / "style.css").read_text(encoding="utf-8")
    title = text.splitlines()[0].lstrip("# ").strip()
    return (f'<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8"><title>{title}</title>'
            f"<style>{css}</style></head><body>{body}</body></html>")


# ----------------------------------------------------------------------------- printing
def find_browser() -> str:
    if os.environ.get("PTZ_BROWSER"):
        return os.environ["PTZ_BROWSER"]
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ]
    for c in candidates:
        if Path(c).exists():
            return c
    for name in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge", "msedge", "chrome"):
        if shutil.which(name):
            return shutil.which(name)
    sys.exit("No Edge, Chrome or Chromium found. Set PTZ_BROWSER to the browser's program file.")


def print_pdf(browser: str, url: str, pdf: Path, wait_ms: int = 4000):
    with tempfile.TemporaryDirectory() as profile:   # own profile: works while the browser is open elsewhere
        cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-pdf-header-footer",
               f"--user-data-dir={profile}", f"--virtual-time-budget={wait_ms}", f"--print-to-pdf={pdf}", url]
        if sys.platform.startswith("linux") and os.geteuid() == 0:
            cmd.insert(1, "--no-sandbox")
        subprocess.run(cmd, check=True, capture_output=True, timeout=180)
    if not pdf.exists() or pdf.stat().st_size < 10_000:
        sys.exit(f"Printing {url} failed.")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class GameServer:
    """The game in local mode, for the rules page."""

    def __enter__(self):
        self.port = free_port()
        env = {**os.environ, "PYTHONPATH": str(ROOT), "PTZ_WORKERS": "1"}
        self.proc = subprocess.Popen([sys.executable, "-m", "ptz.server.app", "--local", "--port", str(self.port)],
                                     cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(120):
            try:
                urllib.request.urlopen(f"http://localhost:{self.port}/regeln", timeout=2)
                return self
            except OSError:
                time.sleep(0.5)
        self.proc.kill()
        sys.exit("The game did not start (needed for the rules).")

    def __exit__(self, *exc):
        self.proc.terminate()
        try:
            self.proc.wait(10)
        except subprocess.TimeoutExpired:
            self.proc.kill()


def main():
    only = sys.argv[1:]
    todo = [d for d in DOCUMENTS if not only or any(o.lower() in (d[0] + d[1]).lower() for o in only)]
    browser = find_browser()
    with tempfile.TemporaryDirectory() as tmp:
        for source, pdf, lang in [d for d in todo if not d[0].startswith("/")]:
            html_file = Path(tmp) / (pdf[:-4] + ".html")
            html_file.write_text(render(source, lang), encoding="utf-8")
            print_pdf(browser, html_file.as_uri(), DOCS / pdf, wait_ms=1500)
            print("  ", pdf)
    pages = [d for d in todo if d[0].startswith("/")]
    if pages:
        with GameServer() as server:
            for path, pdf, lang in pages:
                print_pdf(browser, f"http://localhost:{server.port}{path}?lang={lang}&druck=1", DOCS / pdf, 10000)
                print("  ", pdf)


if __name__ == "__main__":
    main()
