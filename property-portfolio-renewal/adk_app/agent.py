import sys
import os
from google.adk.agents.llm_agent import Agent

# Add the project root to sys.path so we can import from agents and mock_apis
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from agents.change_detection import detect_changes_for_property
from agents.property_reevaluation import reevaluate_property_risk
from mock_apis.portfolio_loader import load_portfolio

async def check_property_changes(portfolio_id: str, property_id: str) -> dict:
    """Detects changes in a property given a portfolio ID and a property ID."""
    try:
        portfolio = load_portfolio(portfolio_id)
        props = portfolio.get("properties", [])
        prop = next((p for p in props if p["property_id"] == property_id), None)
        
        if not prop:
            return {"error": f"Property {property_id} not found in portfolio {portfolio_id}."}
            
        result = await detect_changes_for_property(
            property_id=prop["property_id"],
            current_data=prop["current_year"],
            prior_data=prop["prior_year"],
            property_type=prop["property_type"],
        )
        return result
    except Exception as e:
        return {"error": str(e)}

async def detect_and_reevaluate_property_risk(portfolio_id: str, property_id: str) -> dict:
    """Detects changes AND re-evaluates the overall risk for a property across 4 categories."""
    try:
        portfolio = load_portfolio(portfolio_id)
        props = portfolio.get("properties", [])
        prop = next((p for p in props if p["property_id"] == property_id), None)
        
        if not prop:
            return {"error": f"Property {property_id} not found in portfolio {portfolio_id}."}
            
        change_report = await detect_changes_for_property(
            property_id=prop["property_id"],
            current_data=prop["current_year"],
            prior_data=prop["prior_year"],
            property_type=prop["property_type"],
        )
        
        reeval_result = await reevaluate_property_risk(
            property_id=prop["property_id"],
            property_name=prop["property_name"],
            property_address=prop["address"],
            current_data=prop["current_year"],
            prior_data=prop["prior_year"],
            change_report=change_report,
        )
        
        return {
            "change_report": change_report,
            "risk_reevaluation": reeval_result
        }
    except Exception as e:
        return {"error": str(e)}

root_agent = Agent(
    model='gemini-2.5-flash-lite',
    name='renewal_agent',
    description='A property renewal agent that detects changes and re-evaluates risks.',
    instruction='''You are a property renewal assistant.
When a user asks to check changes for a property, use the check_property_changes tool.
When a user asks to re-evaluate risk, use the detect_and_reevaluate_property_risk tool.
Always explain the findings clearly to the user, breaking down the material changes and the risk trends for Fire, NatCat, Occupancy, and Building categories.''',
    tools=[check_property_changes, detect_and_reevaluate_property_risk]
)
