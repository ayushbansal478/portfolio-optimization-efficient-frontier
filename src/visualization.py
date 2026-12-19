"""Plotting utilities for Efficient Frontier, Correlation Heatmap, Portfolio Weights, and Growth."""

import os
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
import numpy as np
import pandas as pd
import seaborn as sns


def _ensure_dir(output_dir: str):
    os.makedirs(output_dir, exist_ok=True)


def plot_efficient_frontier(frontier_vol, target_returns, gmv_risk, gmv_return, tan_risk, tan_return, output_dir="outputs"):
    _ensure_dir(output_dir)
    plt.figure(figsize=(11, 6))
    plt.plot(frontier_vol, target_returns, label="Efficient Frontier")
    plt.scatter(gmv_risk, gmv_return, s=200, marker="o", label="GMV Portfolio")
    plt.scatter(tan_risk, tan_return, s=200, marker="*", label="Tangency Portfolio")
    plt.title("Efficient Frontier")
    plt.xlabel("Risk (Annual Volatility)")
    plt.ylabel("Expected Return (Annual)")
    plt.grid(True)
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "efficient_frontier.png"), dpi=150)
    plt.close()


def plot_correlation_heatmap(corr_matrix: pd.DataFrame, output_dir="outputs"):
    _ensure_dir(output_dir)
    plt.figure(figsize=(10, 6))
    sns.heatmap(corr_matrix, annot=True, cmap="coolwarm")
    plt.title("Correlation Heatmap of Weekly Returns")
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "correlation_heatmap.png"), dpi=150)
    plt.close()


def plot_gmv_donut(labels, weights_pct, output_dir="outputs"):
    _ensure_dir(output_dir)
    sizes = np.array(weights_pct)
    colors = ["#ffd1dc", "#c1e1c1", "#c9d7f8", "#f7e7c4", "#e6d7f0"]

    def autopct_nonzero(pct):
        return "" if pct < 0.1 else f"{pct:.1f}%"

    fig, ax = plt.subplots(figsize=(8, 6))
    wedges, _, autotexts = ax.pie(
        sizes,
        labels=None,
        colors=colors[: len(labels)],
        startangle=90,
        autopct=autopct_nonzero,
        pctdistance=0.72,
        wedgeprops=dict(width=0.36, edgecolor="white"),
    )
    for at in autotexts:
        at.set_fontsize(11)
        at.set_fontweight("bold")
        at.set_fontstyle("oblique")
        at.set_color("black")

    ax.add_artist(plt.Circle((0, 0), 0.50, fc="white"))
    legend_labels = [f"{lab} — {w:.2f}%" for lab, w in zip(labels, weights_pct)]
    font_prop = FontProperties(style="oblique", weight="bold", size=11)
    leg = ax.legend(
        wedges,
        legend_labels,
        title="Portfolio Weights",
        loc="center left",
        bbox_to_anchor=(1.02, 0.5),
        frameon=False,
        prop=font_prop,
    )
    for text, w in zip(leg.get_texts(), weights_pct):
        if w == 0:
            text.set_alpha(0.6)

    ax.set_title("Portfolio Weights — Donut Chart (GMV)", fontsize=10, fontweight="semibold")
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "gmv_weights_donut.png"), dpi=150)
    plt.close()


def plot_tangency_bar(labels, weights_pct, output_dir="outputs"):
    _ensure_dir(output_dir)
    colors = ["#b56576", "#6d597a", "#355070", "#8d99ae", "#005f73"]
    final_colors = [(0.7, 0.7, 0.7, 0.5) if w == 0 else c for w, c in zip(weights_pct, colors)]

    plt.figure(figsize=(6, 5))
    bars = plt.bar(labels, weights_pct, color=final_colors)
    for bar, w in zip(bars, weights_pct):
        height = bar.get_height()
        if w > 0:
            plt.text(bar.get_x() + bar.get_width() / 2, height + 1, f"{w:.2f}%", ha="center", va="bottom", fontsize=11, fontweight="bold")
        else:
            plt.text(bar.get_x() + bar.get_width() / 2, 1, "0%", ha="center", va="bottom", fontsize=10, color="gray")

    plt.title("Tangency Portfolio Weights (Maximum Sharpe Ratio)", fontsize=13, fontweight="bold")
    plt.ylabel("Portfolio Weight (%)", fontsize=11)
    plt.ylim(0, max(weights_pct) + 10)
    plt.grid(axis="y", linestyle="--", alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "tangency_weights_bar.png"), dpi=150)
    plt.close()


def plot_cumulative_growth(cum_port: pd.DataFrame, output_dir="outputs"):
    _ensure_dir(output_dir)
    plt.style.use("seaborn-v0_8-whitegrid")
    colors = ["#00A0B0", "#EB6841", "#6B8E23"]

    cum_port.plot(figsize=(11, 6), color=colors, linewidth=2.5)
    plt.title("Cumulative Growth of Portfolio Strategies (2015–2024)", fontsize=16, fontweight="bold", pad=20)
    plt.xlabel("Date", fontsize=12)
    plt.ylabel("Cumulative Return", fontsize=12)
    plt.legend(title="Portfolio Strategy", loc="upper left", fontsize=10, frameon=True, shadow=True)
    plt.grid(True, linestyle="-", alpha=0.6, axis="y")
    plt.tick_params(axis="both", which="major", labelsize=10)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "cumulative_growth.png"), dpi=150)
    plt.close()