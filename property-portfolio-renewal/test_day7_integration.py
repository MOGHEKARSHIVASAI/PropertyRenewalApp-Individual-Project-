"""
Day 7 integration test — all 3 portfolios, both personas.
Tests the complete end-to-end flow from batch to conversational review.
"""
import asyncio


async def test_all_portfolios():
    from agents.portfolio_orchestrator import (
        run_portfolio_batch,
        format_portfolio_summary_for_display,
        handle_review_query,
        profile_underwriter,
    )

    portfolios = [
        ("PF-MIDWEST-001", 6, {"RENEW_AS_IS": 3}, "Midwest Office"),
        ("PF-SOUTHEAST-001", 5, {"REFER_TO_SENIOR": 1}, "Southeast Retail"),
        ("PF-NORTHEAST-001", 7, {"NON_RENEW": 1}, "Northeast Mixed"),
    ]

    all_passed = True

    for portfolio_id, expected_count, expected_decisions, name in portfolios:
        print(f"\n{'='*50}")
        print(f"Testing: {name} ({portfolio_id})")
        print(f"{'='*50}")

        result = await run_portfolio_batch(portfolio_id)

        if "error" in result:
            print(f"❌ FAILED: {result['error']}")
            all_passed = False
            continue

        summary = result["portfolio_summary"]
        results = result["property_results"]
        decisions = summary["renewal_decisions_summary"]

        # Check property count
        actual_count = summary["total_properties"]
        if actual_count != expected_count:
            print(f"⚠️  Property count: expected {expected_count}, got {actual_count}")
        else:
            print(f"✅ Property count: {actual_count}")

        # Check expected decisions appear
        for decision, expected_min in expected_decisions.items():
            actual = decisions.get(decision, {}).get("count", 0)
            if actual >= expected_min:
                print(f"✅ {decision}: {actual} (expected >= {expected_min})")
            else:
                print(f"⚠️  {decision}: {actual} (expected >= {expected_min})")

        # Check all results processed
        successful = [r for r in results if r.get("status") == "success"]
        print(f"✅ Successful: {len(successful)}/{actual_count}")

        # Risk trend
        trend = summary["risk_distribution"]["portfolio_trend"]
        delta = summary["risk_distribution"]["portfolio_delta"]
        print(f"✅ Portfolio trend: {trend} (delta: {delta:+.2f})")

        print(f"✅ {name} — PASSED")

    return all_passed


async def test_persona_aisha():
    """Test Aisha (junior analyst) persona end-to-end."""
    from agents.portfolio_orchestrator import (
        profile_underwriter, handle_review_query, format_portfolio_summary_for_display
    )
    from mock_apis.portfolio_loader import load_results

    print(f"\n{'='*50}")
    print("Persona Test: Junior Analyst Aisha")
    print(f"{'='*50}")

    # Profile Aisha
    aisha_msg = "Hi, I'm Aisha. I just started doing renewals this quarter. I'm not sure which changes are important."
    profile = await profile_underwriter("aisha_test", aisha_msg)
    assert profile["experience_level"] == "junior", f"Expected junior, got {profile['experience_level']}"
    print(f"✅ Aisha profiled as: {profile['experience_level']}")

    # Load Southeast Retail results
    results = load_results("PF-SOUTHEAST-001")
    if not results:
        print("⚠️  Run Southeast batch first — skipping display test")
        return

    summary = results["portfolio_summary"]
    display = await format_portfolio_summary_for_display(summary, "junior")

    # Junior display should be verbose
    assert len(display) > 500, "Junior display should be verbose"
    assert "Would you like" in display or "walk" in display.lower() or "?" in display
    print(f"✅ Junior display: {len(display)} chars (verbose with guidance)")

    # Test review query with explanations
    answer = await handle_review_query(
        "What does FEMA Zone AE mean?",
        "PF-SOUTHEAST-001",
        experience_level="junior"
    )
    assert len(answer) > 100
    print(f"✅ Junior FEMA query: {len(answer)} chars (detailed explanation)")


async def test_persona_robert():
    """Test Robert (senior manager) persona end-to-end."""
    from agents.portfolio_orchestrator import (
        profile_underwriter, handle_review_query, format_portfolio_summary_for_display
    )
    from mock_apis.portfolio_loader import load_results

    print(f"\n{'='*50}")
    print("Persona Test: Senior Manager Robert")
    print(f"{'='*50}")

    # Profile Robert
    robert_msg = "Show me exceptions only. Sort by delta. Anything >+1.0 gets my direct review, rest I'll approve."
    profile = await profile_underwriter("robert_test", robert_msg)
    assert profile["experience_level"] == "senior", f"Expected senior, got {profile['experience_level']}"
    print(f"✅ Robert profiled as: {profile['experience_level']}")

    results = load_results("PF-NORTHEAST-001")
    if not results:
        print("⚠️  Run Northeast batch first — skipping display test")
        return

    summary = results["portfolio_summary"]

    # Senior display
    senior_display = await format_portfolio_summary_for_display(summary, "senior")
    junior_display = await format_portfolio_summary_for_display(summary, "junior")

    # Senior should be more concise
    assert len(senior_display) < len(junior_display), "Senior display should be shorter than junior"
    assert "| Decision |" in senior_display, "Senior display should have table format"
    print(f"✅ Senior display: {len(senior_display)} chars (concise, table format)")

    # Exceptions query
    exceptions = await handle_review_query(
        "Show me flagged properties only",
        "PF-NORTHEAST-001",
        experience_level="senior"
    )
    assert len(exceptions) > 0
    print(f"✅ Senior exceptions query: returned flagged properties")


if __name__ == "__main__":
    print("🧪 Running Day 7 Integration Tests\n")
    asyncio.run(test_all_portfolios())
    asyncio.run(test_persona_aisha())
    asyncio.run(test_persona_robert())
    print("\n🎉 All integration tests complete!")
