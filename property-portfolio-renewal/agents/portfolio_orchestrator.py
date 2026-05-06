"""
Portfolio Orchestrator Agent - Batch Mode + Conversational Review + A2A + User Profiling
Accepts portfolio JSON, fans out N parallel property pipelines.
Each property: Change Detection -> Risk Re-evaluation -> Renewal Recommendation
All N properties processed simultaneously via asyncio.gather.
Model: gemini-2.5-flash
"""

import asyncio
import json
import time
import os
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

from mock_apis.portfolio_loader import load_portfolio, save_results
from agents.change_detection import detect_changes_for_property
from agents.property_reevaluation import reevaluate_property_risk
from agents.renewal_recommendation import generate_renewal_recommendation
from telemetry.arize_setup import get_tracer

tracer = get_tracer("portfolio_orchestrator")


def _parse_json_response(text: str, fallback=None):
    """Parse JSON from model response, handling markdown code blocks."""
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        import re
        json_match = re.search(r"[\[{].*[\]}]", text, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass
    return fallback


# --- A2A Client (Day 5) ------------------------------------------------------

async def detect_changes_via_a2a(prop: dict) -> dict | None:
    """
    Demonstrate A2A protocol by calling Change Detection Agent via HTTP.
    Only used for the first property in a batch (as protocol demo).
    Falls back to direct function call if A2A server is not running.
    """
    try:
        import aiohttp
    except ImportError:
        print("  [WARN]  aiohttp not installed - skipping A2A demo")
        return None

    task_payload = {
        "id": f"a2a-task-{prop['property_id']}",
        "skill_id": "property-change-detection",
        "message": {
            "role": "user",
            "parts": [{
                "text": json.dumps({
                    "property_id": prop["property_id"],
                    "current_year": prop["current_year"],
                    "prior_year": prop["prior_year"],
                    "property_type": prop.get("property_type", "office"),
                })
            }]
        }
    }

    try:
        async with aiohttp.ClientSession() as session:
            # First: discover agent card (A2A discovery)
            async with session.get("http://localhost:8002/.well-known/agent.json", timeout=aiohttp.ClientTimeout(total=2)) as resp:
                card = await resp.json()
                print(f"  [A2A] A2A Discovery: Found agent '{card['name']}' at {card['url']}")

            # Then: send task
            async with session.post(
                "http://localhost:8002/tasks/send",
                json=task_payload,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as resp:
                result = await resp.json()
                # Parse artifact from A2A response
                artifacts = result.get("artifacts", [])
                if artifacts:
                    text = artifacts[0]["parts"][0]["text"]
                    return json.loads(text)
    except Exception as e:
        print(f"  [WARN]  A2A server not available ({e}) - using direct call")
        return None


# --- Single Property Pipeline ------------------------------------------------

async def process_single_property(prop: dict, portfolio_id: str) -> dict:
    """
    Process ONE property through the full pipeline:
    1. Change Detection (detects all changes vs prior year)
    2. Risk Re-evaluation (4 categories in parallel, CoT)
    3. Renewal Recommendation (few-shot classification + rationale)
    All sequential - each step depends on prior step's output.
    """
    pid = prop["property_id"]
    name = prop["property_name"]
    ptype = prop.get("property_type", "office")

    print(f"  [...] {name} - detecting changes...")

    try:
        # Step 1: Change Detection
        change_report = await detect_changes_for_property(
            property_id=pid,
            current_data=prop["current_year"],
            prior_data=prop["prior_year"],
            property_type=ptype,
        )

        print(f"  [...] {name} - re-evaluating risk ({change_report['material_count']} material changes)...")

        # Step 2: Risk Re-evaluation (4 categories in parallel internally)
        risk_reevaluation = await reevaluate_property_risk(
            property_id=pid,
            property_name=name,
            property_address=prop.get("address", ""),
            current_data=prop["current_year"],
            prior_data=prop["prior_year"],
            change_report=change_report,
        )

        print(f"  [...] {name} - generating recommendation...")

        # Step 3: Renewal Recommendation
        recommendation = await generate_renewal_recommendation(
            property_id=pid,
            property_name=name,
            change_report=change_report,
            risk_reevaluation=risk_reevaluation,
            property_context={
                "property_type": ptype,
                "address": prop.get("address", ""),
                "total_insured_value": prop.get("total_insured_value", 0),
            },
        )

        print(f"  [OK] {name} - {recommendation.get('decision', 'UNKNOWN')} (confidence: {recommendation.get('confidence', 'N/A')})")

        return {
            "property_id": pid,
            "property_name": name,
            "address": prop.get("address", ""),
            "property_type": ptype,
            "total_insured_value": prop.get("total_insured_value", 0),
            "change_report": change_report,
            "risk_reevaluation": risk_reevaluation,
            "recommendation": recommendation,
            "status": "success",
        }

    except Exception as e:
        print(f"  [FAIL] {name} - ERROR: {e}")
        return {
            "property_id": pid,
            "property_name": name,
            "status": "error",
            "error": str(e),
        }


async def _complete_property_pipeline(prop: dict, change_report: dict) -> dict:
    """
    Complete the pipeline for a property that already has change detection done (via A2A).
    Runs steps 2 and 3 only.
    """
    pid = prop["property_id"]
    name = prop["property_name"]
    ptype = prop.get("property_type", "office")

    try:
        print(f"  [...] {name} - re-evaluating risk ({change_report.get('material_count', 0)} material changes)...")

        risk_reevaluation = await reevaluate_property_risk(
            property_id=pid,
            property_name=name,
            property_address=prop.get("address", ""),
            current_data=prop["current_year"],
            prior_data=prop["prior_year"],
            change_report=change_report,
        )

        print(f"  [...] {name} - generating recommendation...")

        recommendation = await generate_renewal_recommendation(
            property_id=pid,
            property_name=name,
            change_report=change_report,
            risk_reevaluation=risk_reevaluation,
            property_context={
                "property_type": ptype,
                "address": prop.get("address", ""),
                "total_insured_value": prop.get("total_insured_value", 0),
            },
        )

        print(f"  [OK] {name} - {recommendation.get('decision', 'UNKNOWN')} (confidence: {recommendation.get('confidence', 'N/A')})")

        return {
            "property_id": pid,
            "property_name": name,
            "address": prop.get("address", ""),
            "property_type": ptype,
            "total_insured_value": prop.get("total_insured_value", 0),
            "change_report": change_report,
            "risk_reevaluation": risk_reevaluation,
            "recommendation": recommendation,
            "status": "success",
        }

    except Exception as e:
        print(f"  [FAIL] {name} - ERROR: {e}")
        return {
            "property_id": pid,
            "property_name": name,
            "status": "error",
            "error": str(e),
        }


# --- Batch Processing --------------------------------------------------------

async def process_portfolio_batch(portfolio: dict) -> dict:
    """
    CORE BATCH FUNCTION: Process ALL properties in PARALLEL.
    Uses asyncio.gather to run N property pipelines simultaneously.
    Attempts A2A for the first property as a protocol demo.
    Returns list of per-property results.
    """
    portfolio_id = portfolio.get("portfolio_id", "UNKNOWN")
    portfolio_name = portfolio.get("portfolio_name", "Unknown Portfolio")
    properties = portfolio.get("properties", [])
    total = len(properties)

    print(f"\n[PORTFOLIO] Portfolio: {portfolio_name} ({total} properties)")
    print(f"[START] Starting parallel batch processing...\n")

    with tracer.start_as_current_span("process_portfolio_batch") as span:
        span.set_attribute("portfolio_id", portfolio_id)
        span.set_attribute("portfolio_name", portfolio_name)
        span.set_attribute("property_count", total)

        start = time.time()

        # -- Try A2A for first property --
        if properties:
            first_prop = properties[0]
            a2a_result = await detect_changes_via_a2a(first_prop)
            if a2a_result:
                print(f"  [OK] First property change detection via A2A protocol")
                first_result = await _complete_property_pipeline(first_prop, a2a_result)
                remaining_results = await asyncio.gather(*[
                    process_single_property(p, portfolio_id) for p in properties[1:]
                ])
                results = [first_result] + list(remaining_results)
            else:
                # A2A server not running - process all normally
                results = await asyncio.gather(*[
                    process_single_property(prop, portfolio_id)
                    for prop in properties
                ])
        else:
            results = []

        batch_duration = round(time.time() - start, 2)
        results_list = list(results)

        span.set_attribute("batch_duration_seconds", batch_duration)
        span.set_attribute("successful_properties", sum(1 for r in results_list if r.get("status") == "success"))

        print(f"\n[OK] Batch complete! {total} properties in {batch_duration}s")
        return results_list


def generate_portfolio_summary(portfolio: dict, property_results: list) -> dict:
    """
    Aggregate per-property results into portfolio-level summary.
    Pure Python aggregation - no LLM call needed.
    """
    portfolio_id = portfolio.get("portfolio_id", "UNKNOWN")
    portfolio_name = portfolio.get("portfolio_name", "")

    successful = [r for r in property_results if r.get("status") == "success"]
    failed = [r for r in property_results if r.get("status") == "error"]

    # -- Decision counts --
    decision_counts = {"RENEW_AS_IS": 0, "RENEW_WITH_ADJUSTMENTS": 0,
                       "REFER_TO_SENIOR": 0, "NON_RENEW": 0}
    for r in successful:
        d = r.get("recommendation", {}).get("decision", "RENEW_AS_IS")
        decision_counts[d] = decision_counts.get(d, 0) + 1

    total = len(successful)
    decision_mix = {
        k: {"count": v, "pct": round(v / total * 100, 1) if total > 0 else 0}
        for k, v in decision_counts.items()
    }

    # -- Risk scores --
    prior_scores = [r["risk_reevaluation"]["overall"]["prior_overall_score"]
                    for r in successful if "risk_reevaluation" in r]
    current_scores = [r["risk_reevaluation"]["overall"]["current_overall_score"]
                      for r in successful if "risk_reevaluation" in r]

    prior_avg = round(sum(prior_scores) / len(prior_scores), 2) if prior_scores else 0.0
    current_avg = round(sum(current_scores) / len(current_scores), 2) if current_scores else 0.0
    portfolio_delta = round(current_avg - prior_avg, 2)
    portfolio_trend = "DETERIORATED" if portfolio_delta > 0.5 else ("IMPROVED" if portfolio_delta < -0.5 else "STABLE")

    # -- Flagged properties (sorted by delta magnitude) --
    flagged = []
    for r in successful:
        material_count = r.get("change_report", {}).get("material_count", 0)
        delta = r.get("risk_reevaluation", {}).get("overall", {}).get("overall_delta", 0)
        decision = r.get("recommendation", {}).get("decision", "RENEW_AS_IS")
        if material_count > 0 or decision != "RENEW_AS_IS":
            # Find top material change
            mat_changes = r.get("change_report", {}).get("material_changes", [])
            top_change = mat_changes[0].get("field_path", "N/A") if mat_changes else "N/A"
            flagged.append({
                "property_id": r["property_id"],
                "property_name": r["property_name"],
                "decision": decision,
                "delta": round(delta, 2),
                "material_changes": material_count,
                "top_change": top_change,
            })
    flagged.sort(key=lambda x: abs(x["delta"]), reverse=True)

    # -- Premium impact --
    total_premium_impact = 0
    current_premium = portfolio.get("current_premium", 0)
    for r in successful:
        adj_pct = r.get("recommendation", {}).get("premium_adjustment_pct") or 0
        prop_tiv = r.get("total_insured_value", 0)
        # Rough estimate: adjust based on TIV share of portfolio
        if adj_pct and prop_tiv:
            total_premium_impact += round(current_premium * (prop_tiv / sum(
                p.get("total_insured_value", 1) for p in portfolio.get("properties", [{"total_insured_value": 1}])
            )) * adj_pct / 100)

    return {
        "portfolio_id": portfolio_id,
        "portfolio_name": portfolio_name,
        "summary_timestamp": datetime.now(timezone.utc).isoformat(),
        "total_properties": total,
        "failed_properties": len(failed),
        "renewal_decisions_summary": decision_mix,
        "risk_distribution": {
            "prior_year_avg_score": prior_avg,
            "current_year_avg_score": current_avg,
            "portfolio_delta": portfolio_delta,
            "portfolio_trend": portfolio_trend,
        },
        "flagged_properties": flagged,
        "total_material_changes": sum(r.get("change_report", {}).get("material_count", 0) for r in successful),
        "properties_with_material_changes": sum(1 for r in successful if r.get("change_report", {}).get("material_count", 0) > 0),
        "estimated_premium_impact": total_premium_impact,
        "current_premium": current_premium,
    }


async def run_portfolio_batch(portfolio_id_or_path: str) -> dict:
    """
    Top-level function: load -> batch process -> summarize -> save results.
    Returns dict with portfolio_summary and per-property results.
    """
    portfolio = load_portfolio(portfolio_id_or_path)
    if "error" in portfolio:
        return portfolio

    property_results = await process_portfolio_batch(portfolio)
    summary = generate_portfolio_summary(portfolio, property_results)

    output = {
        "portfolio_summary": summary,
        "property_results": property_results,
    }

    saved_path = save_results(portfolio["portfolio_id"], output)
    print(f"\n[SAVE] Results saved to: {saved_path}")

    return output


# --- User Profiling (Day 5) --------------------------------------------------

async def profile_underwriter(user_id: str, messages: str) -> dict:
    """
    Classify underwriter as junior or senior from their messages.
    Uses 'user_profiling_few_shot' prompt.
    Saves profile to UserProfileStore.
    Returns profile dict.
    """
    import google.generativeai as genai
    from prompt_manager import get_prompt_manager
    from user_profile.profile_store import UserProfileStore

    genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
    model = genai.GenerativeModel("gemini-2.5-flash")
    pm = get_prompt_manager()

    prompt = pm.get_prompt(
        agent="orchestrator",
        name="user_profiling_few_shot",
        variables={"underwriter_messages": messages}
    )

    try:
        response = model.generate_content(prompt)
        result = _parse_json_response(response.text)
    except Exception as e:
        print(f"  [WARN]  Profiling LLM call failed: {e}")
        result = None

    if not result:
        result = {"experience_level": "junior", "reasoning": "Could not classify", "preferred_mode": "full-walkthrough"}

    # Save to profile store
    store = UserProfileStore()
    profile = store.update_from_profiling(user_id, result)

    return profile


# --- Conversational Review (Day 6) ------------------------------------------

async def format_portfolio_summary_for_display(
    summary: dict,
    experience_level: str = "junior"
) -> str:
    """
    Format portfolio summary as markdown for display in review chat.
    junior: full narrative with explanations
    senior: concise table, exceptions only
    """
    portfolio_name = summary.get("portfolio_name", "Portfolio")
    risk = summary.get("risk_distribution", {})
    decisions = summary.get("renewal_decisions_summary", {})
    flagged = summary.get("flagged_properties", [])

    if experience_level == "senior":
        # Concise table format
        lines = [
            f"## {portfolio_name} - Renewal Summary",
            f"**Risk trend:** {risk.get('portfolio_trend', 'N/A')} "
            f"(prior: {risk.get('prior_year_avg_score', 0):.1f} -> current: {risk.get('current_year_avg_score', 0):.1f}, delta: {risk.get('portfolio_delta', 0):+.2f})",
            "",
            "| Decision | Count | % |",
            "|----------|-------|---|",
        ]
        for d, info in decisions.items():
            if info["count"] > 0:
                lines.append(f"| {d} | {info['count']} | {info['pct']}% |")

        lines += ["", f"**{len(flagged)} properties flagged for attention:**", ""]
        for f in flagged:
            lines.append(f"- **{f['property_name']}** - {f['decision']} (delta: {f['delta']:+.2f}, {f['material_changes']} material change(s))")

        if not flagged:
            lines.append("- None - all properties stable")

        return "\n".join(lines)

    else:
        # Full narrative format for junior
        lines = [
            f"# {portfolio_name} - Renewal Summary",
            "",
            f"I've completed the renewal review for all **{summary.get('total_properties', 0)} properties**.",
            "",
            f"**Portfolio Risk Trend:** {risk.get('portfolio_trend', 'N/A')}",
            f"- Prior year average risk score: {risk.get('prior_year_avg_score', 0):.1f}/10",
            f"- Current year average risk score: {risk.get('current_year_avg_score', 0):.1f}/10",
            f"- Change from last year: {risk.get('portfolio_delta', 0):+.2f} ({'risk increased' if risk.get('portfolio_delta', 0) > 0 else 'risk decreased or stable'})",
            "",
            "**Renewal Decisions:**",
        ]
        for d, info in decisions.items():
            emoji = {"RENEW_AS_IS": "[OK]", "RENEW_WITH_ADJUSTMENTS": "[WARN]", "REFER_TO_SENIOR": "[!]", "NON_RENEW": "[FAIL]"}.get(d, "*")
            lines.append(f"- {emoji} **{d.replace('_', ' ').title()}:** {info['count']} properties ({info['pct']}%)")

        lines += [
            "",
            f"**{len(flagged)} properties need your attention:**",
        ]
        for i, f in enumerate(flagged, 1):
            lines.append(f"\n{i}. **{f['property_name']}** - {f['decision']}")
            lines.append(f"   - Risk change: {f['delta']:+.2f}")
            lines.append(f"   - Material changes: {f['material_changes']}")
            lines.append(f"   - Key change: {f['top_change']}")

        if not flagged:
            lines.append("\n[OK] All properties are stable - no flagged items.")

        lines += ["", "Would you like me to walk through the flagged properties in detail, or start with a specific one?"]
        return "\n".join(lines)


async def handle_review_query(
    query: str,
    portfolio_id: str,
    experience_level: str = "junior",
    user_id: str = "user_001"
) -> str:
    """
    Handle a conversational review query after batch processing.
    Uses loaded results from results/{portfolio_id}_results.json.
    Adapts response style based on experience_level.
    """
    import google.generativeai as genai
    from mock_apis.portfolio_loader import load_results
    from prompt_manager import get_prompt_manager

    genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
    model = genai.GenerativeModel("gemini-2.5-flash")
    pm = get_prompt_manager()

    results = load_results(portfolio_id)
    if not results:
        return f"No results found for portfolio '{portfolio_id}'. Please run the batch first."

    summary = results.get("portfolio_summary", {})
    property_results = results.get("property_results", [])

    # Detect query type
    query_lower = query.lower()

    # Property drill-down query
    if any(keyword in query_lower for keyword in ["property", "tell me about", "what happened", "changes on", "details"]):
        # Try to find property ID or name in query
        matching_props = []
        for r in property_results:
            if (r.get("property_id", "").lower() in query_lower or
                any(word in query_lower for word in r.get("property_name", "").lower().split() if len(word) > 3)):
                matching_props.append(r)

        if matching_props:
            prop = matching_props[0]
            return _format_property_detail(prop, experience_level)

    # Exceptions / flagged query
    if any(keyword in query_lower for keyword in ["exception", "flagged", "attention", "problem", "issue"]):
        flagged = summary.get("flagged_properties", [])
        if experience_level == "senior":
            lines = [f"**{len(flagged)} flagged properties:**\n"]
            for f in flagged:
                lines.append(f"**{f['property_name']}** | {f['decision']} | delta {f['delta']:+.2f} | {f['material_changes']} material changes")
        else:
            lines = [f"Here are the {len(flagged)} properties that need your attention:\n"]
            for i, f in enumerate(flagged, 1):
                lines.append(f"{i}. **{f['property_name']}**")
                lines.append(f"   Decision: {f['decision']}")
                lines.append(f"   Risk change: {f['delta']:+.2f}")
                lines.append(f"   Key change: {f['top_change']}\n")
        return "\n".join(lines)

    # General question - use Gemini with context
    prompt = pm.get_prompt(
        agent="orchestrator",
        name="review_chat_general_zero_shot",
        variables={
            "experience_level": experience_level,
            "portfolio_name": summary.get("portfolio_name", ""),
            "property_count": summary.get("total_properties", 0),
            "question": query,
        }
    )

    try:
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        return f"I apologize, I couldn't process that question due to an error: {e}. Please try rephrasing."


def _format_property_detail(prop: dict, experience_level: str) -> str:
    """Format a single property's full result as markdown."""
    name = prop.get("property_name", "Unknown")
    change_report = prop.get("change_report", {})
    risk_eval = prop.get("risk_reevaluation", {})
    rec = prop.get("recommendation", {})
    categories = risk_eval.get("risk_categories", {})
    overall = risk_eval.get("overall", {})

    if experience_level == "senior":
        lines = [
            f"## {name}",
            f"**Decision:** {rec.get('decision', 'N/A')} (confidence: {rec.get('confidence', 'N/A')})",
            f"**Risk delta:** {overall.get('overall_delta', 0):+.2f} ({overall.get('overall_trend', 'N/A')})",
            f"**Material changes:** {change_report.get('material_count', 0)}",
            "",
            "| Category | Prior | Current | Delta | Direction |",
            "|----------|-------|---------|-------|-----------|",
        ]
        for cat_name, cat_data in categories.items():
            lines.append(f"| {cat_name.title()} | {cat_data.get('prior_score', 0):.1f} | {cat_data.get('current_score', 0):.1f} | {cat_data.get('delta', 0):+.2f} | {cat_data.get('direction', 'N/A')} |")
        lines.append(f"\n**Rationale:** {rec.get('rationale', 'N/A')}")
    else:
        lines = [
            f"## {name} - Detailed Analysis",
            "",
            f"**Renewal Recommendation:** {rec.get('decision', 'N/A')}",
            f"**Confidence:** {rec.get('confidence', 'N/A')}",
            "",
            "### What Changed Since Last Year",
        ]
        mat_changes = change_report.get("material_changes", [])
        if mat_changes:
            for c in mat_changes:
                lines.append(f"- **{c.get('field_path', '')}**: {c.get('prior_value', '')} -> {c.get('current_value', '')} *(MATERIAL - {c.get('risk_impact', '')})*")
        else:
            lines.append("- No material changes detected")

        lines += ["", "### Risk Re-evaluation by Category", ""]
        for cat_name, cat_data in categories.items():
            direction_emoji = {"IMPROVED": "[OK]", "STABLE": "-->", "DETERIORATED": "^"}.get(cat_data.get("direction", ""), "*")
            lines.append(f"**{cat_name.title()} Risk** {direction_emoji}")
            lines.append(f"- Last year: {cat_data.get('prior_score', 0):.1f}/10  ->  This year: {cat_data.get('current_score', 0):.1f}/10")
            lines.append(f"- Change: {cat_data.get('direction', 'N/A')} ({cat_data.get('magnitude', 'N/A')})")
            if cat_data.get("primary_drivers"):
                drivers = cat_data.get("primary_drivers", [])
                if isinstance(drivers, list):
                    lines.append(f"- Key factors: {', '.join(str(d) for d in drivers)}")
            lines.append("")

        lines += [
            f"### Why This Decision",
            rec.get("rationale", "No rationale available."),
        ]

        if rec.get("conditions"):
            lines += ["", "### Required Conditions for Renewal"]
            for cond in rec.get("conditions", []):
                lines.append(f"- {cond}")

    return "\n".join(lines)
