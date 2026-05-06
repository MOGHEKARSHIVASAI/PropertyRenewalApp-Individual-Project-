# Demo Scenarios — Property Portfolio Renewal Agent System

This document provides complete demo scripts for two user personas interacting with the system.

---

## Section 1: Setup Instructions

### Starting the System

```bash
# Terminal 1: Start ADK web UI
cd property-portfolio-renewal
python main.py  # or: adk web agents.portfolio_orchestrator

# Terminal 2 (optional): Start A2A server for protocol demo
python main.py --a2a-server

# Open browser: http://localhost:8000
```

### Pre-flight Checks

```bash
# Verify all portfolios are loadable
python main.py --list

# Quick headless test
python main.py --portfolio PF-MIDWEST-001
```

---

## Section 2: Scenario 1 — Junior Analyst Aisha (Southeast Retail)

**Persona:** Aisha is a junior portfolio analyst, ~1.5 years experience, recently promoted from underwriting assistant. She's comfortable with Midwest office portfolios but this is her first time reviewing a coastal retail portfolio.

**Portfolio:** Southeast Retail (PF-SOUTHEAST-001) — 5 properties with coastal exposure, flood zone changes, and occupancy shifts.

### Chat Inputs (in order)

**Input 1:** Start the portfolio review
```
Hi, I need to review the Southeast Retail portfolio for renewal. The file is data/portfolios/southeast_retail.json
```

**Input 2:** Self-introduction (triggers profiling)
```
I'm Aisha — I've been a portfolio analyst for about a year and a half. Just got promoted from underwriting assistant.
```

**Input 3:** Background context
```
Mostly mid-market office portfolios in the Midwest. This is actually my first time reviewing a coastal retail portfolio.
```

**Input 4:** Preference for detail level
```
I'd prefer a detailed walkthrough. I learn better seeing each property explained step by step.
```

**Input 5:** Property drill-down
```
Tell me more about the Gulf Coast Retail Plaza changes.
```

**Input 6:** Term explanation (tests junior-friendly responses)
```
What does FEMA Zone AE mean? How is it different from Zone X?
```

**Input 7:** Another property drill-down
```
What about the 800 Coastal Industrial Ave property?
```

**Input 8:** Portfolio summary request
```
Can you show me the portfolio summary again with all the numbers?
```

### Expected Behaviors
- System profiles Aisha as **junior** → full-walkthrough mode
- Responses include **term definitions** (e.g., FEMA zones, material vs notable)
- Property walkthroughs are **verbose with guidance prompts**
- Portfolio summary uses **narrative format** with emoji indicators

---

## Section 3: Scenario 2 — Senior Manager Robert (Northeast Mixed)

**Persona:** Robert Chen is a senior underwriting manager with 15 years in commercial property. He manages the mid-market segment and prefers concise, exceptions-only review.

**Portfolio:** Northeast Mixed (PF-NORTHEAST-001) — 7 properties with mixed use types, code violations, and occupancy changes.

### Chat Inputs (in order)

**Input 1:** Direct portfolio request with preference stated
```
Northeast Mixed portfolio — exceptions only please. File: data/portfolios/northeast_mixed.json
```

**Input 2:** Self-introduction (triggers profiling)
```
Robert Chen, 15 years in commercial property. I manage the mid-market segment.
```

**Input 3:** Confirm review style
```
Exceptions only, I don't need a walkthrough.
```

**Input 4:** Override a decision
```
Override 44 Elm Street to Renew As-Is. Electrical renovation confirmed, starts next month.
```

**Input 5:** Specific property inquiry
```
What's the bottom line on Harbor View Mixed Use?
```

**Input 6:** Final summary request
```
Generate the final renewal summary for this portfolio.
```

### Expected Behaviors
- System profiles Robert as **senior** → exceptions-only mode
- Responses are **concise, table-formatted, data-first**
- No term definitions or educational content
- Portfolio summary uses **markdown table format**
- Flagged properties only shown by default

---

## Section 4: Key Demo Points to Highlight

### 1. Parallel Processing Speed
- All N properties process simultaneously via `asyncio.gather`
- Show terminal output — all properties start at the same time
- Total batch time ≈ single property time (not N × single)

### 2. Different Output Style for Junior vs Senior
- **Junior (Aisha):** verbose narrative, term definitions, guidance prompts
- **Senior (Robert):** concise tables, exceptions-only, no definitions
- Side-by-side comparison is very effective in demo

### 3. A2A Protocol Demo
- First property in batch goes via A2A HTTP protocol
- Show agent card discovery at `/.well-known/agent.json`
- Remaining properties use direct function calls
- Demonstrates interoperability pattern

### 4. Arize Dashboard (if available)
- Show traces for individual LLM calls
- Highlight token counts and latency per agent
- Show span hierarchy: portfolio → property → agent → LLM call

### 5. Change Detection Accuracy
- Material changes: flood zone, sprinkler status, occupancy type
- Notable changes: roof age crossing thresholds, vacancy shifts
- Cosmetic changes: tenant name formatting, unchanged fields

### 6. Chain-of-Thought Reasoning in Risk Scores
- Each of 4 categories shows prior vs current score
- CoT reasoning explains why score changed
- Overall synthesis combines all 4 categories

---

## Section 5: Troubleshooting

### Common Issues

| Issue | Fix |
|-------|-----|
| `GOOGLE_API_KEY not set` | Add key to `.env` file |
| `429 / ResourceExhausted` | Rate limiting — wait 30s and retry, or reduce portfolio size |
| `Portfolio not found` | Check `data/portfolios/` directory; use `--list` flag |
| `A2A server not available` | Start with `python main.py --a2a-server` in separate terminal |
| `aiohttp not installed` | Run `pip install aiohttp` — only needed for A2A demo |
| `Module not found` errors | Ensure you're in the `property-portfolio-renewal/` directory |

### Rate Limit Mitigation
- The system has built-in fallbacks for 429 errors
- Change detection and risk re-evaluation have deterministic fallback classifiers
- If the LLM is unavailable, results will still be generated (marked as heuristic)

### Quick Smoke Test
```bash
python test_day4.py   # Tests batch pipeline
python test_day5.py   # Tests A2A + profiling
python test_day6.py   # Tests conversational review
python test_day7_integration.py   # Full integration test
```
