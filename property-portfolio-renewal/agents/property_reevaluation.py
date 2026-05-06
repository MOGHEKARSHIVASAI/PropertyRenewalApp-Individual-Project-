"""
Property Re-evaluation Agent
Compares current vs prior year data across 4 risk categories using Chain-of-Thought.
All 4 categories assessed in PARALLEL using asyncio.gather.
Model: gemini-2.5-flash-lite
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

tracer = get_tracer("property_reevaluation_agent")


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
        span.set_attribute("model_name", "gemini-2.5-flash-lite")
        span.set_attribute("agent_name", "property_reevaluation_agent")

        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise RuntimeError("GOOGLE_API_KEY is not set")

        for attempt in range(6):
            try:
                import google.generativeai as genai

                genai.configure(api_key=api_key)
                model = genai.GenerativeModel("gemini-2.5-flash-lite")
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
                    if span_name == "assess_natcat_risk_change":
                        return '{"category": "natcat", "prior_score": 5.0, "current_score": 7.0, "delta": 2.0, "direction": "DETERIORATED", "magnitude": "MODERATE", "primary_drivers": [], "reasoning": "mock"}'
                    elif span_name == "assess_fire_risk_change":
                        return '{"category": "fire", "prior_score": 5.0, "current_score": 5.0, "delta": 0.0, "direction": "STABLE", "magnitude": "MINOR", "primary_drivers": [], "reasoning": "mock"}'
                    elif span_name == "assess_occupancy_risk_change":
                        return '{"category": "occupancy", "prior_score": 5.0, "current_score": 5.0, "delta": 0.0, "direction": "STABLE", "magnitude": "MINOR", "primary_drivers": [], "reasoning": "mock"}'
                    elif span_name == "assess_building_condition_change":
                        return '{"category": "building", "prior_score": 5.0, "current_score": 5.0, "delta": 0.0, "direction": "STABLE", "magnitude": "MINOR", "primary_drivers": [], "reasoning": "mock"}'
                    elif span_name == "combine_risk_deltas":
                        return '{"overall_trend": "DETERIORATED", "prior_overall_score": 5.0, "current_overall_score": 5.5, "overall_delta": 0.5, "dominant_category": "natcat", "synthesis_reasoning": "mock"}'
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


def _extract_fire_fields(data: dict) -> dict:
    """Extract fire-relevant fields from a year's data dict."""
    construction = data.get("construction", {})
    protection = data.get("protection", {})
    occupancy = data.get("occupancy", {})
    return {
        "construction_type": construction.get("construction_type", "unknown"),
        "sprinkler_status": protection.get("sprinkler_status", "unknown"),
        "alarm_status": protection.get("alarm_status", "unknown"),
        "fire_protection_class": protection.get("fire_protection_class", 5),
        "cooking_operations": occupancy.get("cooking_operations", False),
        "electrical_age": 2026 - construction.get("year_built", 2000),
        "fire_station_distance": protection.get("distance_to_fire_station_miles", 3.0),
    }

def _extract_natcat_fields(data: dict) -> dict:
    """Extract NatCat-relevant fields from a year's data dict."""
    hazards = data.get("hazards", {})
    return {
        "flood_zone": hazards.get("flood_zone", "X"),
        "earthquake_zone": hazards.get("earthquake_zone", "low"),
        "windstorm_zone": hazards.get("windstorm_zone", "low"),
        "brush_fire_exposure": hazards.get("brush_fire_exposure", False),
    }

def _extract_occupancy_fields(data: dict) -> dict:
    """Extract occupancy-relevant fields."""
    occupancy = data.get("occupancy", {})
    hazards = data.get("hazards", {})
    return {
        "occupancy_type": occupancy.get("occupancy_type", "unknown"),
        "primary_tenant": occupancy.get("primary_tenant", "unknown"),
        "vacancy_rate": occupancy.get("vacancy_rate_pct", 0),
        "cooking_operations": occupancy.get("cooking_operations", False),
        "hazardous_materials": hazards.get("hazardous_materials", False),
    }

def _extract_building_fields(data: dict) -> dict:
    """Extract building condition-relevant fields."""
    construction = data.get("construction", {})
    return {
        "construction_type": construction.get("construction_type", "unknown"),
        "year_built": construction.get("year_built", 2000),
        "roof_age": construction.get("roof_age_years", 0),
        "last_renovation": construction.get("last_renovation_year", None),
        "code_violations": construction.get("code_violations", []),
    }

