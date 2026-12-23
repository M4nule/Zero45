# SPDX-FileCopyrightText: 2026 Manuel Lerschmacher
# SPDX-License-Identifier: GPL-2.0-or-later
"""In-memory game registry with persistence and asynchronous (process-pool) stage resolution."""
from __future__ import annotations

import asyncio
import logging
import multiprocessing
import os
import re
import shutil
import time
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

import numpy as np
import pandas as pd

from ptz.game import core, runner
from ptz.i18n import tr

log = logging.getLogger("ptz")
GAMES_DIR = Path(__file__).resolve().parents[2] / "games"
SAVE_DELAY_S = 2.0   # changes within a phase are written at most every 2 s; phase changes immediately
# saved games untouched for this many days are deleted when the server starts (environment variable PTZ_KEEP_DAYS,
# 0 = keep for ever). They contain team names, and every finished single-player game stays too.
KEEP_DAYS = float(os.environ.get("PTZ_KEEP_DAYS") or 30)


_POOL: ProcessPoolExecutor | None = None
WORKERS = {"n": None}


GB_PER_WORKER = 1.25   # peak RAM of one solver process (2045 with storage abroad, flexibility, hydrogen: ~1.1 GB)


def default_workers() -> int:
    """Parallel solver processes: limited by cores and by the memory that is free when the server starts.
    Override: environment variable PTZ_WORKERS or --workers (start_spiel.ps1 -Workers 3)."""
    if os.environ.get("PTZ_WORKERS"):
        return max(1, int(os.environ["PTZ_WORKERS"]))
    cores = os.cpu_count() or 2
    n = max(1, min(cores - 1, 6))
    try:
        import psutil
        vm = psutil.virtual_memory()
        free_gb, total_gb = vm.available / 1e9, vm.total / 1e9
        by_mem = int((free_gb - 0.5) / GB_PER_WORKER)
        floor = 2 if (total_gb >= 12 and cores >= 3) else 1   # 2 processes rarely peak at the same moment
        n = max(1, min(n, max(by_mem, floor)))
        if not getattr(default_workers, "logged", False):
            default_workers.logged = True
            log.info("Simulation processes: %d (%.1f of %.1f GB free, up to ~%.1f GB per process, %d cores) – more with "
                     "start_spiel.ps1 -Workers N", n, free_gb, total_gb, GB_PER_WORKER, cores)
    except Exception:  # psutil missing: trust the core count
        pass
    return n


def pool() -> ProcessPoolExecutor:
    global _POOL
    if _POOL is None:
        n = WORKERS["n"] or default_workers()
        WORKERS["n"] = n
        _POOL = ProcessPoolExecutor(max_workers=n, mp_context=multiprocessing.get_context("spawn"))
    return _POOL


async def run_job(fn, *args):
    """Run fn in a solver process. If a process died (e.g. out of memory), the whole pool is unusable
    (BrokenProcessPool) - start a fresh pool and try once more instead of failing every later job."""
    global _POOL
    loop = asyncio.get_running_loop()
    for attempt in (1, 2):
        p = pool()
        try:
            return await loop.run_in_executor(p, fn, *args)
        except BrokenProcessPool:
            log.warning("solver process died - restarting the process pool (attempt %d)", attempt)
            if _POOL is p:
                _POOL = None
                p.shutdown(wait=False, cancel_futures=True)
            if attempt == 2:
                raise


