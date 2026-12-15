# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Game settings for a new game (game master and single player): the settings form, presets (built-in and own) and
the system check."""
from __future__ import annotations

import copy
import math
import re
from pathlib import Path

import yaml
from nicegui import ui

from ptz.game import core
from ptz.i18n import LANGS, lang, tr
from ptz.server import runtime
from ptz.server.theme import de

PRESETS = Path(__file__).resolve().parents[2] / "presets"


def safe_preset_name(name: str) -> str:
    """Only letters, digits, space, - and _ (no path separators or dots)."""
    return re.sub(r"[^\w \-]", "", name or "", flags=re.UNICODE).strip()[:40]


# presets that come with the game (read-only; the game master's own presets are in PRESETS)
BUILTIN_PRESETS = Path(__file__).resolve().parents[1] / "config" / "presets"
BUILTIN_LABELS = {"1_workshop_90": "Workshop 90 Min. (1. Runde)", "2_round_2": "2. Runde / erfahrene Gruppen"}


def list_presets() -> dict[str, Path]:
    PRESETS.mkdir(exist_ok=True)
    return {p.stem: p for p in sorted(PRESETS.glob("*.yaml"))}


def builtin_presets() -> dict[str, Path]:
    return {f"builtin:{p.stem}": p for p in sorted(BUILTIN_PRESETS.glob("*.yaml"))}


def preset_options() -> dict[str, str]:
    """Select options: Standard, the built-in presets (translated), then the game master's own presets."""
    opts = {"Standard": tr("Standard")}
    for key, p in builtin_presets().items():
        opts[key] = tr(BUILTIN_LABELS.get(p.stem, p.stem))
    opts.update({k: k for k in list_presets()})
    return opts


