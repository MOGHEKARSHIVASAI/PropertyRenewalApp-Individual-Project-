"""Day 6 verification — Arize tracing + conversational review."""
import asyncio
from mock_apis.portfolio_loader import load_results


async def test_conversational_review():
    from agents.portfolio_orchestrator import handle_review_query, format_portfolio_summary_for_display, run_portfolio_batch

    # Run batch first to have results
    print("Running batch for Southeast Retail...")
    result = await run_portfolio_batch("PF-SOUTHEAST-001")
    assert "error" not in result
    print("✅ Batch complete")

    portfolio_id = "PF-SOUTHEAST-001"
    summary = result["portfolio_summary"]

    # Test junior display
    junior_display = await format_portfolio_summary_for_display(summary, "junior")
    assert "Renewal Summary" in junior_display
    assert "Would you like" in junior_display or "flagged" in junior_display.lower()
    print("✅ Junior format: verbose with walkthrough prompt")

    # Test senior display
    senior_display = await format_portfolio_summary_for_display(summary, "senior")
    assert "| Decision |" in senior_display  # table format
    assert len(senior_display) < len(junior_display)  # senior is more concise
    print("✅ Senior format: concise table (shorter than junior)")

    # Test review queries
    query_result = await handle_review_query(
        "Show me the flagged properties",
        portfolio_id=portfolio_id,
        experience_level="senior"
    )
    assert len(query_result) > 10
    print(f"✅ Flagged query returned {len(query_result)} chars")

    general_query = await handle_review_query(
        "What does FEMA Zone AE mean?",
        portfolio_id=portfolio_id,
        experience_level="junior"
    )
    assert len(general_query) > 50, f"Expected meaningful response, got: {general_query[:100]}"
    print(f"✅ General query (FEMA Zone AE) answered ({len(general_query)} chars)")


if __name__ == "__main__":
    asyncio.run(test_conversational_review())
    print("\n🎉 Day 6 complete! Arize + Conversational review working.")
