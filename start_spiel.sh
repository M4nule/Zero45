#!/usr/bin/env bash
# Zero45 – start the game (Mac/Linux). No option: network mode. --local: local mode with single-player game,
# --solo: local + open the single-player game.
# Network mode asks which network the teams are in (if there are several). Linux with ufw/firewalld: opens the game
# port for that network only, until the game ends (asks for sudo once). macOS asks itself whether Python may accept
# connections. More options: --bind <IP> (network of the teams) --no-firewall (print the commands instead)
# --max-hours 8 (stop automatically; 0 = never) --port 8000 --host-remote --workers 3
# Game master password: export PTZ_PASSWORD='secret' before the start (or --password secret).
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:$PATH"
exec uv run --frozen python -m ptz.server.app "$@"
