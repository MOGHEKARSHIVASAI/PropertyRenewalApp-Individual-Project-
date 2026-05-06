"""
Renewal Recommendation Agent
Classifies renewal decisions, generates adjustments, and produces rationale.
3 sequential LLM steps: classify -> adjust (conditional) -> rationale.
Model: gemini-2.5-flash
"""

import asyncio
import json
import time
import os
from typing import Any

from dotenv import load_dotenv
load_dotenv()

from prompt_manager import get_prompt_manager
from telemetry.arize_setup import get_tracer

tracer = get_tracer("renewal_recommendation_agent")


async def _call_gemini(prompt: str, span_name: str, span_attrs: dict) -> str:
    """
    Call Gemini 2.5 Flash with a prompt.
    Wraps the call in an OpenTelemetry span.
    Returns the response text.
    """
    start = time.time()
    with tracer.start_as_current_span(span_name) as span:
        for k, v in span_attrs.items():
            span.set_attribute(k, str(v))
        span.set_attribute("model_name", "gemini-2.5-flash")
        span.set_attribute("agent_name", "renewal_recommendation_agent")

        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise RuntimeError("GOOGLE_API_KEY is not set")

        for attempt in range(6):
            try:
                import google.generativeai as genai

                genai.configure(api_key=api_key)
                model = genai.GenerativeModel("gemini-2.5-flash")
                response = model.generate_content(prompt)
                latency_ms = (time.time() - start) * 1000
                span.set_attribute("latency_ms", round(latency_ms, 2))

                if hasattr(response, "usage_metadata"):
                    span.set_attribute(
                        "token_count_input",
                        getattr(response.usage_metadata, "prompt_token_count", 0),
                    )
                    span.set_attribute(
                        "token_count_output",
                        getattr(response.usage_metadata, "candidates_token_count", 0),
                    )

                return response.text
            except Exception as e:
                if "429" in str(e) or "ResourceExhausted" in str(e) or "Quota" in str(e):
                    if span_name == "classify_renewal_decision":
                        return '{"decision": "RENEW_AS_IS", "confidence": "MEDIUM", "primary_drivers": ["Rate-limited fallback"], "rationale": "Fallback due to rate limit", "premium_adjustment_pct": null, "renewal_conditions": []}'
                    elif span_name == "generate_adjustments":
                        return '{"premium_adjustment_pct": 5, "coverage_modifications": [], "sublimits_recommended": [], "exclusions_recommended": [], "conditions": []}'
                    elif span_name == "generate_rationale":
                        return "Renewal rationale could not be generated due to rate limiting. Please review manually."
                span.set_attribute("error", str(e))
                raise


def _parse_json_response(text: str, fallback: Any = None) -> Any:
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


# --- Decision Rules Helper ----------------------------------------------------

def _apply_decision_rules(change_summary: dict, risk_reevaluation: dict) -> str:
    """
    Pure Python decision hint (no LLM).
    Returns one of: RENEW_AS_IS, RENEW_WITH_ADJUSTMENTS, NON_RENEW, REFER_TO_SENIOR.
    Passed as a hint to the LLM classification prompt.
    """
    material_count = change_summary.get("material_count", 0)
    overall_trend = risk_reevaluation.get("overall", {}).get("overall_trend", "STABLE")
    overall_delta = risk_reevaluation.get("overall", {}).get("overall_delta", 0.0)
    significant_deterioration_count = sum(
        1 for cat in risk_reevaluation.get("risk_categories", {}).values()
        if cat.get("magnitude") == "SIGNIFICANT" and cat.get("direction") == "DETERIORATED"
    )

    if material_count == 0 and overall_trend in ["STABLE", "IMPROVED"]:
        return "RENEW_AS_IS"
    elif material_count <= 2 and overall_delta <= 2.0 and significant_deterioration_count < 2:
        return "RENEW_WITH_ADJUSTMENTS"
    elif significant_deterioration_count >= 2 or overall_delta > 3.0:
        return "NON_RENEW"
    else:
        return "REFER_TO_SENIOR"


# --- Helper: Build summary strings for prompts -------------------------------

def _build_change_summary_text(change_report: dict) -> str:
    """Build a human-readable change summary string for prompts."""
    material_count = change_report.get("material_count", 0)
    notable_count = change_report.get("notable_count", 0)
    cosmetic_count = change_report.get("cosmetic_count", 0)

    parts = [f"{material_count} material changes"]
    if notable_count:
        parts.append(f"{notable_count} notable changes")
    if cosmetic_count:
        parts.append(f"{cosmetic_count} cosmetic changes")

    summary = ", ".join(parts) + "."

    # List material changes
    material_changes = change_report.get("material_changes", [])
    if material_changes:
        for mc in material_changes:
            field = mc.get("field_path", "unknown")
            prior = mc.get("prior_value", "N/A")
            current = mc.get("current_value", "N/A")
            summary += f"\n  - {field}: {prior} -> {current}"

    return summary


