# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""End of the game for everyone: once the game master clicks "Spiel beenden & Siegerehrung", every team device shows
the same final view as the projector (podium, ranking, debrief, charts), with downloads: a printable page (print or
save as PDF in the browser) and an Excel workbook with all results."""
from __future__ import annotations

from nicegui import ui

from ptz.game import core
from ptz.i18n import tr
from ptz.server import export
from ptz.server.standings import debrief, keep_together, last_result_stage, podium, ranking_table, stage_charts


def downloads_row(st: dict, print_button: bool = True):
    """Buttons: printable page (opens in a new tab, printed from there) and the Excel workbook."""
    with ui.row().classes("items-center gap-2 flex-wrap ptz-noprint"):
        if print_button:
            ui.button(tr("Auswertung drucken / als PDF speichern"), icon="print",
                      on_click=lambda: ui.navigate.to(f"/auswertung/{st['pin']}", new_tab=True)).props(
                "color=primary unelevated no-caps").mark("print_debrief")
        ui.button(tr("Alle Ergebnisse als Excel"), icon="download",
                  on_click=lambda: ui.download.content(export.results_xlsx(st), export.file_name(st, "xlsx"))).props(
            "outline no-caps").mark("download_xlsx")


def final_view(st: dict, printing: bool = False):
    """Podium, ranking, debrief and the charts of the last stage - as on the projector."""
    s_res = last_result_stage(st)
    if s_res is None:
        ui.label(tr("Keine Ergebnisse.")).classes("text-lg")
        return
    lb = core.leaderboard(st)
    podium(lb)
    with keep_together():
        ui.label(tr("Rangliste (alle Stufen)")).classes("ptz-h2")
        ranking_table(st, lb)
    debrief(st, printing=printing)
    stage_charts(st, s_res, title=tr("Stufe {0} im Vergleich", s_res + 1))


PRINT_PAGE_CSS = """<style>
.ptz-final { max-width: 182mm; margin: 0 auto; }
.ptz-final .js-plotly-plot .modebar { display: none !important; }
.ptz-final .nicegui-plotly, .ptz-final .js-plotly-plot, .ptz-final .q-table__container, .ptz-final .ptz-card,
.ptz-final .ptz-keep
  { break-inside: avoid; page-break-inside: avoid; }
.ptz-final .ptz-h2, .ptz-final .ptz-h3, .ptz-final .text-lg { break-after: avoid; page-break-after: avoid; }
.ptz-final .q-table__container, .ptz-final .q-table__middle { overflow: visible !important; }
.ptz-final .q-table { width: 100% !important; table-layout: auto; }
.ptz-final .q-table td, .ptz-final .q-table th { white-space: normal !important; padding: 3px 5px !important;
  font-size: .78rem !important; height: auto !important; }
@media print { .ptz-final { max-width: none; } }
/* PRINT_CSS (app.py) hides .ptz-noprint on screen too; here the print button must be visible, except on paper */
@media screen { .ptz-final .ptz-noprint { display: flex !important; } }
</style>"""


def print_page(st: dict):
    """The printable final page (A4): title, what chance brought, final view. Printed with the button at the top (no
    automatic print dialog: it would open again on every reload and could come before the charts are drawn)."""
    ui.add_head_html(PRINT_PAGE_CSS)
    with ui.column().classes("w-full gap-2 ptz-final p-2"):
        with ui.row().classes("w-full items-center justify-between ptz-noprint"):
            ui.label(tr("Tipp: Im Druckdialog „Als PDF speichern“ wählen.")).classes("ptz-muted")
            with ui.row().classes("gap-2"):
                ui.button(tr("Drucken / als PDF speichern"), icon="print",
                          on_click=lambda: ui.run_javascript("window.print()")).props("color=primary unelevated no-caps")
                downloads_row(st, print_button=False)
        ui.label(tr("⚡ Zero45 – Auswertung")).classes("text-2xl font-extrabold")
        ui.label(tr("Spiel {0} · {1} Teams · {2} Stufen", st["pin"], len(st["teams"]), st["cfg"]["stages"])).classes("ptz-sub")
        ui.label(tr("Zero45 ist ein Lernspiel, keine Prognose: Deutschland als ein Netzknoten, perfekte Voraussicht, Kosten ohne Netze, Umlagen und Steuern.")).classes("ptz-muted text-xs")
        with ui.element("div").classes("ptz-card w-full p-2"):
            ui.label(tr("Was der Zufall brachte")).classes("ptz-h3")
            for i, luck in enumerate(st["luck"]):
                if luck:
                    ui.label(tr("Stufe {0} ({1}): ", i + 1, core.stage_years()[i]) + core.describe_luck(luck)).classes("text-sm")
        final_view(st, printing=True)
