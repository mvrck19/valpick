"""
Valorant Agent Roster, Utility Profiles, and Curated Duo Synergies.
Covers all 30 agents (through 2026: Tejo, Waylay, Veto, Miks, Hush).
"""

from typing import Dict, List, Tuple

ROLES = ("Controller", "Initiator", "Duelist", "Sentinel")

ROLE_COLORS: Dict[str, str] = {
    "Duelist": "#FF4655",
    "Initiator": "#4ECDC4",
    "Controller": "#A78BFA",
    "Sentinel": "#F5B749",
}

UTILITY_PILLARS = ("smokes", "flash", "info", "flank", "entry", "stall")

UTILITY_LABELS: Dict[str, str] = {
    "smokes": "Smokes",
    "flash": "Flash",
    "info": "Info",
    "flank": "Flank",
    "entry": "Entry",
    "stall": "Stall",
}

# Utility values are 0.0 to 1.0 representing how strongly the agent covers that pillar.
AGENTS: Dict[str, Dict] = {
    # --- CONTROLLERS (7) ---
    "Omen": {
        "role": "Controller",
        "utility": {"smokes": 1.0, "flash": 0.35, "info": 0.1, "flank": 0.0, "entry": 0.25, "stall": 0.25},
        "tags": ["dome smokes", "paranoia blind", "reposition"],
    },
    "Clove": {
        "role": "Controller",
        "utility": {"smokes": 1.0, "flash": 0.0, "info": 0.0, "flank": 0.0, "entry": 0.65, "stall": 0.35},
        "tags": ["post-death smokes", "decay", "aggressive controller"],
    },
    "Brimstone": {
        "role": "Controller",
        "utility": {"smokes": 1.0, "flash": 0.0, "info": 0.0, "flank": 0.0, "entry": 0.35, "stall": 0.9},
        "tags": ["triple smoke", "stim exec", "post-plant molly"],
    },
    "Astra": {
        "role": "Controller",
        "utility": {"smokes": 1.0, "flash": 0.0, "info": 0.1, "flank": 0.25, "entry": 0.0, "stall": 0.9},
        "tags": ["global smokes", "pull & stun", "site anchor"],
    },
    "Viper": {
        "role": "Controller",
        "utility": {"smokes": 0.8, "flash": 0.0, "info": 0.0, "flank": 0.15, "entry": 0.0, "stall": 1.0},
        "tags": ["wall smokes", "heavy stall", "lurk & post-plant"],
    },
    "Harbor": {
        "role": "Controller",
        "utility": {"smokes": 0.85, "flash": 0.0, "info": 0.0, "flank": 0.0, "entry": 0.35, "stall": 0.7},
        "tags": ["vision walls", "cove plant", "site flood"],
    },
    "Miks": {
        "role": "Controller",
        "utility": {"smokes": 1.0, "flash": 0.0, "info": 0.0, "flank": 0.0, "entry": 0.45, "stall": 0.65},
        "tags": ["global hollow smokes", "team heal/concuss", "speed buff"],
    },

    # --- INITIATORS (7) ---
    "Sova": {
        "role": "Initiator",
        "utility": {"smokes": 0.0, "flash": 0.0, "info": 1.0, "flank": 0.1, "entry": 0.1, "stall": 0.45},
        "tags": ["recon dart", "owl drone", "post-plant shock"],
    },
    "Fade": {
        "role": "Initiator",
        "utility": {"smokes": 0.0, "flash": 0.15, "info": 1.0, "flank": 0.1, "entry": 0.2, "stall": 0.45},
        "tags": ["haunt reveal", "prowler clear", "seize tether"],
    },
    "Skye": {
        "role": "Initiator",
        "utility": {"smokes": 0.0, "flash": 0.95, "info": 0.85, "flank": 0.0, "entry": 0.2, "stall": 0.15},
        "tags": ["info flash", "dog clear", "team heal"],
    },
    "KAY/O": {
        "role": "Initiator",
        "utility": {"smokes": 0.0, "flash": 1.0, "info": 0.65, "flank": 0.0, "entry": 0.25, "stall": 0.45},
        "tags": ["pop flash", "suppress info", "anti-sentinel"],
    },
    "Breach": {
        "role": "Initiator",
        "utility": {"smokes": 0.0, "flash": 1.0, "info": 0.0, "flank": 0.0, "entry": 0.35, "stall": 0.6},
        "tags": ["through-wall flash", "stun setup", "site crunch"],
    },
    "Gekko": {
        "role": "Initiator",
        "utility": {"smokes": 0.0, "flash": 0.85, "info": 0.75, "flank": 0.1, "entry": 0.25, "stall": 0.45},
        "tags": ["reusable flash", "wingman plant", "thrash clear"],
    },
    "Tejo": {
        "role": "Initiator",
        "utility": {"smokes": 0.0, "flash": 0.0, "info": 0.85, "flank": 0.0, "entry": 0.2, "stall": 0.85},
        "tags": ["stealth drone suppress", "salvo flush", "concuss"],
    },

    # --- DUELISTS (9) ---
    "Jett": {
        "role": "Duelist",
        "utility": {"smokes": 0.15, "flash": 0.0, "info": 0.0, "flank": 0.0, "entry": 1.0, "stall": 0.0},
        "tags": ["dash entry", "op threat", "vertical space"],
    },
    "Raze": {
        "role": "Duelist",
        "utility": {"smokes": 0.0, "flash": 0.0, "info": 0.35, "flank": 0.0, "entry": 1.0, "stall": 0.55},
        "tags": ["satchel entry", "nade flush", "boombot clear"],
    },
    "Neon": {
        "role": "Duelist",
        "utility": {"smokes": 0.2, "flash": 0.0, "info": 0.0, "flank": 0.0, "entry": 1.0, "stall": 0.2},
        "tags": ["fast entry", "relay stun", "fast rotate"],
    },
    "Waylay": {
        "role": "Duelist",
        "utility": {"smokes": 0.0, "flash": 0.0, "info": 0.0, "flank": 0.0, "entry": 0.95, "stall": 0.25},
        "tags": ["rapid dash entry", "refract dive", "haste pressure"],
    },
    "Yoru": {
        "role": "Duelist",
        "utility": {"smokes": 0.0, "flash": 0.95, "info": 0.4, "flank": 0.0, "entry": 0.8, "stall": 0.0},
        "tags": ["bounce flash", "tp entry/lurk", "clone info"],
    },
    "Phoenix": {
        "role": "Duelist",
        "utility": {"smokes": 0.15, "flash": 0.9, "info": 0.0, "flank": 0.0, "entry": 0.75, "stall": 0.35},
        "tags": ["curve flash", "self-sustain", "ult entry"],
    },
    "Reyna": {
        "role": "Duelist",
        "utility": {"smokes": 0.0, "flash": 0.7, "info": 0.0, "flank": 0.0, "entry": 0.55, "stall": 0.0},
        "tags": ["leer blind", "contact frag", "snowball"],
    },
    "Iso": {
        "role": "Duelist",
        "utility": {"smokes": 0.1, "flash": 0.0, "info": 0.0, "flank": 0.0, "entry": 0.65, "stall": 0.2},
        "tags": ["shield duels", "vulnerable debuff", "1v1 isolation"],
    },
    "Hush": {
        "role": "Duelist",
        "utility": {"smokes": 0.0, "flash": 0.9, "info": 0.0, "flank": 0.0, "entry": 0.85, "stall": 0.25},
        "tags": ["steerable flash", "pull displacement", "pick ult"],
    },

    # --- SENTINELS (7) ---
    "Cypher": {
        "role": "Sentinel",
        "utility": {"smokes": 0.15, "flash": 0.0, "info": 0.7, "flank": 1.0, "entry": 0.0, "stall": 0.75},
        "tags": ["global trips", "cam info", "site lockdown"],
    },
    "Killjoy": {
        "role": "Sentinel",
        "utility": {"smokes": 0.0, "flash": 0.0, "info": 0.55, "flank": 0.9, "entry": 0.0, "stall": 1.0},
        "tags": ["turret info", "swarm stall", "lockdown ult"],
    },
    "Chamber": {
        "role": "Sentinel",
        "utility": {"smokes": 0.0, "flash": 0.0, "info": 0.25, "flank": 0.75, "entry": 0.25, "stall": 0.25},
        "tags": ["flank trap", "first-pick tp", "eco/op anchor"],
    },
    "Sage": {
        "role": "Sentinel",
        "utility": {"smokes": 0.0, "flash": 0.0, "info": 0.0, "flank": 0.35, "entry": 0.0, "stall": 0.95},
        "tags": ["barrier wall", "slow stall", "heal & res"],
    },
    "Deadlock": {
        "role": "Sentinel",
        "utility": {"smokes": 0.0, "flash": 0.0, "info": 0.15, "flank": 0.55, "entry": 0.0, "stall": 0.95},
        "tags": ["sound sensors", "gravnet trap", "anti-rush wall"],
    },
    "Vyse": {
        "role": "Sentinel",
        "utility": {"smokes": 0.0, "flash": 0.75, "info": 0.45, "flank": 0.85, "entry": 0.0, "stall": 0.9},
        "tags": ["trap wall", "info flash", "thorn stall"],
    },
    "Veto": {
        "role": "Sentinel",
        "utility": {"smokes": 0.0, "flash": 0.0, "info": 0.2, "flank": 0.75, "entry": 0.15, "stall": 0.9},
        "tags": ["anti-util phage", "tether trap", "anchor tp"],
    },
}

