# Portfolio Optimization and Efficient Frontier Analysis

Multi-asset portfolio optimization and Efficient Frontier analysis using **Modern Portfolio Theory (MPT)** in Python. Evaluates **Global Minimum Variance (GMV)**, **Tangency (Maximum Sharpe Ratio)**, and **Equal-Weight** portfolios across five asset classes (2015–2024).

## Project Structure

```text
portfolio-optimization-efficient-frontier/
├── data/                  # Place your weekly Excel price dataset here (portfolio_data.xlsx)
├── docs/                  # Project report (GROUP 3_Report.pdf)
├── outputs/               # Generated charts (Efficient Frontier, Heatmap, Weights, Growth)
├── src/
│   ├── __init__.py
│   ├── data_ingestion.py  # Excel loading, W-FRI resampling, weekly log returns
│   ├── portfolio_math.py  # MPT optimization (SLSQP), risk contribution, betas, cumulative growth
│   └── visualization.py   # Matplotlib & Seaborn plotting functions
├── main.py                # Pipeline entry point
├── requirements.txt       # Python dependencies
└── .gitignore
```

## Setup & Usage

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Place your weekly Excel dataset at `data/portfolio_data.xlsx` (with a `Date` column and asset price columns: Gold, S&P 500 Index, 20+ Year Treasury Bond ETF, iShares U.S. Real Estate ETF, Nasdaq 100).
3. Run the analysis:
   ```bash
   python main.py
   ```
4. View generated charts in `outputs/`:
   - `efficient_frontier.png`
   - `correlation_heatmap.png`
   - `gmv_weights_donut.png`
   - `tangency_weights_bar.png`
   - `cumulative_growth.png`