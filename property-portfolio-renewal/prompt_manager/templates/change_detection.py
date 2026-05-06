# CHANGE DETECTION PROMPT TEMPLATES

FIELD_COMPARISON_ZERO_SHOT_V1 = """
You are a property data comparison specialist for commercial property insurance renewal.
Compare the CURRENT YEAR and PRIOR YEAR data for this property and list every single
field that has changed between the two years.

PROPERTY ID: {property_id}

PRIOR YEAR DATA:
{prior_year_json}

CURRENT YEAR DATA:
{current_year_json}

Instructions:
- Compare EVERY field in both nested objects
- Use dot notation for nested fields (e.g., "hazards.flood_zone", "protection.sprinkler_status")
- Include ALL changes no matter how small
- Do NOT skip any field

Return ONLY a JSON array, no other text:
[
  {{
    "field_path": "hazards.flood_zone",
    "prior_value": "AE",
    "current_value": "VE"
  }},
  ...
]

If no changes are detected, return: []
"""

CHANGE_SEVERITY_FEW_SHOT_V1 = """
You are a commercial property risk analyst. For each detected field change, classify
its severity as MATERIAL, NOTABLE, or COSMETIC.

Severity definitions:
- MATERIAL: Directly affects risk score or renewal premium/terms
- NOTABLE: Worth flagging in review but may not change terms
- COSMETIC: No risk impact whatsoever

EXAMPLES:

Example 1 - MATERIAL:
Field: hazards.flood_zone | Prior: "AE" | Current: "VE" | Property type: retail
Severity: MATERIAL
Risk category affected: natcat
Risk impact: VE (coastal high-velocity flood zone) carries significantly higher expected loss than AE (riverine). Requires flood sublimit review and premium increase.

Example 2 - MATERIAL:
Field: protection.sprinkler_status | Prior: "full_wet" | Current: "none" | Property type: office
Severity: MATERIAL
Risk category affected: fire
Risk impact: Removal of full sprinkler system removes the primary fire suppression mechanism. Fire risk increases substantially. Renewal terms must be adjusted or policy non-renewed.

Example 3 - NOTABLE:
Field: construction.roof_age_years | Prior: 14 | Current: 15 | Property type: office
Severity: NOTABLE
Risk category affected: building
Risk impact: Roof crossing 15-year threshold warrants inspection and monitoring but does not by itself require premium change.

Example 4 - NOTABLE:
Field: occupancy.vacancy_rate_pct | Prior: 8 | Current: 18 | Property type: retail
Severity: NOTABLE
Risk category affected: occupancy
Risk impact: Vacancy increase from 8% to 18% is notable but below the 25% threshold that would trigger material risk concern.

Example 5 - COSMETIC:
Field: occupancy.primary_tenant | Prior: "ABC Corp" | Current: "ABC Corporation" | Property type: office
Severity: COSMETIC
Risk category affected: none
Risk impact: Legal name format update only. Same tenant, same operations, no risk change.

Example 6 - COSMETIC:
Field: loss.claims_last_3yr | Prior: 0 | Current: 0 | Property type: warehouse
Severity: COSMETIC
Risk category affected: none
Risk impact: No change in loss history.

Now classify this change:
Field: {field_name} | Prior: {prior_value} | Current: {current_value} | Property type: {property_type}

Return ONLY a JSON object, no other text:
{{
  "field_path": "{field_name}",
  "prior_value": "{prior_value}",
  "current_value": "{current_value}",
  "severity": "MATERIAL|NOTABLE|COSMETIC",
  "risk_category_affected": "fire|natcat|occupancy|building|none",
  "risk_impact": "one sentence explanation",
  "reasoning": "brief reasoning based on insurance domain knowledge"
}}
"""


def register_all(manager) -> None:
    manager.register(
        "change_detection",
        "field_comparison_zero_shot",
        "v1",
        FIELD_COMPARISON_ZERO_SHOT_V1,
    )
    manager.register(
        "change_detection", "change_severity_few_shot", "v1", CHANGE_SEVERITY_FEW_SHOT_V1
    )
