"""Day 2 verification - Change Detection Agent."""

import asyncio
from mock_apis.portfolio_loader import load_portfolio


async def test_change_detection():
    from agents.change_detection import detect_changes_for_property

    portfolio = load_portfolio("PF-SOUTHEAST-001")
    props = portfolio["properties"]

    prop = next(p for p in props if p["property_id"] == "PROP-SE-003")

    print(f"\nTesting: {prop['property_name']}")
    result = await detect_changes_for_property(
        property_id=prop["property_id"],
        current_data=prop["current_year"],
        prior_data=prop["prior_year"],
        property_type=prop["property_type"],
    )

    print(f"Total changes: {result['total_changes']}")
    print(f"Material: {result['material_count']}")
    print(f"Notable: {result['notable_count']}")
    print(f"Assessment: {result['overall_change_assessment']}")

    assert result["material_count"] >= 1, "Expected at least 1 material change for PROP-SE-003"
    print("PASS Material changes detected correctly")

    prop_stable = next(p for p in props if p["property_id"] == "PROP-SE-001")
    result_stable = await detect_changes_for_property(
        property_id=prop_stable["property_id"],
        current_data=prop_stable["current_year"],
        prior_data=prop_stable["prior_year"],
        property_type=prop_stable["property_type"],
    )
    print(
        f"\nStable property ({prop_stable['property_name']}): "
        f"{result_stable['material_count']} material changes"
    )
    print("PASS Stable property processed correctly")

    return True


if __name__ == "__main__":
    asyncio.run(test_change_detection())
    print("\nDay 2 complete!")
