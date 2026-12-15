# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Network mode: choosing the network, warnings, firewall commands, closing joining, PIN guessing brake."""
from types import SimpleNamespace

import pytest

from ptz.game import core
from ptz.server import netsetup
from ptz.server.netsetup import Net


def nets():
    return [Net("WLAN", "192.168.43.12", 24), Net("Ethernet 2", "192.168.1.10", 24),
            Net("vEthernet (WSL)", "172.20.80.1", 20, virtual=True)]


def test_subnet():
    assert Net("x", "192.168.1.10", 24).subnet == "192.168.1.0/24"
    assert Net("x", "10.1.2.3", 16).subnet == "10.1.0.0/16"


def test_choose_bind():
    assert netsetup.choose(nets(), "192.168.1.10").name == "Ethernet 2"
    with pytest.raises(SystemExit):
        netsetup.choose(nets(), "10.9.9.9")


def test_choose_single_real_network_without_question(monkeypatch):
    monkeypatch.setattr(netsetup, "_ask", lambda p: pytest.fail("must not ask"))
    one = [Net("Ethernet 2", "192.168.1.10", 24), Net("vEthernet (WSL)", "172.20.80.1", 20, virtual=True)]
    assert netsetup.choose(one).ip == "192.168.1.10"


def test_choose_asks_between_real_networks(monkeypatch):
    answers = iter(["7", "x", "2"])          # invalid answers are asked again
    monkeypatch.setattr(netsetup, "_ask", lambda p: next(answers))
    assert netsetup.choose(nets()).name == "Ethernet 2"
    monkeypatch.setattr(netsetup, "_ask", lambda p: None)   # no console: first network
    assert netsetup.choose(nets()).name == "WLAN"


def test_choose_without_network():
    with pytest.raises(SystemExit):
        netsetup.choose([])


def test_company_network_needs_confirmation(monkeypatch):
    corp = Net("Ethernet", "10.1.2.3", 16, category="DomainAuthenticated")
    monkeypatch.setattr(netsetup, "_ask", lambda p: "")
    with pytest.raises(SystemExit):
        netsetup.check(corp)
    monkeypatch.setattr(netsetup, "_ask", lambda p: "y")
    netsetup.check(corp)
    netsetup.check(Net("WLAN", "192.168.43.12", 24, category="Private"))   # only a note


def test_linux_commands_are_limited_to_the_network():
    net = Net("wlp2s0", "192.168.43.12", 24)
    add, remove = netsetup.linux_commands("ufw", net, 8000)
    assert add[:2] == ["ufw", "allow"] and remove[:3] == ["ufw", "delete", "allow"]
    for part in ("wlp2s0", "192.168.43.0/24", "192.168.43.12", "8000"):
        assert part in add and part in remove
    add, remove = netsetup.linux_commands("firewalld", net, 8000, zone="home")
    assert "--zone=home" in add and 'source address="192.168.43.0/24"' in add[-1]
    assert add[-1].replace("--add-", "") == remove[-1].replace("--remove-", "")


def test_join_can_be_closed():
    game = {"phase": "build", "teams": {}, "cfg": {"max_teams": 8}}
    assert core.can_join(game) is None
    game["join_closed"] = True
    assert core.can_join(game)


def test_wrong_pins_are_slowed_down():
    from ptz.server import security as app
    req = SimpleNamespace(client=SimpleNamespace(host="192.168.43.99"))
    other = SimpleNamespace(client=SimpleNamespace(host="192.168.43.98"))
    app.FAILED_PINS.clear()
    for _ in range(app.PIN_TRIES_PER_MINUTE):
        assert not app.pin_guessing_blocked(req)
        app.note_wrong_pin(req)
    assert app.pin_guessing_blocked(req)
    assert not app.pin_guessing_blocked(other)
    app.FAILED_PINS.clear()


def test_wrong_host_passwords_are_limited():
    from ptz.server import security as app
    dev = [SimpleNamespace(client=SimpleNamespace(host=f"192.168.43.{i}")) for i in range(10, 20)]
    laptop = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"))
    app.FAILED_LOGINS.clear()
    for _ in range(app.LOGIN_TRIES_PER_DEVICE):
        assert not app.login_blocked(dev[0])
        app.note_wrong_login(dev[0])
    assert app.login_blocked(dev[0]) and not app.login_blocked(dev[1])      # per device
    for d in dev[1:]:
        for _ in range(app.LOGIN_TRIES_PER_DEVICE - 1):
            app.note_wrong_login(d)
    assert app.login_blocked(dev[9])                                          # all devices together
    app.note_wrong_login(laptop)
    assert not app.login_blocked(laptop)                                      # the game laptop is never locked out
    app.FAILED_LOGINS.clear()


def test_orjson_is_not_used():
    """orjson has unpatched security bugs: NiceGUI must use Python's own json module (see pyproject.toml)."""
    import sys
    from nicegui import json as nicegui_json
    assert sys.modules.get("orjson") is None
    assert nicegui_json.dumps.__module__.endswith("builtin_wrapper")


def test_devices_per_team_are_counted():
    from ptz.server import runtime
    rt = runtime.Runtime({"pin": "123456", "phase": "build", "stage": 0, "teams": {}})
    v = rt.version
    rt.device_seen("t1", "page-a", "browser-1", "192.168.43.20")
    rt.device_seen("t1", "page-b", "browser-1", "192.168.43.20")   # second tab of the same browser
    rt.device_seen("t1", "page-c", "browser-2", "192.168.43.21")
    assert rt.device_count("t1") == 2 and rt.device_ips("t1") == ["192.168.43.20", "192.168.43.21"]
    assert rt.version > v                                            # the game master page updates
    rt.device_gone("t1", "page-c")
    rt.device_gone("t1", "page-c")
    assert rt.device_count("t1") == 1 and rt.device_count("other") == 0
