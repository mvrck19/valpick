"""
VALPICK // HUD — Sleek Always-On-Top Valorant Agent Pick Overlay.

- Frameless top-level Windows HUD (zero game hooking, zero memory reading).
- Passive Windows OCR Auto-Scan reads map + 4 teammates automatically.
- Auto-hides when Agent Select ends and reopens for your next lobby.
- Press Alt+V anywhere to toggle visibility.
"""

from __future__ import annotations

import os
import subprocess
import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Dict, List, Optional

from agents_data import (
    AGENTS,
    MAP_NAMES,
    MAPS,
    ROLE_COLORS,
    UTILITY_LABELS,
    UTILITY_PILLARS,
)
from hotkey import GlobalHotkeyListener
from recommender import analyze_team, recommend_agents
from screen_scanner import ScreenAutoScanner
from storage import COMFORT_LABELS, ProfileStore
from tray_icon import SystemTrayIcon

# Valorant-inspired dark HUD palette
BG_DARK = "#0F1923"
BG_PANEL = "#16222E"
BG_CARD = "#1D2C3B"
BG_CARD_ALT = "#233547"
BG_INPUT = "#101B26"
BORDER = "#2B3E50"

ACCENT_RED = "#FF4655"
ACCENT_TEAL = "#00E5B4"
ACCENT_AMBER = "#F5B749"

TEXT_MAIN = "#ECE8E1"
TEXT_MUTED = "#8FA3B8"
TEXT_DIM = "#60758A"

COMFORT_COLORS = {
    0: "#546578",  # Skip
    1: "#7B93AB",  # Flex
    2: "#4ECDC4",  # Good
    3: "#F5B749",  # Main
}

HUD_WIDTH = 340
HUD_HEIGHT = 520
PID_FILE = Path(__file__).resolve().parent / "data" / "valpick.pid"