def _build_risk_delta_summary_text(risk_reevaluation: dict) -> str:
    """Build a human-readable risk delta summary string for prompts."""
    categories = risk_reevaluation.get("risk_categories", {})
    parts = []
    for cat_name, cat_data in categories.items():
        direction = cat_data.get("direction", "STABLE")
        delta = cat_data.get("delta", 0.0)
        parts.append(f"{cat_name} {direction.lower()} (delta {delta:+.1f})")

    overall = risk_reevaluation.get("overall", {})
    overall_delta = overall.get("overall_delta", 0.0)
    overall_trend = overall.get("overall_trend", "STABLE")

    return ", ".join(parts) + f". Overall risk trend: {overall_trend} (delta {overall_delta:+.1f})."


# --- 3 Async Tool Functions --------------------------------------------------

async def classify_renewal_decision(
    property_id: str,
    change_summary: dict,
    risk_reevaluation: dict,
    property_context: dict,
) -> dict:
    """
    Classify the renewal decision using few-shot prompt.
    Uses 'renewal_classification_fewshot' prompt.
    Returns: {decision, confidence, primary_drivers, ...}
    """
    pm = get_prompt_manager()

    # Build readable summaries
    change_text = _build_change_summary_text(change_summary)
    risk_text = _build_risk_delta_summary_text(risk_reevaluation)
    overall = risk_reevaluation.get("overall", {})
    overall_delta = overall.get("overall_delta", 0.0)
    overall_trend = overall.get("overall_trend", "STABLE")

    # Get rules-based hint
    rules_hint = _apply_decision_rules(change_summary, risk_reevaluation)

    property_type = property_context.get("property_type", "office")
    address = property_context.get("address", "")
    tiv = property_context.get("total_insured_value", 0)
    property_summary = f"{address}, {property_type}, TIV ${tiv:,.0f}"

    prompt = pm.get_prompt(
        agent="renewal_recommendation",
        name="renewal_classification_fewshot",
        variables={
            "property_summary": property_summary,
            "change_summary": change_text,
            "risk_delta_summary": risk_text,
            "overall_risk_trend": f"delta {overall_delta:+.1f} ({overall_trend}). Rules-based hint: {rules_hint}",
        },
    )

    response_text = await _call_gemini(
        prompt=prompt,
        span_name="classify_renewal_decision",
        span_attrs={
            "property_id": property_id,
            "prompt_template": "renewal_classification_fewshot",
            "prompt_version": "v1",
            "rules_hint": rules_hint,
        },
    )

    result = _parse_json_response(response_text)
    if not result:
        # Fallback using rules
        result = {
            "decision": rules_hint,
            "confidence": "MEDIUM",
            "primary_drivers": ["Rules-based classification (LLM parse error)"],
            "rationale": "Classification determined by decision rules due to parse error.",
            "premium_adjustment_pct": None,
            "renewal_conditions": [],
        }

    return result


async def generate_adjustments(
    property_id: str,
    decision: str,
    change_summary: dict,
    risk_reevaluation: dict,
) -> dict:
    """
    Generate renewal adjustments. ONLY called if decision == 'RENEW_WITH_ADJUSTMENTS'.
    Uses 'adjustment_generation_zero_shot' prompt.
    Returns: {premium_adjustment_pct, coverage_modifications, sublimits_recommended,
              exclusions_recommended, conditions}
    """
    if decision != "RENEW_WITH_ADJUSTMENTS":
        return {
            "premium_adjustment_pct": None,
            "coverage_modifications": [],
            "sublimits_recommended": [],
            "exclusions_recommended": [],
            "conditions": [],
        }

    pm = get_prompt_manager()
    change_text = _build_change_summary_text(change_summary)
    risk_text = _build_risk_delta_summary_text(risk_reevaluation)

    prompt = pm.get_prompt(
        agent="renewal_recommendation",
        name="adjustment_generation_zero_shot",
        variables={
            "property_name": property_id,
            "change_summary": change_text,
            "risk_delta_summary": risk_text,
        },
    )

    response_text = await _call_gemini(
        prompt=prompt,
        span_name="generate_adjustments",
        span_attrs={
            "property_id": property_id,
            "prompt_template": "adjustment_generation_zero_shot",
            "prompt_version": "v1",
        },
    )

    result = _parse_json_response(response_text)
    if not result:
        result = {
            "premium_adjustment_pct": 5,
            "coverage_modifications": ["Review coverage terms"],
            "sublimits_recommended": [],
            "exclusions_recommended": [],
            "conditions": ["Standard loss control review"],
        }

    return result


