"""
Local JSON persistence for personal agent pool comfort ratings,
match/win-rate history, and overlay settings.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from agents_data import AGENTS

RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
if getattr(sys, "frozen", False):
    DATA_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "VALPICK"
else:
    DATA_DIR = Path(__file__).resolve().parent / "data"
PROFILE_PATH = DATA_DIR / "profile.json"

COMFORT_LABELS = {
    0: "Skip",
    1: "Flex",
    2: "Good",
    3: "Main",
}

DEFAULT_SETTINGS = {
    "opacity": 0.92,
    "comfort_weight": 0.5,  # 0.0 = pure team need, 1.0 = heavy comfort
    "only_playable": False,  # hide Skip(0) agents when True
    "x": 40,
    "y": 60,
    "width": 340,
    "height": 520,
}


class ProfileStore:
    def __init__(self, path: Path = PROFILE_PATH):
        self.path = path
        self.comfort: Dict[str, int] = {}
        self.matches: List[Dict[str, Any]] = []
        self.settings: Dict[str, Any] = dict(DEFAULT_SETTINGS)
        self.load()

    def load(self) -> None:
        if self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                self.comfort = {
                    agent: int(raw.get("comfort", {}).get(agent, 1))
                    for agent in AGENTS
                }
                self.matches = list(raw.get("matches", []))
                merged = dict(DEFAULT_SETTINGS)
                merged.update(raw.get("settings", {}))
                self.settings = merged
                return
            except Exception:
                pass
        # Fresh profile defaults
        self.comfort = {agent: 1 for agent in AGENTS}
        self.matches = []
        self.settings = dict(DEFAULT_SETTINGS)
        self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "comfort": self.comfort,
            "matches": self.matches,
            "settings": self.settings,
        }
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    def get_comfort(self, agent: str) -> int:
        return int(self.comfort.get(agent, 1))

    def set_comfort(self, agent: str, level: int) -> None:
        self.comfort[agent] = max(0, min(3, int(level)))
        self.save()

    def log_match(
        self,
        agent: str,
        won: bool,
        teammates: Optional[List[str]] = None,
        note: str = "",
        map_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        entry = {
            "id": datetime.now().strftime("%Y%m%d%H%M%S%f"),
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "agent": agent,
            "result": "W" if won else "L",
            "map": map_name if (map_name and map_name != "Any Map") else "",
            "teammates": list(teammates or []),
            "note": note.strip(),
        }
        self.matches.insert(0, entry)
        self.save()
        return entry

    def delete_match(self, match_id: str) -> bool:
        before = len(self.matches)
        self.matches = [m for m in self.matches if m.get("id") != match_id]
        if len(self.matches) != before:
            self.save()
            return True
        return False

    def get_agent_stats(self, agent: str) -> Dict[str, Any]:
        games = 0
        wins = 0
        for m in self.matches:
            if m.get("agent") == agent:
                games += 1
                if m.get("result") == "W":
                    wins += 1
        losses = games - wins
        raw_wr = (wins / games) if games > 0 else None
        # Bayesian-smoothed win rate (50% prior with 5 pseudo-games)
        # Prevents 1-0 (100%) from overpowering genuine high-sample performance.
        smoothed_wr = (wins + 2.5) / (games + 5.0)
        return {
            "agent": agent,
            "games": games,
            "wins": wins,
            "losses": losses,
            "raw_wr": raw_wr,
            "smoothed_wr": smoothed_wr,
        }

    def get_all_agent_stats(self) -> List[Dict[str, Any]]:
        stats = [self.get_agent_stats(a) for a in AGENTS]
        stats = [s for s in stats if s["games"] > 0]
        stats.sort(key=lambda s: (s["games"], s["smoothed_wr"]), reverse=True)
        return stats

    def get_overall_stats(self) -> Dict[str, Any]:
        games = len(self.matches)
        wins = sum(1 for m in self.matches if m.get("result") == "W")
        losses = games - wins
        wr = (wins / games * 100.0) if games > 0 else 0.0
        return {"games": games, "wins": wins, "losses": losses, "wr": wr}