# ----------------------------------------------------------------------------- settings window
def settings_form(on_create, solo: bool = False):
    cfg = copy.deepcopy(core.default_config())
    cfg["lang"] = lang()   # a new game starts in the language the game master is using
    holder = {"cfg": cfg, "bad": set(), "preset": "Standard"}   # bad: threshold fields that are not 5 numbers

    @ui.refreshable
    def form():
        c = holder["cfg"]
        ui.label(tr("Spiel-Einstellungen")).classes("text-xl font-bold")
        with ui.row().classes("items-end gap-2"):
            presets = {**builtin_presets(), **list_presets()}
            options = preset_options()
            sel = ui.select(options, value=holder["preset"] if holder["preset"] in options else "Standard",
                            label=tr("Vorlage laden")).classes("w-72")

            def load_preset():
                keep = holder["cfg"].get("lang", lang())   # presets without a language keep the chosen one
                if sel.value == "Standard" or sel.value not in presets:
                    holder["cfg"] = {**copy.deepcopy(core.default_config()), "lang": keep}
                else:
                    cfg = {**copy.deepcopy(core.default_config()),
                           **(yaml.safe_load(presets[sel.value].read_text(encoding="utf-8")) or {})}
                    if not core.thresholds_ok(cfg):
                        ui.notify(tr("Vorlage „{0}“ nicht geladen: Jede Punkteschwelle braucht genau 5 Werte.",
                                     options[sel.value]), type="warning")
                        return
                    if cfg.get("lang") not in LANGS:
                        cfg["lang"] = keep
                    holder["cfg"] = cfg
                holder["preset"] = sel.value
                holder["bad"].clear()
                form.refresh()
            ui.button(tr("Laden"), on_click=load_preset).props("outline dense")

        with ui.expansion(tr("Ablauf"), icon="schedule", value=True).classes("w-full"):
            with ui.row().classes("gap-2 flex-wrap"):
                for i in range(c["stages"]):
                    ui.number(tr("Timer Stufe {0} (Min., 0 = aus)", i + 1), value=c["timer_minutes"][i], min=0, max=120,
                              on_change=lambda e, i=i: c["timer_minutes"].__setitem__(i, int(e.value or 0))).classes("w-40")
            with ui.row().classes("gap-2 flex-wrap"):
                ui.number(tr("Simulationen pro Stufe"), value=c["simulations_per_stage"], min=0, max=50,
                          on_change=lambda e: e.value is not None and c.update(simulations_per_stage=int(e.value))).classes("w-48")
                ui.number(tr("Max. Teams"), value=c["max_teams"], min=1, max=50,
                          on_change=lambda e: c.update(max_teams=int(e.value or 1))).classes("w-32")
                ui.number(tr("Zufalls-Seed (leer = zufällig)"), value=c.get("seed"),
                          on_change=lambda e: c.update(seed=int(e.value) if e.value not in (None, "") else None)).classes("w-56")
                if not solo:
                    ui.select({"de": "Deutsch", "en": "English"}, value=c.get("lang", lang()),
                              label=tr("Sprache des Spiels"), on_change=lambda e: c.update(lang=e.value)).classes(
                        "w-48").tooltip(tr("Sprache für Team-Seiten, Beitreten und Beamer. Jedes Gerät kann mit dem "
                                           "Knopf EN / DE unten links trotzdem umschalten."))
                ui.switch(tr("Woche abspielen (Beamer)"), value=c.get("projector_replay", False),
                          on_change=lambda e: c.update(projector_replay=e.value)).tooltip(
                    tr("Nach jeder Stufe kann die Spielleitung die Woche mit der Katastrophe (oder die schwierigste "
                       "Woche) auf dem Beamer abspielen. Aus: kein Knopf, keine Wiedergabe."))
        with ui.expansion(tr("Budget & Token"), icon="savings").classes("w-full"):
            with ui.row().classes("gap-2 flex-wrap"):
                ui.number(tr("Wert eines Bau-Tokens (Mrd. €)"), value=c["token_value_bn"], min=1, max=100, step=1,
                          on_change=lambda e: c.update(token_value_bn=float(e.value or 10))).classes("w-56")
                for i in range(c["stages"]):
                    ui.number(tr("Bau-Token Stufe {0}", i + 1), value=c["build_tokens"][i], min=0, max=100,
                              on_change=lambda e, i=i: c["build_tokens"].__setitem__(i, int(e.value or 0))).classes("w-36")
            with ui.row().classes("gap-2 flex-wrap"):
                ui.number(tr("Max. Kredit-Token pro Stufe"), value=c["max_borrow_tokens"], min=0, max=20,
                          on_change=lambda e: c.update(max_borrow_tokens=int(e.value or 0))).classes("w-56")
                ui.number(tr("Einfluss-Token zu Beginn"), value=c["influence_tokens_start"], min=0, max=4,
                          on_change=lambda e: c.update(influence_tokens_start=int(e.value or 0))).classes("w-48")
        with ui.expansion(tr("Zufall & Ereignisse"), icon="casino").classes("w-full"):
            with ui.row().classes("gap-2 flex-wrap items-center"):
                wp = c.setdefault("weather_probabilities", {"normal": 0.6, "hard": 0.3, "extreme": 0.1})

                def set_wp(key, v):
                    wp[key] = float(v or 0)
                    wp["normal"] = max(0.0, 1.0 - wp["hard"] - wp["extreme"])
                ui.number(tr("Wahrsch. schwieriges Jahr (1995)"), value=wp["hard"], min=0, max=1, step=0.05,
                          on_change=lambda e: set_wp("hard", e.value)).classes("w-60")
                ui.number(tr("Wahrsch. extremer Winter (2009)"), value=wp["extreme"], min=0, max=1, step=0.05,
                          on_change=lambda e: set_wp("extreme", e.value)).classes("w-60")
                ui.number(tr("Nachfrageschock (Std.-Abw.)"), value=c["demand_shock_sd"], min=0, max=0.1, step=0.01,
                          on_change=lambda e: c.update(demand_shock_sd=float(e.value or 0))).classes("w-56")
                ui.switch(tr("Katastrophen"), value=c["disasters_enabled"],
                          on_change=lambda e: c.update(disasters_enabled=e.value))
                ui.switch(tr("Gesellschaftliche Gegenreaktionen"), value=c["backlash_enabled"],
                          on_change=lambda e: c.update(backlash_enabled=e.value))
            with ui.row().classes("gap-2 flex-wrap"):
                for i in range(c["stages"]):
                    ui.number(tr("Katastrophe Stufe {0}", i + 1), value=c["disaster_probability"][i], min=0, max=1, step=0.05,
                              on_change=lambda e, i=i: c["disaster_probability"].__setitem__(i, float(e.value or 0))).classes("w-40")
        with ui.expansion(tr("Punkteschwellen (Fortgeschritten)"), icon="tune").classes("w-full"):
            ui.label(tr("Werte für 5, 4, 3, 2, 1 Punkte, kommagetrennt.")).classes("ptz-muted")
            bad = holder["bad"]
            ui.input(tr("Versorgungslücke (Stunden)"), value=", ".join(map(str, c["lole_thresholds"])), validation=_list_error,
                     on_change=lambda e: _set_list(c, "lole_thresholds", e.value, bad)).classes("w-96")
            for i in range(c["stages"]):
                with ui.row().classes("gap-2"):
                    ui.input(tr("CO₂-frei % Stufe {0}", i + 1), value=", ".join(map(str, c["clean_thresholds"][i])), validation=_list_error,
                             on_change=lambda e, i=i: _set_list(c["clean_thresholds"], i, e.value, bad)).classes("w-64")
                    if c.get("co2_mt_thresholds"):
                        ui.input(tr("CO₂ Mt Stufe {0}", i + 1), value=", ".join(map(str, c["co2_mt_thresholds"][i])), validation=_list_error,
                                 on_change=lambda e, i=i: _set_list(c["co2_mt_thresholds"], i, e.value, bad)).classes("w-64")
                    ui.input(tr("Kosten €/MWh Stufe {0}", i + 1), value=", ".join(map(str, c["cost_thresholds"][i])), validation=_list_error,
                             on_change=lambda e, i=i: _set_list(c["cost_thresholds"], i, e.value, bad)).classes("w-72")
        with ui.row().classes("items-end gap-2 mt-2"):
            name = ui.input(tr("Als Vorlage speichern unter")).classes("w-56")

            def save_preset():
                if not thresholds_valid():
                    return
                nm = safe_preset_name(name.value)
                if not nm:
                    ui.notify(tr("Bitte einen Namen eingeben (Buchstaben, Ziffern, Leerzeichen, - und _)"), type="warning")
                    return
                PRESETS.mkdir(exist_ok=True)
                (PRESETS / f"{nm}.yaml").write_text(yaml.safe_dump(holder["cfg"], allow_unicode=True), encoding="utf-8")
                ui.notify(tr("Vorlage „{0}“ gespeichert", nm), type="positive")
            ui.button(tr("Speichern"), on_click=save_preset).props("outline dense")
        ui.button(tr("Einzelspiel starten") if solo else tr("Spiel erstellen"),
                  on_click=lambda: thresholds_valid() and on_create(holder["cfg"])).props("color=primary size=lg").classes("mt-4")

    def thresholds_valid() -> bool:
        """Do not start a game (or save a preset) while a threshold field shows something other than 5 numbers."""
        if holder["bad"] or not core.thresholds_ok(holder["cfg"]):
            ui.notify(tr("Bitte die rot markierten Punkteschwellen korrigieren: Jede braucht genau 5 Werte."), type="warning")
            return False
        return True

    form()


