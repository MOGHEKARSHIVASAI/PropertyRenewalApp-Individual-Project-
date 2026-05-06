"""
Change Detection Agent
Compares current-year vs prior-year property data.
Identifies and classifies all changes as Material / Notable / Cosmetic.
Model: gemini-2.5-flash-lite
"""

import asyncio
import json
import os
import time
from typing import Any

from dotenv import load_dotenv

load_dotenv()

from prompt_manager import get_prompt_manager
from telemetry.arize_setup import get_tracer

tracer = get_tracer("change_detection_agent")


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
        span.set_attribute("agent_name", "change_detection_agent")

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
                    return "{}"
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


def _flatten_dict(data: dict, prefix: str = "") -> dict:
    """Flatten a nested dictionary using dot notation paths."""
    flat = {}
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            flat.update(_flatten_dict(value, path))
        else:
            flat[path] = value
    return flat


def _fallback_compare_fields(current_data: dict, prior_data: dict) -> list:
    """Local deterministic fallback when LLM is unavailable."""
    current_flat = _flatten_dict(current_data)
    prior_flat = _flatten_dict(prior_data)

    all_paths = sorted(set(current_flat.keys()) | set(prior_flat.keys()))
    changes = []
    for path in all_paths:
        prior_val = prior_flat.get(path)
        current_val = current_flat.get(path)
        if prior_val != current_val:
            changes.append(
                {
                    "field_path": path,
                    "prior_value": prior_val,
                    "current_value": current_val,
                }
            )
    return changes


def _fallback_classify(change: dict, property_type: str) -> dict:
    """Local severity classification heuristic aligned with underwriting rules."""
    field_name = str(change.get("field_path", ""))
    prior = change.get("prior_value")
    current = change.get("current_value")

    severity = "COSMETIC"
    category = "none"
    impact = "No meaningful risk impact."

    if field_name in {
        "hazards.flood_zone",
        "protection.sprinkler_status",
        "occupancy.occupancy_type",
        "occupancy.cooking_operations",
        "hazards.hazardous_materials",
    }:
        severity = "MATERIAL"
    elif field_name in {
        "construction.code_violations",
        "occupancy.vacancy_rate_pct",
        "construction.roof_age_years",
        "protection.fire_protection_class",
    }:
        severity = "NOTABLE"

    if field_name.startswith("hazards."):
        category = "natcat" if "flood_zone" in field_name or "windstorm" in field_name else "building"
    elif field_name.startswith("protection.") or field_name == "occupancy.cooking_operations":
        category = "fire"
    elif field_name.startswith("occupancy."):
        category = "occupancy"
    elif field_name.startswith("construction."):
        category = "building"

    if severity == "MATERIAL":
        impact = f"Material change detected in {field_name}."
    elif severity == "NOTABLE":
        impact = f"Notable change detected in {field_name}; review recommended."

    return {
        **change,
        "field_path": field_name,
        "prior_value": prior,
        "current_value": current,
        "severity": severity,
        "risk_category_affected": category,
        "risk_impact": impact,
        "reasoning": "Heuristic fallback classification used due to unavailable model response.",
    }


async def compare_property_fields(property_id: str, current_data: dict, prior_data: dict) -> list:
    """
    Compare all nested fields between current and prior year data.
    Uses 'field_comparison_zero_shot' prompt.
    Returns list of raw changes: [{field_path, prior_value, current_value}]
    """
    pm = get_prompt_manager()
    prompt = pm.get_prompt(
        agent="change_detection",
        name="field_comparison_zero_shot",
        variables={
            "property_id": property_id,
            "prior_year_json": json.dumps(prior_data, indent=2),
            "current_year_json": json.dumps(current_data, indent=2),
        },
    )

    try:
        response_text = await _call_gemini(
            prompt=prompt,
            span_name="compare_property_fields",
            span_attrs={
                "property_id": property_id,
                "prompt_template": "field_comparison_zero_shot",
                "prompt_version": "v1",
            },
        )
        changes = _parse_json_response(response_text, fallback=[])
        if isinstance(changes, list):
            return changes
    except Exception:
        pass

    return _fallback_compare_fields(current_data=current_data, prior_data=prior_data)


async def classify_change_severity(property_id: str, raw_changes: list, property_type: str) -> list:
    """
    Classify each detected change as MATERIAL / NOTABLE / COSMETIC.
    Uses 'change_severity_few_shot' prompt for each change.
    Runs all classifications in parallel with asyncio.gather.
    Returns enriched change list.
    """
    if not raw_changes:
        return []

    pm = get_prompt_manager()

    async def classify_single(change: dict) -> dict:
        prompt = pm.get_prompt(
            agent="change_detection",
            name="change_severity_few_shot",
            variables={
                "field_name": change.get("field_path", ""),
                "prior_value": str(change.get("prior_value", "")),
                "current_value": str(change.get("current_value", "")),
                "property_type": property_type,
            },
        )

        try:
            response_text = await _call_gemini(
                prompt=prompt,
                span_name="classify_change_severity",
                span_attrs={
                    "property_id": property_id,
                    "field_name": change.get("field_path", ""),
                    "prompt_template": "change_severity_few_shot",
                    "prompt_version": "v1",
                },
            )
            result = _parse_json_response(response_text)
            if result and isinstance(result, dict):
                return {**change, **result}
        except Exception:
            pass

        return _fallback_classify(change, property_type)

    classified = await asyncio.gather(*[classify_single(c) for c in raw_changes])
    return list(classified)


def generate_change_summary(property_id: str, classified_changes: list) -> dict:
    """
    Aggregate classified changes into a summary dict.
    Pure Python - no LLM call needed.
    """
    material = [c for c in classified_changes if c.get("severity") == "MATERIAL"]
    notable = [c for c in classified_changes if c.get("severity") == "NOTABLE"]
    cosmetic = [c for c in classified_changes if c.get("severity") == "COSMETIC"]

    if len(material) >= 3:
        assessment = "Significant changes detected - multiple material changes requiring senior review"
    elif len(material) >= 1:
        assessment = f"{len(material)} material change(s) detected - renewal terms likely affected"
    elif len(notable) >= 2:
        assessment = "Multiple notable changes - review recommended but terms may be unchanged"
    else:
        assessment = "No material changes - property risk profile stable"

    return {
        "property_id": property_id,
        "total_changes": len(classified_changes),
        "material_count": len(material),
        "notable_count": len(notable),
        "cosmetic_count": len(cosmetic),
        "material_changes": material,
        "notable_changes": notable,
        "overall_change_assessment": assessment,
    }


async def detect_changes_for_property(
    property_id: str,
    current_data: dict,
    prior_data: dict,
    property_type: str = "office",
) -> dict:
    """
    Full change detection pipeline for one property.
    Steps: compare_fields -> classify_severity -> generate_summary
    Returns complete change report.
    """
    with tracer.start_as_current_span("detect_changes_for_property") as span:
        span.set_attribute("property_id", property_id)
        span.set_attribute("property_type", property_type)
        span.set_attribute("agent_name", "change_detection_agent")

        start = time.time()

        raw_changes = await compare_property_fields(property_id, current_data, prior_data)
        classified_changes = await classify_change_severity(property_id, raw_changes, property_type)
        summary = generate_change_summary(property_id, classified_changes)

        latency = round((time.time() - start) * 1000, 2)
        span.set_attribute("total_changes_detected", summary["total_changes"])
        span.set_attribute("material_changes_count", summary["material_count"])
        span.set_attribute("latency_ms", latency)

        return {
            **summary,
            "detection_latency_ms": latency,
        }
