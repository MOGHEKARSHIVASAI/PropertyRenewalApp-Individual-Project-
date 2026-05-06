# Property Portfolio Renewal Agent System

AI-powered multi-agent system for commercial property insurance portfolio renewal. Built with Google Gemini 2.5 Flash, Google ADK, and A2A protocol.

## What It Does

Automates renewal review for mid-market commercial property portfolios (5-50 properties). Compares current vs prior year data to detect changes, re-evaluate risk across four categories, and generate renewal recommendations — all in parallel.

Adapts output to user experience level: junior analysts get detailed walkthroughs with definitions; senior managers get exceptions-only tables.

Each property pipeline: **Change Detection** → **Risk Re-evaluation** (4 parallel CoT categories) → **Renewal Recommendation** (few-shot classification + rationale).

## Architecture

```
Portfolio Orchestrator (asyncio.gather fan-out)
  ├── Property 1 ──► Change Detection → Risk Re-eval (4‖) → Recommendation
  ├── Property 2 ──► Change Detection → Risk Re-eval (4‖) → Recommendation
  ├── ...
  └── Property N ──► Change Detection → Risk Re-eval (4‖) → Recommendation
       │
       ▼
  Portfolio Summary + Conversational Review (junior/senior)
```

## Quick Start

```bash
cd property-portfolio-renewal
pip install -r requirements.txt
# Add GOOGLE_API_KEY to .env
python main.py --list          # List portfolios
python main.py --portfolio PF-MIDWEST-001  # Run batch
python main.py                 # ADK web UI
python main.py --a2a-server    # A2A server
```

## Available Portfolios

| ID | Name | Properties | Scenario |
|----|------|-----------|----------|
| PF-MIDWEST-001 | Midwest Office | 6 | Stable, mostly RENEW_AS_IS |
| PF-SOUTHEAST-001 | Southeast Retail | 5 | Coastal risk, flood zones |
| PF-NORTHEAST-001 | Northeast Mixed | 7 | Complex changes, hazmat |

## Agents

| Agent | Model | Role |
|-------|-------|------|
| Change Detection | gemini-2.5-flash-lite | Field comparison + severity classification |
| Property Re-evaluation | gemini-2.5-flash-lite | 4-category parallel CoT risk scoring |
| Renewal Recommendation | gemini-2.5-flash | Few-shot decision + adjustments + rationale |
| Portfolio Orchestrator | gemini-2.5-flash | Batch fan-out, review chat, user profiling |

## Monitoring

Set `ARIZE_SPACE_ID` and `ARIZE_API_KEY` in `.env` for cloud tracing. Without keys, traces print to console.

See `demo_scripts/demo_scenarios.md` for full demo scripts.
