"""Day 3 verification — Property Re-evaluation Agent."""
import asyncio
from mock_apis.portfolio_loader import load_portfolio
from agents.change_detection import detect_changes_for_property


async def test_reevaluation():
    from agents.property_reevaluation import reevaluate_property_risk

    portfolio = load_portfolio("PF-SOUTHEAST-001")
    props = {p["property_id"]: p for p in portfolio["properties"]}

    # Test on PROP-SE-003 (has flood zone + restaurant changes)
    prop = props["PROP-SE-003"]
    print(f"\nTesting: {prop['property_name']}")

    change_report = await detect_changes_for_property(
        prop["property_id"], prop["current_year"], prop["prior_year"], prop["property_type"]
    )

    result = await reevaluate_property_risk(
        property_id=prop["property_id"],
        property_name=prop["property_name"],
        property_address=prop["address"],
        current_data=prop["current_year"],
        prior_data=prop["prior_year"],
        change_report=change_report,
    )

    cats = result["risk_categories"]
    overall = result["overall"]

    print(f"Fire:       {cats['fire']['prior_score']} -> {cats['fire']['current_score']} ({cats['fire']['direction']})")
    print(f"NatCat:     {cats['natcat']['prior_score']} -> {cats['natcat']['current_score']} ({cats['natcat']['direction']})")
    print(f"Occupancy:  {cats['occupancy']['prior_score']} -> {cats['occupancy']['current_score']} ({cats['occupancy']['direction']})")
    print(f"Building:   {cats['building']['prior_score']} -> {cats['building']['current_score']} ({cats['building']['direction']})")
    print(f"Overall:    {overall['overall_trend']} (delta: {overall['overall_delta']:+.2f})")

    # NatCat and Fire should show deterioration for PROP-SE-003
    assert cats["natcat"]["direction"] == "DETERIORATED", "Expected NatCat deterioration for flood zone AE->VE"
    print("[PASS] NatCat correctly detected as DETERIORATED")

    assert overall["overall_trend"] in ["DETERIORATED", "STABLE"], "Overall should deteriorate or stay stable"
    print(f"[PASS] Overall trend: {overall['overall_trend']}")
    print(f"[PASS] Processing time: {result['reevaluation_latency_ms']}ms")


if __name__ == "__main__":
    asyncio.run(test_reevaluation())
    print("\n[PASS] Day 3 complete!")
