# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Notes for the game master (only on /host, never on the projector): what to say in the current stage, what teams
typically get wrong, and live hints from the game state ("team X has not simulated yet").

notes() and live_hints() return plain text (tested without a page); facilitator_card() draws them."""
from __future__ import annotations

from nicegui import ui

from ptz.engine.model import peak_demand_mw
from ptz.game import core, runner
from ptz.i18n import tr
from ptz.server import rules
from ptz.server.theme import PHASE_DE, de

# per stage: what to say at the start of the build phase / what to watch for while teams build
SAY = [
    ["Kurz erklären (ca. 8 Min.), am besten in einem Demo-Team: Ziele und Punkte → Tab „Bauen“ (Kacheln, Ampeln "
     "rechts) → Einfluss-Karten → Simulator → „Fertig melden“.",
     "Einfluss-Karten: Politik wirkt sofort, Infrastruktur (Wasserstoff, Netzausbau) erst ab der nächsten Stufe. Wer "
     "2040 Wasserstoff will, braucht die Karte spätestens in Stufe 2.",
     "Wind und Sonne sind der größte Hebel für Klima und Kosten. Elektrolyse läuft nur mit Überschuss aus Wind und "
     "Sonne – ohne ihn steht sie still.",
     "Aufgaben im Team verteilen: eine Person baut, eine testet, eine hat Karten und Zeit im Blick."],
    ["Was in Stufe 1 gebaut wurde, bleibt. Wer wenig gebaut hat, braucht jetzt viel gesicherte Leistung.",
     "Letzte Gelegenheit für Wasserstoff ab 2040: die Karte jetzt einsetzen.",
     "Netzausbau Europa wirkt ebenfalls erst ab der nächsten Stufe; Flexible Verbraucher (Politik) sofort."],
    ["Eine Wasserstoff-Karte jetzt wirkt 2045. Gasturbinen umrüsten, sobald Elektrolyse und Speicher (oder das "
     "Wasserstoff-Netz) da sind.",
     "Viele alte Windräder gehen vom Netz – Ersatz einplanen."],
    ["Letzte Stufe: Ein Protest stoppt die Hälfte von dem, was von einer Technologie geplant ist. Das Risiko steht auf jeder Karte im Tab „Bauen“.",
     "Infrastruktur-Karten und „Beschleunigte Innovation“ sind jetzt gesperrt (keine Wirkung mehr). Politik-Karten "
     "wirken sofort."],
]
WATCH = [
    ["Nur billige Sonne gebaut, Ampeln rot: Der Simulator zeigt dann Lücken am Winterabend.",
     "Einfluss-Token liegen gelassen: Politik-Karten wirken sofort, früh lohnt sich.",
     "Kohle bis zur Obergrenze behalten kostet CO₂: Sie läuft immer mit mindestens 15 %."],
    ["Ampeln nur knapp grün: Im schwierigen oder extremen Wetterjahr reicht das nicht.",
     "Importe als Polster eingeplant: Bei europaweiter Flaute fehlen sie, und CO₂-frei zählen sie nicht."],
    ["Wasserstoff unvollständig: Elektrolyse ohne Speicher oder ohne umgerüstete Turbinen nützt wenig (das Spiel "
     "warnt).",
     "Elektrolyse ohne Überschuss: Sie nutzt nur Strom aus neuen Wind- und Solaranlagen des Teams oder Abregelung – "
     "sonst steht sie still (Volllaststunden im Ergebnis).",
     "Alte Gaskraftwerke laufen vor den H₂-Turbinen, weil sie billiger sind. Wer sie behält, nutzt seinen Wasserstoff kaum und verfehlt die CO₂-Grenze."],
    ["Exporte helfen nicht gegen zu viel CO₂: Gezählt werden Tonnen in Deutschland.",
     "Klimaneutral ohne Reserve: Wer alle alten Gaskraftwerke stilllegt, riskiert Lücken im extremen Winter."],
]
LOBBY = [
    "Beitritt testen: mit einem zweiten Gerät den QR-Code scannen.",
    "Beamer-Ansicht öffnen und auf den Beamer ziehen – diese Seite bleibt bei dir.",
    "Systemcheck: zeigt, wie lange eine Stufe mit der geplanten Zahl an Teams dauert.",
    "Sprache: Knopf EN / DE unten links, für jedes Gerät einzeln.",
    "Sind alle Teams da: „Beitritt schließen“. Ein Demo-Team für die Erklärung vor dem Ende von Stufe 1 entfernen.",
]
RESULTS = [
    "Ereignisse vorlesen (Pop-up auf dem Beamer), dann kurz die Rangliste zeigen.",
    "1–2 Teams fragen: Was hat euch überrascht? Was macht ihr in der nächsten Stufe anders?",
    "Teams auf den 💡-Tipp im Tab „Ergebnisse“ hinweisen – ein Klick auf eine „Warum?“-Zeile zeigt die passende Woche.",
]
FINISHED = [
    "Auswertung (ca. 9 Min.): 3 Teams je 90 Sekunden – Strategie in einem Satz, was hat überrascht, was würdet ihr "
    "anders machen?",
    "Für alle: Welches Ziel war am schwersten – Versorgung, Klimaschutz oder Kosten?",
    "Fragen: Was war im Spiel leichter als in der Wirklichkeit? Erst sammeln, dann ergänzen, was noch nicht kam: "
    "Netze, Genehmigungen und Akzeptanz, Wärme und Verkehr, perfekte Voraussicht, Politik.",
    "Einordnen: Lernspiel, keine Prognose.",
    "Zweite Runde? Neues Spiel mit der Vorlage „2. Runde / erfahrene Gruppen“. Herausforderung: 2045 höchstens 8 Mt "
    "ohne Versorgungslücken.",
]


def notes(cfg: dict, phase: str, stage: int) -> tuple[list[str], list[str]]:
    """(what to say, what to watch for) for the current phase and stage."""
    s = min(stage, len(SAY) - 1)
    if phase == "lobby":
        return [tr(x) for x in LOBBY], []
    if phase in ("build", "resolving"):
        # what is new in the stage is in the banner right above the card – no need to repeat it here
        return [tr(x) for x in SAY[s]], [tr(x) for x in WATCH[s]]
    if phase == "results":
        say = [tr(x) for x in RESULTS]
        warn = rules.stage_notes(cfg)
        if s + 1 < min(cfg["stages"], len(warn)):
            say.append(tr("Vorschau auf die nächste Stufe: {0}", warn[s + 1]))
        return say, []
    return [tr(x) for x in FINISHED], []


def live_hints(st: dict) -> list[str]:
    """Hints from the current game state: who might need a nudge (build phase), what stood out (results)."""
    teams = list(st["teams"].values())
    if not teams:
        return []
    out = []
    if st["phase"] == "build":
        year = core.stage_years()[st["stage"]]
        peak = peak_demand_mw(year)
        no_sim = [t["name"] for t in teams if t["sims_used"] == 0 and not t.get("ready")]
        tokens = [(t["name"], core.tokens_left(st, t["id"])) for t in teams if not t.get("ready")]
        tokens = [f"{n} ({k})" for n, k in tokens if k >= 3]
        short, h2 = [], []
        for t in teams:
            cap = core.portfolio(st, t["id"])
            if core.firm_capacity(cap) + core.short_term_capacity(cap) < peak:
                short.append(t["name"])
            if core.h2_warnings(cap):
                h2.append(t["name"])
        if no_sim:
            out.append(tr("Noch nicht simuliert: {0}", ", ".join(no_sim)))
        if tokens:
            out.append(tr("Noch viele Bau-Token übrig: {0}", ", ".join(tokens)))
        if short:
            out.append(tr("Gesicherte Leistung mit Speicher & Flex unter der Spitzenlast: {0}", ", ".join(short)))
        if h2:
            out.append(tr("Wasserstoff unvollständig: {0}", ", ".join(h2)))
    elif st["phase"] in ("results", "finished"):
        s = max((h["stage"] for t in teams for h in t["history"]), default=None)
        rows = [(t["name"], h) for t in teams for h in t["history"] if h["stage"] == s]
        if not rows:
            return []
        best = max(rows, key=lambda r: r[1]["stage_points"])
        out.append(tr("Beste Stufe: {0} ({1} Punkte)", best[0], best[1]["stage_points"]))
        gaps = sorted(((n, h["summary"]["lole_hours"]) for n, h in rows if h["summary"]["lole_hours"] > 3),
                      key=lambda r: -r[1])
        if gaps:
            out.append(tr("Versorgungslücken: {0}", ", ".join(f"{n} {h} h" for n, h in gaps)))
        co2 = max(rows, key=lambda r: r[1]["summary"]["co2_mt"])
        out.append(tr("Höchster CO₂-Ausstoß: {0} ({1} Mt)", co2[0], de(co2[1]["summary"]["co2_mt"])))
        cheap = min(rows, key=lambda r: r[1]["cost"]["eur_per_mwh"])
        out.append(tr("Am günstigsten: {0} ({1} €/MWh)", cheap[0], de(cheap[1]["cost"]["eur_per_mwh"], 0)))
        idle = []
        for n, h in rows:
            hours = runner.electrolysis_hours(h["summary"], h.get("cap"))
            if hours is not None and hours < 1500:
                idle.append(f"{n} ({de(hours, 0)} h)")
        if idle:
            out.append(tr("Elektrolyse kaum gelaufen (zu wenig Überschuss): {0}", ", ".join(idle)))
        ws = sorted(((n, core.wind_solar_share(h["summary"])) for n, h in rows), key=lambda r: -r[1])
        out.append(tr("Wind & Sonne in % des Verbrauchs: {0}", ", ".join(f"{n} {de(v, 0)}" for n, v in ws)))
    return out


def facilitator_card(st: dict, view: dict):
    """Collapsible card for the game master. view: {"open": bool} - kept by the page across redraws."""
    cfg = st["cfg"]
    say, watch = notes(cfg, st["phase"], st["stage"])
    hints = live_hints(st)
    title = tr("Moderation: Stufe {0} · {1}", st["stage"] + 1, PHASE_DE[st["phase"]])
    with ui.expansion(title, icon="record_voice_over", value=view.get("open", True),
                      on_value_change=lambda e: view.update(open=e.value)).classes("w-full ptz-card bg-blue-50"):
        with ui.row().classes("w-full gap-6 items-start max-md:flex-wrap"):
            with ui.column().classes("flex-1 min-w-[280px] gap-1"):
                ui.label(tr("Ansagen")).classes("ptz-h3")
                for line in say:
                    ui.label("• " + line).classes("text-base")
            if watch:
                with ui.column().classes("flex-1 min-w-[280px] gap-1"):
                    ui.label(tr("Darauf achten")).classes("ptz-h3")
                    for line in watch:
                        ui.label("• " + line).classes("text-base")
        if hints:
            with ui.column().classes("w-full gap-1 mt-2").style(
                    "background:#fffbeb;border-left:6px solid #d97706;padding:8px 12px;border-radius:6px"):
                ui.label(tr("Jetzt im Blick")).classes("font-bold")
                for line in hints:
                    ui.label("• " + line).classes("text-base")
        ui.label(tr("Nur auf dieser Seite sichtbar, nicht in der Beamer-Ansicht.")).classes("ptz-muted text-xs")
