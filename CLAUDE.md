# CLAUDE.md — Vittantra

Vittantra is a 90-day investment-research and portfolio-intelligence project
(formerly "AI Financial Analyst"). The owner is learning Python/SQL/ML on top of
a finance background; explanations should be step by step and beginner-friendly,
with exact commands for Windows PowerShell + VS Code when the owner must run
something locally.

## Architecture

```
Data → ML research → Portfolio construction → Multi-asset risk → Rebalancing
→ Risk budgeting → Monitoring → Governance → Remediation → Approval workflow
→ Vittantra app / AI Analyst / Research Copilot → Human decision
```

Each day's module reads earlier days' CSV outputs and writes `dayNN_*.csv`
outputs plus a `dayNN_validation_summary.csv`. Key chain:

| Day | Module | Main output |
|-----|--------|-------------|
| 66 | `portfolio_risk_budgeting.py` | `day66_*` risk budgets |
| 67 | `portfolio_risk_monitor.py` | `day67_portfolio_risk_dashboard.csv` |
| 68 | `portfolio_risk_governance.py` | `day68_*governance*` |
| 69 | `portfolio_risk_remediation.py` | `day69_*remediation*` |
| 69b | `remediation_sizing.py`, `vittantra_approval_page.py` | Sizes the remediation by re-running Days 59–66 (reductions only, every position below 80% of its risk limit); owner approves in the app → `approved_positions.json` → chain re-runs |
| 70 | `portfolio_approval_workflow.py` | `day70_*` tickets, queue, audit log |
| 71–72 | `vittantra_app.py` | Streamlit app (7 pages) |
| 73 | `vittantra_ai_analyst.py` | Analyst brief from Days 67–70 |
| 74 | `vittantra_research_copilot.py` | NL Q&A over Vittantra data |
| 75 | `vittantra_data_hub.py`, `vittantra_live_inputs.py`, `run_vittantra.py` | Free live data → risk chain; one-command pipeline |
| 76 | `fundamental_engine.py`, `vittantra_research_page.py` | SEC EDGAR point-in-time fundamentals and scores |
| 76b | `us_fundamental_engine.py` | All US-listed stocks via SEC frames; sector-relative scores |
| 76c | `multi_asset_universe.py`, `vittantra_markets_page.py` | Rates, credit, FX, commodities, crypto, REITs, alternatives |
| 76d | `macro_drivers.py` | Macro factor betas and attribution per asset class; economic dashboard; CRE by property type |
| 77 | `multi_factor_rating.py` | Five-pillar rating, IC tests; ratings use the IC-weighted composite, point in time |
| 78 | `valuation_engine.py`, `research_report.py` | DCF (FCFF), residual income, DDM, reverse DCF; evidence-linked research notes; `research_any()` gives an on-demand note for any US-listed company from the all-US scan |
| 78b | `world_brief.py` | Free RSS headlines tagged by theme, FOMC/FRED release calendar, data moves linked to headlines |
| 79 | `portfolio_construction.py` | Grinold–Kahn alpha, shrinkage covariance, optimizer within a 4% tracking-error budget; proposal pending human approval |
| 80 | `performance_attribution.py` | Brinson–Fachler (Carino-linked) and pillar-factor attribution of the Day 77 backtest |
| 81 | `whatif_engine.py`, `vittantra_pm_page.py` | What-if weights and macro scenarios with live risk (vol, VaR/ES, beta, Euler shares) |
| 82–84 | `advisory_engine.py`, `vittantra_advisory_page.py`, `advisory_clients.json` | Risk questionnaire / IPS, capital market assumptions, model allocations, suitability engine (CFA III(C)), Monte Carlo goals, client reports |
| 85 | `vittantra_copilot.py` | Copilot across all desks: evidence retrieval with citations, refusals, optional free local LLM (Ollama) with a number-grounding check |
| 86 | `test_governance_rules.py` | One test per non-negotiable rule, run on committed outputs |
| 87–90 | `vittantra_home_page.py`, `case_studies.py`, `DEPLOY.md`, `CAREER_KIT.md`, `CHANGELOG.md` | Home page and polish, free deployment, data-generated case studies, career kit, v1.0 |
| 91 | `private_markets.py` | VC/PE desk: VC method, rounds and option-pool shuffle, cap table, exit waterfall, unit economics, power-law fund math, LBO; fictional deal simulator with real public comps |
| 92 | `trader_agent.py`, `vittantra_trading_page.py` | Trader agent on live prices (history + 15-min snapshot overlay): regime (SPX vs 200-day, VIX), setups (trend, pullback, breakout, downtrend), plans with 2-ATR stop / 3-ATR target / 0.5%-of-book sizing, honest setup backtest with costs; paper blotter in the work record (`paper_trades`, never executed); Academy Trader desk (trade plan, execution report / implementation shortfall), lessons TR1–TR5, item set `trading` |
| 93 | `india_markets.py`, `vittantra_india_page.py`, `vittantra_market.py` | India, kept separate from the US: US \| India switch in the sidebar (India shows only pages with India data, `INDIA_PAGES`; India top-bar ticker and sidebar snapshot); NSE/BSE indices and sectors, India VIX, Nifty 50 stocks, equity/gold/silver/gilt/liquid ETFs, REITs/InvITs, rupee pairs (Yahoo, INR) and Indian macro (FRED OECD/IMF, monthly) → `day93_*`; trader agent runs a separate India book (`trader_agent.MARKETS`, ₹1 crore, Nifty 50 + India VIX regime, lakh/crore formatting); refreshed every 15 min in NSE hours; lesson IA8. Next India phases: equity research, portfolio/risk, advisory (SEBI) |
| 94 | `analyst_agents.py`, `vittantra_agents_page.py` | Agent Desk (US): seven analyst agents (investment analyst morning note with a 'World today' section — world benchmark, Asia-Pacific, Europe, Americas, best/weakest market, equity research note for any US ticker, portfolio construction review, PM decision memo, portfolio analyst attribution, risk analyst report, trader plan) that read only saved outputs, log their steps, cite file · field · value for every number (`Finding`), and end with 'needs your judgment' and limits; morning pack; reviews saved to the work record as `Agent review: <agent>` and counted by the Job Tracker; lesson IA9 (Standard V(A)). New agents: add to `AGENTS` and a review responsibility in `job_tracker.RESPONSIBILITIES` |
| 95 | `economy_monitor.py`, `vittantra_economy_page.py` | Economy page (US and India, follows the market switch): US from FRED (growth, CPI y/y and 3-month annualized, core PCE, jobs, claims, rates, curve, HY spread, NFCI, sentiment) with recession watch (curve inversion, Sahm rule, recession-probability model, claims vs 1-year low), inflation vs 2% and conditions signals; India from MOSPI API (CPI/food, base 2012 to Dec 2025; IIP), RBI home-page rates card (repo, SDF, MSF, CRR, SLR), World Bank (GDP growth, unemployment, current account, reserves), FRED (10y, INR) with inflation-vs-4%-target, real repo rate, growth and rupee signals; every row has source, as-of and Current/Stale status; runs daily in the full refresh; feeds the Investment Analyst agent and lesson IA10 |
| 96 | `tools_lab.py`, `vittantra_tools_page.py` | Tools Lab (Learn): SQL sandbox (SQLite in memory per visitor, authorizer allows only SELECT/READ/FUNCTION, one SELECT/WITH statement, 3 s limit, 500 rows) over tables stocks, valuation, companies, assets, prices, economy with 10 graded exercises (result-set comparison); Python (6, run in Colab/VS Code on the downloadable practice CSV), Excel (7, downloadable openpyxl workbook: STDEV.S, XLOOKUP, AVERAGEIFS, COUNTIFS, PMT, IRR) and Modelling (DCF via `vittantra_pricing.two_stage_value`, first-year loan interest, two-asset volatility) graded numerically against answers computed from the same saved data; progress in `tools_done`. Level 2 (`level: 2`): SQL11–13 (moving average, rolling returns, NULLs), PY7–12 (trend backtest with yesterday's signal, R², rolling vol, minimum-variance weight, historical VaR, Sharpe), XL8–13 (sensitivity table, scenarios, EPS forecast, LBO via `private_markets.lbo`, IFRS 16 lease PV, FIFO vs LIFO) and a Data hunting track DH1–6 (FRED, SEC EDGAR, RBI, World Bank, MOSPI; dated tasks graded against saved values). Never execute user Python on the server |
| 97 | `world_markets.py`, `world_economies.py`, `vittantra_world_page.py` | World view (third option in the market switch, `WORLD_PAGES`; kept separate from US and India): World Home (best/weakest markets today), Markets (local indices by region — Americas, Europe, Asia-Pacific, Middle East & Africa — with the matching US-listed country ETF for USD returns, currencies, 10-year yields), Economy (17 economies: World Bank GDP growth, inflation, unemployment, current account, GDP; FRED OECD 10-year yields; real yield); World ticker and sidebar snapshot; Guide tab 'Careers worldwide' (exams and licences by region). Prices → `day97_world_markets.csv` in the 15-min refresh (Yahoo; benchmark ACWI); economies daily |
| 98 | `thesis_monitor.py`, `vittantra_changes_page.py` | What Changed (Overview): investment-thesis monitor — per position why you own/follow it, what would make you sell, and conditions checked daily on saved data (`METRICS`: price, Day 78 upside, Day 77 rating/trend, Day 76 scores and fundamentals, Day 95 US economy); each value cites file · field · value, missing data reads 'No data'; 'Needs review' = newly broken condition, material move (`Metric.move`) or new SEC filing since the last review; Mark reviewed sets the baseline and logs the decision (keep/add/trim/exit/rewrite — notes, nothing traded); theses saved in `portfolios/<user>.json` (`theses`), visitors per session with examples; Home briefing line; lesson PM10 |
| My Portfolio | `my_portfolio.py`, `vittantra_my_portfolio_page.py` | Anyone builds their own portfolio (templates or holdings from 4,000+ US stocks and 200+ instruments; history for stocks without saved prices is fetched on demand and cached a day); daily Day 81 risk model built per portfolio; judged against the chosen advisory risk level, diversification checks, stress tests; performance since the last save vs the S&P 500; watchlist with daily-move and price alerts (also in the Home briefing); signed-in users save to `portfolios/<user>.json`. Visitors see a market snapshot in the sidebar; the demo risk book (Days 59–70) status is shown to the owner only |
| Cloud | `vittantra_cloud.py`, `vittantra_accounts.py` | Online sign-in (`sign_in_form`, Home welcome card and sidebar): owner signs in with a username — their name from `owner_name` (default `arjun`), optional `owner_username`, or `owner` — plus `owner_password`, and saves everything; anyone can create an account (PBKDF2-hashed passwords in `users.json`) and keeps their own Academy progress in `academy_progress/<user>.json`; saves are committed to GitHub via a token in Streamlit secrets |
| Coach | `vittantra_coach.py` | 4-week guided training (28 days, each ≤ 60 min; every step has page, task, minutes and a "why"); Home card + coach strip on every page ("Take me there" / "Done"); one training day per calendar day — missed days shift the programme, never pile up (`completed_on`); progress in the work record under `training` |
| Daily checklist | `daily_checklist.py` | Home checklist for the day (≤ 60 min; also on India and World Home via `vittantra_welcome.render_checklist_compact`): market & economy check with a cited snapshot from the Investment Analyst agent incl. 'World today' (ACWI, Asia-Pacific, Europe from `day97_world_markets.csv`) (ticked by the person, `daily_log`), then the training day's steps while training runs (training days ≤ 55 min) or the Job Tracker's desk/CFA/lesson steps (tick themselves from saved work); open items stay ○ with Do it; yesterday's open items are shown for information only, never carried into today |
| Levels | `vittantra_levels.py`, `beginner_track.py`, `vittantra_basics_page.py` | Vittantra for everyone: levels New to money / Learning finance / Professional (welcome question on Home for new people, sidebar picker; saved in `profile.level`, default Professional; owner keeps Professional); 'Explain simply' switch (on by default for New to money) adds an 'In plain English' box to each page from live data (`PAGE_EXPLAINERS`; India lines when India is selected; nothing invented); Money Basics page: 10 beginner lessons (MB1–MB10) with live examples (MissingData when absent) and a two-question check; Home checklist follows the level (new: market + Money Basics + try it; learning: market + CFA + lesson; pro unchanged). New pages: add a `PAGE_EXPLAINERS` entry |
| Welcome | `vittantra_welcome.py` | Visitors: welcome card with sign-in on Home. Signed in: sign-in toast, time-of-day greeting, today's three Job Tracker steps with Start buttons and a "why" each, personal briefing on Home (market move, own portfolio, Academy level, pending approvals); owner's name from the optional `owner_name` secret (default Arjun) |
| Guide | `vittantra_guide.py`, `vittantra_guide_page.py` | Guide page (navigation, playbooks, how professionals test factors with live IC and macro-beta evidence, asset-class primers with live numbers, glossary) and a 'How to use this page' box on every page; add a `PAGE_HELP` entry for every new page; 'A day on the desk' (`DAY_ON_THE_DESK`) per role |
| Search & menu | `vittantra_search.py`, `vittantra_chrome.py` | Findability: search box at the top of the sidebar (selectbox over ~4,200 targets: `TOPICS` — concepts/tools/tabs with their page, tab(s), widget state and market — every page, and every company in the all-US scan → its research note via `research-view`/`any-ticker`); `install()` makes st.tabs open the pending tab; menu in six areas (`NAV_GROUPS`; only the current area unfolded); role Focus (`FOCUS`) shows only that job's pages. New features: add a `TOPICS` entry (exact tab label) |
| Tooltips | `vittantra_tooltips.py` | Hover explanations (what it is + why professionals use it) on every metric and table column via `install()`; add a `TIPS` entry for every new metric |
| Job Tracker | `job_tracker.py`, `vittantra_tracker_page.py` | Daily plan of three steps (desk duty for the role of the day — target roles Mon–Fri (`WEEKDAY_ROLES`: investment analyst, equity research, trader, risk/portfolio analyst, PM), Saturday PE/VC, Sunday the weakest; advisor is not in the plan; CFA L2 item set in the weakest topic; next lesson), built only from work before today so it stays put; readiness per role = responsibilities with graded work ≥70; CFA exam countdown and topic focus; evidence pack for interviews; lessons are logged with dates in `lesson_log`. Add new desk tasks/item sets to `RESPONSIBILITIES`/`ITEM_SET_TOPIC` |
| Academy | `academy_content.py`, `academy_live.py`, `academy_desk.py`, `vittantra_academy_page.py` | Learn-by-doing desk for 7 roles (incl. PE/VC analyst at a small fund and a multi-asset trader); progress in `academy_progress.json` |

## Non-negotiable rules

- **No automatic execution.** Nothing may submit or execute trades; keep
  `automatic_execution_authorized_count = 0`. Recommendations go through the
  approval workflow to a human.
- **Remediation must never increase modeled risk.**
- **Advice must pass suitability.** Every recommendation is checked against
  the client profile or IPS; sample clients in `advisory_clients.json` are
  fictional and labelled as such.
- **The AI layer must not invent data.** If Vittantra's outputs do not support
  an answer, say so. Research notes cite source file, field and value for
  every claim.
- **No look-ahead bias** in research: point-in-time data, walk-forward splits.
- Present backtests as historical research results, never as promised returns.

## Finance framework

- Shared formulas live in `vittantra_pricing.py` (Black-Scholes, bond
  analytics, CAPM/WACC/DCF/residual income/DDM) and `vittantra_risk_model.py` (Euler covariance risk
  contributions, delta-adjusted option exposure, Ledoit–Wolf
  constant-correlation shrinkage). Reuse them; don't
  re-implement.
- `test_finance_formulas.py` pins formulas to textbook values; keep it
  green. `FINANCE_AUDIT.md` lists methods, fixes and known simplifications —
  update it when a method changes.
- Sharpe/Sortino use excess returns over the point-in-time T-bill rate for
  long-only portfolios; costs apply to every dollar traded.

## Data

- Free sources only (Yahoo Finance via yfinance, FRED public CSV, public RSS
  feeds, MOSPI API, RBI website, World Bank API; the FRED release calendar uses the free `FRED_API_KEY`).
  FRED rejects custom User-Agent headers: use the default client header. The owner
  cannot pay for data; do not add paid providers.
- Data modes: LIVE when `day75_live_instrument_prices.csv` exists, SAMPLE
  otherwise or with `VITTANTRA_DATA_MODE=sample`. Without live data the
  Day 60 risk engine uses synthetic validation history; label it as such.
- Fundamentals come from SEC EDGAR companyfacts (needs `SEC_USER_AGENT` in
  `.env`; cached in `sec_cache/`, git-ignored). Use only facts filed on or
  before the as-of date.
- Refresh schedule (GitHub Actions): `refresh-prices.yml` every 15 min in US and Indian (NSE) market hours and hourly otherwise (prices, markets, brief, risk chain; commits only the live files, not histories); `refresh-data.yml` daily full run incl. SEC and ratings. The sidebar shows the time from `day75_refresh_stamp.csv`.
  GitHub's free scheduler is best-effort: after the workflow was added (2026-10-04) timed runs
  only began hours later and arrive irregularly (gaps of 3–4 h seen). Manual dispatch always works.
  Fallback if it stays unreliable (owner has not approved it yet): a Claude routine that dispatches
  `refresh-prices.yml` hourly (costs Claude usage; hourly at best).
- Cloud sessions on the personal environment 'AI-Financial-Analyst' can reach FRED, World Bank, MOSPI and RBI
  (not Yahoo/SEC); test Yahoo/SEC code with the fake fetchers in `test_data_hub.py`.

## Academy

- The owner wants to learn by doing the job, not from a book: tasks first,
  lessons on demand. Keep adding desk tasks and lessons as features are built
  (one lesson per new feature).
- Live examples must use Vittantra data and raise `MissingData` rather than
  invent numbers; reference answers are labelled as one reasonable view.
- CFA Level II: tag new lessons in `academy_cfa.LESSON_CFA_TOPIC` and add item
  sets for new features; the owner studies Level II through the desk work.
- `academy_progress.json` is the owner's work record (committed so their work
  can be reviewed).

