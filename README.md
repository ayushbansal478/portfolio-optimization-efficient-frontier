# Portfolio Diagnosis & Restructuring Platform

Goal-based wealth advisory and portfolio restructuring app built with a clean separation between **`backend/`** (quant math, diagnostics, optimization) and **`frontend/`** (Streamlit UI & Plotly charts).

## Key Features
- **Current Portfolio Diagnosis:** One blended expected return, volatility, Sharpe ratio, and asset-level risk contribution breakdown.
- **Risk Profile + Goal Horizon Optimization:** SLSQP optimizer combining investor risk appetite (`Conservative`, `Moderate`, `Aggressive`) with inflation-adjusted goal timelines.
- **Gap-First Rebalancing:** Routes new monthly SIP contributions into underweight asset classes first.
- **Monte Carlo Simulation:** Estimates the probability of reaching each goal.

## Run Locally

```powershell
py -m pip install -r requirements.txt
py -m streamlit run frontend/app.py
```
