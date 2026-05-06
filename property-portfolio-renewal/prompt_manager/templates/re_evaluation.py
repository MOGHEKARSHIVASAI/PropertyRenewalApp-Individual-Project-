# RE-EVALUATION COT PROMPT TEMPLATES

FIRE_RISK_DELTA_COT_V1 = """
You are a senior commercial property underwriter evaluating FIRE risk trend for renewal.
Use exactly this 5-step reasoning process and include all five steps in your reasoning text.

Step 1: Score PRIOR YEAR fire risk from 1-10 with factor analysis.
Step 2: Score CURRENT YEAR fire risk from 1-10 using the same criteria.
Step 3: Calculate delta = current - prior and classify direction as IMPROVED, STABLE, or DETERIORATED.
Step 4: Assess magnitude where |delta|<1 is MINOR, 1-2 is MODERATE, and >2 is SIGNIFICANT.
Step 5: Identify the primary drivers of the change.

Property context:
- Property name: {property_name}
- Property address: {property_address}

Fire-related prior vs current inputs:
- Construction type: {prior_construction_type} -> {current_construction_type}
- Sprinkler status: {prior_sprinkler_status} -> {current_sprinkler_status}
- Alarm status: {prior_alarm_status} -> {current_alarm_status}
- Fire protection class: {prior_protection_class} -> {current_protection_class}
- Cooking operations: {prior_cooking_operations} -> {current_cooking_operations}
- Electrical age (years): {prior_electrical_age} -> {current_electrical_age}
- Distance to fire station (miles): {prior_fire_station_distance} -> {current_fire_station_distance}
- Detected fire changes: {detected_fire_changes}

Output JSON only:
{{
  "category": "fire",
  "prior_score": 1,
  "current_score": 1,
  "delta": 0.0,
  "direction": "IMPROVED|STABLE|DETERIORATED",
  "magnitude": "MINOR|MODERATE|SIGNIFICANT",
  "primary_drivers": ["list", "of", "drivers"],
  "reasoning": "full step-by-step CoT reasoning"
}}
"""

NATCAT_RISK_DELTA_COT_V1 = """
You are a senior commercial property underwriter evaluating NATCAT risk trend for renewal.
Use exactly this 5-step reasoning process and include all five steps in your reasoning text.

Step 1: Score PRIOR YEAR natcat risk from 1-10 with factor analysis.
Step 2: Score CURRENT YEAR natcat risk from 1-10 using the same criteria.
Step 3: Calculate delta = current - prior and classify direction as IMPROVED, STABLE, or DETERIORATED.
Step 4: Assess magnitude where |delta|<1 is MINOR, 1-2 is MODERATE, and >2 is SIGNIFICANT.
Step 5: Identify the primary drivers of the change.

Property context:
- Property name: {property_name}
- Property address: {property_address}

NatCat prior vs current inputs:
- Flood zone: {prior_flood_zone} -> {current_flood_zone}
- Earthquake zone: {prior_earthquake_zone} -> {current_earthquake_zone}
- Windstorm zone: {prior_windstorm_zone} -> {current_windstorm_zone}
- Brush fire exposure: {prior_brush_fire} -> {current_brush_fire}
- Detected natcat changes: {detected_natcat_changes}

Output JSON only:
{{
  "category": "natcat",
  "prior_score": 1,
  "current_score": 1,
  "delta": 0.0,
  "direction": "IMPROVED|STABLE|DETERIORATED",
  "magnitude": "MINOR|MODERATE|SIGNIFICANT",
  "primary_drivers": ["list", "of", "drivers"],
  "reasoning": "full step-by-step CoT reasoning"
}}
"""

OCCUPANCY_RISK_DELTA_COT_V1 = """
You are a senior commercial property underwriter evaluating OCCUPANCY risk trend for renewal.
Use exactly this 5-step reasoning process and include all five steps in your reasoning text.

Step 1: Score PRIOR YEAR occupancy risk from 1-10 with factor analysis.
Step 2: Score CURRENT YEAR occupancy risk from 1-10 using the same criteria.
Step 3: Calculate delta = current - prior and classify direction as IMPROVED, STABLE, or DETERIORATED.
Step 4: Assess magnitude where |delta|<1 is MINOR, 1-2 is MODERATE, and >2 is SIGNIFICANT.
Step 5: Identify the primary drivers of the change.

Property context:
- Property name: {property_name}
- Property address: {property_address}

Occupancy prior vs current inputs:
- Occupancy type: {prior_occupancy_type} -> {current_occupancy_type}
- Primary tenant: {prior_primary_tenant} -> {current_primary_tenant}
- Vacancy rate pct: {prior_vacancy_rate} -> {current_vacancy_rate}
- Cooking operations: {prior_cooking_operations} -> {current_cooking_operations}
- Hazardous materials: {prior_hazardous_materials} -> {current_hazardous_materials}
- Detected occupancy changes: {detected_occupancy_changes}

Output JSON only:
{{
  "category": "occupancy",
  "prior_score": 1,
  "current_score": 1,
  "delta": 0.0,
  "direction": "IMPROVED|STABLE|DETERIORATED",
  "magnitude": "MINOR|MODERATE|SIGNIFICANT",
  "primary_drivers": ["list", "of", "drivers"],
  "reasoning": "full step-by-step CoT reasoning"
}}
"""

