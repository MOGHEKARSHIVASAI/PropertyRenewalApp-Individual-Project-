# RENEWAL RECOMMENDATION PROMPT TEMPLATES

RENEWAL_CLASSIFICATION_FEWSHOT_V1 = """
You are a commercial property renewal decision engine.
Classify each property into one of:
- RENEW_AS_IS
- RENEW_WITH_ADJUSTMENTS
- REFER_TO_SENIOR
- NON_RENEW

Decision guidance:
- RENEW_AS_IS: stable/improved profile, no material issues.
- RENEW_WITH_ADJUSTMENTS: manageable deterioration, terms can be tightened.
- REFER_TO_SENIOR: complex material concerns requiring senior judgment.
- NON_RENEW: risk exceeds acceptable appetite or safety controls have materially failed.

Examples:

Example 1:
Property summary: Chicago Class A office, fully sprinklered, no code issues.
Change summary: 0 material changes, minor cosmetic updates only.
Risk delta summary: fire stable, natcat stable, occupancy stable, building improved slightly.
Overall risk trend: delta -0.2 (stable to slightly improved).
Output:
{{
  "decision": "RENEW_AS_IS",
  "confidence": "HIGH",
  "primary_drivers": ["No material risk changes", "Stable protection systems", "Favorable trend delta"],
  "rationale": "The property remains within appetite with no meaningful deterioration across core risk categories. Current controls and occupancy profile are consistent with prior-year acceptable risk.",
  "premium_adjustment_pct": null,
  "renewal_conditions": []
}}

Example 2:
Property summary: Tampa retail plaza near coast.
Change summary: flood zone AE->VE and occupancy shifted to restaurant with cooking operations.
Risk delta summary: fire deteriorated, natcat deteriorated, occupancy deteriorated, building stable.
Overall risk trend: delta +1.7.
Output:
{{
  "decision": "RENEW_WITH_ADJUSTMENTS",
  "confidence": "HIGH",
  "primary_drivers": ["Flood zone deterioration to VE", "Added cooking fire exposure", "Moderate positive risk delta"],
  "rationale": "The account remains potentially renewable but now has materially higher natcat and fire exposure. Risk is still insurable with targeted pricing and coverage controls to address coastal flood and restaurant operations.",
  "premium_adjustment_pct": 18,
  "renewal_conditions": ["Flood sublimit applied", "Kitchen suppression inspection required", "Higher all-other-perils deductible"]
}}

Example 3:
Property summary: Newark mixed-use warehouse conversion.
Change summary: code violations added, occupancy shifted to higher hazard use, hazardous materials introduced.
Risk delta summary: fire deteriorated, occupancy deteriorated, building deteriorated, natcat stable.
Overall risk trend: delta +2.8.
Output:
{{
  "decision": "REFER_TO_SENIOR",
  "confidence": "HIGH",
  "primary_drivers": ["Multiple material changes", "Hazmat and occupancy complexity", "Significant risk delta"],
  "rationale": "The property moved into a materially different risk profile with compounding drivers across multiple categories. Senior underwriting review is required to evaluate appetite fit, engineering requirements, and potential restrictions.",
  "premium_adjustment_pct": null,
  "renewal_conditions": ["Senior referral required before quote", "Engineering survey within 30 days", "Updated compliance documentation"]
}}

Example 4:
Property summary: Biloxi warehouse with severe operational decline.
Change summary: condemned building, fully vacant, sprinkler decommissioned, and three fire losses.
Risk delta summary: all four categories significantly deteriorated.
Overall risk trend: delta +3.7.
Output:
{{
  "decision": "NON_RENEW",
  "confidence": "HIGH",
  "primary_drivers": ["Condemned status", "Protection system failure", "Severe loss and occupancy deterioration"],
  "rationale": "The property is outside insurable appetite due to structural and life-safety breakdowns, extreme occupancy deterioration, and adverse claims trajectory. The account cannot be responsibly renewed under standard terms.",
  "premium_adjustment_pct": null,
  "renewal_conditions": []
}}

Now classify this case:
Property summary: {property_summary}
Change summary: {change_summary}
Risk delta summary: {risk_delta_summary}
Overall risk trend: {overall_risk_trend}

Return JSON only:
{{
  "decision": "RENEW_AS_IS|RENEW_WITH_ADJUSTMENTS|REFER_TO_SENIOR|NON_RENEW",
  "confidence": "HIGH|MEDIUM|LOW",
  "primary_drivers": ["driver1", "driver2", "driver3"],
  "rationale": "one paragraph",
  "premium_adjustment_pct": 0,
  "renewal_conditions": []
}}
"""

ADJUSTMENT_GENERATION_ZERO_SHOT_V1 = """
You are generating renewal adjustments for a commercial property that can still be renewed.
Use underwriting best practices and ensure output is practical and specific.

Property name: {property_name}
Change summary: {change_summary}
Risk delta summary: {risk_delta_summary}

Return JSON only:
{{
  "premium_adjustment_pct": 0,
  "coverage_modifications": ["modification 1", "modification 2"],
  "sublimits_recommended": ["sublimit recommendation"],
  "exclusions_recommended": ["exclusion recommendation"],
  "conditions": ["loss control condition", "documentation requirement"]
}}
"""

RATIONALE_GENERATION_ZERO_SHOT_V1 = """
You are writing broker-ready rationale text for a renewal outcome.
Write a single concise paragraph in professional underwriting language.
Do not return JSON. Do not include bullet points.

Property name: {property_name}
Decision: {decision}
Change summary: {change_summary}
Risk delta summary: {risk_delta_summary}
Adjustments JSON: {adjustments_json}
"""


def register_all(manager) -> None:
    manager.register(
        "renewal_recommendation",
        "renewal_classification_fewshot",
        "v1",
        RENEWAL_CLASSIFICATION_FEWSHOT_V1,
    )
    manager.register(
        "renewal_recommendation",
        "adjustment_generation_zero_shot",
        "v1",
        ADJUSTMENT_GENERATION_ZERO_SHOT_V1,
    )
    manager.register(
        "renewal_recommendation",
        "rationale_generation_zero_shot",
        "v1",
        RATIONALE_GENERATION_ZERO_SHOT_V1,
    )
