"""Day 1 verification test."""

from prompt_manager import get_prompt_manager
from mock_apis.portfolio_loader import list_portfolios, load_portfolio


def test_prompt_manager():
    pm = get_prompt_manager()
    templates = pm.list_templates()
    assert "change_detection" in templates
    assert "re_evaluation" in templates
    assert "renewal_recommendation" in templates
    assert "orchestrator" in templates
    print("PASS Prompt Manager: All agents registered")

    prompt = pm.get_prompt(
        "change_detection",
        "field_comparison_zero_shot",
        variables={
            "property_id": "TEST-001",
            "prior_year_json": "{}",
            "current_year_json": "{}",
        },
        version="v1",
    )
    assert "TEST-001" in prompt
    print("PASS Prompt Manager: Template rendering works")


def test_portfolios():
    portfolios = list_portfolios()
    assert len(portfolios) == 3
    print(f"PASS Portfolios: {len(portfolios)} portfolios found")

    midwest = load_portfolio("PF-MIDWEST-001")
    assert "error" not in midwest
    assert len(midwest["properties"]) == 6
    for prop in midwest["properties"]:
        assert "current_year" in prop
        assert "prior_year" in prop
        assert "construction" in prop["current_year"]
        assert "hazards" in prop["current_year"]
        assert "occupancy" in prop["current_year"]
        assert "protection" in prop["current_year"]
        assert "loss" in prop["current_year"]
    print("PASS Midwest Office: 6 properties, all have current+prior year")

    southeast = load_portfolio("PF-SOUTHEAST-001")
    assert len(southeast["properties"]) == 5
    print("PASS Southeast Retail: 5 properties loaded")

    northeast = load_portfolio("PF-NORTHEAST-001")
    assert len(northeast["properties"]) == 7
    print("PASS Northeast Mixed: 7 properties loaded")


if __name__ == "__main__":
    test_prompt_manager()
    test_portfolios()
    print("\nDay 1 complete! All tests passed.")