def _ensure_single_instance() -> None:
    """Ensure only one VALPICK overlay instance runs at a time."""
    PID_FILE.parent.mkdir(parents=True, exist_ok=True)
    my_pid = os.getpid()
    if PID_FILE.exists():
        try:
            old_pid = int(PID_FILE.read_text(encoding="utf-8").strip())
            if old_pid != my_pid:
                creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
                subprocess.run(
                    ["taskkill", "/PID", str(old_pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=creation_flags,
                    timeout=3,
                )
        except Exception:
            pass
    try:
        PID_FILE.write_text(str(my_pid), encoding="utf-8")
    except Exception:
        pass


class ScrollableFrame(tk.Frame):
    """Lightweight vertically scrollable container with Windows mouse-wheel support."""

    def __init__(self, parent: tk.Widget, bg: str = BG_DARK, **kwargs):
        super().__init__(parent, bg=bg, **kwargs)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.scrollbar = tk.Scrollbar(
            self,
            orient="vertical",
            command=self.canvas.yview,
            bg=BG_PANEL,
            troughcolor=BG_DARK,
            activebackground=ACCENT_RED,
            width=7,
            relief="flat",
            bd=0,
        )
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._window_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")

        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self._bind_wheel(self.canvas)
        self._bind_wheel(self.inner)

    def _on_inner_configure(self, _event=None) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event) -> None:
        self.canvas.itemconfigure(self._window_id, width=event.width)

    def _on_mousewheel(self, event) -> None:
        if self.inner.winfo_height() <= self.canvas.winfo_height():
            return
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _bind_wheel(self, widget: tk.Widget) -> None:
        widget.bind("<Enter>", lambda _e: self.canvas.bind_all("<MouseWheel>", self._on_mousewheel))
        widget.bind("<Leave>", lambda _e: self.canvas.unbind_all("<MouseWheel>"))


class ValPickOverlay:
    def __init__(
        self,
        store: Optional[ProfileStore] = None,
        enable_scanner: bool = True,
        start_hidden: bool = True,
    ):
        self.store = store or ProfileStore()
        self.teammates: List[str] = []
        self._last_ocr_agents: List[str] = []
        self.selected_map: str = "Any Map"
        self._last_ocr_map: Optional[str] = None
        self._in_agent_select: bool = False
        self._empty_scan_streak: int = 0
        self._auto_hidden: bool = start_hidden
        self._manual_pinned: bool = False

        self.active_tab = "pick"
        self.picker_role_filter = "All"
        self.pool_role_filter = "All"
        self.manual_edit_open = False
        self.compact_mode = False
        self.visible = not start_hidden

        self._drag_x = 0
        self._drag_y = 0
        self._toast_after_id: Optional[str] = None

        self.root = tk.Tk()
        self.root.title("VALPICK // Overlay")
        icon_path = Path(__file__).resolve().parent / "valpick.ico"
        if icon_path.exists():
            try:
                self.root.iconbitmap(str(icon_path))
            except Exception:
                pass
        self.root.configure(bg=BG_DARK)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)

        opacity = float(self.store.settings.get("opacity", 0.92))
        self.root.attributes("-alpha", opacity)

        # Compact sleek HUD dimensions
        w = HUD_WIDTH
        h = HUD_HEIGHT
        x = int(self.store.settings.get("x", 40))
        y = int(self.store.settings.get("y", 60))
        self._full_size = (w, h)
        self._overlay_rect = (x, y, w, h)
        self.root.geometry(f"{w}x{h}+{x}+{y}")
        self.root.bind("<Configure>", self._on_window_configure)

        self.shell = tk.Frame(self.root, bg=BG_DARK, highlightbackground=BORDER, highlightthickness=1)
        self.shell.pack(fill="both", expand=True)

        self._build_titlebar()
        self._build_tabs()
        self._build_body()
        self._build_toast_bar()

        self._refresh_pick_tab()

        if start_hidden:
            self.root.withdraw()

        self.hotkey = GlobalHotkeyListener(callback=self._schedule_toggle_visibility)
        self.hotkey.start()

        self.tray = SystemTrayIcon(
            icon_path=icon_path,
            on_toggle=self._schedule_toggle_visibility,
            on_quit=lambda: self.root.after(0, self.on_close),
        )
        self.tray.start()

        self.scanner: Optional[ScreenAutoScanner] = None
        if enable_scanner:
            self.scanner = ScreenAutoScanner(
                get_overlay_rect=self._get_overlay_rect,
                on_result=self._schedule_ocr_result,
                interval_sec=0.45,
                idle_game_interval_sec=1.6,
            )
            self.scanner.start()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    # ------------------------------------------------------------------
    # Title bar & Window Controls
    # ------------------------------------------------------------------
    def _build_titlebar(self) -> None:
        bar = tk.Frame(self.shell, bg=BG_PANEL, height=30)
        bar.pack(fill="x", side="top")
        bar.pack_propagate(False)

        stripe = tk.Frame(bar, bg=ACCENT_RED, width=3)
        stripe.pack(side="left", fill="y")

        title = tk.Label(
            bar,
            text="VALPICK",
            bg=BG_PANEL,
            fg=TEXT_MAIN,
            font=("Segoe UI Semibold", 9),
            padx=7,
        )
        title.pack(side="left")

        self.scan_badge = tk.Label(
            bar,
            text="● AUTO",
            bg="#123A32",
            fg=ACCENT_TEAL,
            font=("Segoe UI", 7, "bold"),
            padx=5,
            pady=1,
        )
        self.scan_badge.pack(side="left", padx=(0, 4))

        hotkey_hint = tk.Label(
            bar,
            text="Alt+V",
            bg=BG_CARD,
            fg=TEXT_DIM,
            font=("Segoe UI", 7),
            padx=4,
            pady=1,
        )
        hotkey_hint.pack(side="left")

        for w in (bar, title, self.scan_badge, hotkey_hint):
            w.bind("<ButtonPress-1>", self._start_drag)
            w.bind("<B1-Motion>", self._on_drag)

        tk.Button(
            bar,
            text="×",
            command=self.on_close,
            bg=BG_PANEL,
            fg=TEXT_MUTED,
            activebackground=ACCENT_RED,
            activeforeground=TEXT_MAIN,
            font=("Segoe UI", 10, "bold"),
            bd=0,
            padx=6,
            cursor="hand2",
        ).pack(side="right", fill="y")

        self.btn_compact = tk.Button(
            bar,
            text="—",
            command=self._toggle_compact,
            bg=BG_PANEL,
            fg=TEXT_MUTED,
            activebackground=BG_CARD_ALT,
            activeforeground=TEXT_MAIN,
            font=("Segoe UI", 8, "bold"),
            bd=0,
            padx=6,
            cursor="hand2",
        )
        self.btn_compact.pack(side="right", fill="y")

        self.opacity_var = tk.DoubleVar(value=float(self.store.settings.get("opacity", 0.92)))
        tk.Scale(
            bar,
            from_=0.45,
            to=1.0,
            resolution=0.05,
            orient="horizontal",
            variable=self.opacity_var,
            command=self._on_opacity_change,
            showvalue=False,
            length=48,
            sliderlength=9,
            width=5,
            bg=BG_PANEL,
            fg=TEXT_MUTED,
            troughcolor=BG_DARK,
            activebackground=ACCENT_RED,
            highlightthickness=0,
            bd=0,
        ).pack(side="right", padx=(2, 4))

    def _on_window_configure(self, _event=None) -> None:
        if self.visible:
            self._overlay_rect = (
                self.root.winfo_x(),
                self.root.winfo_y(),
                self.root.winfo_width(),
                self.root.winfo_height(),
            )
        else:
            self._overlay_rect = (0, 0, 0, 0)

    def _get_overlay_rect(self) -> tuple[int, int, int, int]:
        return self._overlay_rect if self.visible else (0, 0, 0, 0)

    def _schedule_ocr_result(self, agents: List[str], detected_map: Optional[str], error: Optional[str]) -> None:
        try:
            self.root.after(0, lambda: self._handle_ocr_result(agents, detected_map, error))
        except Exception:
            pass

    def _handle_ocr_result(self, agents: List[str], detected_map: Optional[str], error: Optional[str]) -> None:
        if error in ("IDLE", "BG"):
            label = "● IDLE" if error == "IDLE" else "● PAUSED"
            self.scan_badge.configure(text=label, bg=BG_CARD, fg=TEXT_DIM)
            self._last_ocr_map = None
            self._last_ocr_agents = []
            # Immediately hide when Valorant is closed or alt-tabbed,
            # unless the user manually opened the overlay via tray / Alt+V.
            if self.visible and not self._manual_pinned:
                self._in_agent_select = False
                self._empty_scan_streak = 0
                self.root.withdraw()
                self.visible = False
                self._auto_hidden = True
            return
        if error:
            self.scan_badge.configure(text="● ERR", bg="#3A1820", fg="#FF7A85")
            return

        detected = agents[:4]
        in_select_now = bool(detected_map or detected)

        if in_select_now:
            self._in_agent_select = True
            self._empty_scan_streak = 0
            self._manual_pinned = False
            # Auto-show whenever Agent Select starts
            if self._auto_hidden and not self.visible:
                self._auto_hidden = False
                if self.compact_mode:
                    self._toggle_compact()
                self.root.deiconify()
                self.root.attributes("-topmost", True)
                self.root.lift()
                self.visible = True
        else:
            self._last_ocr_map = None
            self._last_ocr_agents = []
            self.scan_badge.configure(text="● AUTO", bg="#123A32", fg=ACCENT_TEAL)
            self._empty_scan_streak += 1
            # Auto-hide whenever NOT in Agent Select (main menu, queue, or in-game),
            # unless the user manually summoned it with Alt+V or is editing MY POOL.
            if (
                self.visible
                and not self._manual_pinned
                and self.active_tab != "pool"
                and self._empty_scan_streak >= 3
            ):
                self._in_agent_select = False
                self._empty_scan_streak = 0
                self.root.withdraw()
                self.visible = False
                self._auto_hidden = True
            return

        changed = False
        toast_parts: List[str] = []

        if detected_map and detected_map != self._last_ocr_map:
            self._last_ocr_map = detected_map
            self.selected_map = detected_map
            self.map_var.set(detected_map)
            changed = True
            toast_parts.append(f"Map: {detected_map}")

        if not detected:
            self._last_ocr_agents = []
            badge_txt = f"● {self.selected_map.upper()}" if detected_map else "● AUTO"
            self.scan_badge.configure(text=badge_txt, bg="#123A32", fg=ACCENT_TEAL)
        else:
            self.scan_badge.configure(text=f"● {len(detected)} FOUND", bg="#123A32", fg=ACCENT_TEAL)
            if detected != self._last_ocr_agents:
                self._last_ocr_agents = list(detected)
                self.teammates = list(detected)
                changed = True
                toast_parts.append(", ".join(detected))

        if changed:
            self._refresh_pick_tab()
            if toast_parts:
                self.show_toast("Auto-Scan: " + " | ".join(toast_parts), ACCENT_TEAL)

    def _force_rescan(self) -> None:
        self._last_ocr_agents = []
        self._last_ocr_map = None
        if self.scanner:
            self.scanner.trigger_now()
            self.show_toast("Scanning screen...", ACCENT_AMBER)

    def _start_drag(self, event) -> None:
        self._drag_x = event.x_root - self.root.winfo_x()
        self._drag_y = event.y_root - self.root.winfo_y()

    def _on_drag(self, event) -> None:
        nx = event.x_root - self._drag_x
        ny = event.y_root - self._drag_y
        self.root.geometry(f"+{nx}+{ny}")

    def _on_opacity_change(self, val: str) -> None:
        alpha = float(val)
        self.root.attributes("-alpha", alpha)
        self.store.settings["opacity"] = round(alpha, 2)

    def _toggle_compact(self) -> None:
        self.compact_mode = not self.compact_mode
        x = self.root.winfo_x()
        y = self.root.winfo_y()
        if self.compact_mode:
            self.tab_bar.pack_forget()
            self.body_container.pack_forget()
            self.toast_bar.pack_forget()
            self.btn_compact.configure(text="□")
            self.root.geometry(f"220x32+{x}+{y}")
        else:
            self.tab_bar.pack(fill="x", side="top")
            self.body_container.pack(fill="both", expand=True)
            self.toast_bar.pack(fill="x", side="bottom")
            self.btn_compact.configure(text="—")
            w, h = self._full_size
            self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _schedule_toggle_visibility(self) -> None:
        self.root.after(0, self.toggle_visibility)

    def toggle_visibility(self) -> None:
        self._auto_hidden = False
        if self.visible:
            self._manual_pinned = False
            self.root.withdraw()
            self.visible = False
        else:
            self._manual_pinned = True
            self.root.deiconify()
            self.root.attributes("-topmost", True)
            self.root.lift()
            self.visible = True

    # ------------------------------------------------------------------
    # Navigation Tabs (2 clean tabs: PICK & MY POOL)
    # ------------------------------------------------------------------
    def _build_tabs(self) -> None:
        self.tab_bar = tk.Frame(self.shell, bg=BG_DARK, height=28)
        self.tab_bar.pack(fill="x", side="top")
        self.tab_bar.pack_propagate(False)

        self.tab_buttons: Dict[str, tk.Button] = {}
        for key, label in (("pick", "PICK HELPER"), ("pool", "MY POOL")):
            btn = tk.Button(
                self.tab_bar,
                text=label,
                command=lambda k=key: self._switch_tab(k),
                bg=BG_DARK,
                fg=TEXT_MUTED,
                activebackground=BG_PANEL,
                activeforeground=TEXT_MAIN,
                font=("Segoe UI Semibold", 8),
                bd=0,
                cursor="hand2",
            )
            btn.pack(side="left", fill="both", expand=True)
            self.tab_buttons[key] = btn

        self._style_tabs()

    def _style_tabs(self) -> None:
        for key, btn in self.tab_buttons.items():
            if key == self.active_tab:
                btn.configure(bg=BG_CARD, fg=ACCENT_RED)
            else:
                btn.configure(bg=BG_DARK, fg=TEXT_MUTED)

    def _switch_tab(self, key: str) -> None:
        self.active_tab = key
        self._style_tabs()
        for name, frame in self.tab_frames.items():
            if name == key:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()
        if key == "pick":
            self._refresh_pick_tab()
        elif key == "pool":
            self._refresh_pool_tab()

    # ------------------------------------------------------------------
    # Main Body Container & Status Bar
    # ------------------------------------------------------------------
    def _build_body(self) -> None:
        self.body_container = tk.Frame(self.shell, bg=BG_DARK)
        self.body_container.pack(fill="both", expand=True)

        self.tab_frames: Dict[str, tk.Frame] = {
            "pick": tk.Frame(self.body_container, bg=BG_DARK),
            "pool": tk.Frame(self.body_container, bg=BG_DARK),
        }
        self._build_pick_tab(self.tab_frames["pick"])
        self._build_pool_tab(self.tab_frames["pool"])
        self.tab_frames["pick"].pack(fill="both", expand=True)

    def _build_toast_bar(self) -> None:
        self.toast_bar = tk.Frame(self.shell, bg=BG_PANEL, height=20)
        self.toast_bar.pack(fill="x", side="bottom")
        self.toast_bar.pack_propagate(False)
        self.toast_label = tk.Label(
            self.toast_bar,
            text="Auto-Scan active • Auto-hides when match starts",
            bg=BG_PANEL,
            fg=TEXT_DIM,
            font=("Segoe UI", 7),
            anchor="w",
            padx=7,
        )
        self.toast_label.pack(fill="both", expand=True)

    def show_toast(self, message: str, color: str = ACCENT_TEAL) -> None:
        self.toast_label.configure(text=message, fg=color)
        if self._toast_after_id:
            self.root.after_cancel(self._toast_after_id)
        self._toast_after_id = self.root.after(
            3200,
            lambda: self.toast_label.configure(
                text="Auto-Scan active • Auto-hides when match starts",
                fg=TEXT_DIM,
            ),
        )

    # ==================================================================
    # TAB 1: PICK HELPER
    # ==================================================================
    def _build_pick_tab(self, parent: tk.Frame) -> None:
        # 1. Compact Map Bar
        map_box = tk.Frame(parent, bg=BG_PANEL, padx=7, pady=4)
        map_box.pack(fill="x", padx=6, pady=(6, 3))

        tk.Label(
            map_box,
            text="MAP",
            bg=BG_PANEL,
            fg=TEXT_MUTED,
            font=("Segoe UI Semibold", 7),
        ).pack(side="left", padx=(0, 5))

        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Val.TCombobox",
            fieldbackground=BG_INPUT,
            background=BG_CARD,
            foreground=TEXT_MAIN,
            arrowcolor=TEXT_MAIN,
            bordercolor=BORDER,
            lightcolor=BG_INPUT,
            darkcolor=BG_INPUT,
        )
        style.map(
            "Val.TCombobox",
            fieldbackground=[("readonly", BG_INPUT)],
            foreground=[("readonly", TEXT_MAIN)],
            selectbackground=[("readonly", BG_INPUT)],
            selectforeground=[("readonly", TEXT_MAIN)],
        )
        self.map_var = tk.StringVar(value=self.selected_map)
        map_combo = ttk.Combobox(
            map_box,
            textvariable=self.map_var,
            values=["Any Map"] + MAP_NAMES,
            state="readonly",
            width=10,
            style="Val.TCombobox",
        )
        map_combo.pack(side="left")
        map_combo.bind("<<ComboboxSelected>>", self._on_map_selected)

        self.map_style_lbl = tk.Label(
            map_box,
            text="Auto-detects",
            bg=BG_PANEL,
            fg=TEXT_DIM,
            font=("Segoe UI", 7),
            padx=6,
            anchor="w",
        )
        self.map_style_lbl.pack(side="left", fill="x", expand=True)

        # 2. Teammate Slots + Compact Controls (Edit / Rescan / Clear)
        team_box = tk.Frame(parent, bg=BG_PANEL, padx=7, pady=5)
        team_box.pack(fill="x", padx=6, pady=3)

        top_row = tk.Frame(team_box, bg=BG_PANEL)
        top_row.pack(fill="x")
        tk.Label(
            top_row,
            text="TEAMMATES",
            bg=BG_PANEL,
            fg=TEXT_MUTED,
            font=("Segoe UI Semibold", 7),
        ).pack(side="left")

        tk.Button(
            top_row,
            text="Clear",
            command=self._clear_teammates,
            bg=BG_CARD,
            fg=TEXT_MUTED,
            activebackground=ACCENT_RED,
            activeforeground=TEXT_MAIN,
            font=("Segoe UI", 7, "bold"),
            bd=0,
            padx=5,
            pady=1,
            cursor="hand2",
        ).pack(side="right")

        tk.Button(
            top_row,
            text="Rescan",
            command=self._force_rescan,
            bg="#123A32",
            fg=ACCENT_TEAL,
            activebackground=ACCENT_TEAL,
            activeforeground=BG_DARK,
            font=("Segoe UI", 7, "bold"),
            bd=0,
            padx=5,
            pady=1,
            cursor="hand2",
        ).pack(side="right", padx=(0, 3))

        self.btn_edit = tk.Button(
            top_row,
            text="Edit",
            command=self._toggle_manual_edit,
            bg=BG_CARD,
            fg=TEXT_MAIN,
            activebackground=BG_CARD_ALT,
            activeforeground=TEXT_MAIN,
            font=("Segoe UI", 7, "bold"),
            bd=0,
            padx=6,
            pady=1,
            cursor="hand2",
        )
        self.btn_edit.pack(side="right", padx=(0, 3))

        self.slot_frame = tk.Frame(team_box, bg=BG_PANEL)
        self.slot_frame.pack(fill="x", pady=(4, 0))
        self.slot_buttons: List[tk.Button] = []
        for idx in range(4):
            btn = tk.Button(
                self.slot_frame,
                text=f"P{idx + 1}",
                command=lambda i=idx: self._remove_slot(i),
                bg=BG_INPUT,
                fg=TEXT_DIM,
                activebackground=BG_CARD_ALT,
                activeforeground=TEXT_MAIN,
                font=("Segoe UI Semibold", 8),
                bd=0,
                pady=3,
                cursor="hand2",
            )
            btn.pack(side="left", fill="x", expand=True, padx=(0 if idx == 0 else 3, 0))
            self.slot_buttons.append(btn)

        # 3. Collapsible Manual Agent Picker (hidden by default!)
        self.picker_box = tk.Frame(parent, bg=BG_PANEL, padx=7, pady=5)

        filter_row = tk.Frame(self.picker_box, bg=BG_PANEL)
        filter_row.pack(fill="x")

        self.picker_search_var = tk.StringVar()
        self.picker_search_var.trace_add("write", lambda *_: self._render_agent_grid())
        search_entry = tk.Entry(
            filter_row,
            textvariable=self.picker_search_var,
            bg=BG_INPUT,
            fg=TEXT_MAIN,
            insertbackground=TEXT_MAIN,
            font=("Segoe UI", 8),
            bd=0,
            width=9,
        )
        search_entry.pack(side="left", ipady=2, padx=(0, 3))
        search_entry.bind("<Return>", self._on_search_enter)

        self.picker_filter_btns: Dict[str, tk.Button] = {}
        for role_key, short in (("All", "All"), ("Duelist", "Due"), ("Initiator", "Ini"), ("Controller", "Con"), ("Sentinel", "Sen")):
            b = tk.Button(
                filter_row,
                text=short,
                command=lambda r=role_key: self._set_picker_filter(r),
                bg=BG_CARD,
                fg=TEXT_MUTED,
                font=("Segoe UI", 7, "bold"),
                bd=0,
                padx=4,
                pady=2,
                cursor="hand2",
            )
            b.pack(side="left", padx=1)
            self.picker_filter_btns[role_key] = b

        self.agent_grid_frame = tk.Frame(self.picker_box, bg=BG_PANEL)
        self.agent_grid_frame.pack(fill="x", pady=(4, 0))
        self._render_agent_grid()

        # 4. Utility Coverage Bar
        self.util_box = tk.Frame(parent, bg=BG_PANEL, padx=7, pady=4)
        self.util_box.pack(fill="x", padx=6, pady=3)

        self.util_pills_frame = tk.Frame(self.util_box, bg=BG_PANEL)
        self.util_pills_frame.pack(fill="x")
        self.util_pills: Dict[str, tk.Label] = {}
        for idx, p in enumerate(UTILITY_PILLARS):
            lbl = tk.Label(
                self.util_pills_frame,
                text=UTILITY_LABELS[p],
                bg=BG_INPUT,
                fg=TEXT_MUTED,
                font=("Segoe UI Semibold", 7),
                pady=2,
            )
            lbl.pack(side="left", fill="x", expand=True, padx=(0 if idx == 0 else 2, 0))
            self.util_pills[p] = lbl

        # 5. Recommendations Header + Scrollable Cards
        rec_header = tk.Frame(parent, bg=BG_DARK, padx=8)
        rec_header.pack(fill="x", pady=(3, 2))
        tk.Label(
            rec_header,
            text="BEST PICKS FOR YOU",
            bg=BG_DARK,
            fg=TEXT_MAIN,
            font=("Segoe UI Semibold", 8),
        ).pack(side="left")

        self.rec_meta_lbl = tk.Label(
            rec_header,
            text="Balanced",
            bg=BG_DARK,
            fg=TEXT_DIM,
            font=("Segoe UI", 7),
        )
        self.rec_meta_lbl.pack(side="right")

        self.rec_scroll = ScrollableFrame(parent, bg=BG_DARK)
        self.rec_scroll.pack(fill="both", expand=True, padx=6, pady=(0, 4))

    def _toggle_manual_edit(self) -> None:
        self.manual_edit_open = not self.manual_edit_open
        if self.manual_edit_open:
            self.picker_box.pack(fill="x", padx=6, pady=3, before=self.util_box)
            self.btn_edit.configure(text="Done", bg=ACCENT_RED, fg=TEXT_MAIN)
        else:
            self.picker_box.pack_forget()
            self.btn_edit.configure(text="Edit", bg=BG_CARD, fg=TEXT_MAIN)

    def _set_picker_filter(self, role: str) -> None:
        self.picker_role_filter = role
        self._render_agent_grid()

    def _render_agent_grid(self) -> None:
        for child in self.agent_grid_frame.winfo_children():
            child.destroy()

        for role_key, btn in self.picker_filter_btns.items():
            if role_key == self.picker_role_filter:
                fg = ROLE_COLORS.get(role_key, ACCENT_RED)
                btn.configure(bg=BG_CARD_ALT, fg=fg)
            else:
                btn.configure(bg=BG_INPUT, fg=TEXT_MUTED)

        query = self.picker_search_var.get().strip().lower()
        agents = sorted(
            a for a, info in AGENTS.items()
            if (self.picker_role_filter == "All" or info["role"] == self.picker_role_filter)
            and (not query or query in a.lower())
        )

        cols = 5
        for c in range(cols):
            self.agent_grid_frame.columnconfigure(c, weight=1)

        for idx, agent in enumerate(agents):
            r, c = divmod(idx, cols)
            selected = agent in self.teammates
            role_color = ROLE_COLORS[AGENTS[agent]["role"]]
            btn = tk.Button(
                self.agent_grid_frame,
                text=agent,
                command=lambda a=agent: self._toggle_teammate(a),
                bg=ACCENT_RED if selected else BG_CARD,
                fg=TEXT_MAIN if selected else role_color,
                activebackground=BG_CARD_ALT,
                activeforeground=TEXT_MAIN,
                font=("Segoe UI Semibold" if selected else "Segoe UI", 7),
                bd=0,
                pady=2,
                cursor="hand2",
            )
            btn.grid(row=r, column=c, sticky="ew", padx=1, pady=1)

    def _on_search_enter(self, _event=None) -> None:
        query = self.picker_search_var.get().strip().lower()
        if not query:
            return
        matches = sorted(
            a for a, info in AGENTS.items()
            if (self.picker_role_filter == "All" or info["role"] == self.picker_role_filter)
            and query in a.lower()
        )
        prefix = [a for a in matches if a.lower().startswith(query)]
        pick = prefix[0] if prefix else (matches[0] if matches else None)
        if pick:
            self._toggle_teammate(pick)
            self.picker_search_var.set("")

    def _toggle_teammate(self, agent: str) -> None:
        if agent in self.teammates:
            self.teammates.remove(agent)
        elif len(self.teammates) < 4:
            self.teammates.append(agent)
        else:
            self.show_toast("All 4 teammate slots are full.", ACCENT_AMBER)
            return
        self._refresh_pick_tab()

    def _remove_slot(self, idx: int) -> None:
        if idx < len(self.teammates):
            self.teammates.pop(idx)
            self._refresh_pick_tab()

    def _clear_teammates(self) -> None:
        self.teammates.clear()
        self.picker_search_var.set("")
        self._refresh_pick_tab()

    def _on_map_selected(self, _event=None) -> None:
        self.selected_map = self.map_var.get()
        self._refresh_pick_tab()

    def _refresh_pick_tab(self) -> None:
        if self.selected_map in MAPS:
            self.map_style_lbl.configure(text=MAPS[self.selected_map]["style"], fg=TEXT_MUTED)
        else:
            self.map_style_lbl.configure(text="Auto-detects", fg=TEXT_DIM)

        for idx, btn in enumerate(self.slot_buttons):
            if idx < len(self.teammates):
                agent = self.teammates[idx]
                role_col = ROLE_COLORS[AGENTS[agent]["role"]]
                btn.configure(text=f"{agent} ×", bg=BG_CARD_ALT, fg=role_col)
            else:
                btn.configure(text=f"P{idx + 1}", bg=BG_INPUT, fg=TEXT_DIM)

        if self.manual_edit_open:
            self._render_agent_grid()

        analysis = analyze_team(self.teammates)
        for p in UTILITY_PILLARS:
            status = analysis["pillar_status"][p]["status"]
            if status == "good":
                bg, fg = "#123A32", ACCENT_TEAL
            elif status == "partial":
                bg, fg = "#3A2E14", ACCENT_AMBER
            else:
                bg, fg = "#3A1820", "#FF7A85"
            self.util_pills[p].configure(bg=bg, fg=fg)

        cw = float(self.store.settings.get("comfort_weight", 0.5))
        mode_txt = "Meta-focused" if cw < 0.35 else ("Comfort-focused" if cw > 0.65 else "Balanced")
        self.rec_meta_lbl.configure(text=mode_txt)

        for child in self.rec_scroll.inner.winfo_children():
            child.destroy()

        recs = recommend_agents(
            self.teammates,
            self.store,
            top_n=7,
            map_name=self.selected_map,
        )
        if not recs:
            tk.Label(
                self.rec_scroll.inner,
                text="No agents available. Check 'My Pool' filters.",
                bg=BG_DARK,
                fg=TEXT_MUTED,
                font=("Segoe UI", 8),
                pady=14,
            ).pack()
            return

        for rank, rec in enumerate(recs, start=1):
            self._build_rec_card(self.rec_scroll.inner, rank, rec)

    def _build_rec_card(self, parent: tk.Widget, rank: int, rec) -> None:
        role_color = ROLE_COLORS[rec.role]
        card = tk.Frame(parent, bg=BG_CARD, padx=7, pady=5)
        card.pack(fill="x", pady=(0, 4))

        # Top row: Rank + Name + Role + Comfort + Score
        top = tk.Frame(card, bg=BG_CARD)
        top.pack(fill="x")

        tk.Label(
            top,
            text=f"#{rank}",
            bg=BG_CARD,
            fg=ACCENT_RED if rank == 1 else TEXT_DIM,
            font=("Segoe UI", 8, "bold"),
            width=2,
            anchor="w",
        ).pack(side="left")

        tk.Label(
            top,
            text=rec.agent,
            bg=BG_CARD,
            fg=TEXT_MAIN,
            font=("Segoe UI Semibold", 9),
        ).pack(side="left", padx=(1, 5))

        tk.Label(
            top,
            text=rec.role[:3].upper(),
            bg=BG_INPUT,
            fg=role_color,
            font=("Segoe UI", 7, "bold"),
            padx=4,
            pady=1,
        ).pack(side="left")

        comfort_txt = COMFORT_LABELS.get(rec.comfort, "Flex")
        tk.Label(
            top,
            text=comfort_txt,
            bg=BG_CARD,
            fg=COMFORT_COLORS.get(rec.comfort, TEXT_MUTED),
            font=("Segoe UI", 7),
            padx=5,
        ).pack(side="left")

        score_int = int(round(rec.total_score))
        score_fg = ACCENT_TEAL if score_int >= 75 else (ACCENT_AMBER if score_int >= 55 else TEXT_MUTED)
        tk.Label(
            top,
            text=f"{score_int}",
            bg=BG_INPUT,
            fg=score_fg,
            font=("Segoe UI", 9, "bold"),
            padx=5,
            pady=1,
        ).pack(side="right")

        # Reasons line
        reason_text = "  •  ".join(rec.reasons[:3])
        tk.Label(
            card,
            text=reason_text,
            bg=BG_CARD,
            fg=TEXT_MUTED,
            font=("Segoe UI", 7),
            anchor="w",
            justify="left",
            wraplength=296,
        ).pack(fill="x", pady=(2, 2))

        # Compact score breakdown
        map_part = f" | Map {rec.map_score:.0f}" if self.selected_map != "Any Map" else ""
        breakdown = (
            f"Role {rec.role_score:.0f} | Util {rec.utility_score:.0f} | "
            f"Syn {rec.synergy_score:.0f}{map_part} | You {rec.personal_score:.0f}"
        )
        tk.Label(
            card,
            text=breakdown,
            bg=BG_CARD,
            fg=TEXT_DIM,
            font=("Segoe UI", 7),
            anchor="w",
        ).pack(fill="x")

    # ==================================================================
    # TAB 2: MY POOL (Comfort Ratings & Priority)
    # ==================================================================
    def _build_pool_tab(self, parent: tk.Frame) -> None:
        settings_box = tk.Frame(parent, bg=BG_PANEL, padx=7, pady=6)
        settings_box.pack(fill="x", padx=6, pady=(6, 3))

        tk.Label(
            settings_box,
            text="PRIORITY",
            bg=BG_PANEL,
            fg=TEXT_MUTED,
            font=("Segoe UI Semibold", 7),
        ).pack(anchor="w")

        slider_row = tk.Frame(settings_box, bg=BG_PANEL)
        slider_row.pack(fill="x", pady=(2, 2))

        tk.Label(slider_row, text="Team Need", bg=BG_PANEL, fg=TEXT_DIM, font=("Segoe UI", 7)).pack(side="left")
        self.cw_var = tk.DoubleVar(value=float(self.store.settings.get("comfort_weight", 0.5)))
        tk.Scale(
            slider_row,
            from_=0.0,
            to=1.0,
            resolution=0.05,
            orient="horizontal",
            variable=self.cw_var,
            command=self._on_cw_change,
            showvalue=False,
            bg=BG_PANEL,
            troughcolor=BG_DARK,
            activebackground=ACCENT_RED,
            highlightthickness=0,
            bd=0,
        ).pack(side="left", fill="x", expand=True, padx=5)
        tk.Label(slider_row, text="Comfort", bg=BG_PANEL, fg=TEXT_DIM, font=("Segoe UI", 7)).pack(side="right")

        self.only_playable_var = tk.BooleanVar(value=bool(self.store.settings.get("only_playable", False)))
        tk.Checkbutton(
            settings_box,
            text="Hide 'Skip' agents from picks",
            variable=self.only_playable_var,
            command=self._on_only_playable_toggle,
            bg=BG_PANEL,
            fg=TEXT_MAIN,
            selectcolor=BG_INPUT,
            activebackground=BG_PANEL,
            activeforeground=TEXT_MAIN,
            font=("Segoe UI", 8),
        ).pack(anchor="w")

        f_row = tk.Frame(parent, bg=BG_DARK, padx=6)
        f_row.pack(fill="x", pady=3)
        self.pool_filter_btns: Dict[str, tk.Button] = {}
        for rk, short in (("All", "All"), ("Controller", "Con"), ("Initiator", "Ini"), ("Duelist", "Due"), ("Sentinel", "Sen")):
            b = tk.Button(
                f_row,
                text=short,
                command=lambda r=rk: self._set_pool_filter(r),
                bg=BG_CARD,
                fg=TEXT_MUTED,
                font=("Segoe UI", 7, "bold"),
                bd=0,
                padx=5,
                pady=2,
                cursor="hand2",
            )
            b.pack(side="left", fill="x", expand=True, padx=1)
            self.pool_filter_btns[rk] = b

        self.pool_scroll = ScrollableFrame(parent, bg=BG_DARK)
        self.pool_scroll.pack(fill="both", expand=True, padx=6, pady=(0, 4))

    def _on_cw_change(self, val: str) -> None:
        self.store.settings["comfort_weight"] = round(float(val), 2)
        self.store.save()

    def _on_only_playable_toggle(self) -> None:
        self.store.settings["only_playable"] = bool(self.only_playable_var.get())
        self.store.save()

    def _set_pool_filter(self, role: str) -> None:
        self.pool_role_filter = role
        self._refresh_pool_tab()

    def _set_agent_comfort(self, agent: str, level: int) -> None:
        self.store.set_comfort(agent, level)
        self._refresh_pool_tab()

    def _refresh_pool_tab(self) -> None:
        for rk, btn in self.pool_filter_btns.items():
            if rk == self.pool_role_filter:
                btn.configure(bg=BG_CARD_ALT, fg=ROLE_COLORS.get(rk, ACCENT_RED))
            else:
                btn.configure(bg=BG_PANEL, fg=TEXT_MUTED)

        for child in self.pool_scroll.inner.winfo_children():
            child.destroy()

        for agent in sorted(AGENTS.keys()):
            info = AGENTS[agent]
            if self.pool_role_filter != "All" and info["role"] != self.pool_role_filter:
                continue

            row = tk.Frame(self.pool_scroll.inner, bg=BG_CARD, padx=7, pady=3)
            row.pack(fill="x", pady=(0, 2))

            role_col = ROLE_COLORS[info["role"]]
            tk.Label(
                row,
                text=agent,
                bg=BG_CARD,
                fg=TEXT_MAIN,
                font=("Segoe UI Semibold", 8),
                width=9,
                anchor="w",
            ).pack(side="left")

            tk.Label(
                row,
                text=info["role"][:3].upper(),
                bg=BG_INPUT,
                fg=role_col,
                font=("Segoe UI", 6, "bold"),
                padx=3,
            ).pack(side="left", padx=(0, 4))

            current = self.store.get_comfort(agent)
            for lvl in (0, 1, 2, 3):
                active = current == lvl
                tk.Button(
                    row,
                    text=COMFORT_LABELS[lvl],
                    command=lambda a=agent, lv=lvl: self._set_agent_comfort(a, lv),
                    bg=COMFORT_COLORS[lvl] if active else BG_INPUT,
                    fg=BG_DARK if active else TEXT_MUTED,
                    font=("Segoe UI", 7, "bold" if active else "normal"),
                    bd=0,
                    padx=4,
                    pady=1,
                    cursor="hand2",
                ).pack(side="right", padx=1)

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def on_close(self) -> None:
        self.store.settings["x"] = self.root.winfo_x()
        self.store.settings["y"] = self.root.winfo_y()
        self.store.save()
        if self.scanner:
            self.scanner.stop()
        if self.tray:
            self.tray.stop()
        self.hotkey.stop()
        try:
            if PID_FILE.exists() and PID_FILE.read_text(encoding="utf-8").strip() == str(os.getpid()):
                PID_FILE.unlink(missing_ok=True)
        except Exception:
            pass
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


if __name__ == "__main__":
    _ensure_single_instance()
    app = ValPickOverlay()
    app.run()
