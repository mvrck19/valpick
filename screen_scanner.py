"""
Passive Screen-OCR Scanner for VALPICK Auto-Scan.
Uses Windows' built-in WinRT OCR via a single lightweight background
PowerShell worker (zero external packages, zero Riot API / memory access).
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wintypes
import difflib
import os
import re
import subprocess
import threading
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from agents_data import AGENTS, MAP_NAMES
from storage import RESOURCE_DIR

WORKER_SCRIPT = RESOURCE_DIR / "ocr_worker.ps1"

_TH32CS_SNAPPROCESS = 0x00000002
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_VALORANT_EXES = {"valorant-win64-shipping.exe", "valorant.exe"}
_MY_PID = os.getpid()


class _PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


def is_valorant_running() -> bool:
    """Fast, zero-subprocess Win32 snapshot check for the Valorant process."""
    k32 = ctypes.windll.kernel32
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snap = k32.CreateToolhelp32Snapshot(_TH32CS_SNAPPROCESS, 0)
    if not snap or snap == wintypes.HANDLE(-1).value:
        return True  # Fallback: don't block scanning if snapshot unavailable
    try:
        entry = _PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
        if not k32.Process32FirstW(snap, ctypes.byref(entry)):
            return False
        while True:
            if entry.szExeFile.lower() in _VALORANT_EXES:
                return True
            if not k32.Process32NextW(snap, ctypes.byref(entry)):
                return False
    finally:
        k32.CloseHandle(snap)


def is_valorant_foreground(allow_self: bool = True) -> bool:
    """Return True if the active foreground window is Valorant (or this overlay while Valorant runs)."""
    try:
        u32 = ctypes.windll.user32
        k32 = ctypes.windll.kernel32
        u32.GetForegroundWindow.restype = wintypes.HWND
        hwnd = u32.GetForegroundWindow()
        if not hwnd:
            return False
        pid = wintypes.DWORD(0)
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return False
        if allow_self and pid.value == _MY_PID:
            return True

        k32.OpenProcess.restype = wintypes.HANDLE
        hproc = k32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
        if not hproc:
            return False
        try:
            buf = ctypes.create_unicode_buffer(512)
            size = wintypes.DWORD(len(buf))
            if k32.QueryFullProcessImageNameW(hproc, 0, buf, ctypes.byref(size)):
                exe_name = os.path.basename(buf.value).lower()
                return exe_name in _VALORANT_EXES
        finally:
            k32.CloseHandle(hproc)
    except Exception:
        pass
    return False

# Precomputed lookup tables for fast, low-false-positive agent & map matching
_EXACT_MAP = {}
_LONG_AGENTS = {}  # normalized -> canonical name (length >= 5)

for _name in AGENTS:
    _norm = re.sub(r"[^A-Z]", "", _name.upper())
    _EXACT_MAP[_norm] = _name
    if len(_norm) >= 5:
        _LONG_AGENTS[_norm] = _name

_MAP_EXACT = {re.sub(r"[^A-Z]", "", m.upper()): m for m in MAP_NAMES}
_MAP_LONG = {k: v for k, v in _MAP_EXACT.items() if len(k) >= 5}

# Explicit OCR aliases for tricky Valorant typography
_ALIASES = {
    "KAYO": "KAY/O",
    "KAY0": "KAY/O",
    "KAY/0": "KAY/O",
    "KAY/O": "KAY/O",
    "K4YO": "KAY/O",
    "BRIM": "Brimstone",
    "KILLJ0Y": "Killjoy",
    "S0VA": "Sova",
    "0MEN": "Omen",
    "IS0": "Iso",
    "1SO": "Iso",
    "Y0RU": "Yoru",
    "CL0VE": "Clove",
    "TEJ0": "Tejo",
    "VET0": "Veto",
    "NE0N": "Neon",
    "PH0ENIX": "Phoenix",
    "DEADL0CK": "Deadlock",
    "HARB0R": "Harbor",
    "GEKK0": "Gekko",
    "VY5E": "Vyse",
    "HU5H": "Hush",
    "MIK5": "Miks",
    "M1KS": "Miks",
}


def _normalize_token(tok: str) -> str:
    """Normalize an OCR token while keeping uppercase OCR-digit fixes."""
    cleaned = tok.strip().upper()
    if cleaned in _ALIASES:
        return cleaned
    # Fix common OCR digit-for-letter confusions in all-caps tokens
    fixed = cleaned.replace("0", "O").replace("1", "I").replace("5", "S").replace("|", "I")
    return re.sub(r"[^A-Z]", "", fixed)


def extract_agents_from_ocr_lines(lines: List[str]) -> List[str]:
    """
    Extract ordered, deduplicated Valorant agent names from OCR text lines.
    Conservative on short names (exact match only) to avoid desktop false positives,
    fuzzy-tolerant on longer names (len >= 5).
    """
    found: List[str] = []
    seen = set()

    def _add(agent: str) -> None:
        if agent not in seen:
            seen.add(agent)
            found.append(agent)

    for line in lines:
        raw = line.strip()
        if not raw:
            continue

        # Check full line first (handles "KAY/O" or "KAY O")
        compact_line = re.sub(r"\s+", "", raw.upper())
        if compact_line in _ALIASES:
            _add(_ALIASES[compact_line])
            continue

        tokens = re.split(r"[\s,;:|•·\-]+", raw)
        for tok in tokens:
            if not tok or len(tok) < 3:
                continue

            upper_tok = tok.upper()
            if upper_tok in _ALIASES:
                _add(_ALIASES[upper_tok])
                continue

            norm = _normalize_token(tok)
            if not norm or len(norm) < 3:
                continue

            if norm in _EXACT_MAP:
                _add(_EXACT_MAP[norm])
                continue

            # Fuzzy match only for longer agent names (>= 5 chars)
            if len(norm) >= 5:
                best_agent = None
                best_ratio = 0.0
                for target_norm, canonical in _LONG_AGENTS.items():
                    if abs(len(norm) - len(target_norm)) > 2:
                        continue
                    ratio = difflib.SequenceMatcher(None, norm, target_norm).ratio()
                    if ratio > best_ratio:
                        best_ratio = ratio
                        best_agent = canonical
                if best_agent and best_ratio >= 0.84:
                    _add(best_agent)

    return found


def extract_map_from_ocr_lines(lines: List[str]) -> Optional[str]:
    """Detect a Valorant map name from OCR text lines (top-left of Agent Select)."""
    for line in lines:
        raw = line.strip()
        if not raw:
            continue
        tokens = re.split(r"[\s,;:|•·\-]+", raw)
        for tok in tokens:
            if not tok or len(tok) < 4:
                continue
            norm = _normalize_token(tok)
            if not norm or len(norm) < 4:
                continue
            if norm in _MAP_EXACT:
                return _MAP_EXACT[norm]
            if len(norm) >= 5:
                best_map = None
                best_ratio = 0.0
                for target_norm, canonical in _MAP_LONG.items():
                    if abs(len(norm) - len(target_norm)) > 2:
                        continue
                    ratio = difflib.SequenceMatcher(None, norm, target_norm).ratio()
                    if ratio > best_ratio:
                        best_ratio = ratio
                        best_map = canonical
                if best_map and best_ratio >= 0.85:
                    return best_map
    return None


class ScreenAutoScanner:
    """
    Background auto-scanner that periodically runs passive Windows OCR
    on the left side of the primary screen and invokes `on_result(agents, map_name, error)`.
    """

    def __init__(
        self,
        get_overlay_rect: Callable[[], Tuple[int, int, int, int]],
        on_result: Callable[[List[str], Optional[str], Optional[str]], None],
        interval_sec: float = 0.45,
        idle_game_interval_sec: float = 1.6,
    ):
        self._get_overlay_rect = get_overlay_rect
        self._on_result = on_result
        self._active_interval = interval_sec
        self._idle_game_interval = idle_game_interval_sec
        self._in_select = False
        self._proc: Optional[subprocess.Popen] = None
        self._stop_event = threading.Event()
        self._trigger_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self.ready = False

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def trigger_now(self) -> None:
        """Wake the worker to scan immediately."""
        self._trigger_event.set()

    def _stop_worker(self) -> None:
        with self._lock:
            self.ready = False
            if self._proc:
                try:
                    if self._proc.stdin:
                        self._proc.stdin.write("QUIT\n")
                        self._proc.stdin.flush()
                except Exception:
                    pass
                try:
                    self._proc.terminate()
                except Exception:
                    pass
                self._proc = None

    def stop(self) -> None:
        self._stop_event.set()
        self._trigger_event.set()
        self._stop_worker()

    def _ensure_worker(self) -> bool:
        with self._lock:
            if self._proc and self._proc.poll() is None and self.ready:
                return True
            if self._proc:
                try:
                    self._proc.terminate()
                except Exception:
                    pass
                self._proc = None
            self.ready = False

            creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            try:
                proc = subprocess.Popen(
                    [
                        "powershell.exe",
                        "-NoProfile",
                        "-ExecutionPolicy",
                        "Bypass",
                        "-File",
                        str(WORKER_SCRIPT),
                    ],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=creation_flags,
                )
            except Exception as exc:
                self._on_result([], None, f"OCR start failed: {exc}")
                return False

            line = proc.stdout.readline().strip() if proc.stdout else ""
            if line == "READY":
                self._proc = proc
                self.ready = True
                return True

            try:
                proc.terminate()
            except Exception:
                pass
            self._on_result([], None, line or "OCR unavailable")
            return False

    def _scan_once(self) -> None:
        if not self._ensure_worker():
            return
        try:
            ox, oy, ow, oh = self._get_overlay_rect()
        except Exception:
            ox, oy, ow, oh = (0, 0, 0, 0)

        with self._lock:
            proc = self._proc
        if not proc or not proc.stdin or not proc.stdout:
            return

        try:
            proc.stdin.write(f"SCAN {ox} {oy} {ow} {oh}\n")
            proc.stdin.flush()
            resp = proc.stdout.readline().strip()
        except Exception:
            self.ready = False
            return

        if resp.startswith("OK|"):
            payload = resp[3:]
            if "||" in payload:
                map_part, team_part = payload.split("||", 1)
                map_lines = [ln for ln in map_part.split("\t") if ln.strip()]
                team_lines = [ln for ln in team_part.split("\t") if ln.strip()]
            else:
                map_lines = [ln for ln in payload.split("\t") if ln.strip()]
                team_lines = map_lines
            agents = extract_agents_from_ocr_lines(team_lines)
            detected_map = extract_map_from_ocr_lines(map_lines)
            self._in_select = bool(agents or detected_map)
            self._on_result(agents, detected_map, None)
        elif resp.startswith("ERR|"):
            self._in_select = False
            self._on_result([], None, resp[4:])

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            if not is_valorant_running():
                # Valorant is closed -> stop OCR worker to use ~0% CPU/RAM
                self._in_select = False
                self._stop_worker()
                self._on_result([], None, "IDLE")
                self._trigger_event.wait(timeout=4.0)
                self._trigger_event.clear()
                continue

            if not is_valorant_foreground(allow_self=True):
                # User is alt-tabbed out of Valorant -> don't scan desktop/browser
                self._in_select = False
                self._on_result([], None, "BG")
                self._trigger_event.wait(timeout=1.0)
                self._trigger_event.clear()
                continue

            self._scan_once()
            wait_sec = self._active_interval if self._in_select else self._idle_game_interval
            self._trigger_event.wait(timeout=wait_sec)
            self._trigger_event.clear()
