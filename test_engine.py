"""Quick automated verification for VALPICK engine, storage, and UI init."""

import tempfile
from pathlib import Path

from agents_data import AGENTS
from recommender import analyze_team, recommend_agents
from storage import ProfileStore


def run_tests() -> None:
    assert len(AGENTS) == 30, f"Expected 30 agents, got {len(AGENTS)}"

    with tempfile.TemporaryDirectory() as tmp:
        store = ProfileStore(path=Path(tmp) / "profile.json")

        # 1. Missing Controller scenario: Jett, Sova, Cypher, Reyna -> must strongly recommend a Controller
        teammates = ["Jett", "Sova", "Cypher", "Reyna"]
        analysis = analyze_team(teammates)
        assert analysis["pillar_status"]["smokes"]["status"] == "missing"
        recs = recommend_agents(teammates, store, top_n=5)
        assert recs[0].role == "Controller", f"Expected Controller #1, got {recs[0].agent} ({recs[0].role})"
        print("Test 1 (Missing Controller) top 3:", [(r.agent, r.role, r.total_score) for r in recs[:3]])

        # 2. Personal comfort + match win-rate refinement
        store.set_comfort("Omen", 3)
        store.set_comfort("Brimstone", 0)
        for _ in range(6):
            store.log_match("Omen", won=True, teammates=teammates)
        recs2 = recommend_agents(teammates, store, top_n=5)
        assert recs2[0].agent == "Omen", f"Expected Omen #1 after Main+6W, got {recs2[0].agent}"
        assert recs2[0].games == 6 and recs2[0].wins == 6
        print("Test 2 (Omen Main + 6W) top 3:", [(r.agent, r.total_score, r.reasons) for r in recs2[:3]])

        # 3. Synergy scenario: Fade + Omen + Cypher -> Raze should score very high (Seize + Paint Shells + Entry)
        recs3 = recommend_agents(["Fade", "Omen", "Cypher"], store, top_n=5)
        top_agents = [r.agent for r in recs3]
        assert "Raze" in top_agents, f"Expected Raze in top 5 for Fade+Omen+Cypher, got {top_agents}"
        print("Test 3 (Fade+Omen+Cypher) top 3:", [(r.agent, r.total_score, r.reasons) for r in recs3[:3]])

        # 4. Persistence round-trip
        reloaded = ProfileStore(path=Path(tmp) / "profile.json")
        assert reloaded.get_comfort("Omen") == 3
        assert reloaded.get_overall_stats()["wins"] == 6

    print("ALL ENGINE & STORAGE TESTS PASSED!")


if __name__ == "__main__":
    run_tests()