# Curated high-impact duo synergies: (AgentA, AgentB) -> (bonus_points, short_reason)
# Treated symmetrically in the recommender.
SYNERGY_PAIRS: Dict[Tuple[str, str], Tuple[float, str]] = {
    ("Jett", "Sova"): (9.0, "Dart + Dash site entry"),
    ("Jett", "Omen"): (8.0, "Paranoia + Dash entry"),
    ("Jett", "KAY/O"): (7.5, "Pop-flash + Dash entry"),
    ("Jett", "Skye"): (7.5, "Flash/Dog + Dash entry"),
    ("Raze", "Fade"): (10.0, "Seize + Paint Shells combo"),
    ("Raze", "Breach"): (8.5, "Stun + Satchel/Nade crunch"),
    ("Raze", "Omen"): (7.0, "Paranoia + Satchel entry"),
    ("Raze", "Astra"): (8.5, "Gravity Well + Nade combo"),
    ("Raze", "Deadlock"): (7.5, "GravNet + Paint Shells combo"),
    ("Raze", "Hush"): (8.5, "Displacement pull + Nade"),
    ("Neon", "Breach"): (10.0, "Fault Line + Sprint entry"),
    ("Neon", "Miks"): (9.0, "Harmonize speed + Sprint"),
    ("Neon", "KAY/O"): (7.5, "Flash/Suppress + Sprint"),
    ("Waylay", "Breach"): (8.5, "Stun + Refract dive"),
    ("Waylay", "Omen"): (7.5, "Paranoia + Light Speed entry"),
    ("Waylay", "Miks"): (8.5, "Harmonize + Haste rush"),
    ("Yoru", "Fade"): (7.5, "Haunt + TP blindside"),
    ("Yoru", "Omen"): (7.0, "Double flash/TP chaos"),
    ("Hush", "Breach"): (8.0, "Stun + Displacement pull"),
    ("Hush", "Tejo"): (8.5, "Displacement pull + Salvo"),
    ("Tejo", "Breach"): (9.0, "Concuss + Guided Salvo flush"),
    ("Tejo", "Fade"): (8.5, "Seize + Guided Salvo combo"),
    ("Tejo", "Deadlock"): (8.0, "GravNet + Guided Salvo"),
    ("Viper", "Harbor"): (8.0, "Double-wall map control"),
    ("Viper", "Omen"): (8.0, "Dome + Wall double controller"),
    ("Viper", "Astra"): (7.5, "Global smoke + Wall stall"),
    ("Viper", "Miks"): (7.5, "Hollow smokes + Wall control"),
    ("Sova", "Cypher"): (7.5, "Double recon & wallbang info"),
    ("Sova", "Killjoy"): (7.0, "Info + Post-plant lockdown"),
    ("Gekko", "Brimstone"): (7.0, "Wingman plant + Molly stall"),
    ("Gekko", "Viper"): (7.0, "Wingman plant + Poison stall"),
    ("Brimstone", "Breach"): (7.5, "Stim + Stun fast execute"),
    ("Clove", "Reyna"): (6.0, "Aggressive contact & trade"),
    ("Clove", "Jett"): (6.5, "Fast smokes + Dash pace"),
    ("Vyse", "Omen"): (6.5, "Double flash & site trap"),
    ("Veto", "Killjoy"): (7.0, "Anti-util + Anchor lockdown"),
    ("Veto", "Cypher"): (6.5, "Protected trips & site hold"),
    ("Astra", "Sova"): (7.5, "Gravity Well + Shock Dart"),
    ("Miks", "Brimstone"): (6.5, "Double tempo stim & exec"),
    ("Iso", "Omen"): (7.0, "Vulnerable + Paranoia push"),
}


