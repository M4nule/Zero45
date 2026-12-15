# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Who may do what: the game master page only on the game laptop (unless --host-remote), brakes against guessing
PINs, team codes and the game master password, and security headers.

All decisions use the address of the connection itself (never X-Forwarded-For headers): the server runs without a
reverse proxy. Allowed host names (protection against DNS rebinding) are set at start in cli.py."""
from __future__ import annotations

import time

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from ptz.server.options import ARGS


def is_this_computer(request: Request) -> bool:
    ip = request.client.host if request.client else ""
    return ip in ARGS["own_ips"] or ip.startswith("127.")


def host_allowed(request: Request) -> bool:
    """In network mode the host pages only open on the game laptop itself (unless --host-remote)."""
    return ARGS["local"] or ARGS["host_remote"] or is_this_computer(request)


class SecurityHeaders(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        return resp



# wrong PINs per client address: slows down guessing the PIN of a running game
FAILED_PINS: dict[str, list[float]] = {}
PIN_TRIES_PER_MINUTE = 10


def client_ip(request: Request) -> str:
    return request.client.host if request.client else ""


def pin_guessing_blocked(request: Request) -> bool:
    now = time.monotonic()
    ip = client_ip(request)
    recent = [t for t in FAILED_PINS.get(ip, []) if now - t < 60]
    FAILED_PINS[ip] = recent
    return len(recent) >= PIN_TRIES_PER_MINUTE


def note_wrong_pin(request: Request):
    FAILED_PINS.setdefault(client_ip(request), []).append(time.monotonic())


# wrong game master passwords from other devices (the /host page only opens there with --host-remote). Counted per
# device and for all devices together, so neither parallel attempts nor several devices get around the limit. The game
# laptop itself is never locked out (whoever sits there does not need to guess).
FAILED_LOGINS: dict[str, list[float]] = {}
LOGIN_WINDOW_S = 600
LOGIN_TRIES_PER_DEVICE = 5
LOGIN_TRIES_ALL_DEVICES = 20


def login_blocked(request: Request) -> bool:
    if is_this_computer(request):
        return False
    now = time.monotonic()
    for ip in list(FAILED_LOGINS):
        FAILED_LOGINS[ip] = [t for t in FAILED_LOGINS[ip] if now - t < LOGIN_WINDOW_S]
        if not FAILED_LOGINS[ip]:
            del FAILED_LOGINS[ip]
    return (len(FAILED_LOGINS.get(client_ip(request), [])) >= LOGIN_TRIES_PER_DEVICE
            or sum(map(len, FAILED_LOGINS.values())) >= LOGIN_TRIES_ALL_DEVICES)


def note_wrong_login(request: Request):
    if not is_this_computer(request):
        FAILED_LOGINS.setdefault(client_ip(request), []).append(time.monotonic())