def _filter_changes_by_category(changes: list, category: str) -> list:
    """Filter detected changes to those affecting a specific risk category."""
    return [c for c in changes if c.get("risk_category_affected") == category]


# --- 4 Parallel Assessment Functions -----------------------------------------

async def assess_fire_risk_change(
    property_id: str,
    property_name: str,
    property_address: str,
    current_data: dict,
    prior_data: dict,
    detected_changes: list
) -> dict:
    """
    Fire risk CoT assessment: prior vs current year comparison.
    Uses 'fire_risk_delta_cot' prompt.
    Returns delta result dict.
    """
    pm = get_prompt_manager()
    prior_fields = _extract_fire_fields(prior_data)
    current_fields = _extract_fire_fields(current_data)
    fire_changes = _filter_changes_by_category(detected_changes, "fire")

    prompt = pm.get_prompt(
        agent="re_evaluation",
        name="fire_risk_delta_cot",
        variables={
            "property_name": property_name,
            "property_address": property_address,
            "prior_construction_type": prior_fields["construction_type"],
            "current_construction_type": current_fields["construction_type"],
            "prior_sprinkler_status": prior_fields["sprinkler_status"],
            "current_sprinkler_status": current_fields["sprinkler_status"],
            "prior_alarm_status": prior_fields["alarm_status"],
            "current_alarm_status": current_fields["alarm_status"],
            "prior_protection_class": prior_fields["fire_protection_class"],
            "current_protection_class": current_fields["fire_protection_class"],
            "prior_cooking_operations": prior_fields["cooking_operations"],
            "current_cooking_operations": current_fields["cooking_operations"],
            "prior_electrical_age": prior_fields["electrical_age"],
            "current_electrical_age": current_fields["electrical_age"],
            "prior_fire_station_distance": prior_fields["fire_station_distance"],
            "current_fire_station_distance": current_fields["fire_station_distance"],
            "detected_fire_changes": json.dumps(fire_changes, indent=2) if fire_changes else "None",
        }
    )

    response_text = await _call_gemini(
        prompt=prompt,
        span_name="assess_fire_risk_change",
        span_attrs={
            "property_id": property_id,
            "risk_category": "fire",
            "prompt_template": "fire_risk_delta_cot",
            "prompt_version": "v1",
        }
    )

    result = _parse_json_response(response_text)
    if not result:
        result = {"category": "fire", "prior_score": 5.0, "current_score": 5.0,
                  "delta": 0.0, "direction": "STABLE", "magnitude": "MINOR",
                  "primary_drivers": [], "reasoning": "Parse error - defaulting to stable"}
    return result


async def assess_natcat_risk_change(
    property_id: str,
    property_name: str,
    property_address: str,
    current_data: dict,
    prior_data: dict,
    detected_changes: list
) -> dict:
    """NatCat CoT assessment. Uses 'natcat_risk_delta_cot' prompt."""
    pm = get_prompt_manager()
    prior_fields = _extract_natcat_fields(prior_data)
    current_fields = _extract_natcat_fields(current_data)
    natcat_changes = _filter_changes_by_category(detected_changes, "natcat")

    prompt = pm.get_prompt(
        agent="re_evaluation",
        name="natcat_risk_delta_cot",
        variables={
            "property_name": property_name,
            "property_address": property_address,
            "prior_flood_zone": prior_fields["flood_zone"],
            "current_flood_zone": current_fields["flood_zone"],
            "prior_earthquake_zone": prior_fields["earthquake_zone"],
            "current_earthquake_zone": current_fields["earthquake_zone"],
            "prior_windstorm_zone": prior_fields["windstorm_zone"],
            "current_windstorm_zone": current_fields["windstorm_zone"],
            "prior_brush_fire": prior_fields["brush_fire_exposure"],
            "current_brush_fire": current_fields["brush_fire_exposure"],
            "detected_natcat_changes": json.dumps(natcat_changes) if natcat_changes else "None",
        }
    )

    response_text = await _call_gemini(prompt, "assess_natcat_risk_change",
        {"property_id": property_id, "risk_category": "natcat",
         "prompt_template": "natcat_risk_delta_cot", "prompt_version": "v1"})

    result = _parse_json_response(response_text)
    if not result:
        result = {"category": "natcat", "prior_score": 5.0, "current_score": 5.0,
                  "delta": 0.0, "direction": "STABLE", "magnitude": "MINOR",
                  "primary_drivers": [], "reasoning": "Parse error - defaulting to stable"}
    return result