class Runtime:
    """One running game plus caches that are not part of the saved state."""

    def __init__(self, state: dict):
        self.state = state
        self.version = 0
        self.lock = asyncio.Lock()
        self.dispatch: dict[tuple[str, int], pd.DataFrame] = {}   # resolved stage dispatch per team
        self.sim: dict[str, dict] = {}                             # last simulator result per team
        self.sim_running: set[str] = set()
        self.resolve_progress = (0, 0)
        self.replay_request = (None, 0)   # game master: (stage, counter) - the projector plays that week (not saved)
        self.ips: dict[str, str] = {}                              # team id -> device address (host page, not saved)
        self.devices: dict[str, dict[str, tuple[str, str]]] = {}  # team id -> {page id: (browser id, address)}
        self._saved_key = None                                     # (phase, stage) of the last save
        self._save_timer: asyncio.TimerHandle | None = None

    @property
    def pin(self) -> str:
        return self.state["pin"]

    @property
    def folder(self) -> Path:
        return GAMES_DIR / self.pin

    def touch(self):
        """Something changed: other pages update at once (version); the save follows within SAVE_DELAY_S, or at once
        when the phase or stage changed (crash recovery relies on those). Every click no longer writes the whole game."""
        self.version += 1
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:             # no event loop (tests, start-up): save now
            loop = None
        if loop is None or (self.state["phase"], self.state["stage"]) != self._saved_key:
            self.save_now()
        elif self._save_timer is None:   # otherwise a save is already scheduled and will include this change
            self._save_timer = loop.call_later(SAVE_DELAY_S, self.save_now)

    # ------------------------------------------------------------------ devices of a team (game master: team list)
    def device_seen(self, tid: str, page: str, browser: str, ip: str):
        """A team page connected (or reconnected)."""
        self.devices.setdefault(tid, {})[page] = (browser, ip)
        self.version += 1

    def device_gone(self, tid: str, page: str):
        if self.devices.get(tid, {}).pop(page, None) is not None:
            self.version += 1

    def device_count(self, tid: str) -> int:
        """Browsers with the team page open right now (several tabs of one browser count once)."""
        return len({b for b, _ in self.devices.get(tid, {}).values()})

    def device_ips(self, tid: str) -> list[str]:
        return sorted({ip for _, ip in self.devices.get(tid, {}).values() if ip})

    def save_now(self):
        if self._save_timer is not None:
            self._save_timer.cancel()
            self._save_timer = None
        self._saved_key = (self.state["phase"], self.state["stage"])
        try:
            core.save(self.state, GAMES_DIR)
        except Exception:  # never let a disk problem stop the game
            log.exception("could not save game %s", self.pin)

    # ------------------------------------------------------------------ dispatch storage
    def store_dispatch(self, tid: str, stage: int, disp: pd.DataFrame):
        self.dispatch[(tid, stage)] = disp
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(self.folder / f"{tid}_{stage}.npz", **{c: disp[c].to_numpy() for c in disp.columns})
        except Exception:
            log.exception("could not save dispatch")

    def get_dispatch(self, tid: str, stage: int) -> pd.DataFrame | None:
        key = (tid, stage)
        if key not in self.dispatch:
            f = self.folder / f"{tid}_{stage}.npz"
            if f.exists():
                z = np.load(f)
                self.dispatch[key] = pd.DataFrame({k: z[k] for k in z.files})
        return self.dispatch.get(key)

    # ------------------------------------------------------------------ actions
    async def simulate(self, tid: str) -> str | None:
        st = self.state
        team = st["teams"][tid]
        limit = st["cfg"]["simulations_per_stage"] + team.get("sims_extra", 0)
        if st["phase"] != "build":
            return tr("Der Simulator ist nur in der Bauphase verfügbar.")
        if team["sims_used"] >= limit:
            return tr("Keine Simulationen mehr in dieser Stufe.")
        if tid in self.sim_running:
            return tr("Simulation läuft bereits.")
        snap = core.team_snapshot(st, tid)   # the plan at the click; the team may keep building while the solver runs
        plan = core.plan_signature(snap, tid)
        args = core.engine_args(snap, tid, None)
        self.sim_running.add(tid)
        team["sims_used"] += 1
        self.touch()
        try:
            summary, disp = await run_job(runner.run_engine, args)
        except Exception as e:  # noqa: BLE001
            log.exception("simulation failed")
            team["sims_used"] -= 1
            return tr("Simulation fehlgeschlagen: {0}", e)
        finally:
            self.sim_running.discard(tid)
        if tid not in st["teams"] or st["phase"] != "build":   # team removed or build phase closed meanwhile
            return None
        ev = core.evaluate(snap, tid, summary)
        old = self.sim.get(tid)
        prev = None
        if old and old["stage"] == st["stage"]:   # keep the key figures of the previous test for a comparison
            prev = {"points": old["eval"]["points"], "eur": old["eval"]["cost"]["eur_per_mwh"],
                    "co2": old["summary"]["co2_mt"], "share": old["summary"]["clean_share"],
                    "lole": old["summary"]["lole_hours"], "time": old["time"]}
        now = time.time()
        entry = core.log_simulation(st, tid, snap["teams"][tid]["draft"], summary, ev, now)
        self.sim[tid] = {"summary": summary, "dispatch": disp, "eval": ev, "stage": st["stage"],
                         "cap": core.portfolio(snap, tid), "time": now, "prev": prev, "plan": plan, "no": entry["no"],
                         "build": dict(snap["teams"][tid]["draft"]["build"])}
        self.touch()
        return None

    async def close_and_resolve(self):
        async with self.lock:
            st = self.state
            if st["phase"] != "build":
                return
            luck = core.close_stage(st)
            self.touch()
            try:
                await self._resolve(list(st["teams"]), luck)
            finally:   # whatever happens, the game must not stay in "resolving"
                core.finish_resolution(st)
                self.sim.clear()
                self.touch()

    def failed_teams(self) -> list[str]:
        """Teams whose calculation failed in the current stage (status "Fehler")."""
        return [tid for tid, t in self.state["teams"].items() if t["status"] == "Fehler"]

    async def retry_failed(self):
        """Host: calculate the failed teams of this stage again, with the same luck as everyone else."""
        async with self.lock:
            st = self.state
            tids = self.failed_teams()
            if st["phase"] != "results" or not tids:
                return
            for tid in tids:
                st["teams"][tid]["status"] = "wird berechnet"
            self.touch()
            try:
                await self._resolve(tids, st["luck"][st["stage"]])
            finally:
                self.touch()

    async def _resolve(self, tids: list[str], luck: dict):
        """Run the stage for these teams in the solver processes and book the results; a team whose calculation
        or booking fails gets the status "Fehler" (the host can calculate it again)."""
        st = self.state
        self.resolve_progress = (0, len(tids))
        jobs = [asyncio.create_task(run_job(runner.run_engine, core.engine_args(st, tid, luck))) for tid in tids]
        results = {}
        for done, (tid, job) in enumerate(zip(tids, jobs), 1):
            try:
                results[tid] = await job
            except Exception:
                log.exception("resolution failed for %s", tid)
                results[tid] = None
            self.resolve_progress = (done, len(tids))
            self.version += 1
        for tid in tids:
            team = st["teams"].get(tid)
            if team is None:
                continue
            if results[tid] is None:
                team["status"] = "Fehler"
                continue
            if team["history"] and team["history"][-1]["stage"] == st["stage"]:   # already booked (retry)
                team["status"] = "fertig"
                continue
            try:
                summary, disp = results[tid]
                core.apply_stage_result(st, tid, summary)
                self.store_dispatch(tid, st["stage"], disp)
                team["status"] = "fertig"
            except Exception:
                log.exception("booking the result failed for %s", tid)
                team["status"] = "Fehler"


