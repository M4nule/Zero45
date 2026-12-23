# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Small page building blocks used by several pages (team page, game master, projector, join page).

Everything here draws NiceGUI elements at the current place in the page. Plain names, colours and number formats are
in theme.py; whole sections of a page are in the page modules."""
from __future__ import annotations

import html
import re
import time

from nicegui import ui

from ptz.game import core
from ptz.i18n import tr
from ptz.server.theme import CAT, EVENT_ICONS, RISK_COLOR, RISK_DE, WEATHER_ICONS, de, gw, points_color, qr_svg


# ----------------------------------------------------------------------------- text and values
def amount(tech: str, mw: float, d: int = 1) -> str:
    """Capacity with unit: GW, or TWh hydrogen for the storage (stored in MWh)."""
    return f"{de(mw / 1e6, d)} TWh H₂" if tech == "h2_storage" else gw(mw, d)


def rich(text: str, icon: str = "") -> ui.row:
    """Line of text with **bold** parts (everything else is escaped), with an optional icon in front."""
    body = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(text, quote=False))
    with ui.row().classes("w-full items-start no-wrap gap-2") as row:
        if icon:
            ui.icon(icon, size="sm").classes("shrink-0")
        ui.html(body).classes("flex-1 min-w-0")
    return row


def kv(rows: list[tuple[str, str]]):
    """Label–value grid. The texts are HTML: never put user-provided text (team names) in here."""
    inner = "".join(f'<span class="k">{k}</span><span class="v">{v}</span>' for k, v in rows)
    ui.html(f'<div class="ptz-kv">{inner}</div>').classes("w-full")


def section_title(no: int, title: str, intro: str = ""):
    """Numbered section heading (build tab)."""
    with ui.row().classes("items-center ptz-section w-full gap-0"):
        ui.html(f'<span class="ptz-sec-no">{no}</span>')
        ui.label(title).classes("ptz-h2").style("margin-top:0")
    if intro:
        ui.label(intro).classes("ptz-sub")


def info_button(text: str):
    """Small (i) button; a click opens the details (works with mouse and touch). text: HTML, own text only."""
    with ui.button(icon="info_outline").props("flat round dense size=sm color=grey-7").classes("shrink-0"):
        with ui.menu().props("anchor='bottom left' self='top left'"):
            ui.html(f'<div class="text-sm" style="max-width:340px;padding:10px 12px;line-height:1.4">{text}</div>')


def risk_badge(risk: str):
    ui.badge(tr("Risiko {0}", RISK_DE[risk]), color=RISK_COLOR[risk]).props("outline").classes("text-xs")


def limits(value: float, thresholds: list, unit: str, higher_better: bool = False, d: int = 1) -> str:
    """Small table for a score box: the limit for 5 points, for the next point and for the points reached now, each
    with the distance (how much is missing or to spare). thresholds: values for 5, 4, 3, 2, 1 points."""
    ok = (lambda th: value >= th) if higher_better else (lambda th: value <= th)
    pts = next((5 - i for i, th in enumerate(thresholds[:5]) if ok(th)), 0)
    rows = []
    for p in sorted({5, min(5, pts + 1), max(1, pts)}, reverse=True):
        th = thresholds[5 - p]
        diff = abs(value - th)
        gap = f"< {de(10 ** -d, d)}" if 0 < diff < 0.5 * 10 ** -d else de(diff, d)
        if ok(th):
            txt, col = tr("{0} Spielraum", gap), "#15803d"
        else:
            txt, col = (tr("{0} fehlen", gap) if higher_better else tr("{0} zu viel", gap)), "#b91c1c"
        num_ = de(th, 0 if float(th).is_integer() else 1)
        rows.append(f'<span class="k">{tr("{0} P.", p)}</span><span>{"≥" if higher_better else "≤"} {num_} {unit}</span>'
                    f'<span class="v" style="color:{col}">{txt}</span>')
    return f'<div class="ptz-limits">{"".join(rows)}</div>'


def points_box(key: str, pts: int, value: str, target: str):
    """Big box of one score category: points, the value behind them, the limits (HTML: own text only)."""
    label, icon, color = CAT[key]
    with ui.card().classes("ptz-card flex-1 min-w-[200px]").style(f"border-top: 5px solid {color}"):
        with ui.row().classes("w-full items-center justify-between no-wrap"):
            with ui.row().classes("items-center gap-1 no-wrap"):
                ui.icon(icon).style(f"color:{color}")
                ui.label(label).classes("ptz-h3")
            ui.html(f'<span class="ptz-pts" style="background:{points_color(pts)}">{pts} / 5</span>')
        ui.label(value).classes("ptz-big ptz-num")
        ui.html(target).classes("ptz-muted w-full")


def points_chips(points: dict):
    """The three categories with their points as small coloured chips (result pop-up)."""
    with ui.row().classes("w-full gap-2 mt-2"):
        for k in CAT:
            ui.html(f'<div class="text-center"><div class="ptz-muted">{CAT[k][0]}</div>'
                    f'<span class="ptz-pts" style="background:{points_color(points[k])}">{points[k]} / 5</span></div>')


def timer_text(st: dict) -> tuple[str, bool]:
    """Countdown of the build phase ("⏱ 12:34") and whether it should blink (last 2 minutes). Empty without timer."""
    if st["phase"] != "build" or not st.get("timer_end"):
        return "", False
    rest = int(st["timer_end"] - time.time())
    if rest <= 0:
        return tr("⏱ Zeit um"), False
    return f"⏱ {rest // 60}:{rest % 60:02d}", rest <= 120


def show_timer(label: ui.label, st: dict):
    """Put the countdown into a label (called every second by the pages)."""
    text, blink = timer_text(st)
    label.text = text
    label.classes(add="ptz-blink" if blink else "", remove="" if blink else "ptz-blink")


# ----------------------------------------------------------------------------- dialogs
def ask(title: str, on_yes, yes_label: str, *, text: str | list[str] = (), body=None, container=None,
        cancel_label: str | None = None, danger: bool = False, width: str = "max-w-lg"):
    """Question dialog with "cancel" and one action. on_yes may be async. body: optional function that draws more
    content. container: a parent that is not rebuilt while the dialog is open (dialogs inside refreshable parts would
    vanish with the next refresh)."""
    def build():
        with ui.dialog() as dlg, ui.card().classes(f"ptz-card min-w-[300px] {width}"):
            ui.label(title).classes("ptz-h2").style("margin-top:0")
            for line in ([text] if isinstance(text, str) else text):
                ui.label(line).classes("text-base")
            if body is not None:
                body()

            async def yes():
                dlg.close()
                r = on_yes()
                if hasattr(r, "__await__"):
                    await r
            with ui.row().classes("w-full justify-end gap-2 mt-2"):
                ui.button(cancel_label or tr("Abbrechen"), on_click=dlg.close).props("flat")
                ui.button(yes_label, on_click=yes).props(("color=negative" if danger else "color=positive")
                                                         + " unelevated")
        dlg.open()
        return dlg
    if container is None:
        return build()
    with container:
        return build()


def icon_line(icon: str, text: str, cls: str = "", big: bool = False):
    """One line with an icon in front (event pop-ups)."""
    with ui.row().classes("items-start no-wrap " + ("gap-3 my-1" if big else "gap-2")):
        ui.icon(icon, size="lg" if big else "sm").classes("text-blue-800")
        ui.label(text).classes(("text-2xl " if big else "text-base ") + cls)


def event_lines(luck: dict | None, big: bool = False):
    """What chance brought in a stage: weather year, demand, disaster (with start week and hit technologies)."""
    if not luck:
        return
    lvl = core.weather_level(luck)
    icon_line(WEATHER_ICONS[lvl], tr("Wetterjahr {0}: {1}", luck['weather_year'], core.WEATHER_TEXT[lvl]),
              "font-bold text-red-700" if lvl == "extreme" else "", big)
    up = luck["demand_shock"] >= 0
    icon_line("trending_up" if up else "trending_down",
              tr("Stromverbrauch {0}{1} % gegenüber der Prognose", "+" if up else "−",
                 de(abs(luck['demand_shock']) * 100, 1)), "", big)
    ev = luck.get("event")
    if not ev:
        icon_line("check_circle", tr("Keine Katastrophe"), "", big)
        return
    icon_line(EVENT_ICONS.get(ev["kind"], "warning"), tr("Ab Woche {0}: ", ev["start"] // 168 + 1)
              + core.EVENT_TEXT[ev["kind"]], "font-bold text-red-700", big)
    if ev["kind"] == "storm" and ev.get("factors"):
        icon_line("build", tr("Betroffen: ") + ", ".join(
            core.LABELS.get(t, tr("PV") if t == "solar" else t) for t in ev["factors"]), "", big)


# ----------------------------------------------------------------------------- team link
def team_link_url(base: str, pin: str, tid: str, secret: str) -> str:
    """Link that adds another device to a team (also brings a team back after its phone died)."""
    return f"{base.rstrip('/')}/join?pin={pin}&team={tid}&code={secret}"


def team_link_dialog(container, url: str, team_name: str, short_code: str, join_page: str, pin: str,
                     for_host: bool = False, on_reset=None):
    """QR code, link and short team code for another device of a team, in a dialog inside `container` (a parent that
    is not rebuilt). for_host: the game master's version, with on_reset for "new link and code"."""
    with container, ui.dialog() as dlg, ui.card().classes("ptz-card min-w-[300px] max-w-md items-center"):
        ui.label(tr("Gerät für Team „{0}“ verbinden", team_name)).classes("ptz-h2 text-center").style("margin-top:0")
        ui.html(qr_svg(url)).classes("w-56 h-56")
        ui.label(tr("Mit dem anderen Gerät den QR-Code scannen oder diesen Link öffnen:")).classes("text-sm self-start")
        ui.input(value=url).props("readonly dense outlined").classes("w-full")   # select and copy
        ui.label(tr("Oder auf dem anderen Gerät {0} öffnen, die PIN {1} eingeben und dann diesen Team-Code:", join_page, pin)
                 ).classes("text-sm self-start mt-2")
        ui.label(core.format_short_code(short_code)).classes("text-4xl font-extrabold font-mono tracking-widest")
        if for_host:
            ui.label(tr("Wer diesen Link oder Code hat, spielt für das Team mit. Nur dem Team zeigen – nicht am Beamer.")
                     ).classes("text-orange-800 text-sm")
            if on_reset is not None:
                def reset():
                    dlg.close()
                    on_reset()
                ui.button(tr("Neuen Link und Code erzeugen"), icon="lock_reset", on_click=lambda: ask(
                    tr("Neuen Link und Code für „{0}“ erzeugen?", team_name), reset, tr("Neu erzeugen"),
                    text=tr("Alle Geräte des Teams werden abgemeldet und kommen nur mit dem neuen Code wieder "
                            "hinein. Der alte Link und Code gelten nicht mehr. Der Plan des Teams bleibt erhalten."),
                    container=container, danger=True, width="max-w-md")).props("flat dense color=grey-8 no-caps")
        else:
            ui.label(tr("Alle Geräte eines Teams sehen und ändern denselben Plan. Wer diesen Link oder Code hat, spielt für "
                        "euer Team mit – nur im Team weitergeben.")).classes("text-orange-800 text-sm")
        ui.button(tr("Schließen"), on_click=dlg.close).props("flat")
    dlg.open()
