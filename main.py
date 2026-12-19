"""Entry point for Multi-Asset Portfolio Optimization and Efficient Frontier Analysis."""

import os
from src.data_ingestion import load_and_resample_prices, compute_log_returns
from src.portfolio_math import (
    annualize_stats,
    optimize_gmv,
    optimize_tangency,
    compute_efficient_frontier,
    risk_contribution,
    compute_betas,
    compute_cumulative_growth,
)
from src.visualization import (
    plot_efficient_frontier,
    plot_correlation_heatmap,
    plot_gmv_donut,
    plot_tangency_bar,
    plot_cumulative_growth,
)

DATA_PATH = os.path.join("data", "portfolio_data.xlsx")
RISK_FREE_RATE = 0.02
OUTPUT_DIR = "outputs"


def main():
    if not os.path.exists(DATA_PATH):
        raise FileNotFoundError(
            f"Dataset not found at '{DATA_PATH}'. Place your weekly Excel price file there and re-run."
        )

    # 1. Data Ingestion
    weekly_prices = load_and_resample_prices(DATA_PATH, freq="W-FRI")
    weekly_log_returns = compute_log_returns(weekly_prices)
    assets = list(weekly_prices.columns)

    # 2. Portfolio Statistics
    expected_returns, cov_weekly, cov_annual, annual_vol = annualize_stats(weekly_log_returns)
    corr_matrix = weekly_log_returns.corr()

    print("===== EXPECTED RETURNS (annualized) =====")
    print(expected_returns)
    print("\n===== ANNUALIZED VOLATILITY =====")
    print(annual_vol)
    print("\n===== COVARIANCE MATRIX (annualized) =====")
    print(cov_annual)

    # 3. Optimization
    gmv_weights, gmv_ret, gmv_vol, gmv_sharpe = optimize_gmv(expected_returns, cov_annual, rf=RISK_FREE_RATE)
    tan_weights, tan_ret, tan_vol, tan_sharpe = optimize_tangency(expected_returns, cov_annual, rf=RISK_FREE_RATE)
    target_returns, frontier_vol = compute_efficient_frontier(expected_returns, cov_annual, num_points=50)

    print("\n===== GLOBAL MINIMUM VARIANCE PORTFOLIO =====")
    for asset, w in zip(assets, gmv_weights):
        print(f"{asset}: {round(w, 4)}")
    print(f"Return: {gmv_ret:.4f}, Risk: {gmv_vol:.4f}, Sharpe: {gmv_sharpe:.4f}")

    print("\n===== TANGENCY PORTFOLIO (Max Sharpe) =====")
    for asset, w in zip(assets, tan_weights):
        print(f"{asset}: {round(w, 4)}")
    print(f"Return: {tan_ret:.4f}, Risk: {tan_vol:.4f}, Sharpe: {tan_sharpe:.4f}")

    # 4. Risk Attribution & Betas
    rc_gmv = risk_contribution(gmv_weights, cov_annual)
    rc_tan = risk_contribution(tan_weights, cov_annual)
    print("\nRisk Contribution (GMV):", rc_gmv)
    print("Risk Contribution (Tangency):", rc_tan)

    if "S&P 500 Index" in weekly_log_returns.columns:
        betas = compute_betas(weekly_log_returns, benchmark_col="S&P 500 Index")
        print("\nAsset Betas vs S&P 500:", betas)

    # 5. Cumulative Growth (fixed missing cum_port from original Colab script)
    cum_port = compute_cumulative_growth(weekly_log_returns, gmv_weights, tan_weights)

    # 6. Save Charts
    plot_efficient_frontier(frontier_vol, target_returns, gmv_vol, gmv_ret, tan_vol, tan_ret, OUTPUT_DIR)
    plot_correlation_heatmap(corr_matrix, OUTPUT_DIR)
    plot_gmv_donut(assets, [w * 100 for w in gmv_weights], OUTPUT_DIR)
    plot_tangency_bar(assets, [w * 100 for w in tan_weights], OUTPUT_DIR)
    plot_cumulative_growth(cum_port, OUTPUT_DIR)

    print(f"\nAll charts saved to '{OUTPUT_DIR}/'.")


if __name__ == "__main__":
    main()