REGISTRY: dict[str, Runtime] = {}


def create(cfg: dict, mode: str = "server") -> Runtime:
    st = core.new_game(cfg, mode=mode)
    while st["pin"] in REGISTRY:
        st = core.new_game(cfg, mode=mode)
    rt = Runtime(st)
    REGISTRY[rt.pin] = rt
    rt.touch()
    return rt


def get(pin: str) -> Runtime | None:
    return REGISTRY.get(str(pin))


def load_all():
    """Restore saved games after a restart (e.g. laptop crashed)."""
    if not GAMES_DIR.exists():
        return
    for f in GAMES_DIR.glob("*.json"):
        try:
            st = core.load(f)
            if st.get("version", 1) != core.STATE_VERSION:   # saved by an older game version: incompatible
                log.info("skipping %s (old game version)", f.name)
                continue
            if st.get("phase") == "resolving":  # interrupted resolution: reopen build phase
                st["phase"] = "build"
                for t in st["teams"].values():
                    t["submitted"] = False
                    t["status"] = "bearbeitet"
                    (t.get("draft") or {}).pop("backlash", None)   # drawn again when the stage is closed
            elif st.get("phase") == "results":   # interrupted recalculation of failed teams: offer it again
                for t in st["teams"].values():
                    if t["status"] == "wird berechnet":
                        t["status"] = "Fehler"
            REGISTRY[st["pin"]] = Runtime(st)
        except Exception:
            log.exception("could not load %s", f)


def flush_all():
    """Write changes that are still waiting for their delayed save (server shutdown)."""
    for rt in list(REGISTRY.values()):
        if rt._save_timer is not None:
            rt.save_now()


PIN_RE = re.compile(r"\d{6}")


def delete_game(pin: str):
    """Remove a game from memory and disk (state file and stored charts). Only names made by the game itself."""
    pin = str(pin)
    if not PIN_RE.fullmatch(pin):
        return
    rt = REGISTRY.pop(pin, None)
    if rt is not None and rt._save_timer is not None:
        rt._save_timer.cancel()
        rt._save_timer = None
    for f in (GAMES_DIR / f"{pin}.json", GAMES_DIR / f"{pin}.json.tmp"):
        f.unlink(missing_ok=True)
    folder = GAMES_DIR / pin
    if folder.is_dir() and not folder.is_symlink():
        shutil.rmtree(folder, ignore_errors=True)


def finished_games() -> list[str]:
    """PINs of finished games (game master and single-player games)."""
    return [pin for pin, rt in REGISTRY.items() if rt.state["phase"] == "finished"]


def delete_old_games(days: float | None = None) -> int:
    """Delete saved games not changed for `days` days (KEEP_DAYS; 0 = never). Called when the server starts."""
    days = KEEP_DAYS if days is None else days
    if days <= 0 or not GAMES_DIR.exists():
        return 0
    limit = time.time() - days * 86400
    n = 0
    for f in GAMES_DIR.glob("*.json"):
        if PIN_RE.fullmatch(f.stem) and f.stat().st_mtime < limit:
            delete_game(f.stem)
            n += 1
    if n:
        log.info("deleted %d saved game(s) older than %g days (PTZ_KEEP_DAYS)", n, days)
    return n


async def system_check() -> dict:
    """Game master: run one demanding stage calculation in every solver process at the same time and measure it.
    A stage runs the teams in batches of this size, so the time per batch gives the time per stage."""
    n = WORKERS["n"] or default_workers()
    start = time.perf_counter()
    times = await asyncio.gather(*[run_job(runner.check_job) for _ in range(n)])
    info = {"workers": n, "batch_s": time.perf_counter() - start, "slowest_s": max(times), "cores": os.cpu_count() or 0}
    try:
        import psutil
        vm = psutil.virtual_memory()
        info.update(free_gb=vm.available / 1e9, total_gb=vm.total / 1e9)
    except Exception:  # psutil missing
        pass
    return info


def stage_seconds(info: dict, teams: int) -> float:
    """Estimated duration of a stage calculation for this many teams (batches of `workers` teams)."""
    return -(-max(teams, 1) // info["workers"]) * info["batch_s"]
