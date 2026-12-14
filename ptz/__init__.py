# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""Zero45 – energy transition game (based on the game idea of "Path to Zero", Princeton ZERO Lab)."""
import os as _os
import platform as _platform
import sys as _sys
import sysconfig as _sysconfig

# orjson has unpatched security bugs (see pyproject.toml, override-dependencies). It is not installed any more; this
# also keeps a .venv from before that change from using it: "import orjson" then fails, and NiceGUI and FastAPI fall
# back to Python's own json module. Runs before NiceGUI/FastAPI are imported ("python -m ptz.server.app" imports this
# package first).
_sys.modules.setdefault("orjson", None)

# Windows on ARM with the x64 Python (setup.ps1 -X64): it runs under emulation and reports the machine as ARM64, so
# Polars (used by linopy) cannot read the CPU flags and refuses to load ("unknown feature flag: 'sse3'"). The emulator
# supports the SSE4.2 level of Polars' "compat" runtime (installed on Windows via pyproject.toml), so the check is
# skipped there. The native ARM64 Python (default) does not need this.
if _os.name == "nt" and _platform.machine().lower() in ("arm64", "aarch64") and _sysconfig.get_platform() == "win-amd64":
    _os.environ.setdefault("POLARS_SKIP_CPU_CHECK", "1")