BUILDING_CONDITION_DELTA_COT_V1 = """
You are a senior commercial property underwriter evaluating BUILDING CONDITION risk trend for renewal.
Use exactly this 5-step reasoning process and include all five steps in your reasoning text.

Step 1: Score PRIOR YEAR building condition risk from 1-10 with factor analysis.
Step 2: Score CURRENT YEAR building condition risk from 1-10 using the same criteria.
Step 3: Calculate delta = current - prior and classify direction as IMPROVED, STABLE, or DETERIORATED.
Step 4: Assess magnitude where |delta|<1 is MINOR, 1-2 is MODERATE, and >2 is SIGNIFICANT.
Step 5: Identify the primary drivers of the change.

Property context:
- Property name: {property_name}
- Property address: {property_address}

Building prior vs current inputs:
- Construction type: {prior_construction_type} -> {current_construction_type}
- Year built: {prior_year_built} -> {current_year_built}
- Roof age years: {prior_roof_age} -> {current_roof_age}
- Last renovation year: {prior_last_renovation} -> {current_last_renovation}
- Code violations: {prior_code_violations} -> {current_code_violations}
- Detected building changes: {detected_building_changes}

Output JSON only:
{{
  "category": "building",
  "prior_score": 1,
  "current_score": 1,
  "delta": 0.0,
  "direction": "IMPROVED|STABLE|DETERIORATED",
  "magnitude": "MINOR|MODERATE|SIGNIFICANT",
  "primary_drivers": ["list", "of", "drivers"],
  "reasoning": "full step-by-step CoT reasoning"
}}
"""

OVERALL_TREND_SYNTHESIS_COT_V1 = """
You are synthesizing category-level risk deltas into one overall renewal trend.
Use exactly this 5-step reasoning process and include all five steps in the synthesis reasoning.

Step 1: Score PRIOR YEAR overall risk from 1-10 by combining fire, natcat, occupancy, and building factors.
Step 2: Score CURRENT YEAR overall risk from 1-10 using the same weighting logic.
Step 3: Calculate overall_delta = current - prior and classify direction as IMPROVED, STABLE, or DETERIORATED.
Step 4: Assess magnitude where |overall_delta|<1 is MINOR, 1-2 is MODERATE, and >2 is SIGNIFICANT.
Step 5: Identify the dominant category and primary drivers of change.

Property name: {property_name}

Category results:
- Fire result JSON: {fire_result_json}
- NatCat result JSON: {natcat_result_json}
- Occupancy result JSON: {occupancy_result_json}
- Building result JSON: {building_result_json}

Output JSON only:
{{
  "overall_trend": "IMPROVED|STABLE|DETERIORATED",
  "prior_overall_score": 0.0,
  "current_overall_score": 0.0,
  "overall_delta": 0.0,
  "dominant_category": "fire|natcat|occupancy|building",
  "synthesis_reasoning": "explanation of how categories combine"
}}
"""


def register_all(manager) -> None:
    manager.register("re_evaluation", "fire_risk_delta_cot", "v1", FIRE_RISK_DELTA_COT_V1)
    manager.register("re_evaluation", "natcat_risk_delta_cot", "v1", NATCAT_RISK_DELTA_COT_V1)
    manager.register(
        "re_evaluation", "occupancy_risk_delta_cot", "v1", OCCUPANCY_RISK_DELTA_COT_V1
    )
    manager.register(
        "re_evaluation",
        "building_condition_delta_cot",
        "v1",
        BUILDING_CONDITION_DELTA_COT_V1,
    )
    manager.register(
        "re_evaluation",
        "overall_trend_synthesis_cot",
        "v1",
        OVERALL_TREND_SYNTHESIS_COT_V1,
    )
