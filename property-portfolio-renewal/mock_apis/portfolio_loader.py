import json
from pathlib import Path

PORTFOLIO_DIR = Path("data/portfolios")
RESULTS_DIR = Path("results")
PROFILES_DIR = Path("data/profiles")

PORTFOLIO_INDEX = {
    "PF-MIDWEST-001": "midwest_office.json",
    "PF-SOUTHEAST-001": "southeast_retail.json",
    "PF-NORTHEAST-001": "northeast_mixed.json",
}


def load_portfolio(portfolio_id_or_path: str) -> dict:
    """Load portfolio by ID or file path. Returns error dict if not found."""
    if portfolio_id_or_path in PORTFOLIO_INDEX:
        path = PORTFOLIO_DIR / PORTFOLIO_INDEX[portfolio_id_or_path]
    else:
        path = Path(portfolio_id_or_path)

    if not path.exists():
        return {
            "error": f"Portfolio not found: '{portfolio_id_or_path}'",
            "available_ids": list(PORTFOLIO_INDEX.keys()),
            "available_paths": [str(PORTFOLIO_DIR / f) for f in PORTFOLIO_INDEX.values()],
        }

    with open(path, "r", encoding="utf-8") as f:
        portfolio = json.load(f)

    portfolio["_loaded_from"] = str(path)
    return portfolio


def list_portfolios() -> list:
    """Return list of all available portfolios with basic metadata."""
    portfolios = []
    for pid, filename in PORTFOLIO_INDEX.items():
        path = PORTFOLIO_DIR / filename
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            portfolios.append(
                {
                    "portfolio_id": pid,
                    "name": data.get("portfolio_name", ""),
                    "property_count": len(data.get("properties", [])),
                    "renewal_date": data.get("renewal_date", ""),
                    "broker": data.get("broker", ""),
                    "current_premium": data.get("current_premium", 0),
                }
            )
    return portfolios


def save_results(portfolio_id: str, results: dict) -> str:
    """Save batch processing results. Returns path where saved."""
    RESULTS_DIR.mkdir(exist_ok=True)
    path = RESULTS_DIR / f"{portfolio_id}_results.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    return str(path)


def load_results(portfolio_id: str) -> dict | None:
    """Load previously saved results. Returns None if not found."""
    path = RESULTS_DIR / f"{portfolio_id}_results.json"
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def ensure_dirs():
    """Create all required data directories."""
    for d in [PORTFOLIO_DIR, RESULTS_DIR, PROFILES_DIR]:
        d.mkdir(parents=True, exist_ok=True)
