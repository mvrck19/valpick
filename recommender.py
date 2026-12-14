"""
Fast, transparent Valorant agent recommendation engine.
Computes role balance, utility gap coverage, duo synergies,
and personal comfort + Bayesian win-rate scores in <1ms.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from agents_data import (
    AGENTS,
    ROLES,
    UTILITY_LABELS,
    UTILITY_PILLARS,
    get_map_fit,
    get_synergy,
)
from storage import COMFORT_LABELS, ProfileStore

# Importance weights for each of the 6 core tactical utility pillars.
# Smokes & Flash are highest priority in solo/duo queue.
PILLAR_WEIGHTS: Dict[str, float] = {
    "smokes": 1.45,
    "flash": 1.15,
    "info": 1.05,
    "flank": 0.95,
    "entry": 1.05,
    "stall": 0.75,
}

# Target team coverage for each pillar (1.0 = strongly covered).
PILLAR_TARGETS: Dict[str, float] = {
    "smokes": 1.0,
    "flash": 1.0,
    "info": 0.9,
    "flank": 0.85,
    "entry": 0.95,
    "stall": 0.85,
}


@dataclass
class Recommendation:
    agent: str
    role: str
    total_score: float
    role_score: float
    utility_score: float
    synergy_score: float
    personal_score: float
    comfort: int
    games: int
    wins: int
    raw_wr: Optional[float]
    map_score: float = 0.0
    reasons: List[str] = field(default_factory=list)
    fills_pillars: List[str] = field(default_factory=list)
    synergies_with: List[str] = field(default_factory=list)


def analyze_team(teammates: List[str]) -> Dict:
    """Summarize the current teammate picks by role counts and utility coverage."""
    valid = [a for a in teammates if a in AGENTS]
    role_counts = {r: 0 for r in ROLES}
    pillar_totals = {p: 0.0 for p in UTILITY_PILLARS}

    for agent in valid:
        info = AGENTS[agent]
        role_counts[info["role"]] += 1
        for p in UTILITY_PILLARS:
            pillar_totals[p] += info["utility"][p]

    pillar_status = {}
    for p in UTILITY_PILLARS:
        cov = pillar_totals[p]
        target = PILLAR_TARGETS[p]
        if cov >= target:
            status = "good"
        elif cov >= target * 0.45:
            status = "partial"
        else:
            status = "missing"
        pillar_status[p] = {
            "coverage": round(cov, 2),
            "target": target,
            "status": status,
        }

    return {
        "teammates": valid,
        "role_counts": role_counts,
        "pillar_totals": pillar_totals,
        "pillar_status": pillar_status,
    }


def _score_role_fit(role: str, role_counts: Dict[str, int], team_size: int) -> tuple[float, Optional[str]]:
    """Score how well adding `role` balances the team composition (0..35)."""
    count = role_counts[role]
    slots_left_after = max(0, 4 - team_size)  # slots remaining besides you

    # Missing a core role
    if count == 0:
        if role == "Controller":
            # Smokes are non-negotiable; even higher urgency when few slots remain
            bonus = 35.0 if slots_left_after == 0 else 32.0
            return bonus, "Fills missing Controller (Smokes)"
        if role == "Initiator":
            return 28.0, "Fills missing Initiator"
        if role == "Duelist":
            return 26.0, "Fills missing Duelist"
        if role == "Sentinel":
            return 25.0, "Fills missing Sentinel"

    # Second of a role (flex 5th slot — check if critical roles are still missing!)
    if count == 1:
        missing_controller = role_counts["Controller"] == 0
        if missing_controller and slots_left_after == 0:
            # You are the last pick and the team has NO controller
            return 6.0, None
        if role == "Initiator":
            return 19.0, "Strong double-Initiator flex"
        if role == "Controller":
            return 17.5, "Solid double-Controller control"
        if role == "Duelist":
            return 16.5, "Aggressive double-Duelist pace"
        if role == "Sentinel":
            return 14.5, "Defensive double-Sentinel hold"

    # 3rd+ of the same role -> strong diminishing returns
    if count >= 2:
        return 3.0, None

    return 12.0, None


def _score_utility_fit(
    agent_util: Dict[str, float],
    pillar_totals: Dict[str, float],
) -> tuple[float, List[str]]:
    """Score how well this agent closes the team's utility gaps (0..30)."""
    weighted_gain = 0.0
    max_possible = 0.0
    filled: List[str] = []

    for p in UTILITY_PILLARS:
        target = PILLAR_TARGETS[p]
        weight = PILLAR_WEIGHTS[p]
        current = pillar_totals[p]
        gap = max(0.0, target - current)
        contrib = agent_util[p]

        # Marginal gain toward target + small bonus for extra depth on useful utility
        direct_fill = min(gap, contrib)
        extra_depth = max(0.0, contrib - direct_fill) * 0.15

        weighted_gain += (direct_fill + extra_depth) * weight
        max_possible += target * weight

        if gap >= 0.45 and contrib >= 0.6:
            filled.append(UTILITY_LABELS[p])

    if max_possible <= 0:
        return 15.0, filled

    # Normalize into 0..30 range with a gentle curve so top gap-fillers stand out
    ratio = min(1.0, weighted_gain / (max_possible * 0.42))
    score = ratio * 30.0
    return score, filled


