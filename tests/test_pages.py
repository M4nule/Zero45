# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Page tests: simulated users click through the real pages - team page, game master, projector, join page,
single-player game. No browser; the solver is replaced by one stored result (see page_support.py), so a whole
stage takes a few seconds. What the pages show comes from the same code as in a real game."""
import pytest
from nicegui import ui
from nicegui.testing import User, user_simulation

from page_support import new_user, pin_of, tick
from ptz.game import core
from ptz.server import runtime

MAIN = __file__.replace("test_pages.py", "page_app.py")
pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


# ----------------------------------------------------------------------------- helpers
async def login_host(host: User):
    await host.open("/host")
    host.find("Passwort").type("energiewende")
    host.find("Anmelden").click()
    await tick(0.3)
    await host.open("/host")


async def new_game(host: User) -> runtime.Runtime:
    await login_host(host)
    await host.open("/host?neu=1")
    host.find("Spiel erstellen").click()
    await tick(0.3)
    await host.open("/host")
    await host.should_see("Spiel-PIN")
    return runtime.get(pin_of(host))


async def join(user: User, pin: str, name: str) -> str:
    await user.open(f"/join?pin={pin}")
    user.find("Teamname").type(name)
    user.find(kind=ui.button, content="Beitreten").click()
    await tick(0.3)
    await user.open(f"/play/{pin}")
    await user.should_see(name)
    rt = runtime.get(pin)
    return next(t for t, team in rt.state["teams"].items() if team["name"] == name)


async def close_stage(host: User, rt: runtime.Runtime):
    host.find("Bauphase beenden & Jahr simulieren").click()
    await tick(0.3)
    if rt.state["phase"] == "build":       # not all teams ready: the game asks first
        host.find("Trotzdem beenden").click()
    for _ in range(100):
        await tick(0.2)
        if rt.state["phase"] == "results":
            return
    raise AssertionError(f"stage not resolved, phase {rt.state['phase']}")


# ----------------------------------------------------------------------------- tests
async def test_start_page_and_wrong_pin():
    async with user_simulation(main_file=MAIN) as user:
        await user.open("/")
        await user.should_see("Einem Spiel beitreten")
        await user.open("/join?pin=000000")
        await user.should_see("Kein laufendes Spiel mit dieser PIN")


async def test_team_plays_two_stages():
    async with user_simulation(main_file=MAIN) as host:
        rt = await new_game(host)
        team = new_user()
        tid = await join(team, rt.pin, "Rot")
        await tick()
        await host.should_see("Teams (1)")                 # team list of the game master

        host.find("Stufe 1 starten").click()
        await tick()
        await team.should_see("Bau-Token")
        await host.should_see("Moderation: Stufe 1")                # facilitator notes, with live hints
        await host.should_see("Noch nicht simuliert: Rot")
        for _ in range(3):
            team.find(marker="add_onwind").click()
        team.find(marker="add_solar_utility").click()
        assert rt.state["teams"][tid]["draft"]["build"]["onwind"] == 3
        team.find(marker="remove_onwind").click()
        assert rt.state["teams"][tid]["draft"]["build"]["onwind"] == 2

        team.find(kind=ui.tab, content="Simulator").click()
        await tick(0.2)
        team.find(kind=ui.button, content="Simulieren").click()
        await tick(1.5)
        await team.should_see("Ergebnis der Simulation")
        await team.should_see("Am meisten Punkte kostet euch")              # the tip, in the simulator too
        await team.should_see("Kosten nach Bereichen")
        await team.should_see("Füllstand der Speicher")
        await team.should_see("Ganzes Jahr")                         # week buttons under the chart
        assert rt.state["teams"][tid]["sims_used"] == 1

        team.find(kind=ui.tab, content="Bauen").click()
        await tick(0.2)
        team.find(kind=ui.button, content="Fertig melden").click()
        await tick(0.2)
        team.find("Ja, fertig").click()
        await tick()
        assert rt.state["teams"][tid]["ready"]

        await close_stage(host, rt)                        # all ready: no question
        await tick()
        await team.should_see("So lief das Jahr")     # result pop-up on the team page
        await host.should_see("Rangliste")
        await host.should_see("Beste Stufe: Rot")
        assert len(rt.state["teams"][tid]["history"]) == 1

        host.find("Stufe 2 starten").click()
        await tick()
        assert rt.state["stage"] == 1 and rt.state["phase"] == "build"
        await team.should_see("Stufe 2/4")
        team.find(kind=ui.tab, content="Einfluss").click()
        await tick(0.2)
        team.find(kind=ui.button, content="Einsetzen").click()   # first card in the list
        assert rt.state["teams"][tid]["draft"]["influence_new"]

        await close_stage(host, rt)                        # team not ready: game master confirms
        assert len(rt.state["teams"][tid]["history"]) == 2


async def test_second_device_and_new_code():
    async with user_simulation(main_file=MAIN) as host:
        rt = await new_game(host)
        first = new_user()
        tid = await join(first, rt.pin, "Blau")
        code = core.format_short_code(core.team_short_code(rt.state, tid))

        second = new_user()                                # joins with the short team code
        await second.open(f"/join?pin={rt.pin}")
        second.find(kind=ui.input, content="Team-Code").type(code.lower().replace("-", " "))
        second.find("Mit Team-Code beitreten").click()
        await tick(0.3)
        await second.open(f"/play/{rt.pin}")
        await second.should_see("Blau")
        await tick(1.5)
        assert rt.device_count(tid) == 2

        host.find("Stufe 1 starten").click()
        await tick()
        first.find(marker="add_offwind").click()
        await tick(2.5)                                    # the other device follows within about a second
        await second.should_see("= +")
        assert rt.state["teams"][tid]["draft"]["build"]["offwind"] == 1

        await host.open("/host")
        host.find(kind=ui.table).trigger("link", tid)      # devices icon in the team list
        await tick(0.2)
        await host.should_see(code)
        host.find("Neuen Link und Code erzeugen").click()
        await tick(0.2)
        host.find("Neu erzeugen").click()
        await tick(1.5)
        assert core.format_short_code(core.team_short_code(rt.state, tid)) != code
        # the open team pages leave by themselves (in a browser: to the join page, with this note)
        await second.open(f"/join?pin={rt.pin}")
        await second.should_see("nicht mehr in seinem Team angemeldet")

        await second.open(f"/join?pin={rt.pin}")           # the old code no longer works
        second.find(kind=ui.input, content="Team-Code").type(code)
        second.find("Mit Team-Code beitreten").click()
        await tick(0.3)
        await second.should_see("Kein Team mit diesem Code")
        assert rt.state["teams"][tid]["draft"]["build"]["offwind"] == 1   # the plan is kept


async def test_projector_follows_the_game():
    async with user_simulation(main_file=MAIN) as host:
        rt = await new_game(host)
        team = new_user()
        tid = await join(team, rt.pin, "Grün")

        beamer = new_user()                                # projector tab: same game master, other browser
        await beamer.open("/beamer")
        await beamer.should_see("öffnet sich über die Spielleitung")
        await login_host(beamer)
        beamer.find(content=f"PIN {rt.pin}").click()       # "continue running game"
        await tick(0.3)
        await beamer.open("/beamer")
        await beamer.should_see("Beitreten: QR-Code scannen")
        await beamer.should_see("Grün")
        await beamer.should_not_see("Team-Code")           # no links or codes on the projector

        host.find("Stufe 1 starten").click()
        await tick()
        await beamer.should_see("0 von 1 Teams fertig")
        await beamer.should_see("Ziele in Stufe 1")
        await beamer.should_see("test/join")               # the join address stays next to the PIN

        await close_stage(host, rt)
        await tick()
        await beamer.should_see("Was ist passiert?")       # pop-up with the stage's events
        await beamer.should_see("Nächste Stufe 2")
        await beamer.should_not_see("Woche abspielen")     # replay is off by default

        rt.state["cfg"]["projector_replay"] = True         # = switch on the game master page
        rt.touch()
        await tick()
        await beamer.should_see("Woche abspielen")
        await host.open("/host")
        host.find("Woche auf dem Beamer abspielen").click()
        await tick(1.5)
        await beamer.should_see("Rote Linie: die aktuelle Stunde")   # the replay (it plays in the browser)
        await beamer.should_see("Stufe 1 (2030), Woche")

        for s in range(1, 4):                              # to the end of the game
            core.next_stage(rt.state)
            rt.touch()
            await rt.close_and_resolve()
        core.next_stage(rt.state)
        rt.touch()
        assert rt.state["phase"] == "finished" and tid in rt.state["teams"]
        await tick()
        await beamer.should_see("Auswertung: Wege der Teams")
        await beamer.should_see("Zum Gespräch")
        await beamer.should_see("Wofür die Bau-Token ausgegeben wurden")
        await host.open("/host")
        await host.should_see("Wichtige Entscheidungen")
        await host.should_see("Alle Ergebnisse als Excel")
        # after the award ceremony every team device shows the final view, with downloads
        await team.should_see("Spiel beendet")
        await team.should_see("Auswertung: Wege der Teams")
        team.find(marker="download_xlsx").click()
        await tick(0.3)
        team.find(kind=ui.tab, content="Bauen").click()      # the plan of the last stage, from its start (plan_view)
        await team.should_see("Das Spiel ist beendet. Hier seht ihr euren Plan der letzten Stufe.")
        await team.open(f"/auswertung/{rt.pin}")            # printable page: the game's teams may open it
        await team.should_see("Zero45 – Auswertung")
        await team.should_see("Drucken / als PDF speichern")   # printed with the button, no automatic dialog
        from ptz.server import final                          # this page's CSS must show it again on screen (app.PRINT_CSS)
        assert "@media screen { .ptz-final .ptz-noprint { display: flex" in final.PRINT_PAGE_CSS
        await team.should_see("Was der Zufall brachte")
        stranger = new_user()
        await stranger.open(f"/auswertung/{rt.pin}")       # nobody else
        await stranger.should_see("Die Auswertung gibt es am Ende des Spiels")


async def test_new_game_page():
    async with user_simulation(main_file=MAIN) as host:
        await login_host(host)
        await host.open("/host?neu=1")
        host.find("Systemcheck").click()
        await tick(0.5)
        await host.should_see("Geschätzte Rechenzeit pro Stufe")

        host.find("Vorlage laden").click()
        host.find("Workshop 90 Min. (1. Runde)").click()
        host.find("Laden").click()
        await tick(0.2)
        host.find("Spiel erstellen").click()
        await tick(0.3)
        await host.open("/host")
        rt = runtime.get(pin_of(host))
        assert rt.state["cfg"]["timer_minutes"] == [20, 9, 6, 6]
        assert rt.state["cfg"]["simulations_per_stage"] == 5


async def test_delete_running_game():
    async with user_simulation(main_file=MAIN) as host:
        rt = await new_game(host)
        pin = rt.pin
        await host.open("/host?neu=1")
        await host.should_see(f"PIN {pin} | Stufe 1")
        host.find(marker=f"delete-{pin}").click()
        await host.should_see("Spiel löschen?")
        host.find(kind=ui.button, content="Löschen").click()
        await tick(0.3)
        assert runtime.get(pin) is None
        assert not (runtime.GAMES_DIR / f"{pin}.json").exists()


async def test_single_player_game():
    async with user_simulation(main_file=MAIN) as user:
        await user.open("/solo")
        user.find("Einzelspiel starten").click()
        await tick(0.3)
        await user.open("/solo")                           # starts right away in stage 1
        await user.should_see("Bau-Token: 18 von 18")
        user.find(marker="add_battery").click()
        user.find("Stufe abschließen & berechnen").click()
        await tick(0.2)
        user.find("Ja, berechnen").click()
        await tick(2.0)
        await user.should_see("Weiter zur nächsten Stufe")


async def test_language_switch():
    async with user_simulation(main_file=MAIN) as user:
        await user.open("/")
        user.find("EN").click()
        await tick(0.3)
        await user.open("/")
        await user.should_see("Join a game")


async def test_game_language():
    """A game created in English shows English to new devices; the EN / DE button still wins."""
    async with user_simulation(main_file=MAIN) as host:
        await login_host(host)
        await host.open("/host?neu=1")
        host.find("Sprache des Spiels").elements.pop().set_value("en")
        host.find("Spiel erstellen").click()
        await tick(0.3)
        await host.open("/host")
        rt = runtime.get(pin_of(host))
        assert rt.state["cfg"]["lang"] == "en"
        await host.should_see("Game PIN")                  # the game master's page follows the game too

        team = new_user()
        await team.open(f"/join?pin={rt.pin}")
        await team.should_see("Team name")
        team.find("DE").click()                            # own choice of this browser
        await tick(0.3)
        await team.open(f"/join?pin={rt.pin}")
        await team.should_see("Teamname")

        other = new_user()
        await other.open("/join")                          # no game yet: German as before
        await other.should_see("Beitreten")


async def test_restore_earlier_test():
    """Simulator: every test of the stage is listed; the plan of an earlier one can be put back."""
    async with user_simulation(main_file=MAIN) as host:
        rt = await new_game(host)
        team = new_user()
        tid = await join(team, rt.pin, "Blau")
        host.find("Stufe 1 starten").click()
        await tick()
        draft = lambda: rt.state["teams"][tid]["draft"]   # noqa: E731
        for clicks in (2, 1):                              # test 1: 2 tokens wind, test 2: 3 tokens wind
            team.find(kind=ui.tab, content="Bauen").click()
            await tick(0.2)
            for _ in range(clicks):
                team.find(marker="add_onwind").click()
            team.find(kind=ui.tab, content="Simulator").click()
            await tick(0.2)
            team.find(kind=ui.button, content="Simulieren").click()
            await tick(1.5)
        await team.should_see("Eure Testläufe in dieser Stufe")
        await team.should_see("aktueller Plan")
        assert draft()["build"]["onwind"] == 3 and len(rt.state["teams"][tid]["sim_log"]) == 2

        team.find(marker="restore-1").click()              # current plan was tested: no question
        await tick(0.3)
        assert draft()["build"]["onwind"] == 2
        await team.should_see("Euer Plan entspricht Test 1")

        team.find(kind=ui.tab, content="Bauen").click()
        await tick(0.2)
        team.find(marker="add_solar_utility").click()      # untested change: restoring asks first
        team.find(kind=ui.tab, content="Simulator").click()
        await tick(0.2)
        team.find(marker="restore-2").click()
        await team.should_see("Plan von Test 2 wiederherstellen?")
        team.find("Ja, wiederherstellen").click()
        await tick(0.3)
        assert draft()["build"]["onwind"] == 3 and draft()["build"]["solar_utility"] == 0
        assert rt.state["teams"][tid]["sims_used"] == 2     # restoring uses no simulation
