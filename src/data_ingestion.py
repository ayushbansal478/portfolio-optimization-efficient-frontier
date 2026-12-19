"""Data loading and preprocessing for weekly multi-asset price data."""

import numpy as np
import pandas as pd


def load_and_resample_prices(file_path: str, freq: str = "W-FRI") -> pd.DataFrame:
    """Load Excel price data, parse dates, and resample to weekly closing prices."""
    df = pd.read_excel(file_path)
    df["Date"] = pd.to_datetime(df["Date"], dayfirst=True)
    df = df.set_index("Date").sort_index()
    weekly_prices = df.resample(freq).last()
    return weekly_prices


def compute_log_returns(weekly_prices: pd.DataFrame) -> pd.DataFrame:
    """Compute weekly logarithmic returns."""
    return np.log(weekly_prices / weekly_prices.shift(1)).dropna()