def _score_synergy(agent: str, teammates: List[str]) -> tuple[float, List[str]]:
    """Score direct duo synergies with already-picked teammates (0..15)."""
    total = 0.0
    hits: List[tuple[float, str]] = []
    for mate in teammates:
        pts, reason = get_synergy(agent, mate)
        if pts > 0:
            total += pts
            hits.append((pts, f"w/ {mate}: {reason}"))
    hits.sort(key=lambda x: x[0], reverse=True)
    return min(15.0, total), [text for _, text in hits]


def _score_personal(comfort: int, smoothed_wr: float, games: int) -> tuple[float, str]:
    """Score personal comfort (0..3) and Bayesian win rate (0..20)."""
    # Comfort base: 0 -> 0, 1 -> 8, 2 -> 14, 3 -> 18
    comfort_map = {0: 0.0, 1: 8.0, 2: 14.0, 3: 18.0}
    base = comfort_map.get(comfort, 8.0)

    # Win-rate adjustment centered at 0.50: range roughly -4 to +5 pts
    wr_delta = (smoothed_wr - 0.50) * 18.0
    score = max(0.0, min(20.0, base + wr_delta))

    label = COMFORT_LABELS.get(comfort, "Flex")
    if games > 0:
        wr_pct = round(smoothed_wr * 100)
        note = f"{label} • {wr_pct}% adj. WR"
    else:
        note = f"{label} pick"
    return score, note


def recommend_agents(
    teammates: List[str],
    store: ProfileStore,
    top_n: int = 8,
    role_filter: Optional[str] = None,
    map_name: Optional[str] = None,
) -> List[Recommendation]:
    """Return ranked recommendations for the remaining unpicked agents."""
    analysis = analyze_team(teammates)
    picked_set = set(analysis["teammates"])
    role_counts = analysis["role_counts"]
    pillar_totals = analysis["pillar_totals"]
    team_size = len(picked_set)
    active_map = map_name if (map_name and map_name != "Any Map") else None

    comfort_weight = float(store.settings.get("comfort_weight", 0.5))
    only_playable = bool(store.settings.get("only_playable", False))

    # Dynamic blend between Team/Map Need and Personal Score based on comfort_weight (0..1).
    personal_share = 0.05 + 0.50 * comfort_weight
    team_share = 1.0 - personal_share
    team_denom = 92.0 if active_map else 80.0

    results: List[Recommendation] = []

    for agent, info in AGENTS.items():
        if agent in picked_set:
            continue
        if role_filter and role_filter != "All" and info["role"] != role_filter:
            continue

        comfort = store.get_comfort(agent)
        if only_playable and comfort == 0:
            continue

        stats = store.get_agent_stats(agent)
        role_score, role_reason = _score_role_fit(info["role"], role_counts, team_size)
        util_score, filled_pillars = _score_utility_fit(info["utility"], pillar_totals)
        syn_score, syn_notes = _score_synergy(agent, list(picked_set))
        map_score, map_reason = get_map_fit(agent, active_map) if active_map else (0.0, "")
        pers_score, _ = _score_personal(comfort, stats["smoothed_wr"], stats["games"])

        team_norm = min(100.0, (role_score + util_score + syn_score + map_score) / team_denom * 100.0)
        pers_norm = min(100.0, (pers_score / 20.0) * 100.0)

        total = team_norm * team_share + pers_norm * personal_share

        # Small penalty if agent is marked "Skip (0)" and still shown
        if comfort == 0:
            total *= 0.55

        # Build concise human-readable reasons
        reasons: List[str] = []
        if role_reason:
            reasons.append(role_reason)
        if map_reason:
            reasons.append(map_reason)
        if filled_pillars:
            reasons.append("Adds " + " + ".join(filled_pillars[:3]))
        if syn_notes:
            reasons.append("Synergy " + syn_notes[0])
        if comfort == 3:
            if stats["games"] > 0:
                raw_pct = round((stats["raw_wr"] or 0.0) * 100)
                reasons.append(f"Your Main ({raw_pct}% WR in {stats['games']}g)")
            else:
                reasons.append("Your Main agent")
        elif stats["games"] >= 3 and (stats["raw_wr"] or 0.0) >= 0.55:
            raw_pct = round((stats["raw_wr"] or 0.0) * 100)
            reasons.append(f"Strong personal WR ({raw_pct}% in {stats['games']}g)")

        if not reasons:
            reasons.append("Solid flex: " + ", ".join(info["tags"][:2]))

        results.append(
            Recommendation(
                agent=agent,
                role=info["role"],
                total_score=round(total, 1),
                role_score=round(role_score, 1),
                utility_score=round(util_score, 1),
                synergy_score=round(syn_score, 1),
                personal_score=round(pers_score, 1),
                map_score=round(map_score, 1),
                comfort=comfort,
                games=stats["games"],
                wins=stats["wins"],
                raw_wr=stats["raw_wr"],
                reasons=reasons,
                fills_pillars=filled_pillars,
                synergies_with=syn_notes,
            )
        )

    results.sort(key=lambda r: (r.total_score, r.map_score, r.comfort, r.personal_score), reverse=True)
    return results[:top_n]
