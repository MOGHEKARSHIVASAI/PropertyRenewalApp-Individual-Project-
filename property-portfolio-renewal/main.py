"""
Property Portfolio Renewal & Risk Re-evaluation Agent System
Main entry point.

Usage:
  python main.py                                    # Run ADK web UI
  python main.py --portfolio PF-MIDWEST-001         # Headless batch
  python main.py --portfolio data/portfolios/...    # Batch by file path
  python main.py --a2a-server                       # Start A2A server
  python main.py --list                             # List portfolios
"""

import argparse
import asyncio
import os
import json

from dotenv import load_dotenv
load_dotenv()

from telemetry.arize_setup import init_arize_tracing
from mock_apis.portfolio_loader import list_portfolios, ensure_dirs


def parse_args():
    parser = argparse.ArgumentParser(description="Property Portfolio Renewal Agent System")
    parser.add_argument("--portfolio", type=str, help="Portfolio ID or path to run batch")
    parser.add_argument("--a2a-server", action="store_true", help="Start A2A server for Change Detection Agent")
    parser.add_argument("--list", action="store_true", help="List available portfolios")
    return parser.parse_args()


async def run_batch_headless(portfolio_id_or_path: str):
    """Run batch processing and print formatted summary."""
    from agents.portfolio_orchestrator import run_portfolio_batch, format_portfolio_summary_for_display

    result = await run_portfolio_batch(portfolio_id_or_path)

    if "error" in result:
        print(f"[FAIL] Error: {result['error']}")
        return

    summary = result["portfolio_summary"]
    display = await format_portfolio_summary_for_display(summary, experience_level="senior")
    print("\n" + "="*60)
    print(display)
    print("="*60)


def start_a2a_server():
    from a2a.change_detection_server import run_server
    run_server(port=8002)


def list_available_portfolios():
    portfolios = list_portfolios()
    print(f"\nAvailable portfolios ({len(portfolios)}):\n")
    for p in portfolios:
        print(f"  {p['portfolio_id']}")
        print(f"    Name: {p['name']}")
        print(f"    Properties: {p['property_count']}")
        print(f"    Renewal date: {p['renewal_date']}")
        print(f"    Current premium: ${p['current_premium']:,}")
        print()


def main():
    args = parse_args()
    ensure_dirs()
    init_arize_tracing()

    if args.list:
        list_available_portfolios()

    elif args.a2a_server:
        print("Starting A2A server for Change Detection Agent...")
        start_a2a_server()

    elif args.portfolio:
        print(f"\nRunning headless batch for: {args.portfolio}")
        asyncio.run(run_batch_headless(args.portfolio))

    else:
        # Default: run ADK web UI
        print("\n[START] Starting Property Portfolio Renewal Agent...")
        print("[LIST] Available portfolios:")
        for p in list_portfolios():
            print(f"   {p['portfolio_id']} - {p['name']} ({p['property_count']} properties)")
        print("\nExample inputs:")
        print("  'Process PF-SOUTHEAST-001 for renewal'")
        print("  'Run batch on data/portfolios/northeast_mixed.json'")
        print("\nLaunching ADK web UI at http://localhost:8000")

        import subprocess
        subprocess.run(["adk", "web", "agents.portfolio_orchestrator"])


if __name__ == "__main__":
    main()