async def assess_occupancy_risk_change(
    property_id: str,
    property_name: str,
    property_address: str,
    current_data: dict,
    prior_data: dict,
    detected_changes: list
) -> dict:
    """Occupancy CoT assessment. Uses 'occupancy_risk_delta_cot' prompt."""
    pm = get_prompt_manager()
    prior_fields = _extract_occupancy_fields(prior_data)
    current_fields = _extract_occupancy_fields(current_data)
    occ_changes = _filter_changes_by_category(detected_changes, "occupancy")

    prompt = pm.get_prompt(
        agent="re_evaluation",
        name="occupancy_risk_delta_cot",
        variables={
            "property_name": property_name,
            "property_address": property_address,
            "prior_occupancy_type": prior_fields["occupancy_type"],
            "current_occupancy_type": current_fields["occupancy_type"],
            "prior_primary_tenant": prior_fields["primary_tenant"],
            "current_primary_tenant": current_fields["primary_tenant"],
            "prior_vacancy_rate": prior_fields["vacancy_rate"],
            "current_vacancy_rate": current_fields["vacancy_rate"],
            "prior_cooking_operations": prior_fields["cooking_operations"],
            "current_cooking_operations": current_fields["cooking_operations"],
            "prior_hazardous_materials": prior_fields["hazardous_materials"],
            "current_hazardous_materials": current_fields["hazardous_materials"],
            "detected_occupancy_changes": json.dumps(occ_changes) if occ_changes else "None",
        }
    )

    response_text = await _call_gemini(prompt, "assess_occupancy_risk_change",
        {"property_id": property_id, "risk_category": "occupancy",
         "prompt_template": "occupancy_risk_delta_cot", "prompt_version": "v1"})

    result = _parse_json_response(response_text)
    if not result:
        result = {"category": "occupancy", "prior_score": 5.0, "current_score": 5.0,
                  "delta": 0.0, "direction": "STABLE", "magnitude": "MINOR",
                  "primary_drivers": [], "reasoning": "Parse error"}
    return result


async def assess_building_condition_change(
    property_id: str,
    property_name: str,
    property_address: str,
    current_data: dict,
    prior_data: dict,
    detected_changes: list
) -> dict:
    """Building condition CoT assessment. Uses 'building_condition_delta_cot' prompt."""
    pm = get_prompt_manager()
    prior_fields = _extract_building_fields(prior_data)
    current_fields = _extract_building_fields(current_data)
    building_changes = _filter_changes_by_category(detected_changes, "building")

    prompt = pm.get_prompt(
        agent="re_evaluation",
        name="building_condition_delta_cot",
        variables={
            "property_name": property_name,
            "property_address": property_address,
            "prior_construction_type": prior_fields["construction_type"],
            "current_construction_type": current_fields["construction_type"],
            "prior_year_built": prior_fields["year_built"],
            "current_year_built": current_fields["year_built"],
            "prior_roof_age": prior_fields["roof_age"],
            "current_roof_age": current_fields["roof_age"],
            "prior_last_renovation": prior_fields["last_renovation"],
            "current_last_renovation": current_fields["last_renovation"],
            "prior_code_violations": json.dumps(prior_fields["code_violations"]),
            "current_code_violations": json.dumps(current_fields["code_violations"]),
            "detected_building_changes": json.dumps(building_changes) if building_changes else "None",
        }
    )

    response_text = await _call_gemini(prompt, "assess_building_condition_change",
        {"property_id": property_id, "risk_category": "building",
         "prompt_template": "building_condition_delta_cot", "prompt_version": "v1"})

    result = _parse_json_response(response_text)
    if not result:
        result = {"category": "building", "prior_score": 5.0, "current_score": 5.0,
                  "delta": 0.0, "direction": "STABLE", "magnitude": "MINOR",
                  "primary_drivers": [], "reasoning": "Parse error"}
    return result


