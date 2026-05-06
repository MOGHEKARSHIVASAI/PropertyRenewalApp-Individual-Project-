"""Day 4 verification — Full batch pipeline."""
import asyncio
from agents.portfolio_orchestrator import run_portfolio_batch


async def test_batch():
    print("Testing Midwest Office Portfolio (6 properties)...")
    result = await run_portfolio_batch("PF-MIDWEST-001")

    assert "error" not in result
    summary = result["portfolio_summary"]
    results = result["property_results"]

    print(f"\nPortfolio: {summary['portfolio_name']}")
    print(f"Properties: {summary['total_properties']}")
    print(f"Risk trend: {summary['risk_distribution']['portfolio_trend']}")

    decisions = summary["renewal_decisions_summary"]
    for d, info in decisions.items():
        if info["count"] > 0:
            print(f"  {d}: {info['count']} ({info['pct']}%)")

    # Assertions
    assert len(results) == 6, f"Expected 6 results, got {len(results)}"
    successful = [r for r in results if r.get("status") == "success"]
    assert len(successful) >= 5, f"Expected at least 5 successful, got {len(successful)}"
    print(f"\n✅ All 6 properties processed ({len(successful)} successful)")

    # Verify at least some Renew As-Is (stable portfolio)
    as_is_count = decisions.get("RENEW_AS_IS", {}).get("count", 0)
    assert as_is_count >= 3, f"Expected 3+ Renew As-Is for stable Midwest portfolio, got {as_is_count}"
    print(f"✅ {as_is_count} properties correctly classified as Renew As-Is")

    print(f"\nFlagged properties ({len(summary['flagged_properties'])}):")
    for f in summary["flagged_properties"]:
        print(f"  - {f['property_name']}: {f['decision']} (delta: {f['delta']:+.2f})")


if __name__ == "__main__":
    asyncio.run(test_batch())
    print("\n🎉 Day 4 complete! Full parallel batch pipeline working.")
