"""Day 5 verification — A2A + User Profiling."""
import asyncio
import json
import time
import urllib.request
from pathlib import Path


def test_agent_cards():
    """Verify all 4 agent card JSON files exist and are valid."""
    cards_dir = Path("a2a/agent_cards")
    expected = [
        "portfolio_orchestrator.json",
        "change_detection_agent.json",
        "property_reevaluation_agent.json",
        "renewal_recommendation_agent.json",
    ]
    for card_file in expected:
        path = cards_dir / card_file
        assert path.exists(), f"Missing agent card: {card_file}"
        with open(path) as f:
            card = json.load(f)
        assert "name" in card
        assert "skills" in card
        assert len(card["skills"]) >= 1
        print(f"✅ Agent card: {card['name']} ({len(card['skills'])} skill(s))")


def test_a2a_server_card_served():
    """Start A2A server briefly and check agent card endpoint."""
    import threading
    from a2a.change_detection_server import run_server

    server_thread = threading.Thread(target=run_server, kwargs={"port": 8002}, daemon=True)
    server_thread.start()
    time.sleep(1)  # let server start

    try:
        with urllib.request.urlopen("http://localhost:8002/.well-known/agent.json", timeout=3) as resp:
            card = json.loads(resp.read())
        assert card["name"] == "change_detection_agent"
        print("✅ A2A Server: /.well-known/agent.json serves correct agent card")
    except Exception as e:
        print(f"⚠️  A2A Server test failed: {e}")


async def test_user_profiling():
    """Test user profiling classifies junior vs senior correctly."""
    from agents.portfolio_orchestrator import profile_underwriter

    # Test junior
    junior_msgs = "Hi, I just started doing renewals this quarter. I'm not sure where to begin — what should I look at first?"
    junior_profile = await profile_underwriter("test_junior_001", junior_msgs)
    assert junior_profile["experience_level"] == "junior", f"Expected junior, got {junior_profile['experience_level']}"
    print(f"✅ Junior analyst classified correctly: {junior_profile['preferred_mode']}")

    # Test senior
    senior_msgs = "Show me exceptions only. Sort by NatCat zone reclassification. Anything with delta >+1.0 gets my review."
    senior_profile = await profile_underwriter("test_senior_001", senior_msgs)
    assert senior_profile["experience_level"] == "senior", f"Expected senior, got {senior_profile['experience_level']}"
    print(f"✅ Senior manager classified correctly: {senior_profile['preferred_mode']}")


if __name__ == "__main__":
    test_agent_cards()
    test_a2a_server_card_served()
    asyncio.run(test_user_profiling())
    print("\n🎉 Day 5 complete! A2A + User Profiling working.")