async def generate_rationale(
    property_id: str,
    decision: str,
    change_summary: dict,
    risk_reevaluation: dict,
    adjustments: dict,
) -> str:
    """
    Generate broker-ready rationale text.
    Uses 'rationale_generation_zero_shot' prompt.
    Returns: one-paragraph string.
    """
    pm = get_prompt_manager()
    change_text = _build_change_summary_text(change_summary)
    risk_text = _build_risk_delta_summary_text(risk_reevaluation)
    adjustments_json = json.dumps(adjustments, indent=2) if adjustments else "None"

    prompt = pm.get_prompt(
        agent="renewal_recommendation",
        name="rationale_generation_zero_shot",
        variables={
            "property_name": property_id,
            "decision": decision,
            "change_summary": change_text,
            "risk_delta_summary": risk_text,
            "adjustments_json": adjustments_json,
        },
    )

    response_text = await _call_gemini(
        prompt=prompt,
        span_name="generate_rationale",
        span_attrs={
            "property_id": property_id,
            "prompt_template": "rationale_generation_zero_shot",
            "prompt_version": "v1",
            "decision": decision,
        },
    )

    # Rationale is plain text, not JSON
    rationale = response_text.strip()
    if rationale.startswith('"') and rationale.endswith('"'):
        rationale = rationale[1:-1]
    return rationale


# --- MAIN Entry Function -----------------------------------------------------

async def generate_renewal_recommendation(
    property_id: str,
    property_name: str,
    change_report: dict,
    risk_reevaluation: dict,
    property_context: dict,
) -> dict:
    """
    MAIN FUNCTION: Generate complete renewal recommendation.
    Runs 3 steps sequentially (each depends on prior output):
      1. Classify renewal decision (few-shot)
      2. Generate adjustments (only if RENEW_WITH_ADJUSTMENTS)
      3. Generate rationale (zero-shot)
    Returns complete recommendation dict.
    """
    with tracer.start_as_current_span("generate_renewal_recommendation") as span:
        span.set_attribute("property_id", property_id)
        span.set_attribute("agent_name", "renewal_recommendation_agent")
        span.set_attribute("material_changes_count", change_report.get("material_count", 0))

        start = time.time()

        # Build change summary dict for tool functions
        change_summary = {
            "material_count": change_report.get("material_count", 0),
            "notable_count": change_report.get("notable_count", 0),
            "cosmetic_count": change_report.get("cosmetic_count", 0),
            "material_changes": change_report.get("material_changes", []),
            "notable_changes": change_report.get("notable_changes", []),
            "overall_change_assessment": change_report.get("overall_change_assessment", ""),
        }

        # Compute risk delta for span
        overall = risk_reevaluation.get("overall", {})
        risk_delta = overall.get("overall_delta", 0.0)

        # -- Step 1: Classify decision --
        classification = await classify_renewal_decision(
            property_id=property_id,
            change_summary=change_summary,
            risk_reevaluation=risk_reevaluation,
            property_context=property_context,
        )

        decision = classification.get("decision", "RENEW_AS_IS")
        confidence = classification.get("confidence", "MEDIUM")

        # -- Step 2: Generate adjustments (conditional) --
        adjustments = await generate_adjustments(
            property_id=property_id,
            decision=decision,
            change_summary=change_summary,
            risk_reevaluation=risk_reevaluation,
        )

        # -- Step 3: Generate rationale --
        rationale = await generate_rationale(
            property_id=property_id,
            decision=decision,
            change_summary=change_summary,
            risk_reevaluation=risk_reevaluation,
            adjustments=adjustments,
        )

        latency = round((time.time() - start) * 1000, 2)

        # Set span attributes
        span.set_attribute("renewal_decision", decision)
        span.set_attribute("confidence", confidence)
        span.set_attribute("risk_delta", risk_delta)
        span.set_attribute("latency_ms", latency)

        return {
            "property_id": property_id,
            "property_name": property_name,
            "decision": decision,
            "confidence": confidence,
            "primary_drivers": classification.get("primary_drivers", []),
            "rationale": rationale,
            "premium_adjustment_pct": adjustments.get("premium_adjustment_pct")
                if decision == "RENEW_WITH_ADJUSTMENTS"
                else classification.get("premium_adjustment_pct"),
            "coverage_modifications": adjustments.get("coverage_modifications", []),
            "sublimits_recommended": adjustments.get("sublimits_recommended", []),
            "exclusions_recommended": adjustments.get("exclusions_recommended", []),
            "conditions": adjustments.get("conditions", [])
                if decision == "RENEW_WITH_ADJUSTMENTS"
                else classification.get("renewal_conditions", []),
            "recommendation_latency_ms": latency,
        }