## Presentation

- Theme: "Night private bank" (dark green-black, brass accents, Source Serif 4
  headings, IBM Plex Sans body, IBM Plex Mono numbers) — colours live in
  `vittantra_theme.py` and `.streamlit/config.toml`; never hard-code colours.
- Professional, not "AI-generated" (owner's request): no emoji in the UI (use ✓/✗ text marks), terse
  institutional wording, explanations in tooltips or the Page guide. Navigation is grouped by function and
  every page has the top bar with the market ticker (`vittantra_chrome.py`).
- The finished Vittantra must look impressive and professional (owner's goal):
  consistent design, clear navigation, no raw/debug output in the UI, labelled
  sources and assumptions. Polish pass (round 1): phone layout in `vittantra_chrome.py` (@media ≤640px: header
  clearance, wrapped top bar, metrics two per row, scrollable tabs, no chart toolbar; sidebar starts collapsed
  on phones and closes after a page is picked). Speed: the web app never downloads research prices on page
  load (`VITTANTRA_NO_DOWNLOAD=1` set in `vittantra_app.py`); the pipeline saves `day77_price_history.csv`.
  Round 2: `vittantra_tooltips.install()` also gives raw column names readable headers (`pretty_label`: snake_case or
  lowercase → 'Modeled risk contribution', 'VaR 99% 1-day (parametric)'; page labels and hidden columns win), shows
  '—' for empty text cells, and tidies Plotly axis/legend/hover titles. Prefer proper labels in new tables anyway.
  Visitor Home: no username hint in the sign-in box; eight equal-height Workspaces cards.

## Working with the owner

- Owner (Arjun) is non-technical and prefers Claude to do the work: create the PR and merge it into
  `main` (that redeploys vittantra.streamlit.app). Explain results plainly; steps only when they must act.
- Claude must never approve risk decisions for the owner; the owner clicks Approve in the app.
- Never ask for or handle secrets in chat; they live in Streamlit Secrets and GitHub repo secrets.
- Career use: resume/LinkedIn wording lives in `CAREER_KIT.md` section 7; keep its numbers accurate.
- Owner applies for roles **worldwide** (investment/research/equity analyst, portfolio construction/management,
  portfolio/risk analyst, trader) and keeps PE/VC (works at a small VC fund); the advisor desk is not in their plan.
  Tools and skills must be globally relevant (IFRS as well as US GAAP; global markets and economies). The US,
  India and World views exist and stay separate. Vittantra is also for everyone (levels).

## Conventions

- New work continues the `dayNN_` numbering; every module ends with a
  validation step and prints a completion line.
- Python 3.11+; dependencies in `requirements.txt`.
- `*.db` files are local only (git-ignored); the committed CSVs let the app run.

## Commands

```bash
pip install -r requirements.txt
python -m unittest discover -p "test_*.py"
streamlit run vittantra_app.py
python run_vittantra.py              # refresh data + run Days 59-73
python run_vittantra.py --sample     # original sample data
python run_vittantra.py --prices     # fast intraday refresh (prices, markets, brief, risk chain)
python vittantra_ai_analyst.py
python vittantra_research_copilot.py
python vittantra_copilot.py           # Day 85 copilot demo (VITTANTRA_LLM=ollama optional)
```