def _parse_list(text) -> tuple[list[float] | None, str | None]:
    """Threshold field -> (exactly 5 numbers, None) or (None, error message)."""
    try:
        values = [float(x) for x in str(text).replace(";", ",").split(",") if x.strip()]
    except ValueError:
        return None, tr("Bitte nur Zahlen, durch Kommas getrennt")
    if not all(math.isfinite(v) for v in values):   # float() also accepts "nan" and "inf"
        return None, tr("Bitte nur Zahlen, durch Kommas getrennt")
    if len(values) != 5:
        return None, tr("Bitte genau 5 Werte angeben (für 5, 4, 3, 2, 1 Punkte).")
    return values, None


def _list_error(text) -> str | None:
    """Validation of a threshold field: the message is shown in red under the field while typing."""
    return _parse_list(text)[1]


def _set_list(target, key, text, bad: set):
    """Store the thresholds only when the field holds exactly 5 numbers; remember invalid fields (blocks game start)."""
    values, err = _parse_list(text)
    if err:
        bad.add((id(target), key))
        return
    bad.discard((id(target), key))
    target[key] = values


def system_check_row(teams_now=None, teams_max=12):
    """Button "Systemcheck": measures a stage calculation on this computer and estimates how long a stage takes."""
    async def run():
        btn.props("loading")
        out.set_text(tr("Testrechnung läuft … (ca. 10–30 Sekunden)"))
        try:
            info = await runtime.system_check()
        except Exception as e:  # noqa: BLE001
            out.set_text(tr("Systemcheck fehlgeschlagen: {0}", e))
            return
        finally:
            btn.props(remove="loading")
        now = teams_now() if teams_now else 0
        lines = [tr("Testrechnung (Stufe 4, extremer Winter): {0} gleichzeitig in {1} s.", info["workers"],
                    de(info["batch_s"], 0))]
        counts = sorted({c for c in (now, teams_max) if c})
        lines.append(tr("Geschätzte Rechenzeit pro Stufe: ") + ", ".join(
            tr("{0} Teams ≈ {1} s", c, de(runtime.stage_seconds(info, c), 0)) for c in counts))
        mem = tr(" | freier Arbeitsspeicher: {0} von {1} GB", de(info["free_gb"]), de(info["total_gb"], 0)) \
            if "free_gb" in info else ""
        lines.append(tr("Rechenprozesse: {0} | Prozessorkerne: {1}", info["workers"], info["cores"]) + mem)
        if runtime.stage_seconds(info, max(counts)) > 120:
            lines.append(tr("Das ist lang. Weniger Teams, oder – wenn genug Arbeitsspeicher frei ist (bis ~{0} GB pro "
                            "Prozess) – beim Start mehr Rechenprozesse wählen: -Workers N (Windows) bzw. --workers N.",
                            de(runtime.GB_PER_WORKER)))   # same number as in the start window
        out.set_text("\n".join(lines))
    with ui.row().classes("items-start gap-3"):
        btn = ui.button(tr("Systemcheck"), icon="speed", on_click=run).props("outline").tooltip(
            tr("Misst auf diesem Rechner, wie lange die Berechnung einer Stufe dauert."))
        out = ui.label("").classes("ptz-muted whitespace-pre-line")