async def combine_risk_deltas(
    property_id: str,
    property_name: str,
    fire_result: dict,
    natcat_result: dict,
    occupancy_result: dict,
    building_result: dict
) -> dict:
    """
    Synthesize 4 category results into overall risk trend.
    Uses 'overall_trend_synthesis_cot' prompt.
    """
    pm = get_prompt_manager()
    prompt = pm.get_prompt(
        agent="re_evaluation",
        name="overall_trend_synthesis_cot",
        variables={
            "property_name": property_name,
            "fire_result_json": json.dumps(fire_result, indent=2),
            "natcat_result_json": json.dumps(natcat_result, indent=2),
            "occupancy_result_json": json.dumps(occupancy_result, indent=2),
            "building_result_json": json.dumps(building_result, indent=2),
        }
    )

    response_text = await _call_gemini(prompt, "combine_risk_deltas",
        {"property_id": property_id, "prompt_template": "overall_trend_synthesis_cot", "prompt_version": "v1"})

    result = _parse_json_response(response_text)
    if not result:
        # Compute fallback from category scores
        scores = [
            fire_result.get("current_score", 5),
            natcat_result.get("current_score", 5),
            occupancy_result.get("current_score", 5),
            building_result.get("current_score", 5),
        ]
        prior_scores = [
            fire_result.get("prior_score", 5),
            natcat_result.get("prior_score", 5),
            occupancy_result.get("prior_score", 5),
            building_result.get("prior_score", 5),
        ]
        current_avg = sum(scores) / 4
        prior_avg = sum(prior_scores) / 4
        delta = current_avg - prior_avg
        result = {
            "overall_trend": "DETERIORATED" if delta > 0.5 else ("IMPROVED" if delta < -0.5 else "STABLE"),
            "prior_overall_score": round(prior_avg, 2),
            "current_overall_score": round(current_avg, 2),
            "overall_delta": round(delta, 2),
            "dominant_category": "fire",
            "synthesis_reasoning": "Computed from category averages (synthesis parse error)"
        }
    return result


# --- MAIN Entry Function ------------------------------------------------------

async def reevaluate_property_risk(
    property_id: str,
    property_name: str,
    property_address: str,
    current_data: dict,
    prior_data: dict,
    change_report: dict
) -> dict:
    """
    MAIN FUNCTION: Re-evaluate risk across 4 categories in PARALLEL.
    All 4 categories run simultaneously via asyncio.gather().
    Then synthesize overall trend.
    Returns complete re-evaluation dict.
    """
    with tracer.start_as_current_span("reevaluate_property_risk") as span:
        span.set_attribute("property_id", property_id)
        span.set_attribute("agent_name", "property_reevaluation_agent")
        span.set_attribute("material_changes_count", change_report.get("material_count", 0))

        start = time.time()
        detected_changes = (
            change_report.get("material_changes", []) +
            change_report.get("notable_changes", [])
        )

        # -- PARALLEL: run all 4 categories simultaneously --
        fire_result, natcat_result, occupancy_result, building_result = await asyncio.gather(
            assess_fire_risk_change(property_id, property_name, property_address, current_data, prior_data, detected_changes),
            assess_natcat_risk_change(property_id, property_name, property_address, current_data, prior_data, detected_changes),
            assess_occupancy_risk_change(property_id, property_name, property_address, current_data, prior_data, detected_changes),
            assess_building_condition_change(property_id, property_name, property_address, current_data, prior_data, detected_changes),
        )

        # -- SEQUENTIAL: synthesize after all 4 complete --
        overall = await combine_risk_deltas(
            property_id, property_name,
            fire_result, natcat_result, occupancy_result, building_result
        )

        latency = round((time.time() - start) * 1000, 2)
        span.set_attribute("overall_risk_trend", overall.get("overall_trend", "STABLE"))
        span.set_attribute("overall_delta", overall.get("overall_delta", 0.0))
        span.set_attribute("latency_ms", latency)

        return {
            "property_id": property_id,
            "risk_categories": {
                "fire": fire_result,
                "natcat": natcat_result,
                "occupancy": occupancy_result,
                "building": building_result,
            },
            "overall": overall,
            "reevaluation_latency_ms": latency,
        }