def get_synergy(agent_a: str, agent_b: str) -> Tuple[float, str]:
    """Return (bonus_points, reason) for a pair of agents, or (0.0, '')."""
    if (agent_a, agent_b) in SYNERGY_PAIRS:
        return SYNERGY_PAIRS[(agent_a, agent_b)]
    if (agent_b, agent_a) in SYNERGY_PAIRS:
        return SYNERGY_PAIRS[(agent_b, agent_a)]
    return (0.0, "")


# All 13 standard 5v5 Valorant maps (including 2025-2026 maps: Corrode, Summit)
MAPS: Dict[str, Dict] = {
    "Abyss": {
        "style": "Long sightlines • open ledges",
        "s_tier": ["Jett", "Sova", "Omen", "Astra", "Cypher", "Waylay", "Miks"],
        "a_tier": ["Yoru", "Gekko", "KAY/O", "Breach", "Deadlock", "Harbor", "Tejo"],
    },
    "Ascent": {
        "style": "Mid control • classic default",
        "s_tier": ["Jett", "Sova", "Omen", "Clove", "Killjoy", "KAY/O"],
        "a_tier": ["Cypher", "Deadlock", "Fade", "Tejo", "Waylay"],
    },
    "Bind": {
        "style": "No mid • one-way teleporters",
        "s_tier": ["Raze", "Brimstone", "Viper", "Skye", "Gekko", "Fade"],
        "a_tier": ["Cypher", "Deadlock", "Vyse", "Yoru", "Tejo", "Miks", "Veto"],
    },
    "Breeze": {
        "style": "Huge open angles • wall smokes",
        "s_tier": ["Viper", "Jett", "Sova", "Cypher", "KAY/O"],
        "a_tier": ["Harbor", "Yoru", "Chamber", "Astra", "Miks"],
    },
    "Corrode": {
        "style": "Tight chokes • layered mid",
        "s_tier": ["Fade", "Raze", "Cypher", "Viper", "Tejo", "Miks"],
        "a_tier": ["Omen", "Sova", "Breach", "Neon", "Vyse", "Veto", "Hush"],
    },
    "Fracture": {
        "style": "Dual-sided pinch • fast crunch",
        "s_tier": ["Breach", "Raze", "Brimstone", "Neon", "Cypher", "Tejo"],
        "a_tier": ["Fade", "Killjoy", "Chamber", "Viper", "Waylay", "Miks"],
    },
    "Haven": {
        "style": "3 sites • heavy rotate pressure",
        "s_tier": ["Omen", "Sova", "Cypher", "Jett", "Breach", "Neon"],
        "a_tier": ["Iso", "Killjoy", "Astra", "Yoru", "Waylay", "Hush"],
    },
    "Icebox": {
        "style": "Verticality • plant/retake heavy",
        "s_tier": ["Viper", "Sova", "Killjoy", "Jett", "Gekko"],
        "a_tier": ["Harbor", "Sage", "KAY/O", "Omen", "Tejo", "Veto"],
    },
    "Lotus": {
        "style": "3 sites • revolving doors",
        "s_tier": ["Omen", "Raze", "Fade", "Viper", "Killjoy", "Neon"],
        "a_tier": ["Astra", "Breach", "Cypher", "Clove", "Tejo", "Waylay", "Hush"],
    },
    "Pearl": {
        "style": "Long B main • mid lurk control",
        "s_tier": ["Astra", "Viper", "Killjoy", "Fade", "Jett", "Yoru"],
        "a_tier": ["Sova", "KAY/O", "Cypher", "Harbor", "Miks", "Vyse"],
    },
    "Split": {
        "style": "Tight chokes • mid vertical control",
        "s_tier": ["Raze", "Omen", "Viper", "Skye", "Cypher", "Sage"],
        "a_tier": ["Breach", "Jett", "Clove", "Deadlock", "Vyse", "Hush"],
    },
    "Summit": {
        "style": "Elevation duels • fast mid splits",
        "s_tier": ["Sova", "Neon", "Cypher", "Breach", "Miks", "Clove"],
        "a_tier": ["Omen", "Jett", "Waylay", "Fade", "Veto", "Vyse", "Tejo", "Hush"],
    },
    "Sunset": {
        "style": "Strong mid • site anchor heavy",
        "s_tier": ["Cypher", "Omen", "Clove", "Raze", "Breach", "Sova", "Neon"],
        "a_tier": ["Fade", "Gekko", "Deadlock", "Vyse", "Hush"],
    },
}

MAP_NAMES = sorted(MAPS.keys())


def get_map_fit(agent: str, map_name: str) -> Tuple[float, str]:
    """Return (bonus_points, reason) for an agent on a specific map (0..12)."""
    info = MAPS.get(map_name)
    if not info:
        return (0.0, "")
    if agent in info["s_tier"]:
        return (12.0, f"S-tier on {map_name}")
    if agent in info["a_tier"]:
        return (6.5, f"Strong on {map_name}")
    return (0.0, "")

