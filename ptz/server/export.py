# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Downloads at the end of a game: all results as an Excel workbook (game master, teams, single player).

Texts in the viewer's language; team names are cleaned of spreadsheet formulas."""
from __future__ import annotations

import io
import re

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from ptz.game import core, runner
from ptz.i18n import tr
from ptz.server import charts

HEAD_FILL = PatternFill("solid", fgColor="E5E7EB")


FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(cell):
    """Text cells stay text (formula injection via team names): openpyxl would store "=..." as a formula. Stored as a
    string with Excel's hidden quote prefix, so nothing is calculated, not even after editing the cell, and no
    apostrophe shows."""
    if isinstance(cell.value, str) and cell.value[:1] in FORMULA_START:
        cell.data_type = "s"
        cell.quotePrefix = True


def _sheet(wb: Workbook, title: str, head: list[str], rows: list[list], first: bool = False):
    ws = wb.active if first else wb.create_sheet()
    ws.title = title[:31]
    ws.append(head)
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = HEAD_FILL
        c.alignment = Alignment(wrap_text=True, vertical="top")
    for r in rows:
        ws.append(r)
        for c in ws[ws.max_row]:
            safe_cell(c)
    ws.freeze_panes = "B2"
    for i, h in enumerate(head, 1):
        width = max([len(str(h))] + [len(str(r[i - 1])) for r in rows if i - 1 < len(r)])
        ws.column_dimensions[get_column_letter(i)].width = min(max(8, width + 2), 40)
    return ws


def _r(x: float, d: int = 1) -> float:
    return round(float(x), d)


def results_xlsx(st: dict) -> bytes:
    """Workbook with the ranking, every team's stages (points, key figures, costs, decisions), the plant fleets and
    what chance brought."""
    wb = Workbook()
    lb = core.leaderboard(st)
    penalty = any(r["penalty"] for r in lb)   # point deductions only in games before Dec 2026
    _sheet(wb, tr("Rangliste"),
           [tr("Platz"), tr("Team"), tr("Gesamt"), tr("Versorgung"), tr("Klimaschutz"), tr("Kosten")]
           + ([tr("Abzug")] if penalty else []) + [tr("CO₂ 2030–45 (Gt)")],
           [[i, r["name"], r["total"], r["reliability"], r["clean"], r["cost"]] + ([r["penalty"]] if penalty else [])
            + [r["co2_gt"]] for i, r in enumerate(lb, 1)], first=True)

    parts_head = [tr(core.COST_PARTS.raw(k)) + " (€/MWh)" for k in core.COST_PARTS]
    tech_head = [tr("Token {0}", core.LABELS[t]) for t in core.NEW_TECHS]
    head = ([tr("Team"), tr("Stufe"), tr("Jahr"), tr("Punkte Versorgung"), tr("Punkte Klimaschutz"),
             tr("Punkte Kosten"), tr("Punkte Stufe"), tr("Lücken-Stunden"), tr("Nicht gedeckt (TWh)"),
             tr("CO₂-frei %"), tr("CO₂ Mt"), tr("g CO₂/kWh"), tr("g CO₂/kWh mit Import-CO₂"), tr("€/MWh")] + parts_head
            + [tr("Verbrauch (TWh)"), tr("Wind & Sonne (TWh)"), tr("Wind & Sonne (% des Verbrauchs)"),
               tr("Erdgas (TWh)"), tr("Kohle (TWh)"), tr("Wasserstoff-Turbinen (TWh)"), tr("Import (TWh)"),
               tr("Export (TWh)"), tr("Abregelung (TWh)"), tr("Elektrolyse (TWh)"), tr("Elektrolyse (Volllaststunden)"),
               tr("Wasserstoff-Import (TWh H₂)")]
            + tech_head + [tr("Kredit-Token"), tr("Token für Einfluss-Token"), tr("Token verfallen"),
                           tr("Umgerüstet auf H₂ (GW)"), tr("Einfluss-Karten"), tr("Protest")])
    rows = []
    for r in lb:
        t = st["teams"][r["id"]]
        for h in t["history"]:
            sm, c = h["summary"], h["cost"]
            g = sm.get("generation_twh", {})
            parts = core.cost_parts(sm, c)
            tok = core.stage_tokens(st, t, h)
            hours = runner.electrolysis_hours(sm, h.get("cap"))
            rows.append([t["name"], h["stage"] + 1, h["year"], h["points"]["reliability"], h["points"]["clean"],
                         h["points"]["cost"], h["stage_points"], sm["lole_hours"], _r(sm["unserved_twh"], 2),
                         _r(sm["clean_share"]), _r(sm["co2_mt"]), round(core.co2_intensity(sm)),
                         round(core.co2_intensity_with_imports(sm)), _r(c["eur_per_mwh"])]
                        + [_r(core.per_mwh(parts[k], sm)) for k in core.COST_PARTS]
                        + [_r(sm["demand_twh"]), _r(core.wind_solar_twh(sm)), _r(core.wind_solar_share(sm)),
                           _r(g.get("gas", 0) + g.get("gas_new", 0)), _r(g.get("coal", 0)), _r(g.get("gas_new_h2", 0)),
                           _r(sm.get("import_twh", 0)), _r(sm.get("export_twh", 0)), _r(sm.get("curtailment_twh", 0)),
                           _r(sm.get("electrolyser_twh", 0)), round(hours) if hours is not None else "",
                           _r(sm.get("h2_import_twh", 0))]
                        + [h["build"].get(x, 0) for x in core.NEW_TECHS]
                        + [tok["borrow"], tok["influence"], tok["unused"], _r(h.get("convert_mw", 0) / 1e3),
                           ", ".join(core.INFLUENCE[k][0] for k in h.get("influence_new", [])),
                           ", ".join(core.LABELS[b] for b in h["backlash"])])
    _sheet(wb, tr("Stufen"), head, rows)

    cap_head = [tr("Team"), tr("Stufe"), tr("Jahr")] + [tr(lab) + " (GW)" for lab, _, _ in charts.CAP_BAR]
    cap_rows = []
    for r in lb:
        t = st["teams"][r["id"]]
        for h in t["history"]:
            cap = h.get("cap", {})
            cap_rows.append([t["name"], h["stage"] + 1, h["year"]]
                            + [_r(sum(cap.get(k, 0.0) for k in keys) / 1e3) for _, keys, _ in charts.CAP_BAR])
    _sheet(wb, tr("Kraftwerkspark"), cap_head, cap_rows)

    luck_rows = [[i + 1, core.stage_years()[i], core.describe_luck(l)] for i, l in enumerate(st["luck"]) if l]
    _sheet(wb, tr("Zufall"), [tr("Stufe"), tr("Jahr"), tr("Ereignisse")], luck_rows)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def file_name(st: dict, ext: str) -> str:
    """zero45_123456_results.xlsx - only letters, digits and _ ."""
    base = re.sub(r"[^A-Za-z0-9_]", "", f"zero45_{st['pin']}_{tr('Ergebnisse')}")
    return f"{base}.{ext}"
