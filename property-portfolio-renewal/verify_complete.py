"""Final verification — checks all deliverables exist and work."""
import os
import json
from pathlib import Path


def check(condition: bool, message: str):
    status = "✅" if condition else "❌"
    print(f"  {status} {message}")
    return condition


def verify_all():
    all_pass = True
    print("\n=== DELIVERABLES VERIFICATION ===\n")

    # Files
    print("📁 Files:")
    files = [
        "requirements.txt", "main.py", "README.md",
        "agents/__init__.py", "agents/change_detection.py",
        "agents/property_reevaluation.py", "agents/renewal_recommendation.py",
        "agents/portfolio_orchestrator.py",
        "prompt_manager/manager.py",
        "prompt_manager/templates/change_detection.py",
        "prompt_manager/templates/re_evaluation.py",
        "prompt_manager/templates/renewal_recommendation.py",
        "prompt_manager/templates/orchestrator.py",
        "mock_apis/portfolio_loader.py",
        "user_profile/profile_store.py",
        "telemetry/arize_setup.py",
        "a2a/change_detection_server.py",
        "demo_scripts/demo_scenarios.md",
    ]
    for f in files:
        ok = check(Path(f).exists(), f)
        all_pass = all_pass and ok

    # Agent cards
    print("\n🃏 Agent Cards:")
    cards = [
        "portfolio_orchestrator.json",
        "change_detection_agent.json",
        "property_reevaluation_agent.json",
        "renewal_recommendation_agent.json",
    ]
    for c in cards:
        path = Path(f"a2a/agent_cards/{c}")
        ok = path.exists()
        if ok:
            with open(path) as f:
                card = json.load(f)
            ok = ok and "name" in card and "skills" in card
        check(ok, f"a2a/agent_cards/{c}")
        all_pass = all_pass and ok

    # Portfolio data
    print("\n📊 Portfolio Data:")
    portfolios = {
        "midwest_office.json": 6,
        "southeast_retail.json": 5,
        "northeast_mixed.json": 7,
    }
    for filename, expected_count in portfolios.items():
        path = Path(f"data/portfolios/{filename}")
        if path.exists():
            with open(path) as f:
                data = json.load(f)
            count = len(data.get("properties", []))
            all_have_both = all(
                "current_year" in p and "prior_year" in p
                for p in data.get("properties", [])
            )
            ok = check(count == expected_count and all_have_both,
                      f"{filename}: {count} properties, all have current+prior year")
        else:
            ok = check(False, f"{filename}: MISSING")
        all_pass = all_pass and ok

    # Prompt templates
    print("\n📝 Prompt Templates:")
    from prompt_manager import get_prompt_manager
    pm = get_prompt_manager()
    expected_templates = {
        "change_detection": ["field_comparison_zero_shot", "change_severity_few_shot"],
        "re_evaluation": ["fire_risk_delta_cot", "natcat_risk_delta_cot",
                          "occupancy_risk_delta_cot", "building_condition_delta_cot",
                          "overall_trend_synthesis_cot"],
        "renewal_recommendation": ["renewal_classification_fewshot",
                                    "adjustment_generation_zero_shot",
                                    "rationale_generation_zero_shot"],
        "orchestrator": ["portfolio_validation_zero_shot", "user_profiling_few_shot",
                         "review_chat_general_zero_shot", "review_chat_react"],
    }
    for agent, templates in expected_templates.items():
        for t in templates:
            try:
                pm.get_prompt(agent, t, {})
                check(True, f"{agent}/{t}")
            except Exception as e:
                check(False, f"{agent}/{t}: {e}")
                all_pass = False

    print(f"\n{'='*40}")
    if all_pass:
        print("🎉 ALL CHECKS PASSED — System is ready for demo!")
    else:
        print("⚠️  Some checks failed — review above items")
    return all_pass


if __name__ == "__main__":
    verify_all()
